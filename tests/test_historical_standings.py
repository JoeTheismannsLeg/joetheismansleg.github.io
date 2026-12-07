"""Tests for independent historical final-standings comparisons."""

import json
from pathlib import Path

import pytest

from joetheismannsleg.historical import replay_season
from scripts.audit_historical_seasons import EXPECTED_AWARDS
from scripts.compare_historical_standings import compare_final_standings


def test_matching_ten_positions():
    """Verify matching ten positions."""
    expected = {str(i): str(i + 100) for i in range(1, 11)}
    actual = {i: str(i + 100) for i in range(1, 11)}
    assert compare_final_standings("2025", actual, expected) == []


def test_mismatch_identifies_exact_place():
    """Verify mismatch identifies exact place."""
    expected = {str(i): str(i + 100) for i in range(1, 11)}
    actual = {i: str(i + 100) for i in range(1, 11)}
    actual[7] = "999"
    assert "place 7" in compare_final_standings("2025", actual, expected)[0]


def test_missing_reference_is_not_success():
    """Verify missing reference is not success."""
    assert compare_final_standings("2024", {}, None)


def test_incomplete_reference_is_not_success():
    """Verify incomplete reference is not success."""
    assert compare_final_standings("2024", {}, {"1": "101"})


def test_confirmed_awards_regression_guard():
    """Verify confirmed awards regression guard."""
    from scripts.audit_historical_seasons import compare_awards

    replayed = {}
    for year, names in EXPECTED_AWARDS.items():
        places = (1, 2, 5, 10)
        replayed[year] = {
            "final_standings": {str(p): str(p) for p in places},
            "teams": {
                str(p): "patjablonski" if n == "Team Jablonski" else n
                for p, n in zip(places, names, strict=True)
            },
        }
    assert len(EXPECTED_AWARDS) == 7
    assert compare_awards(replayed) == []
    replayed["2024"]["teams"]["1"] = "Wrong champion"
    assert len(compare_awards(replayed)) == 1
    assert "2024 place 1" in compare_awards(replayed)[0]
    del replayed["2025"]
    assert len(compare_awards(replayed)) == 5


ARCHIVE = Path(__file__).resolve().parents[1] / "data/playoffs"


@pytest.fixture(scope="module")
def historical_results():
    """Load archived results and replay stored season snapshots."""
    archived = json.loads((ARCHIVE / "historical_playoff_data.json").read_text())
    snapshots = json.loads((ARCHIVE / "historical_sleeper_snapshot.json").read_text())
    replayed = {year: replay_season(snapshots[year]) for year in EXPECTED_AWARDS}
    return archived["seasons"], replayed


@pytest.mark.parametrize(
    ("year", "place", "expected"),
    [
        pytest.param(year, place, name, id=f"{year}-place-{place}")
        for year, names in sorted(EXPECTED_AWARDS.items())
        for place, name in zip((1, 2, 5, 10), names, strict=True)
    ],
)
def test_confirmed_historical_award(historical_results, year, place, expected):
    """Verify confirmed historical award."""
    archived, replayed = historical_results
    for source, result in (("archive", archived[year]), ("replay", replayed[year])):
        standings = result["final_standings"]
        roster = standings.get(str(place), standings.get(place))
        actual = result["teams"][roster]
        if actual == "patjablonski":
            actual = "Team Jablonski"
        assert actual == expected, f"{source}: {year} place {place}"
