"""Historical 2025 Sleeper replay; print comparisons with saved postseason fixtures."""

import json
from pathlib import Path

from joetheismannsleg.calculations.playoffs import assign_playoff_seeds
from joetheismannsleg.calculations.postseason import final_placements, postseason, snake_draft_order
from joetheismannsleg.config import LeagueConfig
from joetheismannsleg.data.client import LeagueClient
from joetheismannsleg.models import TeamRecord

LEAGUE_ID = "1247641515757404160"


def main():
    """Fetch and validate the 2025 league results."""
    client = LeagueClient(LeagueConfig(league_id=LEAGUE_ID))
    assert str(client.league_info.season) == "2025", "Configured league is not 2025"
    games = client.fetch_season_matchups(17)
    regular = [m for m in games if m.week <= 13 and not m.is_bye() and not m.is_incomplete()]
    divisions = client.get_team_divisions()
    if len(divisions) != 10:
        raise RuntimeError(f"Expected ten division assignments, got {len(divisions)}: {divisions}")
    records = {name: TeamRecord(name) for name in divisions}
    for m in regular:
        a, b = records[m.team_1], records[m.team_2]
        a.points_for += m.score_1
        a.points_against += m.score_2
        b.points_for += m.score_2
        b.points_against += m.score_1
        if m.winner() == 1:
            a.wins += 1
            b.losses += 1
        elif m.winner() == 2:
            b.wins += 1
            a.losses += 1
    seeds = assign_playoff_seeds(list(records.values()), divisions, regular).seeds
    scores = {}
    for m in games:
        if m.week >= 14:
            if not m.is_bye() and not m.is_incomplete():
                scores[(m.week, m.team_1)] = m.score_1
                scores[(m.week, m.team_2)] = m.score_2
    computed = postseason(seeds, scores)
    saved_path = (
        Path(__file__).resolve().parents[1] / "src/joetheismannsleg/data/postseason_matchups.json"
    )
    saved = json.loads(saved_path.read_text())["2025"]
    aliases = {
        client.league_info.users[user_id]: team for user_id, team in client.users_mapping.items()
    }
    print("2025 SEEDS:", json.dumps(seeds, sort_keys=True))
    print("2025 DIVISIONS:", json.dumps(divisions, sort_keys=True))
    print("2025 PLACEMENTS:", json.dumps(final_placements(computed), sort_keys=True))
    print("2026 DRAFT:", json.dumps(snake_draft_order(final_placements(computed)), sort_keys=True))
    lookup = {
        "semi_1": "playoff_g1",
        "semi_2": "playoff_g2",
        "championship": "playoff_g3",
        "third_place": "playoff_g4",
    }
    mismatches = []
    for name, g in computed.items():
        saved_name = lookup.get(name, "postseason_g" + name)
        for week in g.weeks:
            expected = next(
                (row for row in saved if row["name"] == saved_name and row["week"] == week), None
            )
            if expected is None:
                mismatches.append(f"{saved_name} week {week}: missing historical fixture")
                continue
            actual = {
                aliases.get(expected["team_1"], expected["team_1"]),
                aliases.get(expected["team_2"], expected["team_2"]),
            }
            if set(g.teams) != actual:
                mismatches.append(
                    f"{saved_name} week {week}: calculated {g.teams}; saved {sorted(actual)}"
                )
    print("HISTORICAL MATCHUP MISMATCHES:", json.dumps(mismatches))
    if mismatches:
        raise AssertionError("2025 bracket differs from historical fixture data")


if __name__ == "__main__":
    main()
