"""Discover renewed Sleeper leagues from a verified historical anchor."""

from collections.abc import Callable
from typing import Any


def discover_league(
    api_call: Callable[[str], Any],
    anchor: str,
    season: int,
    override: str | None = None,
) -> str:
    """Resolve a season by following verified renewal links.

    Args:
        api_call: Function accepting a Sleeper API endpoint.
        anchor: Known league identifier.
        season: Target NFL season.
        override: Optional explicitly configured league identifier.

    Returns:
        Verified league identifier for the requested season.

    Raises:
        RuntimeError: If discovery is missing, ambiguous, or inconsistent.
    """
    if override:
        league = api_call(f"/league/{override}")
        if str(league.get("season")) != str(season):
            raise RuntimeError("Configured league does not match NFL season")
        return override

    current = anchor
    year = int(api_call(f"/league/{current}")["season"])
    if year > season:
        raise RuntimeError("League anchor is newer than requested season")
    while year < season:
        candidates: set[str] = set()
        users = api_call(f"/league/{current}/users")
        for user in users:
            leagues = api_call(f"/user/{user['user_id']}/leagues/nfl/{year + 1}")
            for league in leagues:
                if (
                    str(league.get("previous_league_id")) == current
                    and str(league.get("season")) == str(year + 1)
                    and league.get("league_id")
                ):
                    candidates.add(str(league["league_id"]))
        if len(candidates) != 1:
            count = len(candidates)
            raise RuntimeError(f"Expected one renewal for {year + 1}; found {count}")
        successor = candidates.pop()
        verified = api_call(f"/league/{successor}")
        if str(verified.get("previous_league_id")) != current or str(verified.get("season")) != str(
            year + 1
        ):
            raise RuntimeError("Renewal verification failed")
        current = successor
        year += 1
    return current
