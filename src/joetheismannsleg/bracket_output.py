"""Frontend-facing bracket serialization."""

from typing import Any, Mapping, TypedDict

from .calculations.postseason import Game, Scores


class WeeklyScore(TypedDict):
    """Represent one week's scores for the two bracket participants."""

    week: int
    scores: list[float | None]


NODES = {
    "semi_1": ((14, 15), ["seed:1", "seed:4"]),
    "semi_2": ((14, 15), ["seed:2", "seed:3"]),
    "championship": ((16, 17), ["semi_1:winner", "semi_2:winner"]),
    "third_place": ((16, 17), ["semi_1:loser", "semi_2:loser"]),
    "1": ((14,), ["seed:7", "seed:10"]),
    "2": ((14,), ["seed:5", "seed:6"]),
    "3": ((14,), ["seed:8", "seed:9"]),
    "4": ((15,), ["1:winner", "2:reseeded", "3:winner"]),
    "5": ((15,), ["3:winner", "2:reseeded", "1:winner"]),
    "6": ((15,), ["1:loser", "3:loser"]),
    "7": ((16, 17), ["4:winner", "5:winner"]),
    "8": ((16,), ["4:loser", "6:reseeded", "5:loser"]),
    "9": ((16,), ["5:loser", "6:reseeded", "4:loser"]),
    "10": ((17,), ["8:winner", "9:winner"]),
    "11": ((17,), ["8:loser", "9:loser"]),
}


def serialize_bracket(
    games: Mapping[str, Game], scores: Scores, year: int, current_week: int
) -> dict[str, Any]:
    """Serialize all bracket nodes, including unresolved games.

    Args:
        games: Resolved or scheduled games keyed by node identifier.
        scores: Weekly scores keyed by week and team.
        year: Season year used to determine playoff weeks.
        current_week: Latest week included in the feed.

    Returns:
        JSON-compatible bracket nodes with scores, feeders, and status.
    """
    result: dict[str, Any] = {}
    for key, (base_weeks, feeders) in NODES.items():
        weeks = [w - (1 if year <= 2020 else 0) for w in base_weeks]
        game = games.get(key)
        teams = list(game.teams) if game else [None, None]
        weekly: list[WeeklyScore] = [
            {
                "week": week,
                "scores": [scores.get((week, team)) if team else None for team in teams],
            }
            for week in weeks
        ]
        totals: list[float | None] = []
        for i in range(2):
            values = [value for row in weekly if (value := row["scores"][i]) is not None]
            totals.append(round(sum(values), 10) if values else None)
        status = "pending"
        if game and game.winner:
            status = "complete"
        elif game and current_week >= weeks[0] and any(v is not None for v in totals):
            status = "in_progress"
        result[key] = {
            "teams": teams,
            "weeks": weeks,
            "scores": totals,
            "weekly_scores": weekly,
            "feeders": feeders,
            "status": status,
            "winner": game.winner if game else None,
            "loser": game.loser if game else None,
            "resolution_method": game.resolution_method if game else None,
        }
    return result
