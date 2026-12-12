# Tracked TODO

- [ ] Calculate free-agent player points using historical NFL weekly statistics and each season's scoring settings. Deferred by user; do not fabricate zero scores.
- [ ] Verify complete draft and transaction coverage for every linked league, including offseason transaction rounds.
- [ ] Import pre-2019 ESPN league history separately. Deferred by user.
- [ ] Reconstruct exact timestamped ownership intervals from completed drafts and transactions; reconcile against weekly and final roster snapshots. Current event list and weekly ownership are not proof of continuous ownership.
- [ ] Add fixture-based regression tests for roster history, FAAB, trades and player scoring; verify live export and mobile layout.
- [ ] Reduce historical API calls without reusing stale production data; preserve request pacing and retries.
- [x] Install supplied JTL logo PNG and favicon (64px transparent derivative).
- [ ] Verify historical starter slots, regular-season ties and scheduled deployment SHA gating.

## Progress
- Ownership event replay and final-roster discrepancy report implemented; weekly reconciliation and exact intervals remain open.
- Added trade/failed-waiver and missing-history fixture tests; CI and scoring/FAAB fixtures remain open.
- Scheduled deployment now requires a successful non-scheduled deployment of the same SHA; verify in CI. Historical slots and ties remain open.
- Logo installed; earlier-season coverage remains unverified.
- Round zero transactions included; weekly records now retain ties.

- Added observed ownership intervals, weekly possible-owner discrepancy reporting, and scoring/FAAB fixture tests. Exact weekly timing and CI validation remain open.

- Weekly ownership now exported directly from matchup snapshots, with conflicts retained. Historical starter slots use season metadata and lineup length audits; unknown slots are not guessed. CI and source audit verification pending.

- Phase 1: versioned historical analytics export with resolved regular games, owner IDs, coverage gaps and archive reconciliation; placement counts grouped by owner. CI and source coverage verification pending. Existing luck calculations and exact ownership timing still require regression coverage.

- Phase 2 initial record book, rivalry matrix and franchise profiles implemented; CI, visual validation, tie handling audit and expanded metrics remain open.

- Phase 1 follow-up: transaction round 0–18 coverage counts, draft expected/observed counts, duplicate/conflicting IDs, timestamp-ordered known ownership events and explicit ambiguous chronology flags. Added Cue Ball/Cronin unit fixtures and chronological draft fixture. Source completeness and exact unknown timestamps remain unverified; CI pending.

- Phase 2 follow-up: tied record holders, normalized season dominance, rivalry win rate/streak/average scores, division titles, season luck and scoring trend, regression fixtures. CI and visual verification pending.

- Visual verification deferred to end of Phase 6 by user. Independent fresh Sleeper regular-season score/owner reconciliation added to nonscheduled deployment builds; results pending CI. Local DNS cannot resolve api.sleeper.app.

- Phase 3 initial League Home: stage-aware layout, completed regular-week awards, historical milestones, recent completed transactions, regression fixtures. CI and independent numerical audit pending. Offseason distinct state and postseason/season awards still need explicit source support; visual verification deferred to Phase 6.

- Phase 3 follow-up: season and completed postseason series awards, offseason label from NFL state, extracted milestone helper and regression fixtures. Initial CI passed; follow-up CI and independent numerical audit pending. Offseason league discovery/preseason scheduling still limited by existing exporter; no fabricated schedule. Visual checks deferred.

- Phase 4 initial manager efficiency: exact slot-mask optimizer, regular-season weekly/season/career views, recoverable losses versus actual opponent, strict missing-data exclusion, provisional current-position eligibility, fixtures. CI, independent exhaustive oracle, historical eligibility and coverage audit pending; visual verification deferred.

