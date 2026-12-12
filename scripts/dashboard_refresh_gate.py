"""Gate scheduled dashboard builds without contacting Sleeper."""

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from urllib.request import urlopen

BEFORE_KICKOFF = timedelta(minutes=30)
AFTER_KICKOFF = timedelta(hours=5)
NFL_SEASON_TYPES = {2, 3}


def in_refresh_window(event, now):
    """Keep polling from pregame through the scoring correction window."""
    if event.get("season", {}).get("type") not in NFL_SEASON_TYPES:
        return False
    status = event["status"]["type"]
    if status.get("name") in {"STATUS_CANCELED", "STATUS_POSTPONED"}:
        return False
    start = datetime.fromisoformat(event["date"].replace("Z", "+00:00"))
    return status["state"] == "in" or start - BEFORE_KICKOFF <= now <= start + AFTER_KICKOFF


def active():
    """Check NFL regular-season and postseason games around the current UTC date."""
    now = datetime.now(timezone.utc)
    dates = f"{now - timedelta(days=1):%Y%m%d}-{now + timedelta(days=1):%Y%m%d}"
    url = (
        "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
        f"?dates={dates}&limit=100"
    )
    try:
        with urlopen(url, timeout=20) as response:
            events = json.load(response)["events"]
        return any(in_refresh_window(event, now) for event in events)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"NFL scoreboard unavailable; running the dashboard refresh: {error}", file=sys.stderr)
        return True


if __name__ == "__main__":
    refresh = (
        os.environ.get("EVENT") != "schedule"
        or os.environ.get("SCHEDULE") == "17 14 * * 3"
        or active()
    )
    print(f"refresh={str(refresh).lower()}")
