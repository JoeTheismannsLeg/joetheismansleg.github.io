"""Tests for postseason pairings, aggregate scores, and draft slots."""

from joetheismannsleg.calculations.playoffs import (
    _head_to_head_leader,
    assign_playoff_seeds,
    rank_teams,
)
from joetheismannsleg.calculations.postseason import (
    final_placements,
    game,
    postseason,
    snake_draft_order,
)
from joetheismannsleg.models import Matchup, TeamRecord


def test_two_week_aggregate_and_unresolved():
    """Verify two week aggregate and unresolved."""
    scores = {(14, "A"): 100, (15, "A"): 120, (14, "B"): 130, (15, "B"): 80}
    result = game("semi", "A", "B", (14, 15), scores)
    assert result.scores == (220, 210)
    assert (result.winner, result.loser) == ("A", "B")
    assert game("pending", "A", "B", (16, 17), scores).winner is None


def test_consolation_dynamic_pairings_and_draft_order():
    """Verify consolation dynamic pairings and draft order."""
    seeds = {i: f"T{i}" for i in range(1, 11)}
    # Choose results with 7 over 10, 8 over 9, 5 over 6.
    scores = {
        (14, "T7"): 100,
        (14, "T10"): 90,
        (14, "T8"): 100,
        (14, "T9"): 90,
        (14, "T5"): 100,
        (14, "T6"): 90,
    }
    first = postseason(seeds, scores)
    assert first["4"].teams == ("T7", "T6")
    assert first["5"].teams == ("T8", "T5")
    assert first["6"].teams == ("T10", "T9")
    assert "7" not in first

    scores.update(
        {
            (15, "T7"): 100,
            (15, "T6"): 90,
            (15, "T8"): 100,
            (15, "T5"): 90,
            (15, "T10"): 100,
            (15, "T9"): 90,
        }
    )
    second = postseason(seeds, scores)
    assert second["7"].teams == ("T7", "T8")
    assert second["8"].teams == ("T6", "T10")
    assert second["9"].teams == ("T5", "T9")

    scores.update(
        {
            (16, "T7"): 100,
            (16, "T8"): 90,
            (17, "T7"): 80,
            (17, "T8"): 120,
            (16, "T5"): 100,
            (16, "T9"): 90,
            (16, "T6"): 100,
            (16, "T10"): 90,
            (17, "T5"): 100,
            (17, "T6"): 90,
            (17, "T9"): 100,
            (17, "T10"): 90,
        }
    )
    last = postseason(seeds, scores)
    assert last["7"].winner == "T8"
    assert last["10"].teams == ("T6", "T5")
    assert last["11"].teams == ("T10", "T9")
    placements = final_placements(last)
    assert [placements[i] for i in range(5, 11)] == ["T8", "T7", "T5", "T6", "T9", "T10"]
    draft = snake_draft_order(placements)
    assert [draft[i] for i in range(1, 7)] == ["T8", "T7", "T5", "T6", "T9", "T10"]


def test_multi_team_head_to_head_does_not_chain():
    """Verify multi team head to head does not chain."""
    matches = [
        Matchup(1, 1, "A", 110, "B", 100),
        Matchup(2, 1, "B", 110, "C", 100),
    ]
    assert _head_to_head_leader(["A", "B", "C"], matches) is None
    records = [
        TeamRecord("A", 8, 5, 1100, 1000),
        TeamRecord("B", 8, 5, 1200, 1000),
        TeamRecord("C", 8, 5, 1300, 1000),
    ]
    assert rank_teams(records, matches) == ["C", "B", "A"]


def test_division_winners_qualify_before_wildcards():
    """Verify division winners qualify before wildcards."""
    records = [TeamRecord(f"T{i}", 11 - i, i, 1200 - i, 1000) for i in range(1, 11)]
    divisions = {f"T{i}": "Boats" if i <= 5 else "Hose" for i in range(1, 11)}
    seeds = assign_playoff_seeds(records, divisions, [])
    assert seeds.seeds == dict(
        enumerate(("T1", "T6", "T2", "T3", "T4", "T5", "T7", "T8", "T9", "T10"), 1)
    )


def test_historical_schedule_boundary():
    """Verify historical schedule boundary."""
    seeds = {i: f"T{i}" for i in range(1, 11)}
    modern = {(w, t): float(100 - i) for w in range(14, 18) for i, t in seeds.items()}
    legacy = {(w - 1, t): p for (w, t), p in modern.items()}
    a = postseason(seeds, modern, season=2021)
    b = postseason(seeds, legacy, season=2020)
    assert len(a) == len(b) == 15
    assert len(final_placements(a)) == 10
    assert final_placements(a) == final_placements(b)
    for key in a:
        assert b[key].weeks == tuple(w - 1 for w in a[key].weeks)
        assert b[key].teams == a[key].teams
        assert b[key].scores == a[key].scores
    assert postseason(seeds, modern, season=2025) == a


