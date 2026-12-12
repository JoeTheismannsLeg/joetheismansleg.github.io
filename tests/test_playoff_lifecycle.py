"""Regression tests for historical archive comparison."""

import json
from unittest.mock import Mock

import pytest

from scripts import playoff_lifecycle as lifecycle
from scripts.playoff_lifecycle import historical_diff


def test_json_key_types_and_order_do_not_change_history():
    """Verify json key types and order do not change history."""
    archived = {"seeds": {"1": "2", "10": "5", "2": "6"}}
    fresh = {"seeds": {2: "6", 1: "2", 10: "5"}}
    assert historical_diff(archived, fresh, "2025/results") == []


@pytest.mark.parametrize("field", ["seeds", "final_standings", "draft_order", "scores"])
def test_real_historical_changes_are_reported(field):
    """Verify real historical changes are reported."""
    archived = {field: {"1": 100, "10": 90}}
    fresh = {field: {1: 101, 10: 90}}
    diff = historical_diff(archived, fresh, "2025/results")
    assert diff
    assert any(line.startswith("-") and "100" in line for line in diff)
    assert any(line.startswith("+") and "101" in line for line in diff)


@pytest.fixture
def season_client(monkeypatch, tmp_path):
    """Provide a mocked current-season Sleeper client."""
    monkeypatch.setenv("SLEEPER_LEAGUE_ID", "current")
    monkeypatch.setattr(lifecycle, "ROOT", tmp_path)
    client = Mock()
    client._api_call.side_effect = lambda path: (
        {"season": "2026", "week": client.week} if path == "/state/nfl" else {"season": "2026"}
    )
    client.week = 14
    return client


def test_refresh_outside_game_window(season_client, monkeypatch, tmp_path):
    """Verify refresh outside game window."""
    monkeypatch.setattr(lifecycle, "game_window", lambda year, week: False)
    lifecycle.refresh(season_client)
    assert not list(tmp_path.iterdir())


def test_refresh_live_scores(season_client, monkeypatch, tmp_path):
    """Verify refresh live scores."""
    monkeypatch.setattr(lifecycle, "game_window", lambda year, week: True)
    snapshot = Mock(return_value={"season": "2026"})
    monkeypatch.setattr(lifecycle, "snapshot", snapshot)
    monkeypatch.setattr(lifecycle, "replay_season", lambda snap: {"complete": False})
    monkeypatch.setattr(lifecycle, "payload", lambda seasons: {"seasons": seasons})
    lifecycle.refresh(season_client)
    snapshot.assert_called_once_with(season_client, "current", 14, 13)
    feed = json.loads((tmp_path / "current_playoff_data.json").read_text())
    assert feed["seasons"]["2026"]["complete"] is False


def test_reconcile_appends_once(season_client, monkeypatch, tmp_path):
    """Verify reconcile appends once."""
    season_client.week = 18
    old = {"2025": {"complete": True}}
    lifecycle.write(tmp_path / "historical_sleeper_snapshot.json", old)
    lifecycle.write(tmp_path / "historical_playoff_data.json", {"seasons": old})
    snapshot = Mock(return_value={"season": "2026"})
    monkeypatch.setattr(lifecycle, "snapshot", snapshot)
    monkeypatch.setattr(lifecycle, "replay_season", lambda snap: {"complete": True})
    monkeypatch.setattr(lifecycle, "payload", lambda seasons: {"seasons": seasons})
    lifecycle.refresh(season_client, reconcile=True)
    snapshot.assert_called_once_with(season_client, "current", 17, 17)
    archive = tmp_path / "historical_playoff_data.json"
    first = archive.read_bytes()
    assert set(json.loads(first)["seasons"]) == {"2025", "2026"}
    lifecycle.refresh(season_client, reconcile=True)
    assert archive.read_bytes() == first