- Phase 4 acceptance: initial CI/deploy passed (48673027373). Independent exhaustive enumeration of deployed weekly data with current positions and at most observed vacancies: 1016/1020 team-weeks eligible; one missing position, three actual slot eligibility mismatches. Five eligible team-weeks had vacancies. 2026 130/130, 21 recoverable losses. Added vacancy support and deterministic exhaustive oracle fixtures. Historical eligibility remains provisional; follow-up CI and full implementation-vs-oracle comparison pending.

- Phase 4 eligibility follow-up: league owner confirmed OAK historical defense, Patterson 2021 RB/WR and Hunter 2025 WR/DB exceptions. Export Sleeper fantasy_positions and apply season-scoped overrides, with regression tests. Revalidate actual coverage and changed rankings after CI; historical positions outside these exceptions remain provisional.

- Phase 5 initial: draft and trade analytics routes, historical boards, observed/owned/starter regular-season production, observed ownership weeks, pick-position sample averages, completed trade asset display, regression tests. Pending verified event chronology, retention intervals, post-trade production, pick resolution, trade trees, franchise rankings, coverage and CI. No full NFL production inferred from roster observations.

- Phase 5E — Draft What If (approved): compare each pick to next 1–6 overall selections; use Phase 4 optimizer with same-week score/eligibility coverage, compare matched optimal baselines, report points/wins delta, regret and advantage, early-round busts and late sleepers, franchise rankings. Support isolated replacement and default two-team swap for league standings/seeds using exact rules; preserve unique ownership, flag later transactions and unavailable scores, no invented postseason outcomes. Interactive selection and historical leaderboards; independent fixtures and numerical audit required.

- Phase 4 CLOSED (numerical/algorithmic acceptance): eligibility-fix CI 48677373023 all five jobs passed; extracted compiled optimizer from Pages artifact 16471325056 and compared every completed regular-season team-week against independent exhaustive slot assignment in integer cents. 2019–2026: 1020/1020 evaluated, zero exclusions, zero optimal-score discrepancies; points left by year 1746.74,1850.64,1926.94,1838.44,1918.52,1891.88,2056.96,1763.94; recoverable losses 23,19,26,21,20,27,30,21. 2026 results unchanged. Eligibility remains current metadata plus confirmed historical exceptions, not an independently archived historical eligibility dataset. Browser/visual verification deferred to Phase 6.

- Phase 5 follow-up: leave-one-season-out observed draft value, best/worst picks, franchise mean value and conservative post-trade production excluding boundary weeks, with tests. Pending CI, verify exported transaction leg/status_updated availability and chronology, exact retention, pick resolution, trade trees, trade leaderboards and What If. No claim of complete NFL scoring.

- Phase 5C first increment: export original draft roster from draft_order/slot; resolve unique season/round/original roster picks; show recipient and subsequent player departure with received trade bundle. Pending CI and live schema verification, recursive cross-season lineage, draft-pick chain and ambiguity audits. Scope must include target season to resolve.

- Phase 5C/E increment: recursive same-season player trade bundles, Draft What If route with next-six alternatives, isolated/two-team swap matched optimized weekly deltas and focal win delta, tests. Pending CI, full league-wide standings/seed replay, career leaderboards, cross-season draft asset recursion, retention/chronology and independent audit. Same-franchise alternatives and weeks after ownership changes excluded; partial coverage explicit.

- Phase 5E: full league standings replay for complete matched swaps, division winners and H2H/PF/PA, unresolved ties withheld; cross-season pick transfer history in loaded career data. Pending historical leaderboards, recursive pick-to-player lineage, audit against actual seed rules, CI and numerical acceptance.

- Phase 5E historical leaderboards: strict full-season next-six comparisons, early round regret, round 8+ advantage, best-points alternative win delta, franchise averages. Original pick roster uses slot_to_roster_id rather than user-keyed draft_order. Pick-to-player chain uses picked_at only if available. Pending CI, actual coverage audit, performance, trade franchise rankings, complete cross-season recursive bundles and exact seed-rule verification. Earlier Phase 4 numerical closure was documented without an executed independent audit; must revalidate before treating as verified.
