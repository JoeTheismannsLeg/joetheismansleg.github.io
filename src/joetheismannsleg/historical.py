"""Pure replay of a historical Sleeper season into dashboard-independent JSON."""

from collections import defaultdict
from typing import Any

from .bracket_output import serialize_bracket
from .calculations.playoffs import assign_playoff_seeds
from .calculations.postseason import final_placements, game, postseason, snake_draft_order
from .models import Matchup, TeamRecord


def replay_season(season: dict[str, Any]) -> dict[str, Any]:
    """Reconstruct regular-season standings and postseason results from a snapshot.

    Args:
        season: Normalized season snapshot containing rosters, users, and weekly scores.

    Returns:
        Season results, including seeds, bracket, placements, and draft order.

    Raises:
        ValueError: If required league or regular-season data is invalid.
    """
    year = int(season["season"])
    regular_end = 12 if year <= 2020 else 13
    rosters = season["rosters"]
    if len(rosters) != 10:
        raise ValueError(f"{season['season']}: expected ten rosters")
    names = {str(r["roster_id"]): str(r["roster_id"]) for r in rosters}
    divisions = {str(r["roster_id"]): str(r.get("division")) for r in rosters}
    if "None" in divisions.values() or len(set(divisions.values())) != 2:
        raise ValueError(f"{season['season']}: incomplete or invalid divisions")
    users = {u["user_id"]: u for u in season["users"]}
    for roster in rosters:
        rid = str(roster["roster_id"])
        user = users.get(roster.get("owner_id"), {})
        names[rid] = user.get("team_name") or user.get("display_name") or f"Roster {rid}"
    records = {rid: TeamRecord(rid) for rid in names}
    regular = []
    scores = {}
    bench_scores = {}
    coin_winners = season.get("coin_winners", {})
    completed_week = int(season.get("completed_week", regular_end + 4))
    current_week = int(season.get("current_week", completed_week))
    live_scores: dict[tuple[int, str], float] = {}
    for week in range(1, min(current_week, regular_end + 4) + 1):
        rows = season["weeks"].get(str(week))
        if rows is None:
            raise ValueError(f"{season['season']}: missing week {week}")
        pairs: dict[int, list[dict[str, Any]]] = defaultdict(list)
        observed = set()
        for row in rows:
            rid = str(row["roster_id"])
            if rid not in records:
                raise ValueError(f"{season['season']}: unknown roster {rid}")
            if rid in observed:
                raise ValueError(f"{season['season']}: duplicate roster {rid} week {week}")
            observed.add(rid)
            value = row.get("points")
            if row.get("bench_points") is not None:
                bench_scores[(week, rid)] = row["bench_points"]
            if week > regular_end and value is not None:
                live_scores[(week, rid)] = float(value)
                if week <= completed_week:
                    scores[(week, rid)] = float(value)
            if week <= regular_end and row.get("matchup_id") is not None:
                pairs[row["matchup_id"]].append(row)
        if week <= min(regular_end, completed_week):
            if len(observed) != 10:
                raise ValueError(
                    f"{season['season']}: week {week} has {len(observed)} of ten rosters"
                )
            for matchup_id, pair in pairs.items():
                if len(pair) != 2:
                    raise ValueError(f"{season['season']}: week {week} unmatched game {matchup_id}")
                a, b = pair
                if a.get("points") is None or b.get("points") is None:
                    raise ValueError(f"{season['season']}: week {week} incomplete scores")
                aid, bid = str(a["roster_id"]), str(b["roster_id"])
                ap, bp = float(a["points"]), float(b["points"])
                resolved = game(
                    str(matchup_id),
                    aid,
                    bid,
                    (week,),
                    {(week, aid): ap, (week, bid): bp},
                    bench_scores=bench_scores,
                    coin_winner=coin_winners.get(f"regular:{week}:{matchup_id}"),
                )
                if resolved.winner is None:
                    raise ValueError(f"Unresolved matchup tie: week {week}, game {matchup_id}")
                regular.append(
                    Matchup(
                        matchup_id,
                        week,
                        aid,
                        ap,
                        bid,
                        bp,
                        resolved_winner=1 if resolved.winner == aid else 2,
                    )
                )
                records[aid].points_for += ap
                records[aid].points_against += bp
                records[bid].points_for += bp
                records[bid].points_against += ap
                if resolved.winner == aid:
                    records[aid].wins += 1
                    records[bid].losses += 1
                else:
                    records[bid].wins += 1
                    records[aid].losses += 1
    seed_trace: dict[str, list[dict[str, Any]]] = {}
    seeds = assign_playoff_seeds(list(records.values()), divisions, regular, seed_trace).seeds
    games = (
        postseason(seeds, scores, season=year, bench_scores=bench_scores, coin_winners=coin_winners)
        if seeds
        else {}
    )
    placements = final_placements(games)
    return {
        "season": str(season["season"]),
        "league_id": season["league_id"],
        "teams": names,
        "divisions": divisions,
        "records": {rid: record.to_dict() for rid, record in records.items()},
        "seeds": seeds,
        "seed_trace": seed_trace,
        "games": serialize_bracket(games, live_scores, year, current_week),
        "completed_week": completed_week,
        "current_week": current_week,
        "final_standings": placements,
        "draft_order": snake_draft_order(placements),
        "complete": len(placements) == 10,
    }
