"""Regression tests for canonical historical analytics."""

from joetheismannsleg.analytics import season_analytics


def test_owner_identity_and_archive_discrepancy():
    """Preserve owner identity and report mismatches without rewriting archives."""
    snapshot = {
        "season": "2026",
        "completed_week": 1,
        "rosters": [{"roster_id": 1, "owner_id": "a"}, {"roster_id": 2, "owner_id": "b"}],
        "weeks": {
            "1": [
                {"roster_id": 1, "matchup_id": 1, "points": 100},
                {"roster_id": 2, "matchup_id": 1, "points": 90},
            ]
        },
    }
    archived = {"teams": {"1": "New name", "2": "Other"}, "seeds": {"1": "2"}}
    replay = {"seeds": {1: "1"}}
    result = season_analytics(snapshot, archived, replay)
    assert result["regular_games"][0]["owner_ids"] == ["a", "b"]
    assert result["regular_games"][0]["winner"] == "1"
    assert result["coverage_gaps"] == []
    assert "seeds" in result["archive_discrepancies"]
    assert archived["seeds"] == {"1": "2"}
