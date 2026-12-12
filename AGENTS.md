# AGENTS.md — Joe Theismann's Leg

## Scope and collaboration
- This is a fantasy football league dashboard and custom playoff engine, not Sleeper's native playoff bracket.
- Keep backend rules authoritative; frontend consumes exported results rather than independently deciding playoff winners or seeds.
- Read the relevant code, tests, workflows and archive before editing. Preserve unrelated changes. Work on the appropriate feature branch; do not merge to main, rewrite history, or change league rules without explicit approval.
- Report commit, CI and deployment status separately. Never claim a visual check or test that was not performed.

## Backend
- Python package: src/joetheismannsleg. Historical replay: historical.py; bracket contract: bracket_output.py; calculations: calculations/; Sleeper client and league discovery: data/.
- Discover renewed leagues through previous_league_id, validating season and rejecting ambiguous successors. Do not silently use a stale league.
- Preserve historical snapshots and verified official placements. Do not overwrite historical results with speculative calculations.
- Ten teams, Boats and Hose divisions. Division winners seeds 1–2; wildcards 3–4; consolation 5–10. Rank by wins, clear head-to-head winner against all tied teams, points for, points against, then league vote. No transitive head-to-head or restart after removing a leader. Do not silently substitute roster ID for a required vote; existing fallback needs review.
- Championship semifinals 1v4 and 2v3, weeks 14–15; championship and third place weeks 16–17. Consolation G1 7v10, G2 5v6, G3 8v9 (week 14); G4/G5 pair G1/G3 winners with G2 winner/loser (week 15), G2 winner faces numerically larger remaining seed. G6 pairs G1/G3 losers. G7 pairs G4/G5 winners (weeks 16–17); G8/G9 pair G4/G5 losers with G6 winner/loser (week 16), G6 winner faces numerically larger remaining seed. G10 pairs G8/G9 winners and G11 losers (week 17). G7 determines 5/6, G10 7/8, G11 9/10. Shift all playoff weeks back one for 2019–20. Draft order 5,6,7,8,9,10,3,4,2,1.
- Matchup ties: full decimal scoring, bench points, then recorded coin toss. Never declare future winners; projected seeds are distinct from locked seeds. Verify exact historical exceptions against archive.
- Run backend CI equivalents: Ruff, Google docstring compliance, Black (use formatter itself), mypy, pytest and archive validation. Consult .github/workflows/backend-ci.yml for exact commands. Add regression tests for changed behavior.

## Data and operations
- Sleeper API usage and GitHub Actions consumption matter. Fetch fresh data on production refresh; do not reuse stale data across runs to save calls. Within-run deduplication, throttling, retry/backoff and dependency caches are acceptable.
- Prefer game-window refreshes during season and weekly offseason refreshes; avoid unnecessary CI duplication. Do not silently weaken test gates or deploy untested code. Inspect lifecycle workflows separately from dashboard deployment.
- Preserve missing/null values versus real zero scores. Never invent roster data, results or winners.

## Frontend
- React/TypeScript/Vite, React Router hash routes, React Flow brackets. Main source frontend/src/main.tsx and style.css; exporter scripts/export_dashboard.py writes static JSON under frontend/public/data. Keep schema changes coordinated with backend and historical/offline export.
- Default root opens current projected/official playoffs; offseason latest completed season. Top-left JTL mark links to the site root without a hash, season selector upper right. Navigation: matchups, standings, playoffs, teams, history. Deployment branch/commit/time in footer.
- Weekly navigation must work for prior weeks; show records as of selected week, not current records. Team history must resolve actual opponent and link to matchup.
- Brackets: compact team/score rows, clickable matchups, discrete zoom with week headings scaling together, horizontal scrolling only as needed. Avoid excess whitespace.
- Matchup detail: back arrow and status on one line; no redundant game number or duplicate score header. Left/right teams and scores with roster slot in middle. Player position after name in small text; RB/WR/TE slot labeled FLEX. Show configured starter slots even before lineups exist; bench expanded by default, separated by whitespace, no middle position for bench. Completed games clearly identify winner/loser.
- Two-week series: show each week's score and aggregate, overall winner only when resolved, selectable weekly lineups; do not sum unrelated player slots. Both weeks default unless opened from a specific week.
- Test TypeScript production build, offline export and Playwright desktop Chromium/Firefox and mobile iPhone 15 Pro Max / Galaxy S25 Ultra. Add tests for week navigation, empty slots, team history, series scores and logo navigation. Existing tests are not proof of full visual correctness.
- Production URL: https://joetheismannsleg.github.io/joetheismansleg.github.io/ . Check actual deployed commit and visual layout separately from successful CI.

## Branch note
This branch integrates the backend engine with the React dashboard. Review existing known gaps (tie handling, historical slot availability, scheduled deployment SHA gating) before claiming full compliance.
