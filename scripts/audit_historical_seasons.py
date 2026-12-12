"""Inventory every linked Sleeper season and compare saved manual postseason fixtures.

This is a read-only audit. Historical fixtures are independent expected results;
seasons without manually verified fixtures are reported as uncovered, not passing.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from joetheismannsleg.config import LeagueConfig
from joetheismannsleg.data.client import LeagueClient
from joetheismannsleg.historical import replay_season

LEAGUE_ID = "1247641515757404160"
FIXTURES = (
    Path(__file__).resolve().parents[1] / "src/joetheismannsleg/data/postseason_matchups.json"
)


# Independent league history supplied and confirmed by the league owner.
# Columns: champion, runner-up, consolation winner, Trinket Master.
EXPECTED_AWARDS = {
    "2025": ("Tom Brady's Arm", "Favre From Over", "Wilfork For Food", "Team Jablonski"),
    "2024": ("Sweet Carroll Line", "Favre From Over", "Paper Champions", "Team Jablonski"),
    "2023": ("Tom Brady's Arm", "Favre From Over", "Los Dophins", "Paper Champions"),
    "2022": ("Tiny Bruschi", "Paper Champions", "Hide Your Beagles", "Wilfork For Food"),
    "2021": ("Tiny Bruschi", "Los Dophins", "Paper Champions", "Hide Your Beagles"),
    "2020": ("Favre From Over", "Wilfork For Food", "Tom Brady's Arm", "Hide Your Beagles"),
    "2019": ("Paper Champions", "Tiny Bruschi", "Wilfork For Food", "Sweet Carroll Line"),
}


def compare_awards(replayed):
    """Compare replayed placements against independently confirmed awards.

    Args:
        replayed: Season results keyed by year.

    Returns:
        Descriptions of mismatched or missing awards.
    """
    errors = []
    for year, expected in EXPECTED_AWARDS.items():
        result = replayed.get(year, {})
        standings = result.get("final_standings", {})
        teams = result.get("teams", {})
        for place, name in zip((1, 2, 5, 10), expected, strict=True):
            roster = standings.get(str(place), standings.get(place))
            actual = teams.get(roster)
            if actual == "patjablonski":
                actual = "Team Jablonski"
            if actual != name:
                errors.append(f"{year} place {place}: expected {name}, got {actual}")
    return errors


def bench_points(row):
    """Calculate bench points using decimal arithmetic.

    Args:
        row: Sleeper matchup row containing players, starters, and player scores.

    Returns:
        Total bench points, or None when required data is missing.
    """
    from decimal import Decimal

    players = row.get("players")
    starters = row.get("starters")
    points = row.get("players_points")
    if players is None or starters is None or points is None:
        return None
    bench = set(players) - set(starters) - {"0"}
    if any(points.get(p) is None for p in bench):
        return None
    return float(sum(Decimal(str(points[p])) for p in bench))


def main():
    """Fetch linked seasons, replay results, and write historical audit files.

    Raises:
        RuntimeError: If history is cyclic, empty, or fails validation.
    """
    client = LeagueClient(LeagueConfig(league_id=LEAGUE_ID))
    manual = json.loads(FIXTURES.read_text())
    seasons = []
    league_id = os.environ.get("SLEEPER_LEAGUE_ID", LEAGUE_ID)
    seen = set()
    while league_id:
        if league_id in seen:
            raise RuntimeError(f"Cyclic previous_league_id: {league_id}")
        seen.add(league_id)
        league = client._api_call(f"/league/{league_id}")
        year = str(league["season"])
        rosters = client._api_call(f"/league/{league_id}/rosters")
        users = client._api_call(f"/league/{league_id}/users")
        weeks = {}
        end_week = 16 if int(year) <= 2020 else 17
        live = league.get("status") != "complete" and int(year) >= datetime.now(timezone.utc).year
        if live:
            state = client._api_call("/state/nfl")
            current_week = min(int(state["week"]), end_week)
            completed_week = min(int(state.get("leg", current_week)) - 1, current_week - 1)
        else:
            current_week = completed_week = end_week
        for week in range(1, current_week + 1):
            raw = client._api_call(f"/league/{league_id}/matchups/{week}")
            weeks[str(week)] = [
                {
                    "roster_id": row["roster_id"],
                    "points": row.get("points"),
                    "matchup_id": row.get("matchup_id"),
                    "bench_points": bench_points(row),
                }
                for row in raw
            ]
        seasons.append(
            {
                "season": year,
                "league_id": league_id,
                "current_week": current_week,
                "completed_week": completed_week,
                "live": live,
                "teams": len(rosters),
                "rosters": [
                    {
                        "roster_id": r["roster_id"],
                        "owner_id": r.get("owner_id"),
                        "division": r.get("settings", {}).get("division"),
                    }
                    for r in rosters
                ],
                "users": [
                    {
                        "user_id": u["user_id"],
                        "display_name": u.get("display_name"),
                        "team_name": u.get("metadata", {}).get("team_name"),
                    }
                    for u in users
                ],
                "weeks": weeks,
                "manual_fixture_count": len(manual.get(year, [])),
                "fixture_coverage": "available" if year in manual else "missing",
            }
        )
        print(
            f"Season {year}: {len(rosters)} rosters; "
            f"{len(manual.get(year, []))} manually recorded postseason fixtures"
        )
        league_id = league.get("previous_league_id")
    replayed = {}
    failures = {}
    for season in seasons:
        year = season["season"]
        try:
            replayed[year] = replay_season(season)
            result = replayed[year]
            if not season["live"] and not result["complete"]:
                raise ValueError("Incomplete historical postseason")
            print(f"REPLAY {year}: {len(result['final_standings'])}/10 placements")
            print(
                "STANDINGS",
                year,
                json.dumps(
                    {p: result["teams"][rid] for p, rid in result["final_standings"].items()}
                ),
            )
            if year == "2024":
                print("DIAGNOSTIC 2024", json.dumps(result))
                for a, b in [(6, 1), (6, 10), (1, 10), (5, 9)]:
                    meetings = []
                    for week in range(1, 14):
                        rows = {int(row["roster_id"]): row for row in season["weeks"][str(week)]}
                        x, y = rows[a], rows[b]
                        if x["matchup_id"] is not None and x["matchup_id"] == y["matchup_id"]:
                            meetings.append({"week": week, "a": x["points"], "b": y["points"]})
                    print(
                        "H2H 2024",
                        result["teams"][str(a)],
                        "vs",
                        result["teams"][str(b)],
                        json.dumps(meetings),
                    )
        except (ValueError, KeyError, TypeError) as exc:
            failures[year] = str(exc)
            print(f"REPLAY ERROR {year}: {exc}")
    payload = {
        "schema_version": 2,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seasons": replayed,
        "errors": failures,
    }
    Path("historical_playoff_data.json").write_text(json.dumps(payload, indent=2, allow_nan=False))
    output = Path("historical_sleeper_snapshot.json")
    output.write_text(json.dumps({"seasons": seasons}, indent=2))
    print(f"Saved {len(seasons)} linked seasons to {output}")
    missing = [s["season"] for s in seasons if s["fixture_coverage"] == "missing"]
    print("SEASONS WITHOUT MANUAL EXPECTED RESULTS:", missing)
    errors = compare_awards(replayed)
    print(f"HISTORICAL AWARDS: {28 - len(errors)}/28 matched")
    if failures or errors:
        raise RuntimeError(f"Historical validation failed: {failures}; {errors}")
    if not seasons:
        raise RuntimeError("No linked Sleeper seasons returned")


if __name__ == "__main__":
    main()
