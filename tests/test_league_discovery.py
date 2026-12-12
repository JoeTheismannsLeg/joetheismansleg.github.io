"""Tests for automatic league renewal discovery."""

import pytest

from joetheismannsleg.data.discovery import discover_league


def test_renewal():
    """Deduplicate matching renewals across members and ignore unrelated leagues."""
    renewal = {"league_id": "new", "previous_league_id": "old", "season": "2026"}
    responses = {
        "/league/old": {"season": "2025"},
        "/league/old/users": [{"user_id": "a"}, {"user_id": "b"}],
        "/user/a/leagues/nfl/2026": [renewal, {"league_id": "other", "season": "2026"}],
        "/user/b/leagues/nfl/2026": [renewal],
        "/league/new": renewal,
    }
    assert discover_league(responses.__getitem__, "old", 2026) == "new"


def test_missing_renewal():
    """Reject missing renewal rather than silently returning stale data."""
    responses = {
        "/league/old": {"season": "2025"},
        "/league/old/users": [{"user_id": "a"}],
        "/user/a/leagues/nfl/2026": [],
    }
    with pytest.raises(RuntimeError, match="found 0"):
        discover_league(responses.__getitem__, "old", 2026)


def test_override():
    """Accept a season-matched override and reject a stale override."""
    responses = {"/league/manual": {"season": "2026"}}
    assert discover_league(responses.__getitem__, "old", 2026, "manual") == "manual"
    with pytest.raises(RuntimeError, match="does not match"):
        discover_league(responses.__getitem__, "old", 2027, "manual")
