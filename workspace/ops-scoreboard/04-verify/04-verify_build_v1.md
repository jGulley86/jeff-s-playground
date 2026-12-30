# Verification v1 (verifier, 2026-12-30) — build before fixes

VERDICT: FIX FIRST

Saved by the orchestrator from the verifier's returned message. Verifier scratch files: `/tmp/claude-0/s/431693208889/scratchpad/verify/` (session-only).

## The failure to route
The source prompt says bracketed values must show as "target not set". On the real 2026-12-30 board:
- "Robots ready to ship ahead of committed ship date" shows `No data` and `Target 100.0%`, with nothing about the unset `[2 weeks]` ready window.
- "Commitments cash-checked before signing" shows the same, with nothing about the unset `$[X]` threshold.

`metrics.yaml` marks both parameters `not_set`. The tile only says "Target not set" once the table has rows (scenario S15). On the empty board the gap appears only in the Data quality list. Code: `target_fields` and the empty-table path in `app/snapshot.py`; `metricBlock` in `app/site/app.js`.

## Required checks
| # | What / method | Observed | Result |
|---|---|---|---|
| 1 | `unittest discover -s tests` | Ran 91, OK, exit 0 | CONFIRMED |
| 2 | `validate.py` + sha256 of `data/` and `manual/` before/after | 50 run, 50 passed, 0 failed, exit 0; hash `230d30c4...ca1afa2f` both times | CONFIRMED |
| 3 | Scenario files | 50 YAML files, all SYNTHETIC; no engine import; expected values literal | CONFIRMED |
| 4 | Hand re-derivation vs engine | No disagreement in 16 scenarios (S10, S11, S17, S18, S19, S20, S23, S24, S28, S36, S37, S38, S45, S46, S48, S50) | CONFIRMED |
| 5 | Section 3 arithmetic | 37/169 = 21.89%; 9/65 = 13.85%; 2/65 = 3.08%; 2,149/3,394 = 63.32%; 2/797 = 0.25%; engine agrees | CONFIRMED |
| 6 | Real `latest.json`, focus note, context file | 27 of 27 null (16 table_empty, 11 raw_missing), each with source and reason; note 1,510 chars; re-run byte-identical; manual CSVs header-only; no `data/raw` | CONFIRMED |
| 6b | Figures in note and context | Trace to snapshot or context; context matches section 3 (expedite baseline is from section 1, mis-cited) | CONFIRMED |
| 7 | Dictionary vs section 1 | 27 entries, no missing fields; bracketed targets/parameters `not_set` | CONFIRMED in file; display fails as above |
| 8 | 10 `queries/*.sql` | One SELECT each, no write keywords, no banned sources | CONFIRMED |
| 9 | Own Playwright script, 390x844, real root + S48 + S18 | 6 tiles, company strip, off-plan, data-quality, focus note; all three states render; 0 console errors; requests all 127.0.0.1; no horizontal overflow | CONFIRMED |
| 10 | Credentials / enabled schedule | Secret names only, no values; no `.github/`; `schedule:` commented out | CONFIRMED |

## Completion criteria
1. Dictionary entries: CONFIRMED.
2. Tile states: CONFIRMED for the states; bracketed-parameter display FAILED (above).
3. Traceable numbers: CONFIRMED for the board (no measured values). Targets and the $360K baseline trace to `00-brief`.
4. Tests and spot-checks: CONFIRMED.
5. Focus run: CONFIRMED. One-phone-screen fit NOT VERIFIABLE and marginal: plain rendering at 390 px was 900 px tall at 14 px type, 1,118 px at 16 px, against an 844 px screen.
6. Morning report: not yet written at time of check.
7. Nothing written/published: no network code in engine scripts, no commit seen; business systems and GitHub not checkable by verifier.
8. 50 of 50: CONFIRMED.

## Could not be independently verified
- Real business numbers and SQL: no warehouse or CRM access; queries hold `TODO_UNVERIFIED_` placeholders.
- Builder's validation history (49/50, 48/50 passes, eight planted defects): not reproduced; no git history proves expectations were never edited.
- Full UI matrix (desktop, dark mode) not repeated.
- Independence of the re-derivation is limited: scenario files carry their answers and the verifier had read several before working them.

## Notes (not blocking)
- S48 off-plan cards show the internal code `derived_from_stated_target` to the reader.
- `data/context/last_known_2026-12-28.json` cites section 3, but its expedite baseline comes from section 1.
- In S48 the expansion-deal CRM item drops out of the note under the caps.
- Invariant I4 accepts any whole number 0-27 as traceable; weak for small integers.
- `__pycache__` folders should stay out of any commit.
