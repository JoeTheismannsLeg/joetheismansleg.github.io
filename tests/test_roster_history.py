"""Regression fixtures for ownership history."""

from scripts.roster_history import draft_picks_with_context, ownership_events, ownership_intervals, weekly_ownership_gaps, player_points, faab_spent, weekly_owners, starter_slots, slot_discrepancies


def test_trade_and_failed_waiver():
    """A completed trade changes ownership; a failed claim does not."""
    events, gaps = ownership_events(
        [{"player_id": "p", "roster_id": 1}],
        [
            {"transaction_id": "a", "status": "complete", "type": "trade", "created": 1, "adds": {"p": 2}, "drops": {"p": 1}},
            {"transaction_id": "b", "status": "failed", "type": "waiver", "created": 2, "adds": {"p": 3}},
        ],
        [{"roster_id": 2, "players": ["p"]}],
    )
    assert [e["to"] for e in events["p"]] == [1, 2]
    assert not gaps


def test_unrecorded_ownership_is_flagged():
    """A snapshot mismatch is reported, not silently repaired."""
    _, gaps = ownership_events([], [], [{"roster_id": 1, "players": ["p"]}])
    assert gaps == [{"player_id": "p", "reconstructed": None, "snapshot": 1}]


def test_points_and_faab():
    """Zero scores are valid and failed bids never count as spending."""
    row = {"starters": ["a", "b"], "starters_points": [0, 12], "players_points": {"c": 3}}
    assert [player_points(row, p) for p in ("a", "b", "c", "d")] == [0, 12, 3, None]
    bid = {"type": "waiver", "adds": {"a": 1}, "settings": {"waiver_bid": 10}}
    assert faab_spent([{**bid, "status": "complete"}, {**bid, "status": "failed"}], 1) == 10
    assert faab_spent([{**bid, "status": "complete"}], 2) == 0


def test_intervals_and_weekly_gaps():
    """Unknown draft dates and unexplained weekly owners remain visible."""
    events, _ = ownership_events(
        [{"player_id": "p", "roster_id": 1}],
        [{"status": "complete", "created": 20, "adds": {"p": 2}, "drops": {"p": 1}}],
        [{"roster_id": 2, "players": ["p"]}],
    )
    intervals = ownership_intervals(events["p"])
    assert intervals[0]["start"] is None
    assert intervals[0]["end"] == 20
    assert intervals[1]["end_observed"] is False
    assert weekly_ownership_gaps(events, [{"roster_id": 3, "players": ["p"]}]) == [{"player_id": "p", "roster_id": 3}]


def test_weekly_owners_and_historical_slots():
    """Weekly conflicts and season-specific slot order are not inferred away."""
    rows = [{"roster_id": 1, "players": ["p"], "starters": ["p", "0"]},
            {"roster_id": 2, "players": ["p"], "starters": ["0"]}]
    assert weekly_owners(rows) == {"p": [1, 2]}
    slots = starter_slots({"roster_positions": ["QB", "FLEX", "BN", "IR"]})
    assert slots == ["QB", "FLEX"]
    assert slot_discrepancies(slots, rows) == [{"roster_id": 2, "expected": 2, "observed": 1}]
    assert starter_slots({}) == []


def test_timestamped_draft_after_offseason_transaction():
    """Known draft timestamps interleave with completed transactions."""
    events, gaps = ownership_events(
        [{"player_id": "p", "roster_id": 2, "picked_at": 20}],
        [{"transaction_id": "a", "status": "complete", "created": 10, "adds": {"p": 1}}],
        [{"roster_id": 2, "players": ["p"]}],
    )
    assert [event["to"] for event in events["p"]] == [1, 2]
    assert not gaps
    assert ownership_intervals(events["p"])[0]["chronology_verified"]


def test_draft_context_resolves_original_owner_separately_from_selection():
    """Join user-keyed draft order to roster IDs and preserve source time bounds."""
    draft = {
        "draft_id": "d",
        "status": "complete",
        "start_time": 100,
        "last_picked": 200,
        "draft_order": {"original": 1, "recipient": 2},
    }
    rosters = [
        {"owner_id": "original", "roster_id": 7},
        {"owner_id": "recipient", "roster_id": 9},
    ]
    pick = {"draft_slot": 1, "roster_id": 9, "player_id": "p"}
    result, = draft_picks_with_context(draft, [pick], rosters)
    assert result["original_roster_id"] == 7
    assert result["roster_id"] == 9
    assert (result["draft_start_at"], result["draft_last_pick_at"]) == (100, 200)
    explicit = {**draft, "slot_to_roster_id": {"1": 8}}
    assert next(draft_picks_with_context(explicit, [pick], rosters))["original_roster_id"] == 8
    ambiguous = rosters + [{"owner_id": "original", "roster_id": 10}]
    assert next(draft_picks_with_context(draft, [pick], ambiguous))["original_roster_id"] is None
