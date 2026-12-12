"""Pure roster history reconstruction from recorded league events."""

def draft_picks_with_context(draft, picks, rosters):
    """Attach the original slot owner and source draft time bounds to each pick."""
    slot_rosters = draft.get("slot_to_roster_id") or {}
    owner_rosters = {}
    for roster in rosters:
        if owner := roster.get("owner_id"):
            owner_rosters.setdefault(owner, []).append(roster["roster_id"])
    order = draft.get("draft_order") or {}
    for pick in picks:
        slot = pick.get("draft_slot")
        roster_id = slot_rosters.get(str(slot))
        if roster_id is None and slot is not None:
            owners = [owner for owner, position in order.items() if position == slot]
            if len(owners) == 1 and len(matches := owner_rosters.get(owners[0], [])) == 1:
                roster_id = matches[0]
        yield {
            **pick,
            "draft_id": draft["draft_id"],
            "original_roster_id": roster_id,
            "draft_start_at": draft.get("start_time"),
            "draft_last_pick_at": draft.get("last_picked") if draft.get("status") == "complete" else None,
        }


def ownership_events(drafts, transactions, rosters):
    """Return observed ownership transitions and final snapshot discrepancies.

    Draft picks without timestamps retain unknown dates. Only completed
    transactions change ownership. Missing initial ownership stays unknown.
    """
    owners = {}
    events = {}
    timeline = []
    for pick in drafts:
        pid, rid = pick.get("player_id"), pick.get("roster_id")
        if not pid or rid is None:
            continue
        at = pick.get("picked_at")
        timeline.append((at, "draft", str(pick.get("draft_id", "")), {pid: rid}, {}))
    for tx in transactions:
        if tx.get("status") != "complete":
            continue
        at = tx.get("status_updated") or tx.get("created")
        timeline.append((at, tx.get("type") or "transaction", tx.get("transaction_id", ""), tx.get("adds") or {}, tx.get("drops") or {}))
    # Unknown dates are provisional, not evidence of ordering.
    timeline.sort(key=lambda item: (item[0] is not None, item[0] or 0, item[2]))
    for at, kind, event_id, adds, drops in timeline:
        for pid in sorted(set(adds) | set(drops)):
            before = owners.get(pid, drops.get(pid))
            after = adds.get(pid)
            event = {"at": at, "from": before, "to": after, "type": kind}
            if kind != "draft":
                event["transaction_id"] = event_id
            if pid in drops and before != drops[pid]:
                event["ownership_conflict"] = True
            events.setdefault(pid, []).append(event)
            owners[pid] = after
    final = {pid: row["roster_id"] for row in rosters for pid in row.get("players") or []}
    discrepancies = [
        {"player_id": pid, "reconstructed": owners.get(pid), "snapshot": final.get(pid)}
        for pid in sorted(set(owners) | set(final))
        if owners.get(pid) != final.get(pid)
    ]
    return events, discrepancies


def ownership_intervals(events):
    """Return observed intervals, retaining unknown boundaries."""
    return [
        {"roster_id": event["to"], "start": event["at"],
         "end": events[index + 1]["at"] if index + 1 < len(events) else None,
         "end_observed": index + 1 < len(events),
         "chronology_verified": all(e["at"] is not None and not e.get("ownership_conflict") for e in events) and len({e["at"] for e in events}) == len(events)}
        for index, event in enumerate(events)
        if event["to"] is not None
    ]


def weekly_ownership_gaps(events, rows):
    """Flag weekly owners absent from recorded acquisition history.

    Weekly matchup snapshots have no reliable observation timestamp, so
    this checks possible ownership, not exact within-week chronology.
    """
    possible = {pid: {e["to"] for e in changes} for pid, changes in events.items()}
    return [
        {"player_id": pid, "roster_id": row["roster_id"]}
        for row in rows
        for pid in sorted(set(row.get("players") or []) | set(row.get("starters") or []))
        if pid and pid != "0" and row["roster_id"] not in possible.get(pid, set())
    ]


def player_points(row, pid):
    """Return recorded points, including zero, or None when unavailable."""
    points = (row.get("players_points") or {}).get(pid)
    starters = row.get("starters") or []
    values = row.get("starters_points") or []
    if points is None and pid in starters:
        index = starters.index(pid)
        return values[index] if index < len(values) else None
    return points


def faab_spent(transactions, roster_id):
    """Sum only successful waiver bids for the acquiring roster."""
    return sum(
        (tx.get("settings") or {}).get("waiver_bid") or 0
        for tx in transactions
        if tx.get("status") == "complete" and tx.get("type") == "waiver"
        and roster_id in (tx.get("adds") or {}).values()
    )


def weekly_owners(rows):
    """Return all observed owners by player, preserving conflicting snapshots."""
    owners = {}
    for row in rows:
        for pid in set(row.get("players") or []) | set(row.get("starters") or []):
            if pid and pid != "0":
                owners.setdefault(pid, set()).add(row["roster_id"])
    return {pid: sorted(ids) for pid, ids in sorted(owners.items())}


def starter_slots(metadata):
    """Preserve the season's configured starter order and exclude reserve slots."""
    return [slot for slot in metadata.get("roster_positions", [])
            if slot not in ("BN", "IR", "TAXI")]


def slot_discrepancies(slots, rows):
    """Report lineup lengths inconsistent with the recorded configuration."""
    return [{"roster_id": row["roster_id"], "expected": len(slots),
             "observed": len(row["starters"])}
            for row in rows if row.get("starters") is not None
            and len(row["starters"]) != len(slots)]
