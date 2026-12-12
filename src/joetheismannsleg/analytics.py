"""Canonical historical analytics inputs and archive reconciliation."""

from typing import Any

from .calculations.postseason import game


def season_analytics(
    snapshot: dict[str, Any], archived: dict[str, Any], replay: dict[str, Any]
) -> dict[str, Any]:
    """Build completed regular-season games and audit recorded results.

    Args:
        snapshot: Season roster and weekly matchup snapshot.
        archived: Published season results.
        replay: Independently replayed season results.

    Returns:
        Owner identities, resolved games, and explicit coverage discrepancies.
    """
    year = int(snapshot["season"])
    owners = {
        str(r["roster_id"]): str(r["owner_id"])
        for r in snapshot["rosters"]
        if r.get("owner_id")
    }
    games = []
    gaps = []
    end = min(snapshot["completed_week"], 12 if year <= 2020 else 13)
    for week in range(1, end + 1):
        pairs: dict[str, list[dict[str, Any]]] = {}
        for row in snapshot["weeks"].get(str(week), []):
            if row.get("matchup_id") is not None:
                pairs.setdefault(str(row["matchup_id"]), []).append(row)
        seen = set()
        for matchup_id, pair in sorted(pairs.items()):
            if len(pair) != 2 or any(row.get("points") is None for row in pair):
                gaps.append({"week": week, "matchup": matchup_id})
                continue
            a, b = pair
            aid, bid = str(a["roster_id"]), str(b["roster_id"])
            if aid == bid or aid in seen or bid in seen:
                gaps.append({"week": week, "matchup": matchup_id})
                continue
            seen.update((aid, bid))
            points = {(week, aid): float(a["points"]), (week, bid): float(b["points"])}
            bench = {
                (week, str(row["roster_id"])): row["bench_points"]
                for row in pair
                if row.get("bench_points") is not None
            }
            resolved = game(
                matchup_id,
                aid,
                bid,
                (week,),
                points,
                bench_scores=bench,
                coin_winner=snapshot.get("coin_winners", {}).get(
                    f"regular:{week}:{matchup_id}"
                ),
            )
            games.append(
                {
                    "week": week,
                    "matchup_id": matchup_id,
                    "roster_ids": [aid, bid],
                    "owner_ids": [owners.get(aid), owners.get(bid)],
                    "scores": [points[(week, aid)], points[(week, bid)]],
                    "winner": resolved.winner,
                }
            )
        if seen != {str(r["roster_id"]) for r in snapshot["rosters"]}:
            gaps.append({"week": week, "reason": "incomplete roster coverage"})
    discrepancies = {}
    for field in ("records", "seeds", "final_standings", "draft_order"):
        left = {str(k): v for k, v in archived.get(field, {}).items()}
        right = {str(k): v for k, v in replay.get(field, {}).items()}
        if left != right:
            discrepancies[field] = {"archived": left, "replayed": right}
    return {
        "season": str(year),
        "owner_ids": owners,
        "teams": archived["teams"],
        "regular_games": games,
        "postseason_games": archived.get("games", {}),
        "completed_regular_weeks": end,
        "complete": archived.get("complete", False),
        "final_standings": archived.get("final_standings", {}),
        "seeds": archived.get("seeds", {}),
        "coverage_gaps": gaps,
        "missing_owner_ids": sorted(set(archived["teams"]) - set(owners)),
        "archive_discrepancies": discrepancies,
    }
