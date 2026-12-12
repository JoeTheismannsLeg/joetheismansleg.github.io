"""Regular-season playoff qualification and fixed seeding for a ten-team league."""

from dataclasses import dataclass
from typing import Dict, List, Sequence

from ..models import Matchup, TeamRecord


@dataclass(frozen=True)
class PlayoffSeeds:
    """Fixed postseason seeds: division winners first, then two wild cards."""

    seeds: Dict[int, str]


def _head_to_head_leader(teams: Sequence[str], matchups: Sequence[Matchup]) -> str | None:
    """Find a team with a winning record against every other tied team.

    Args:
        teams: Tied team identifiers.
        matchups: Regular-season matchup records.

    Returns:
        The unique head-to-head leader, or None.
    """
    leaders = []
    for team in teams:
        beats_everyone = True
        for opponent in teams:
            if opponent == team:
                continue
            wins = losses = 0
            for game in matchups:
                if game.week > 13 or {game.team_1, game.team_2} != {team, opponent}:
                    continue
                winner = game.winner()
                if winner == 0 or winner is None:
                    continue
                won = (winner == 1 and game.team_1 == team) or (winner == 2 and game.team_2 == team)
                wins += int(won)
                losses += int(not won)
            if wins <= losses:
                beats_everyone = False
                break
        if beats_everyone:
            leaders.append(team)
    return leaders[0] if len(leaders) == 1 else None


def rank_teams(
    records: Sequence[TeamRecord], matchups: Sequence[Matchup], trace=None, pool=""
) -> List[str]:
    """Rank by wins, head-to-head, points for, and points against.

    Evaluate head-to-head once per tied group without restarting after a leader is selected.

    Args:
        records: Team standings records.
        matchups: Regular-season matchup records.
        trace: Optional mapping collecting ranking explanations by team.
        pool: Label identifying the qualification pool.

    Returns:
        Team identifiers in rank order.
    """
    by_wins: Dict[int, List[TeamRecord]] = {}
    for record in records:
        by_wins.setdefault(record.wins, []).append(record)

    ordered: List[str] = []
    for wins in sorted(by_wins, reverse=True):
        group = by_wins[wins]
        if trace is not None:
            for r in group:
                trace.setdefault(r.team, []).append(
                    {
                        "pool": pool,
                        "method": "wins",
                        "wins": wins,
                        "tied": [x.team for x in group if x.team != r.team],
                    }
                )
        if len(group) == 1:
            ordered.append(group[0].team)
            continue
        leader = _head_to_head_leader([r.team for r in group], matchups)
        if trace is not None:
            for r in group:
                opponents = {}
                for other in group:
                    if other.team == r.team:
                        continue
                    w = losses = 0
                    for g in matchups:
                        if g.week > 13 or {g.team_1, g.team_2} != {r.team, other.team}:
                            continue
                        winner = g.winner()
                        if winner in (1, 2):
                            won = (winner == 1 and g.team_1 == r.team) or (
                                winner == 2 and g.team_2 == r.team
                            )
                            w += int(won)
                            losses += int(not won)
                    opponents[other.team] = [w, losses]
                trace[r.team].append(
                    {
                        "pool": pool,
                        "method": "head_to_head",
                        "leader": leader,
                        "opponents": opponents,
                    }
                )
        if leader is not None:
            ordered.append(leader)
            group = [r for r in group if r.team != leader]
        if trace is not None:
            for r in group:
                peers = [x for x in group if x.team != r.team]
                if peers:
                    trace[r.team].append(
                        {
                            "pool": pool,
                            "method": "points_for",
                            "value": r.points_for,
                            "peers": {x.team: x.points_for for x in peers},
                        }
                    )
                equal = [x for x in peers if x.points_for == r.points_for]
                if equal:
                    trace[r.team].append(
                        {
                            "pool": pool,
                            "method": "points_against",
                            "value": r.points_against,
                            "peers": {x.team: x.points_against for x in equal},
                        }
                    )
                if any(x.points_against == r.points_against for x in equal):
                    trace[r.team].append({"pool": pool, "method": "fallback"})
        ordered.extend(
            r.team for r in sorted(group, key=lambda r: (-r.points_for, -r.points_against, r.team))
        )
    return ordered


def assign_playoff_seeds(
    records: Sequence[TeamRecord],
    team_divisions: Dict[str, str],
    matchups: Sequence[Matchup],
    trace=None,
) -> PlayoffSeeds:
    """Assign division champions to seeds 1–2 and wild cards to seeds 3–4.

    Args:
        records: Ten distinct team records.
        team_divisions: Division assignments by team.
        matchups: Regular-season matchup records.
        trace: Optional mapping collecting ranking explanations by team.

    Returns:
        All ten postseason seeds.

    Raises:
        ValueError: If team records or division assignments are invalid.
    """
    if len(records) != 10 or len({r.team for r in records}) != 10:
        raise ValueError("Expected ten distinct team records")
    if set(team_divisions) != {r.team for r in records}:
        raise ValueError("Division assignments must cover all ten teams")
    divisions = set(team_divisions.values())
    if len(divisions) != 2:
        raise ValueError("Expected exactly two divisions")

    # Each qualification pool is a separate ranking decision.
    winners = {
        rank_teams(
            [r for r in records if team_divisions[r.team] == division],
            matchups,
            trace,
            "Division " + division,
        )[0]
        for division in divisions
    }
    champions = rank_teams(
        [r for r in records if r.team in winners], matchups, trace, "Division champions"
    )
    non_champions = rank_teams(
        [r for r in records if r.team not in winners], matchups, trace, "Non-division winners"
    )
    return PlayoffSeeds(dict(enumerate(champions + non_champions, start=1)))
