"""Separate archival verification from live refresh."""

import argparse
import difflib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import urlopen

import jsonschema

from joetheismannsleg.config import LeagueConfig
from joetheismannsleg.data.client import LeagueClient
from joetheismannsleg.data.discovery import discover_league
from joetheismannsleg.historical import replay_season
from scripts.audit_historical_seasons import LEAGUE_ID, bench_points, compare_awards

ROOT = Path("data/playoffs")
SCHEMA = Path("schemas/playoff-data.schema.json")


def read(path):
    """Read a JSON file.

    Args:
        path: Path to the JSON file.

    Returns:
        Decoded JSON value.
    """
    return json.loads(path.read_text())


def write(path, value):
    """Write a deterministic JSON file, creating parent directories.

    Args:
        path: Destination file path.
        value: JSON-serializable value.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def snapshot(client, league_id, current=None, completed=None):
    """Capture league data through the requested week.

    Args:
        client: Sleeper API client.
        league_id: League identifier.
        current: Last week to fetch; defaults to the season end.
        completed: Last completed week; defaults to the season end.

    Returns:
        Normalized league snapshot.
    """
    league = client._api_call(f"/league/{league_id}")
    year = int(league["season"])
    end = 16 if year <= 2020 else 17
    current = end if current is None else current
    completed = end if completed is None else completed
    rosters = client._api_call(f"/league/{league_id}/rosters")
    users = client._api_call(f"/league/{league_id}/users")
    weeks = {}
    for week in range(1, current + 1):
        rows = client._api_call(f"/league/{league_id}/matchups/{week}")
        weeks[str(week)] = sorted(
            [
                {
                    "roster_id": r["roster_id"],
                    "points": r.get("points"),
                    "matchup_id": r.get("matchup_id"),
                    "bench_points": bench_points(r),
                }
                for r in rows
            ],
            key=lambda r: r["roster_id"],
        )
    return {
        "season": str(year),
        "league_id": league_id,
        "current_week": current,
        "completed_week": completed,
        "rosters": sorted(
            [
                {
                    "roster_id": r["roster_id"],
                    "owner_id": r.get("owner_id"),
                    "division": r.get("settings", {}).get("division"),
                }
                for r in rosters
            ],
            key=lambda r: r["roster_id"],
        ),
        "users": sorted(
            [
                {
                    "user_id": u["user_id"],
                    "display_name": u.get("display_name"),
                    "team_name": u.get("metadata", {}).get("team_name"),
                }
                for u in users
            ],
            key=lambda u: u["user_id"],
        ),
        "weeks": weeks,
    }


def payload(seasons):
    """Build and validate a versioned playoff feed.

    Args:
        seasons: Season results keyed by year.

    Returns:
        Schema-validated feed.

    Raises:
        jsonschema.ValidationError: If the feed violates the schema.
    """
    value = {
        "schema_version": 2,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seasons": seasons,
        "errors": {},
    }
    jsonschema.validate(value, read(SCHEMA), format_checker=jsonschema.FormatChecker())
    return value


def game_window(year, week):
    """Determine whether NFL games are currently active.

    Args:
        year: NFL season year.
        week: Regular-season week number.

    Returns:
        Whether a game is active or within its unfinished six-hour window.

    Raises:
        RuntimeError: If the schedule contains no events.
    """
    url = (
        "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
        f"?dates={year}&seasontype=2&week={week}"
    )
    with urlopen(url, timeout=30) as response:
        events = json.load(response)["events"]
    if not events:
        raise RuntimeError("NFL schedule returned no events")
    now = datetime.now(timezone.utc)
    for event in events:
        start = datetime.fromisoformat(event["date"].replace("Z", "+00:00"))
        status = event["status"]["type"]
        if status["state"] == "in" or (
            not status["completed"] and start <= now <= start + timedelta(hours=6)
        ):
            return True
    return False


def rebuild(client):
    """Rebuild and publish the validated historical archive.

    Args:
        client: Sleeper API client.

    Raises:
        RuntimeError: If league history is cyclic or historical validation fails.
    """
    snapshots = {}
    league_id = LEAGUE_ID
    seen = set()
    while league_id:
        if league_id in seen:
            raise RuntimeError("Cyclic league history")
        seen.add(league_id)
        league = client._api_call(f"/league/{league_id}")
        snap = snapshot(client, league_id)
        snapshots[snap["season"]] = snap
        league_id = league.get("previous_league_id")
    results = {year: replay_season(snap) for year, snap in snapshots.items()}
    if compare_awards(results) or not all(r["complete"] for r in results.values()):
        raise RuntimeError("Historical validation failed")
    feed = payload(results)
    write(ROOT / "historical_sleeper_snapshot.json", snapshots)
    write(ROOT / "historical_playoff_data.json", feed)


def historical_diff(before, after, label):
    """Compare normalized JSON values, ignoring dictionary key types and ordering.

    Args:
        before: Archived value.
        after: Fresh value.
        label: Label for the diff headers.

    Returns:
        Unified diff lines, or an empty list when values match.
    """
    before = json.loads(json.dumps(before, allow_nan=False))
    after = json.loads(json.dumps(after, allow_nan=False))
    if before == after:
        return []
    a = json.dumps(before, sort_keys=True, indent=2).splitlines()
    b = json.dumps(after, sort_keys=True, indent=2).splitlines()
    return list(difflib.unified_diff(a, b, f"{label}/archived", f"{label}/fresh"))


def audit(client):
    """Compare fresh league data with the historical archive without modifying it.

    Args:
        client: Sleeper API client.

    Raises:
        RuntimeError: If the archive is inconsistent or historical differences are detected.
    """
    archived = read(ROOT / "historical_sleeper_snapshot.json")
    expected = read(ROOT / "historical_playoff_data.json")
    differences = []
    if not archived or set(archived) != set(expected["seasons"]):
        raise RuntimeError("Missing or inconsistent archive")
    for year, old in archived.items():
        fresh = snapshot(client, old["league_id"])
        if "coin_winners" in old:
            fresh["coin_winners"] = old["coin_winners"]
        for label, before, after in (
            ("inputs", old, fresh),
            ("results", expected["seasons"][year], replay_season(fresh)),
        ):
            differences.extend(historical_diff(before, after, f"{year}/{label}"))
    differences.extend(compare_awards(expected["seasons"]))
    Path("historical-audit.diff").write_text("\n".join(differences))
    if differences:
        raise RuntimeError("Historical differences detected; archive unchanged")


def refresh(client, reconcile=False):
    """Refresh current playoff results and optionally archive a completed season.

    Args:
        client: Sleeper API client.
        reconcile: Whether to bypass the game window and reconcile completed results.

    Raises:
        RuntimeError: If the current league cannot be discovered or verified.
    """
    state = client._api_call("/state/nfl")
    year = int(state["season"])
    league_id = discover_league(
        client._api_call, LEAGUE_ID, year, os.environ.get("SLEEPER_LEAGUE_ID")
    )
    if int(state["season"]) != year:
        return
    week = int(state["week"])
    if not 14 <= week <= 18:
        return
    if not reconcile and (week > 17 or not game_window(year, week)):
        return
    current = min(week, 17)
    completed = min(week - 1, 17)
    snap = snapshot(client, league_id, current, completed)
    result = replay_season(snap)
    write(ROOT / "current_playoff_data.json", payload({str(year): result}))
    if reconcile and completed == 17 and result["complete"]:
        snapshots = read(ROOT / "historical_sleeper_snapshot.json")
        archive = read(ROOT / "historical_playoff_data.json")["seasons"]
        if str(year) not in archive:
            snapshots[str(year)] = snap
            archive[str(year)] = result
            feed = payload(archive)
            write(ROOT / "historical_sleeper_snapshot.json", snapshots)
            write(ROOT / "historical_playoff_data.json", feed)


def main():
    """Dispatch the requested playoff lifecycle command."""
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["rebuild", "audit", "refresh", "reconcile"])
    mode = parser.parse_args().mode
    client = LeagueClient(LeagueConfig(league_id=LEAGUE_ID))
    if mode == "rebuild":
        rebuild(client)
    elif mode == "audit":
        audit(client)
    else:
        refresh(client, reconcile=mode == "reconcile")


if __name__ == "__main__":
    main()
