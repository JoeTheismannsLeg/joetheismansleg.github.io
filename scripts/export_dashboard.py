"""Export static dashboard data without changing the historical archive."""

import os
import time
from functools import cache

from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from pathlib import Path

from joetheismannsleg.analytics import season_analytics
from joetheismannsleg.config import LeagueConfig
from joetheismannsleg.data.client import LeagueClient
from joetheismannsleg.data.discovery import discover_league
from joetheismannsleg.historical import replay_season
from scripts.playoff_lifecycle import ROOT, read, snapshot, write
from scripts.roster_history import draft_picks_with_context, ownership_events, ownership_intervals, weekly_ownership_gaps, player_points, faab_spent, weekly_owners, starter_slots, slot_discrepancies

OUT = Path("frontend/public/data")


class ExportClient(LeagueClient):
    """Deduplicate requests only within one fresh export process."""

    @cache
    def _api_call(self, endpoint):
        """Fetch an endpoint once, with bounded retries and pacing.

        Args:
            endpoint: Sleeper API endpoint.

        Returns:
            Fresh decoded response for this execution.
        """
        if not getattr(self, "_export_adapter_ready", False):
            self.session.mount(
                "https://",
                HTTPAdapter(
                    max_retries=Retry(
                        total=3,
                        backoff_factor=1,
                        status_forcelist=(429, 500, 502, 503, 504),
                        allowed_methods=frozenset({"GET"}),
                        respect_retry_after_header=True,
                    )
                ),
            )
            self._export_adapter_ready = True
        time.sleep(0.15)
        return super()._api_call(endpoint)


