"""Compare replayed final placements with independently recorded standings.

Expected standings are keyed by season and finish (1..10), with stable Sleeper
roster IDs as values. Never generate expected standings from the replay itself.
"""

import json
from pathlib import Path

EXPECTED = (
    Path(__file__).resolve().parents[1]
    / "src/joetheismannsleg/data/historical_final_standings.json"
)


def compare_final_standings(season, actual, expected):
    """Compare calculated placements with independent reference standings.

    Args:
        season: Season identifier.
        actual: Calculated placement-to-roster mapping.
        expected: Reference placement-to-roster mapping, or None.

    Returns:
        Human-readable differences, including missing or invalid references.
    """
    if expected is None:
        return [f"{season}: no independently verified final standings"]
    expected = {int(k): str(v) for k, v in expected.items()}
    actual = {int(k): str(v) for k, v in actual.items()}
    if set(expected) != set(range(1, 11)):
        return [f"{season}: expected standings must contain all ten positions"]
    if len(set(expected.values())) != 10:
        return [f"{season}: expected standings contain duplicate roster IDs"]
    return [
        f"{season} place {place}: expected roster {expected[place]}, got {actual.get(place)}"
        for place in range(1, 11)
        if actual.get(place) != expected[place]
    ]


def load_expected():
    """Load independently recorded final standings.

    Returns:
        Reference standings keyed by season.
    """
    return json.loads(EXPECTED.read_text())


def audit(season, actual):
    """Validate one season against independently recorded standings.

    Args:
        season: Season identifier.
        actual: Calculated placement-to-roster mapping.

    Returns:
        True if the standings match.

    Raises:
        AssertionError: If the reference is missing or the standings differ.
    """
    expected = load_expected().get(str(season))
    differences = compare_final_standings(season, actual, expected)
    if differences:
        raise AssertionError("\\n".join(differences))
    return True