def test_2024_independent_qualification_tiebreakers():
    """Verify 2024 independent qualification tiebreakers."""
    records = [
        TeamRecord("Bratwurst", 9, 4, 1475, 1337.68),
        TeamRecord("Favre", 9, 4, 1450.50, 1393.56),
        TeamRecord("Sweet", 9, 4, 1445.46, 1363.40),
        TeamRecord("Tiny", 6, 7, 1497.36, 1465.96),
        TeamRecord("Los", 6, 7, 1477.14, 1492.70),
        TeamRecord("Paper", 6, 7, 1530.40, 1451.64),
        TeamRecord("Brady", 6, 7, 1334.50, 1450.16),
        TeamRecord("Wilfork", 5, 8, 1430.92, 1455.36),
        TeamRecord("Pat", 5, 8, 1229.18, 1371.28),
        TeamRecord("Beagles", 4, 9, 1361.22, 1449.94),
    ]
    divisions = {r.team: "A" if i < 5 else "B" for i, r in enumerate(records)}
    matches = [
        Matchup(10, 1, "Bratwurst", 73.58, "Favre", 87.78),
        Matchup(11, 1, "Bratwurst", 108.58, "Favre", 114.04),
        Matchup(2, 1, "Bratwurst", 114.50, "Sweet", 105.96),
        Matchup(9, 1, "Bratwurst", 128.82, "Sweet", 79.10),
        Matchup(1, 1, "Favre", 100.56, "Sweet", 131.28),
        Matchup(5, 1, "Favre", 103.72, "Sweet", 124.80),
        Matchup(6, 1, "Paper", 112.92, "Brady", 127.80),
        Matchup(9, 2, "Paper", 118.70, "Brady", 132.78),
    ]
    seeds = assign_playoff_seeds(records, divisions, matches).seeds
    assert [seeds[i] for i in range(1, 5)] == ["Bratwurst", "Brady", "Sweet", "Favre"]


def test_matchup_decimal_bench_and_coin_tiebreakers():
    """Verify matchup decimal bench and coin tiebreakers."""
    scores = {(14, "A"): 0.1, (15, "A"): 0.2, (14, "B"): 0.3, (15, "B"): 0.0}
    bench = {(14, "A"): 10, (15, "A"): 20, (14, "B"): 25, (15, "B"): 10}
    assert game("semi", "A", "B", (14, 15), scores).winner is None
    assert game("semi", "A", "B", (14, 15), scores, bench_scores=bench).winner == "B"
    bench[(15, "B")] = 5
    assert (
        game("semi", "A", "B", (14, 15), scores, bench_scores=bench, coin_winner="A").winner == "A"
    )


def test_bench_extraction_and_resolved_head_to_head():
    """Verify bench extraction and resolved head to head."""
    from scripts.audit_historical_seasons import bench_points

    row = {
        "players": ["1", "2", "3"],
        "starters": ["1", "0"],
        "players_points": {"1": 100, "2": 12.5, "3": 7.5},
    }
    assert bench_points(row) == 20
    del row["players_points"]["3"]
    assert bench_points(row) is None
    match = Matchup(1, 1, "A", 100, "B", 100, resolved_winner=2)
    assert _head_to_head_leader(["A", "B"], [match]) == "B"


def test_reseeding_preserves_feeders_when_lower_seed_wins():
    """Verify reseeding preserves feeders when lower seed wins."""
    seeds = {i: f"T{i}" for i in range(1, 11)}
    scores = {
        (14, "T10"): 110,
        (14, "T7"): 90,
        (14, "T8"): 110,
        (14, "T9"): 90,
        (14, "T5"): 110,
        (14, "T6"): 90,
    }
    games = postseason(seeds, scores)
    assert games["4"].teams == ("T10", "T5")
    assert games["5"].teams == ("T8", "T6")
    scores.update(
        {
            (15, "T5"): 110,
            (15, "T10"): 90,
            (15, "T6"): 110,
            (15, "T8"): 90,
            (15, "T7"): 110,
            (15, "T9"): 90,
        }
    )
    games = postseason(seeds, scores)
    assert games["8"].teams == ("T10", "T7")
    assert games["9"].teams == ("T8", "T9")
