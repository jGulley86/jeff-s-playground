# Verification v2 (verifier, 2026-12-30) — after fix round 1
Saved by the orchestrator from the verifier's returned message. Scratch: `/tmp/claude-0/s/431693208889/scratchpad/verify2/` (session-only).

VERDICT: FIX FIRST

B-1 to B-4 are fixed in what could be reproduced; no expectation was loosened without a stated reason. Two failures:
1. Negative manual values still display as values. Entered -4 close days, -3 inventory days, -500 USD expedite spend, -7 field technicians: each shown as a number with no gap reason or warning. Only query results reject negatives. Code: `app/snapshot.py`.
2. The focus note gives 4 of 5 recommendations as a title only; source prompt Phase 4 requires Why, Owner, next action and what would change it on each. JSON and scoreboard have all four. Needs tighter text or Jeff's explicit acceptance.

| # | Check | Observed | Result |
|---|---|---|---|
| 1 | Unit tests | Ran 124, OK | CONFIRMED |
| 2 | validate.py + hashes | S01-S50 50/50, S51-S62 12/12, exit 0; real data/ and manual/ hash `60f42133…7a58629` before and after | CONFIRMED |
| 3 | F1 tiles on real board, own Playwright script | Robots-ready and cash-check tiles each say "Target not set" and name the parameter; no console errors; localhost only | CONFIRMED |
| 4 | B-1 counts | No "10 of 11"; 11 of 11 headline and 27 of 27 overall match latest.json | CONFIRMED |
| 5 | B-2 blank late reason | no data, reason names the row; control with a reason gives 0 green | CONFIRMED |
| 6 | B-3 stale banner | None on 12-30/12-31; red banner and muted chips from 01-01 | CONFIRMED |
| 7a | Note height, own measurement | Plain 770-778 px (681-689 sans-serif); panel 699 px; limit 844 | CONFIRMED |
| 7b | Required fields per item | .md: item 1 all four, items 2-5 none; .json: all four on all five | FAILED in .md |
| 8a-b | Percent 140; numerator > denominator | Rejected with reason | CONFIRMED |
| 8c | Negatives | Query results rejected; manual values shown | FAILED (manual) |
| 8d | Headcount without baseline | no data, names the team | CONFIRMED |
| 8e | Untested query label | Shown on tile | CONFIRMED |
| 9 | Expectation audit | Exactly 13 lines in 10 scenarios changed; all justified. Hand counts: S01 11, S05 11, S07 10, S09 10, S12 10, S15 10, S21 11, S32 11, all matching new expectations. S01 and S37 now check less (reason stated; S62 covers exact wording) | CONFIRMED |
| 10 | Real snapshot | 27/27 null with source and reason; CSVs header-only; no data/raw; context figures match source prompt | CONFIRMED |
| 11 | Credentials, schedules, SQL | None; none enabled; 10 single SELECTs | CONFIRMED |

Not independently verified: any real business number or SQL (no access); mutation check; builder's 43 browser checks; the "40 of 50" pre-edit pass; real-phone, desktop and dark-mode rendering. Pre-fix baseline for the expectation audit was the builder's own scratch copy; no git history.

Minor new defects: `serve.py` drops the query string when redirecting `/` to `/site/`; `app/README.md` line 41 says validate.py runs 50 scenarios (it runs 62).
