"""Independently reconcile completed live regular-season scores with Sleeper."""
import json
import os
from pathlib import Path

import requests

from joetheismannsleg.data.discovery import discover_league


def main():
    """Fetch fresh source data without the exporter cache or scoring code."""
    root = Path("frontend/public/data")
    seasons = json.loads((root / "analytics.json").read_text())["seasons"]
    snapshots = json.loads(Path("data/playoffs/historical_sleeper_snapshot.json").read_text())

    def fetch(endpoint):
        response = requests.get("https://api.sleeper.app/v1" + endpoint, timeout=30)
        response.raise_for_status()
        return response.json()

    state = fetch("/state/nfl")
    year = str(state["season"])
    anchor = snapshots[max(snapshots)]["league_id"]
    league = discover_league(fetch, anchor, int(year), os.getenv("SLEEPER_LEAGUE_ID"))
    exported = seasons[year]
    owners = {str(r["roster_id"]): str(r["owner_id"]) for r in fetch(f"/league/{league}/rosters")}
    assert owners == exported["owner_ids"], "Live owner IDs differ"
    end = min(int(state["week"]) - 1, 12 if int(year) <= 2020 else 13)
    assert end == exported["completed_regular_weeks"], "Completed week changed"
    actual = {}
    for week in range(1, end + 1):
        rows = fetch(f"/league/{league}/matchups/{week}")
        assert len(rows) == len(owners)
        assert {str(r["roster_id"]) for r in rows} == set(owners)
        for row in rows:
            assert row["matchup_id"] is not None and row["points"] is not None
            actual[(week, str(row["roster_id"]))] = (str(row["matchup_id"]), round(row["points"], 2))
    expected = {}
    for game in exported["regular_games"]:
        for rid, points in zip(game["roster_ids"], game["scores"], strict=True):
            key = (game["week"], rid)
            assert key not in expected
            expected[key] = (str(game["matchup_id"]), round(points, 2))
    assert actual == expected, "Fresh Sleeper matchup scores differ from export"
    assert not exported["coverage_gaps"], "Export coverage gaps"
    print(f"PASS: {year}, league {league}, {end} weeks, {len(owners)} owners, {len(actual)} team scores, {len(actual)//2} matchups")


if __name__ == "__main__":
    main()
