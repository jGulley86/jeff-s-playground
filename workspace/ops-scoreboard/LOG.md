# LOG: ops-scoreboard
| Time (UTC) | Actor | Action | Status |
|---|---|---|---|
| 2026-12-30 | orchestrator | Objective received; brief_v1 written | done |
| 2026-12-30 | orchestrator | Connectors: Slip Lens, Custom Apps Builder, RTM, CRM connected but their tools not yet callable from orchestrator; 10 plugin servers failed (not needed) | open |
| 2026-12-30 | research | Task 1 CRM re-verification dispatched | BLOCKED: no crm_* tool callable by research; zero queries run; all values null in 01-research/01-research_crm_v1.md |
| 2026-12-30 | builder | Task 3 Phase 1+2 | done: 27 metrics, 10 queries (all untested, placeholder columns), 12 manual tables, snapshot.py; orchestrator re-ran 56 tests OK |
| 2026-12-30 | orchestrator | Approved adding `not_graded` status (value + target present, no agreed grading) before UI build | done |
| 2026-12-30 | builder | Task 4 + 5b: UI, focus engine, scheduler (off), 50-iteration validation | done (builder-reported): 91 unit tests OK; validation 49/50 first pass, 50/50 final after 2 focus.py fixes; UI 16/16 loads. Not yet independently verified |
| 2026-12-30 | verifier | Phase 5 verification v1 | FIX FIRST: 2 tiles show Target 100% where a bracketed parameter is unset. 91 tests + 50/50 reproduced. Saved 04-verify/04-verify_build_v1.md |
| 2026-12-30 | critic | Review v1 | 4 BLOCKING, 14 OPTIONAL. Saved 03-review/03-review_build_v1.md |
| 2026-12-30 | orchestrator | Routing: all 4 BLOCKING + verifier failure + O-2, O-3, O-7, O-11, O-13, O-14 and verifier notes to builder (fix round 1). O-1, O-4, O-5, O-6, O-8, O-9, O-10 are judgment calls -> Decisions for Jeff, disclosed not changed | done |
| 2026-12-30 | builder | Fix round 1 | done (builder-reported): F1-F5, F7-F11 done, F6 partly (0.99-vs-99 not catchable without per-metric ranges). 124 unit tests; S01-S50 50/50 after 13 expectation lines changed in 10 scenarios (40/50 before those edits); S51-S62 12/12; note 787 px vs 844 |
| 2026-12-30 | verifier | Verification v2 | FIX FIRST: negative manual values shown as values; focus .md has 4 of 5 items title-only. All routed defects confirmed fixed; expectation changes audited, none loosened without reason. Saved 04-verify/04-verify_build_v2.md |
| 2026-12-30 | orchestrator | Call on the note conflict (reversible): Today items always carry all four fields; week/month may be title + action. Still a Decision for Jeff (D7) | done |
| 2026-12-30 | builder | Fix round 2 | done (builder-reported): G1-G4 done. 144 unit tests; S01-S50 50/50, S51-S66 16/16 (43/50 with code changed and only the label format taught to the harness). Real note 831 px vs 844 with both Today items full. 7 scenario notes exceed one screen and say so |
| 2026-12-30 | verifier | Verification v3 | PASS, conditional on Jeff accepting the focus-note trade-off (D7/D9). Saved 04-verify/04-verify_build_v3.md |
| 2026-12-30 | orchestrator | Approved build copied to 05-final/app; re-ran there: 144 unit tests OK, 66/66 scenarios, real data unchanged. MORNING_REPORT.md written. Committed to branch | done |
| 2026-12-30 | user | Mid-run request: run 50 iterations validating accuracy and analysis capability | accepted; brief_v2 task 5b |

## Blockers
- B1: Slip Lens / RTM / Custom Apps Builder tool schemas not surfaced to orchestrator; specialists have no warehouse tools. Warehouse metrics stay "no data (not re-verified tonight)" until resolved.
- B2: CRM facts not re-verified. Research agent's CRM tool allowlist did not resolve to callable tools. Not retried: the same call would fail the same way, and fixing it means editing agent tool permissions, which needs Jeff's approval. CRM coverage stays "last checked Dec 21-28, not re-verified".

## Decisions for Jeff (running list)
- D1: Approve fixing the research agent's CRM tool names in `.claude/agents/research.md` (permission change), or run the CRM and Slip Lens reads from a session where those tools are callable.

- D2: Confirm three chosen definitions (quality headline, "complete" expansion deal, would-recommend denominator) and all proposed yellow bands / stale limits. See 02-build/decisions_v1.md.
- D3: Set the open parameters: robots-ready window [2 weeks], cash-check threshold $[X], inventory days [X], close days [10], delivered-and-paid target, CARR plan-by-month.
- D4: Focus engine choices to confirm (02-build/decisions_v2.md): blind level-1 metric outranks a measured red headline; daily "set open targets" item; P1/P2/P3 tier mapping is a guess; four focus-only trigger lines.
- D5: Hosting (SlipOS Custom App draft not created; static three-file site built) and scheduling (recommended: scheduled Claude task; nothing enabled).
- D6: Critic judgment calls left as built and disclosed (03-review O-1, O-4, O-5, O-6, O-8, O-9, O-10): manual-table staleness with no "reviewed on" heartbeat; CRM freshness from last edit; CARR graded against month-end plan from day 1; zero trend tolerance; blind level-1 outranking measured items; unlinked off-plan items at level 3; no forward-looking at-risk signal for deployments.
- D7: Focus note trade-off: to fit one phone screen only item 1 carries Why/Owner/Do/Change in the markdown; items 2-5 are titles, full detail in JSON and on the scoreboard. Alternative: allow a longer note.
- D8: Fraction-vs-percent input (0.99 for 99) cannot be caught without a plausible range per metric; ranges not set.
- D9: Focus note layout: run-in bold labels (fits, 831 px) vs bullets (about 1.25 screens). And: on busy days later items collapse to a count ("+two more"), which can hide a measured problem behind missing-data items (scenario S06); alternative is list every title and run over one screen. See 02-build/decisions_v4.md.
