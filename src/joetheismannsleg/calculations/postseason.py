"""Deterministic postseason bracket and next-season draft positions.

Scores are keyed by (week, team). Missing scores leave games unresolved.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, Mapping, Optional, Tuple

Scores = Mapping[Tuple[int, str], float]


@dataclass(frozen=True)
class Game:
    """Represent a postseason matchup and its resolution."""

    name: str
    teams: Tuple[str, str]
    weeks: Tuple[int, ...]
    scores: Tuple[Optional[float], Optional[float]]
    winner: Optional[str]
    loser: Optional[str]
    resolution_method: Optional[str] = None


def game(
    name: str,
    a: str,
    b: str,
    weeks: Tuple[int, ...],
    scores: Scores,
    *,
    bench_scores: Optional[Scores] = None,
    coin_winner: Optional[str] = None,
) -> Game:
    """Resolve a matchup using decimal scoring, bench points, and recorded coin tosses.

    Args:
        name: Bracket node identifier.
        a: First team identifier.
        b: Second team identifier.
        weeks: Weeks included in the matchup.
        scores: Weekly team scores.
        bench_scores: Optional weekly bench scores.
        coin_winner: Recorded coin-toss winner, if applicable.

    Returns:
        Matchup with available scores and any resolved winner.
    """
    totals = []
    for team in (a, b):
        values = [scores.get((week, team)) for week in weeks]
        totals.append(
            sum(Decimal(str(value)) for value in values)
            if all(value is not None for value in values)
            else None
        )
    winner = loser = None
    method = None
    if totals[0] is not None and totals[1] is not None and totals[0] != totals[1]:
        method = "decimal_scoring"
        index = 0 if totals[0] > totals[1] else 1
        winner, loser = (a, b)[index], (a, b)[1 - index]
    elif totals[0] is not None and totals[1] is not None:
        if bench_scores is not None:
            bench = [[bench_scores.get((w, t)) for w in weeks] for t in (a, b)]
            if all(v is not None for row in bench for v in row):
                sums = [sum(Decimal(str(v)) for v in row) for row in bench]
                if sums[0] != sums[1]:
                    method = "bench_points"
                    winner, loser = (a, b) if sums[0] > sums[1] else (b, a)
                elif coin_winner is not None:
                    if coin_winner not in (a, b):
                        raise ValueError("Invalid recorded coin toss winner")
                    method = "coin_toss"
                    winner, loser = (a, b) if coin_winner == a else (b, a)
    return Game(
        name,
        (a, b),
        weeks,
        (
            float(totals[0]) if totals[0] is not None else None,
            float(totals[1]) if totals[1] is not None else None,
        ),
        winner,
        loser,
        method,
    )


def postseason(
    seeds: Mapping[int, str],
    scores: Scores,
    *,
    season: int = 2021,
    bench_scores: Optional[Scores] = None,
    coin_winners: Optional[Mapping[str, str]] = None,
) -> Dict[str, Game]:
    """Generate games as soon as prerequisite results are resolved.

    The G2 winner faces the worse seed of G1/G3 winners; the G6 winner faces the worse seed of G4/G5 losers.

    Args:
        seeds: Team identifiers keyed by postseason seed.
        scores: Weekly team scores.
        season: Season year used to select playoff weeks.
        bench_scores: Optional weekly bench scores.
        coin_winners: Recorded coin-toss winners keyed by game.

    Returns:
        Available games keyed by bracket node.
    """
    if set(seeds) != set(range(1, 11)) or len(set(seeds.values())) != 10:
        raise ValueError("Expected unique seeds 1 through 10")
    rank = {team: seed for seed, team in seeds.items()}
    result: Dict[str, Game] = {}

    def add(name: str, a: str, b: str, weeks: Tuple[int, ...]) -> None:
        """Add a game using the season-specific week offset.

        Args:
            name: Bracket node identifier.
            a: First team identifier.
            b: Second team identifier.
            weeks: Modern-schedule weeks for the game.
        """
        result[name] = game(
            name,
            a,
            b,
            tuple(w - (1 if season <= 2020 else 0) for w in weeks),
            scores,
            bench_scores=bench_scores,
            coin_winner=(coin_winners or {}).get(name),
        )

    add("semi_1", seeds[1], seeds[4], (14, 15))
    add("semi_2", seeds[2], seeds[3], (14, 15))
    s1, s2 = result["semi_1"], result["semi_2"]
    if s1.winner and s2.winner and s1.loser and s2.loser:
        add("championship", s1.winner, s2.winner, (16, 17))
        add("third_place", s1.loser, s2.loser, (16, 17))

    add("1", seeds[7], seeds[10], (14,))
    add("2", seeds[5], seeds[6], (14,))
    add("3", seeds[8], seeds[9], (14,))
    g1, g2, g3 = (result[str(n)] for n in (1, 2, 3))
    if g1.winner and g2.winner and g3.winner and g2.loser:
        first, third = g1.winner, g3.winner
        first_gets_winner = rank[first] > rank[third]
        add("4", first, g2.winner if first_gets_winner else g2.loser, (15,))
        add("5", third, g2.loser if first_gets_winner else g2.winner, (15,))
    if g1.loser and g3.loser:
        add("6", g1.loser, g3.loser, (15,))

    if all(str(n) in result and result[str(n)].winner for n in (4, 5)):
        g4, g5 = result["4"], result["5"]
        if g4.winner and g5.winner:
            add("7", g4.winner, g5.winner, (16, 17))
    if all(str(n) in result and result[str(n)].winner for n in (4, 5, 6)):
        g4, g5, g6 = (result[str(n)] for n in (4, 5, 6))
        if g4.loser and g5.loser and g6.loser and g6.winner:
            first_gets_winner = rank[g4.loser] > rank[g5.loser]
            add("8", g4.loser, g6.winner if first_gets_winner else g6.loser, (16,))
            add("9", g5.loser, g6.loser if first_gets_winner else g6.winner, (16,))
    if all(str(n) in result and result[str(n)].winner for n in (8, 9)):
        g8, g9 = result["8"], result["9"]
        if g8.winner and g9.winner and g8.loser and g9.loser:
            add("10", g8.winner, g9.winner, (17,))
            add("11", g8.loser, g9.loser, (17,))
    return result


def final_placements(games: Mapping[str, Game]) -> Dict[int, str]:
    """Return known final placements without projecting unresolved games.

    Args:
        games: Games keyed by bracket node.

    Returns:
        Resolved placements keyed by finishing position.
    """
    positions: Dict[int, str] = {}
    for name, first, second in (
        ("championship", 1, 2),
        ("third_place", 3, 4),
        ("7", 5, 6),
        ("10", 7, 8),
        ("11", 9, 10),
    ):
        match = games.get(name)
        if match and match.winner and match.loser:
            positions[first], positions[second] = match.winner, match.loser
    return positions


def snake_draft_order(placements: Mapping[int, str]) -> Dict[int, str]:
    """Determine draft slots from resolved final placements.

    Args:
        placements: Team identifiers keyed by finishing position.

    Returns:
        Team identifiers keyed by draft slot, not individual round picks.
    """
    return {
        draft_slot: placements[finish]
        for draft_slot, finish in enumerate((5, 6, 7, 8, 9, 10, 3, 4, 2, 1), 1)
        if finish in placements
    }