def main():
    """Publish archived scores and current projections, with weekly lineup details."""
    archive = read(ROOT / "historical_playoff_data.json")["seasons"]
    snapshots = read(ROOT / "historical_sleeper_snapshot.json")
    override = os.getenv("SLEEPER_LEAGUE_ID")
    offline = os.getenv("DASHBOARD_OFFLINE") == "1"
    anchor = snapshots[max(snapshots)]["league_id"]
    client = None if offline else ExportClient(LeagueConfig(league_id=anchor))
    live_configured = False
    nfl_season_type = None
    if client is not None:
        state = client._api_call("/state/nfl")
        year = str(state["season"])
        nfl_season_type = state.get("season_type")
        if state.get("season_type") == "regular" or int(state["week"]) > 0:
            league_id = discover_league(client._api_call, anchor, int(year), override)
            end = 16 if int(year) <= 2020 else 17
            week = min(max(int(state["week"]), 0), end)
            completed = min(max(int(state["week"]) - 1, 0), end)
            if year not in archive or not archive[year]["complete"]:
                snap = snapshot(client, league_id, week, completed)
                snapshots[year] = snap
                archive[year] = replay_season(snap)
            live_configured = True
    analytics = {}
    player_history = {}
    coverage = {}
    historical_leagues = {}
    if client is not None:
        cursor = anchor
        seen = set()
        while cursor and cursor not in seen:
            seen.add(cursor)
            metadata = client._api_call(f'/league/{cursor}')
            historical_leagues[str(metadata['season'])] = cursor
            cursor = metadata.get('previous_league_id')
    for year, snap in snapshots.items():
        historical_leagues[year] = snap['league_id']
    # Earlier linked seasons may have roster history without bracket archives.
    for year, league in historical_leagues.items():
        if year not in snapshots:
            coverage[year] = {'league_id': league, 'status': 'linked league; bracket archive unavailable'}
    for year, snap in snapshots.items():
        result = archive[year]
        replay = replay_season(snap)
        analytics[year] = season_analytics(snap, result, replay)
        trace = replay["seed_trace"]
        replay_ranks = {str(team): int(rank) for rank, team in replay["seeds"].items()}
        archive_ranks = {str(team): int(rank) for rank, team in result["seeds"].items()}
        seed_discrepancies = {
            team: replay_ranks.get(team)
            for team, rank in archive_ranks.items()
            if replay_ranks.get(team) != rank
        }
        teams = {str(r["roster_id"]): r for r in snap["rosters"]}
        users = {u["user_id"]: u for u in snap["users"]}
        if client is not None:
            raw_users = client._api_call(f"/league/{snap['league_id']}/users")
            users = {u["user_id"]: u for u in raw_users}
        avatars = {
            rid: users.get(r.get("owner_id"), {}).get("avatar") for rid, r in teams.items()
        }
        weekly_records = {}
        records = {rid: {"W": 0, "L": 0, "T": 0} for rid in teams}
        for number, rows in sorted(snap["weeks"].items(), key=lambda item: int(item[0])):
            if int(number) <= min(snap["completed_week"], 12 if int(year) <= 2020 else 13):
                groups = {}
                for row in rows:
                    if row["matchup_id"] is not None:
                        groups.setdefault(row["matchup_id"], []).append(row)
                for pair in groups.values():
                    if len(pair) == 2 and all(row["points"] is not None for row in pair):
                        a, b = pair
                        if a["points"] != b["points"]:
                            winner, loser = (a, b) if a["points"] > b["points"] else (b, a)
                            records[str(winner["roster_id"])]["W"] += 1
                            records[str(loser["roster_id"])]["L"] += 1
                        else:
                            for row in pair:
                                records[str(row["roster_id"])]["T"] += 1
            weekly_records[number] = {rid: record.copy() for rid, record in records.items()}
        slots = []
        if client is not None:
            slots = starter_slots(client._api_call(f"/league/{snap['league_id']}"))
        write(OUT / year / "season.json", {
            **result, "seed_trace": trace, "seed_discrepancies": seed_discrepancies, "avatars": avatars, "weekly_records": weekly_records,
            "owner_ids": {rid: str(roster["owner_id"]) for rid, roster in teams.items() if roster.get("owner_id")},
            "starter_slots": slots,
            "starter_slots_source": "season league configuration" if slots else "unavailable",
        })
        if client is not None:
            league = snap['league_id']
            current_rosters = client._api_call(f'/league/{league}/rosters')
            drafts = []
            draft_audit = []
            for draft in client._api_call(f'/league/{league}/drafts'):
                picks = client._api_call(f"/draft/{draft['draft_id']}/picks")
                draft_audit.append({'draft_id': draft['draft_id'], 'status': draft.get('status'), 'observed_picks': len(picks), 'expected_picks': (draft.get('settings') or {}).get('rounds', 0) * (draft.get('settings') or {}).get('teams', 0) or None, 'duplicate_pick_numbers': len(picks) - len({p.get('pick_no') for p in picks})})
                drafts.extend(draft_picks_with_context(draft, picks, current_rosters))
            team_names = result['teams']
            transactions = {}
            round_audit = {}
            duplicate_ids = set()
            conflicting_ids = set()
            # Probe all NFL regular/postseason round endpoints, including offseason zero.
            for round_number in range(0, 19):
                batch = client._api_call(f'/league/{league}/transactions/{round_number}')
                round_audit[str(round_number)] = len(batch)
                for tx in batch:
                    tid = tx['transaction_id']
                    if tid in transactions:
                        duplicate_ids.add(tid)
                        if transactions[tid] != tx:
                            conflicting_ids.add(tid)
                    transactions[tid] = tx
            coverage[year] = {'league_id': league, 'status': 'fetched; source completeness unverified', 'draft_picks': len(drafts), 'draft_audit': draft_audit, 'transactions': len(transactions), 'transaction_round_counts': round_audit, 'duplicate_transaction_ids': sorted(duplicate_ids), 'conflicting_transaction_ids': sorted(conflicting_ids), 'lineup_weeks': len(snap['weeks'])}
            roster_history = {
                'drafts': drafts,
                'transactions': sorted(transactions.values(), key=lambda tx: tx.get('created', 0)),
                'rosters': current_rosters,
                'traded_picks': client._api_call(f'/league/{league}/traded_picks'),
                'conflicting_transaction_ids': sorted(conflicting_ids),
                'available': True,
            }
            events, discrepancies = ownership_events(drafts, transactions.values(), roster_history['rosters'])
            roster_history['ownership_discrepancies'] = discrepancies
            roster_history['faab_spent'] = {rid: faab_spent(transactions.values(), int(rid)) for rid in team_names}
            coverage[year]['weekly_ownership_gaps'] = {}
            coverage[year]['ownership_discrepancies'] = len(discrepancies)
            coverage[year]['unknown_event_timestamps'] = sum(event['at'] is None for changes in events.values() for event in changes)
            coverage[year]['ownership_event_conflicts'] = sum(bool(event.get('ownership_conflict')) for changes in events.values() for event in changes)
            coverage[year]['ambiguous_chronology_players'] = sum(any(not interval['chronology_verified'] for interval in ownership_intervals(changes)) for changes in events.values())
            for pid, changes in events.items():
                history = player_history.setdefault(pid, {'weeks': [], 'drafts': [], 'transactions': []})
                history.setdefault('ownership_intervals', []).extend({'season': year, **interval, 'team_name': team_names.get(str(interval['roster_id']))} for interval in ownership_intervals(changes))
                history.setdefault('ownership', []).extend({'season': year, **event, 'from_name': team_names.get(str(event['from'])), 'to_name': team_names.get(str(event['to']))} for event in changes)
            write(OUT / year / 'roster-history.json', roster_history)
            for pick in drafts:
                pid = pick.get('player_id')
                if pid:
                    player_history.setdefault(pid, {'weeks': [], 'drafts': [], 'transactions': []})['drafts'].append({'season': year, **pick, 'team_name': team_names.get(str(pick.get('roster_id')))})
            for tx in transactions.values():
                for pid in set(tx.get('adds') or {}) | set(tx.get('drops') or {}):
                    player_history.setdefault(pid, {'weeks': [], 'drafts': [], 'transactions': []})['transactions'].append({'season': year, **tx, 'team_names': team_names})
        else:
            write(OUT / year / 'roster-history.json', {'available': False, 'drafts': [], 'transactions': [], 'rosters': []})
        for week, rows in snap["weeks"].items():
            detail = rows
            if client is not None:
                detail = client._api_call(f"/league/{snap['league_id']}/matchups/{week}")
            write(OUT / year / f"week-{week}.json", detail)
            if client is not None:
                coverage[year]["weekly_ownership_gaps"][str(week)] = weekly_ownership_gaps(events, detail)
                observed = weekly_owners(detail)
                coverage[year].setdefault("starter_slot_discrepancies", {})[str(week)] = slot_discrepancies(slots, detail)
                coverage[year].setdefault("weekly_owner_conflicts", {})[str(week)] = {pid: ids for pid, ids in observed.items() if len(ids) > 1}
                for pid, ids in observed.items():
                    history = player_history.setdefault(pid, {"weeks": [], "drafts": [], "transactions": []})
                    history.setdefault("weekly_ownership", []).append({
                        "season": year, "week": int(week), "roster_ids": ids,
                        "teams": [result["teams"].get(str(rid), str(rid)) for rid in ids],
                        "complete": int(week) <= snap["completed_week"],
                        "source": "matchup snapshot", "conflict": len(ids) > 1,
                    })
            if client is not None:
                for row in detail:
                    starters = row.get("starters") or []
                    for pid in set(row.get("players") or []) | set(starters):
                        if not pid or pid == "0":
                            continue
                        points = player_points(row, pid)
                        player_history.setdefault(pid, {"weeks": [], "drafts": [], "transactions": []})["weeks"].append({"season": year, "week": int(week), "team": result["teams"].get(str(row["roster_id"]), str(row["roster_id"])), "role": "Starter" if pid in starters else "Bench", "points": points, "complete": int(week) <= snap["completed_week"]})
    write(OUT / "analytics.json", {"schema_version": 1, "seasons": analytics})
    write(OUT / "history-coverage.json", coverage)
    for pid, history in player_history.items():
        write(OUT / "players" / f"{pid}.json", history)
    if client is not None:
        players = client._api_call("/players/nfl")
        write(
            OUT / "players.json",
            {
                pid: {
                    "name": p.get("full_name") or pid,
                    "position": p.get("position"),
                    "fantasy_positions": p.get("fantasy_positions") or [],
                    "team": p.get("team"),
                }
                for pid, p in players.items()
            },
        )
    write(
        OUT / "index.json",
        {"seasons": sorted(archive, reverse=True), "live_configured": live_configured, "nfl_season_type": nfl_season_type},
    )


if __name__ == "__main__":
    main()
