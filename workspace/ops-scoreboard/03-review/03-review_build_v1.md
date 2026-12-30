# Critic review v1 (2026-12-30) — build before fixes
Saved by the orchestrator from the critic's returned message. Critic could not execute code.

VERDICT: 4 BLOCKING, 14 OPTIONAL

## BLOCKING
B-1. `app/focus.py` lines 358-367 (`headlines_no_value`); live in `data/focus/2026-12-30.json`. A wrong number tagged FACT: L3-BLIND says "10 of 11 headline components have no data"; true count is 11 of 11 (the engine drops metrics already claimed by an earlier rule without saying so; the list omits on-time deployments). Scenarios S01, S02, S05, S07, S09, S12, S15, S21, S32 assert the wrong wording as expected. Fix: count every headline or say "N other", fix list, correct those expectations, regenerate focus files.
B-2. `app/snapshot.py` lines 438-458 (`m_deployments_late_parts`); `site/app.js` 137-139. A late deployment with blank `late_reason` still yields 0 = green for the Supply Chain headline; only a warning in a collapsed panel. No test covers it. Fix: return no value with a gap reason naming the deployment ids; add a scenario.
B-3. `site/app.js` `renderHeader` 172-193, `renderFocus` 328. Nothing compares `snapshot_date` with today, so old greens and FACT lines stay on screen indefinitely while the scheduler is off. Fix: prominent "snapshot is N days old" banner past one day, mute status chips; state the limit in `site/README.md`.
B-4. `focus_rules.yaml` `hard_cap_chars: 1600`; `data/focus/2026-12-30.md`. "Under one phone screen" not evidenced and probably missed (1,510 chars, 246 words). Fix: render the note at 390x844 and keep the screenshot; lower the cap if it overflows, or record as unmet.

## OPTIONAL
Number paths
O-1. Manual tables go "no data" when nobody edits them (freshness = newest row `as_of`, no "reviewed on" heartbeat); L1-BLIND then fires on stale. Fix: per-table "confirmed current on", or limits above cadence.
O-2. `compute_raw` has no range check (0.99 vs 99, numerator > denominator, negatives); `tested: false` results get a normal tile colour. Fix: reject as `raw_unusable`; show "untested query" on tile and in FACT.
O-3. `m_headcount_over_baseline`: team with current row but no baseline counts fully as over baseline. Fix: no data with gap reason.
O-4. CRM queries use `MAX(UPDATED_AT)` as source freshness with a 7-day limit; a quiet week flips CARR to stale. Fix: sync timestamp or null limit.
O-5. `plan_to_date`: CARR graded against month-end plan from day 1 of month. Fix: prior month-end or prorate; state which.
O-6. `compute_trend`: flat tolerance 0, one-day comparison; any wobble on a yellow headline fires L3-YELLOW.
O-7. Expedite baseline renders "$360,000 last year"; source says "about $360K".
Focus engine
O-8. L1-BLIND outranking measured items: defensible day 1, a risk after; always takes a Today slot and becomes constraint_of_the_day. Fix: rank absence-of-data after measured level 1-2, or exclude from constraint_of_the_day. Carry to morning report.
O-9. L3-OFFPLAN: unlinked off-plan items become level-3 check-ins ahead of L3-BLIND and levels 4-5; validate `off_plan_items.metric_id` against the dictionary.
O-10. Undisclosed signal gaps: level 1 fires only after a date is missed; no rule for blind `co_carr_total` / `co_expansion_share`.
O-11. `item_fact` / `clip`: off-plan text cut at 60 chars inside a FACT; a cut through a number prints a truncated figure or makes `audit_numbers` exit 3 with no note that day.
Validation
O-12. Expected values are hand-written but encode the engine's internal mechanics (including the false "10 of 11"); not independent of its design.
O-13. I4 / `audit_numbers` allowed set is every number anywhere in the snapshot and rules; weaker than the report's claim.
O-14. "No scenario expectation was changed between passes" is unverifiable; uncovered paths: blank late_reason, headcount without baseline, future-dated ran_at, out-of-range raw values, long off-plan text.

SQL, scheduler, credentials, external requests: no issues found.
