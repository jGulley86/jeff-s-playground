# Validation report v3: four fixes after the second verification, re-run
Date: 2026-12-30 (UTC). Author: builder. For: verifier, then Jeff.
Follows `validation_report_v1.md` and `validation_report_v2.md`, which are unchanged.
Decisions made in this round are in `../decisions_v4.md`. Input:
`../../04-verify/04-verify_build_v2.md`.

## Result

| What | Run | Passed | Failed |
|---|---|---|---|
| Unit tests (`python3 -m unittest discover -s tests`) | 144 | 144 | 0 |
| S01 to S50, the 50 iterations, final pass | 50 | **50** | 0 |
| S51 to S66, added after the two reviews, final pass | 16 | **16** | 0 |
| Browser checks at phone size (`ui_check_v2.js`, re-run unchanged) | 43 | 43 | 0 |
| Notes measured in a browser: 66 scenario notes and the real one | 67 | 60 within 844 px | 7 over, all 7 say so |
| Today items checked for all four fields, in the file and in the rendered page | 52 notes with a Today item (42 of them with two) | 52 | 0 |
| Planted defects (`mutation_check_v3.py`) | 8 | 8 caught | 0 |

`validate.py` exit code 0. Real `manual/` is byte-identical before and after everything in
this round. In real `data/`, exactly three files changed, all regenerated on purpose:
`data/focus/2026-12-30.md`, `data/focus/2026-12-30.json`, `data/focus/latest.json`. The real
snapshot and `data/latest.json` did not need to change and were not rewritten (a snapshot
built in a temp copy has the same hash, `9ebd68c9...`).

**The real note fits: 831 px as plain markdown and 818 px in the site panel, limit 844.**
Both Today items carry Why, Owner, Do and Change. The margin is 13 px, less than one line.

**Seven scenario notes are over one screen** and say so. They are listed below with their
measured heights. Completion criterion 4 allows this; it is not a pass in disguise.

**One thing the verifier should look at before accepting G2:** in 22 scenario notes the note
fits only because some This week or This month items are counted ("(+two more here: see the
scoreboard.)") instead of listed by title. See "What it cost to fit".

The real board is unchanged in substance: 27 of 27 metrics have no data. No value was added
to `data/raw`, `manual/`, a snapshot or a focus file.

## The passes, in order

| Pass | Scenarios | Passed | Failed | What it was | Record |
|---|---|---|---|---|---|
| 0 | 62 | 3 | 59 | Code changed (`snapshot.py`, `focus.py`). No expectation edited, harness untouched, no new scenario | `v3_pass0_before_expectation_edits.txt`, `.json` |
| 0b | 62 | 54 | 8 | The same code. One harness change only: `validate.py` taught to read the new field-line format ("**Why:** ..." instead of "- Why: ..."). No expectation edited | `v3_pass0b_label_format_only.txt`, `.json` |
| first full pass | 66 | 66 | 0 | Expectations and invariants changed as listed below; S63 to S66 written. At this point the engine never counted later titles, so 29 notes said they were over one screen | `v3_first_full_pass.txt`, `v3_first_full_pass_results.json` |
| final | 66 | 66 | 0 | After one more engine change (later titles are counted when that makes the note fit, as in v2). 7 notes say they are over | `v3_final_pass.txt`, `v3_final_pass_results.json` |

**Pass 0, the 59 failures.** Split by group: S01 to S50, 2 passed and 48 failed; S51 to S62,
1 passed and 11 failed. The three that passed (S39, S49, S58) are quiet days with no item.
58 of the 59 failed for the same reason: the harness looked for the literal text "- Why:" under item 1, and
the note now writes "**Why:**". That says nothing about the fix either way, which is why
pass 0b exists. Pass 0 is reported because the handoff asks for it, not because it is
informative.

**Pass 0b, the 8 failures.** S01 to S50: 43 passed, 7 failed. S51 to S62: 11 passed, 1 failed.
- S01: three texts it expected in the note were reworded to make room (expectation change below).
- S03, S04, S19, S20, S37, S48: invariant I1 said the note does not fit one screen. True:
  these are the notes with two full Today items that cannot fit (invariant change below).
- S60: **a defect I introduced.** I had reworded the engine's failure sentence in passing.
  I put the engine's wording back; the expectation was not touched.

No failure in pass 0b pointed to a wrong number. That is weaker evidence than it sounds: the
person who changed the code also decided which expectations were wrong.

**Between the first full pass and the final pass** the engine changed once. With titles
never counted, 29 of 66 notes were over one screen by the engine's estimate. The handoff says
the note must still fit unless two full Today items cannot, so counting later titles (the v2
behaviour) was restored for the case where it makes the note fit. No expectation changed
between those two passes.

**The four new scenarios passed on their first run.** A first-run pass from the author of
both sides proves little, so each fix was also undone on purpose (see "Planted defects").

## Expectations changed in S01 to S50

Three expectation lines, all in S01, all for one reason: the first line of the note was
shortened so that two full Today items fit (fix G2). No input was changed in any scenario.
S37 and S62 each gained a comment; nothing they expect changed.

| Scenario | Where | Old value | New value | Reason |
|---|---|---|---|---|
| S01 | text expected in the note | "No metric has a value in this snapshot (27 of 27 have no data)." | In the note: "FACT 27 of 27 metrics have no data." In the JSON (`headline_contains`, a new check): the old sentence, word for word | G2: the note says it in fewer words; the full sentence is still required where the scoreboard reads it |
| S01 | text expected in the note | "recommended because data is missing, not because a problem was measured" | In the note: "JUDGMENT Every item below is about missing data, not a measured problem." In the JSON: the old sentence | G2, same |
| S01 | text expected in the note | "NO DATA" | Not expected in the note. Instead all five items must have `basis: absence_of_data` in the JSON (was checked on one item) | G2: a full item's title no longer repeats NO DATA when the first line already says every item is about missing data. v2 already did this for title-only lines |

## Invariants changed

These run on every scenario, so a change here is a change to every scenario's checks. Each is
listed because the required behaviour changed, not to make a run pass.

| Id | Old | New | Reason |
|---|---|---|---|
| I1 | Every note must be marked as fitting one screen, and its plain estimate plus the safety margin must be within 844 | The same, and now the panel estimate too. **One exception:** a note may be over if it has two Today items, both in full, every later item is a title line, the last-checked line is absent, the JSON says `fits_one_screen: false`, and the estimate really is over 844 | G2: "If two full Today items cannot fit ... keep both full ... rather than hiding content". Looser in that one case, stricter elsewhere. A unit test doctors four of these conditions in turn and shows the exception is then refused |
| I3 | Item 1 is in full in the note: the texts "- Why: ", "- Owner: ", "- Do: ", "- Change: " appear somewhere in the note | Item 1 **and every Today item** is in full: inside that item's own lines there is exactly one Why, one Owner, one Do and one Change line, each starting with FACT or JUDGMENT | G2. Stricter: the old check passed if item 1 alone had the labels, and did not look at which item they were under |
| I15 | (new) | No metric shows a negative value, except headcount over baseline | G1 |
| I16 | (new) | A This week or This month item is a title line, a title with one Do line, in full, or counted; its lines in the note match the form the JSON states; when any is not in full the note carries the closing line | G2 |

Three new expectation keys, used only by S01 and S63 to S66: `headline_contains`,
`fits_one_screen`, `md_item_fields`.

## The 50 iterations, S01 to S50

Result columns: pass 0 / pass 0b / first full pass / **final**. "Note" is the state of the
final note. Expected and actual values are in `v3_final_pass_results.json`.

| Id | What it is | Pass 0 | Pass 0b | First full | Final | Note |
|---|---|---|---|---|---|---|
| S01 | Nothing entered and no query run, every metric is no data | FAIL | FAIL | PASS | **PASS** |  |
| S02 | Two deployments on time gives green; a value with no target is target not set | FAIL | PASS | PASS | **PASS** |  |
| S03 | 19 of 20 on time is exactly 95, the yellow boundary | FAIL | FAIL | PASS | **PASS** | **over one screen: 851 px** |
| S04 | 18 of 19 on time is 94.7, just under the yellow band, so red | FAIL | FAIL | PASS | **PASS** | **over one screen: 851 px** |
| S05 | Expansion share of exactly 70 is green, and a first reading has no trend | FAIL | PASS | PASS | **PASS** | later items counted |
| S06 | Expansion share of exactly 60 is yellow and raises a level-2 item | FAIL | PASS | PASS | **PASS** | later items counted |
| S07 | Fleet availability of exactly 98.5 meets the floor | FAIL | PASS | PASS | **PASS** | later items counted |
| S08 | Fleet availability of 98.4 is under the floor, red with no yellow band | FAIL | PASS | PASS | **PASS** | later items counted |
| S09 | A product "no" answered in 19 days leaves the quality count at zero, green | FAIL | PASS | PASS | **PASS** | later items counted |
| S10 | On day 30 an unanswered product "no" is still pending, not a miss | FAIL | PASS | PASS | **PASS** | later items counted |
| S11 | On day 31 the same unanswered product "no" is a miss, red | FAIL | PASS | PASS | **PASS** | later items counted |
| S12 | Close of exactly 12 days against a synthetic 10/12 band is yellow, and not recommended | FAIL | PASS | PASS | **PASS** | later items counted |
| S13 | Close of exactly 10 days against a synthetic target of 10 is green | FAIL | PASS | PASS | **PASS** | later items counted |
| S14 | Close of 12.5 days is past the yellow band, red, and raises a level-3 item | FAIL | PASS | PASS | **PASS** | later items counted |
| S15 | Robots have data but the ready window is not set, so the tile says target not set | FAIL | PASS | PASS | **PASS** |  |
| S16 | With a synthetic 14-day window, a robot ready exactly 14 days ahead is on time | FAIL | PASS | PASS | **PASS** | later items counted |
| S17 | A robot ready 13 days ahead misses a 14-day window; 1 of 2 is 50, red | FAIL | PASS | PASS | **PASS** | later items counted |
| S18 | CARR has a value and a year-end target but no plan row, so it is not graded | FAIL | PASS | PASS | **PASS** | later items counted |
| S19 | CARR at exactly 90 percent of plan-to-date is yellow and takes a Today slot | FAIL | FAIL | PASS | **PASS** | **over one screen: 911 px** |
| S20 | CARR at 89.9 percent of plan-to-date is red | FAIL | FAIL | PASS | **PASS** | **over one screen: 911 px** |
| S21 | A deployments table last updated 8 days ago is stale, so its values are withheld | FAIL | PASS | PASS | **PASS** |  |
| S22 | A deployments table updated exactly 7 days ago is still current | FAIL | PASS | PASS | **PASS** |  |
| S23 | A CRM query run today on data 8 days old is stale | FAIL | PASS | PASS | **PASS** |  |
| S24 | A result from a query run 2 days ago is current; one run 3 days ago is stale | FAIL | PASS | PASS | **PASS** | later items counted |
| S25 | Lead-time coverage 70 then 75 trends up, which is good | FAIL | PASS | PASS | **PASS** | later items counted |
| S26 | Fleet availability slips 99.2 to 98.9, still green, so it is noted but not recommended | FAIL | PASS | PASS | **PASS** | later items counted |
| S27 | Fleet availability 99.0 on both days is flat | FAIL | PASS | PASS | **PASS** | later items counted |
| S28 | With no result yesterday, trend compares against the last day that had a value | FAIL | PASS | PASS | **PASS** | later items counted |
| S29 | Open customer-side "no"s go 1 to 2, a bad trend, but Slip cannot fix them so no item | FAIL | PASS | PASS | **PASS** | later items counted |
| S30 | A file that is not JSON, one with the wrong metric id and one missing a key are all rejected | FAIL | PASS | PASS | **PASS** |  |
| S31 | A null result, a zero denominator and a two-row result are no data, never zero | FAIL | PASS | PASS | **PASS** |  |
| S32 | A fleet availability figure that does not name its catalog metric is refused | FAIL | PASS | PASS | **PASS** |  |
| S33 | A bad date, a short row and a future-dated row are dropped; the good row still counts | FAIL | PASS | PASS | **PASS** |  |
| S34 | A headcount file with the wrong columns is a logged gap, not a guess | FAIL | PASS | PASS | **PASS** |  |
| S35 | A CRM result missing one field count still gives the share; that one field shows no data | FAIL | PASS | PASS | **PASS** |  |
| S36 | Known answer, 169 open deals with 37, 3, 2, 1 and 150 fields filled | FAIL | PASS | PASS | **PASS** | later items counted |
| S37 | Known answer, 65 expansion deals with 9 units, 2 ship dates, 0 forecast categories | FAIL | FAIL | PASS | **PASS** | **over one screen: 891 px** |
| S38 | Known answer, 2,149 of 3,394 parts and 2 of 797 items | FAIL | PASS | PASS | **PASS** | later items counted |
| S39 | Everything at target and current, so the note says nothing needs Jeff | PASS | PASS | PASS | **PASS** |  |
| S40 | A late deployment outranks CRM gaps, a red headline and headcount | FAIL | PASS | PASS | **PASS** |  |
| S41 | With no threat to a contracted date, the CRM gap that blinds planning comes first | FAIL | PASS | PASS | **PASS** |  |
| S42 | With levels 1 and 2 clear, the red headline comes first | FAIL | PASS | PASS | **PASS** |  |
| S43 | With levels 1 to 3 clear, the cross-team dependency comes before headcount | FAIL | PASS | PASS | **PASS** |  |
| S44 | Headcount one over baseline is the only thing wrong | FAIL | PASS | PASS | **PASS** |  |
| S45 | Two red headlines at the same level are ordered by their place in the dictionary | FAIL | PASS | PASS | **PASS** |  |
| S46 | Leaders' off-plan items go to the level of the metric they touch; ties break by id | FAIL | PASS | PASS | **PASS** |  |
| S47 | Of two yellow headlines, only the one getting worse is recommended | FAIL | PASS | PASS | **PASS** |  |
| S48 | Twelve things fire at once; the caps hold and the overflow is counted, not hidden | FAIL | FAIL | PASS | **PASS** | **over one screen: 907 px** |
| S49 | Expedite spend up, lead-time coverage down, a customer-side "no" and more technicians raise nothing | PASS | PASS | PASS | **PASS** |  |
| S50 | CRM completeness clears the level-2 line but ship dates and payment terms are thin | FAIL | PASS | PASS | **PASS** |  |

**Totals: pass 0, 2 passed and 48 failed; pass 0b, 43 and 7; first full pass, 50 and 0; final, 50 and 0.**

## Added scenarios, S51 to S66

S51 to S62 were written in the last round; S63 to S66 are new. Result columns: pass 0 /
pass 0b / first full pass / **final**.

| Id | What it is | Pass 0 | Pass 0b | First full | Final | Note |
|---|---|---|---|---|---|---|
| S51 | On the empty board, a tile whose target needs an unset parameter says which parameter | FAIL | PASS | PASS | **PASS** |  |
| S52 | With rows entered, an unset cash-check threshold blocks the value and is named; a set ready window is not flagged | FAIL | PASS | PASS | **PASS** |  |
| S53 | A late deployment with no late reason means "late for parts" cannot be stated, so no number is shown | FAIL | PASS | PASS | **PASS** |  |
| S54 | A percent over 100, a share over 100, negative results and an impossible count are rejected, not shown | FAIL | PASS | PASS | **PASS** |  |
| S55 | A query result dated after the snapshot date is rejected; one dated the same day is used | FAIL | PASS | PASS | **PASS** | later items counted |
| S56 | A value from an untested query is marked "untested query" on the metric and in the focus FACT; a tested one is not | FAIL | PASS | PASS | **PASS** |  |
| S57 | A team with a current headcount row but no baseline row means headcount over baseline cannot be stated | FAIL | PASS | PASS | **PASS** |  |
| S58 | The expedite baseline is carried as "about $360K", an estimate with its basis; grading text uses plain words | PASS | PASS | PASS | **PASS** |  |
| S59 | Long off-plan text is cut between words, and a number is never printed in part | FAIL | PASS | PASS | **PASS** |  |
| S60 | When the note fails its own checks, a note is still written that says so and why | FAIL | FAIL | PASS | **PASS** | failure note |
| S61 | An off-plan item naming a metric id that does not exist is still listed, with a warning | FAIL | PASS | PASS | **PASS** |  |
| S62 | The labelled last-checked line is in the note when the item it supports is written in full and it fits | FAIL | PASS | PASS | **PASS** |  |
| S63 | Negative close days, inventory days, expedite spend and field technicians are rejected, not shown | not written yet | not written yet | PASS | **PASS** |  |
| S64 | On the empty board both Today items carry Why, Owner, Do and Change in the note, and it still fits one screen | not written yet | not written yet | PASS | **PASS** |  |
| S65 | When two full Today items cannot fit one screen, both stay in full and the note says it is over | not written yet | not written yet | PASS | **PASS** | **over one screen: 911 px** |
| S66 | With room to spare, This week and This month items show their title and one Do line | not written yet | not written yet | PASS | **PASS** |  |

**Totals: pass 0, 1 passed and 11 failed (of 12); pass 0b, 11 and 1 (of 12); first full pass, 16 and 0; final, 16 and 0.**

What the four new ones check:

| Id | Fix | What it checks |
|---|---|---|
| S63 | G1 | The verifier's four entries: -4 close days, -3 inventory days, -500 expedite spend (beside a good entry of 200), -7 field technicians. Each metric: no value, "no data", and a reason naming the file, row and column. Neither 200 nor 300 appears as expedite spend. 27 of 27 no data. |
| S64 | G2 | The empty board. Both Today items have their own Why, Owner, Do and Change lines, each tagged. Later items are title lines. The closing line is present. The note says it fits. |
| S65 | G2 | Two Today items that cannot fit (one is CARR behind plan, whose Why has two facts). Both stay in full, every later item is a title line, the JSON says `fits_one_screen: false`. |
| S66 | G2 | One Today item, so there is room: the This week and This month items each show a title and exactly one Do line, and the closing line is present. |

## Status of each fix

| Fix | Status | What was done | Evidence |
|---|---|---|---|
| G1 negative manual values | Done | A negative in any of the seven number columns of the manual tables, or a manual percent over 100, gives the metric that reads it no value; the reason names file, row and column. One bad entry blocks a sum instead of being left out of it. Headcount over baseline may still be negative (a difference). | S63 (`../app/tests/scenarios/S63_negative_manual_values_are_rejected.yaml`); 8 unit tests in `ImpossibleManualValueTests` (`../app/tests/test_snapshot.py`), covering the four verifier cases and every other number column; invariant I15; planted defects P1 and P2; code: `impossible_manual` in `../app/snapshot.py` |
| G2 focus note | Done for the real note. 7 scenario notes over one screen, reported | Every Today item in full with four tagged fields. Later items: title, then a Do line while it fits. Closing line says where the detail is. Real note 831 px plain, 818 px in the panel. | `../app/data/focus/2026-12-30.md`; `notes_height_v3.json`; `screens_v3/note_plain_REAL_2026-12-30.png`, `screens_v3/note_panel_REAL_2026-12-30.png`, `screens_v3/note_panel_card_REAL_2026-12-30.png`; S64, S65, S66; invariants I1, I3, I16; planted defects P3 to P8; 2 new and 6 edited unit tests in `../app/tests/test_focus.py`, 6 new in `SecondVerificationTests` (`../app/tests/test_validate.py`) |
| G3 `serve.py` redirect | Done | `/` and `/site` redirect to `/site/` with the query string kept | 3 unit tests in `../app/tests/test_serve.py`, against a live server on a system-chosen port |
| G4 README count | Done | `README.md` says 66 in the three places it gave a count; "fourteen invariants" is now "sixteen" | `../app/README.md`; unit test `test_the_readme_states_the_number_of_scenarios_that_validate_runs` |

Each G1 case, as the snapshot now reports it (from S63):

| Entry | Metric | Value | Reason given |
|---|---|---|---|
| -4 close days | `fin_close_days` | none, "no data" | manual value rejected: manual/month_end_close.csv row 2, column close_business_days is -4, and a number of days cannot be negative. Correct the entry; no value is shown until then |
| -3 inventory days | `sc_inventory_days_on_hand` | none, "no data" | manual value rejected: manual/inventory_health.csv row 2, column value is -3, and this measure cannot be negative. Correct the entry; no value is shown until then |
| -500 USD expedite | `sc_expedite_spend` | none, "no data" | manual value rejected: manual/expedite_spend.csv row 3, column amount_usd is -500, and a dollar amount cannot be negative. Correct the entry; no value is shown until then |
| -7 field technicians | `hc_field_technicians` | none, "no data" | manual value rejected: manual/headcount.csv row 2, column headcount is -7, and a headcount cannot be negative. Correct the entry; no value is shown until then |

## The focus note and its height

The regenerated real note, `../app/data/focus/2026-12-30.md`, 1231 characters:

```
**Focus 2026-12-30.** FACT 27 of 27 metrics have no data. JUDGMENT Every item below is about missing data, not a measured problem.

## Today
**1. List the contracted deployments** (L1-BLIND, P1)
**Why:** FACT On-time deployments: no data, the table is empty (manual/deployments.csv). JUDGMENT Until listed, a threatened date cannot be seen.
**Owner:** FACT Jeff. JUDGMENT Jeff acts: his decision.
**Do:** JUDGMENT 30-minute block: enter each contracted deployment and date, or name who keeps the table.
**Change:** JUDGMENT Drops when the table is current.

**2. Get the expansion-deal CRM check run** (L2-BLIND-EXP, P1)
**Why:** FACT Expansion-deal CRM completeness: no data, no query result for this date (OPPORTUNITIES + OPPORTUNITY_LINES). JUDGMENT Nobody can say if builds and buys are planned blind.
**Owner:** FACT No owner named. JUDGMENT Jeff acts: crosses teams.
**Do:** JUDGMENT Decide who runs the read-only CRM completeness query, and by when.
**Change:** JUDGMENT Drops when the check has a current result.

## This week
3. Get the headline tables started

## This month
4. Set the open headline targets
5. Record the headcount baseline

Full detail for This week and This month is on the scoreboard and in the JSON.
```

Measured in Chromium 159.0.8154.112 at 390 x 844, 16 px type, device scale 1 (`measure_notes_v3.js`,
results in `notes_height_v3.json`):

| Note | Characters | Plain: estimate | Plain: measured px | Panel: estimate | Panel: measured px | Says it fits |
|---|---|---|---|---|---|---|
| REAL_2026-12-30 | 1231 | 830.5 | 831 | 818 | 818 | yes |
| S64 | 1231 | 830.5 | 831 | 818 | 818 | yes |
| S02 | 1166 | 810.5 | 811 | 822 | 802 | yes |
| S66 | 1046 | 734.5 | 735 | 716 | 716 | yes |

The first row is the real note. S64 is the same state built synthetically. S02 and S66 have
one Today item. Limit: 844. "Plain" is the `.md` file with the browser's default styles for
headings, paragraphs and lists, 16 px sans-serif, 8 px page margin; height is the whole
document. "Panel" is the scoreboard's focus panel, from the top of the "Today's focus"
heading to the bottom of the note card. The engine's estimate was never below the measured
height; it was above it by at most 19.5 px (plain) and 40 px (panel).

Both Today items of the real note have all four fields, each starting with FACT or JUDGMENT.
That was checked three ways: by `validate.py` (I3) on the file, by `measure_notes_v3.js` on
the file, and by `measure_notes_v3.js` on the text the browser rendered.

### Scenario notes over 844 px

Seven. Each has two Today items in full that do not fit one screen even with every later
item counted. Each says so in its JSON (`fits_one_screen: false`), lists every later item by
title, and adds nothing optional. No note is over 844 without saying so.

| Scenario | Today items | Plain: measured px | Panel: measured px | Over by (the larger) |
|---|---|---|---|---|
| S03 | L1-LATE (late deployments) + L2-BLIND-EXP (CRM check not run) | 851 | 858 | 14 px |
| S04 | L1-LATE (late deployments) + L2-BLIND-EXP (CRM check not run) | 851 | 858 | 14 px |
| S19 | L1-BLIND (deployments not listed) + L2-CARR (CARR behind plan) | 911 | 918 | 74 px |
| S20 | L1-BLIND (deployments not listed) + L2-CARR (CARR behind plan) | 911 | 918 | 74 px |
| S37 | L1-BLIND (deployments not listed) + L2-CRM-EXP (expansion deals lack data) | 891 | 898 | 54 px |
| S48 | L1-LATE (late deployments) + L1-PARTS (late for parts) | 907 | 844 | 63 px |
| S65 | L1-BLIND (deployments not listed) + L2-CARR (CARR behind plan) | 911 | 918 | 74 px |

S48's panel measures exactly 844, the limit; its plain rendering is over. S65 has the same
inputs as S19 and was written to pin this behaviour down.

In all seven, one of the two Today items reports a measured value, whose Why line is longer
than a no-data one (value, target, trend, date and source, sometimes a second fact).
**That is the shape the real note will take once data arrives.** On the day the first
deployment is late, the real note will most likely be over one screen and say so.

### What it cost to fit

- **Layout.** A full item is no longer a title and four bullets. It is five consecutive
  lines with bold labels, which a markdown viewer shows as one paragraph. With bullets, the real note with two full
  items was estimated at 1,040 to 1,080 px (the engine's estimate; not measured in a browser). See `../decisions_v4.md`, item 12. This goes beyond
  "tightening sentences" and is a decision for Jeff.
- **Wording in the note** (the JSON keeps the long form): the first line, "Jeff acts: his
  decision.", and no repeated NO DATA on a full item when the first line already covers it.
- **Counting.** In 22 scenario notes, at least one This week or This month item is a count
  ("(+two more here: see the scoreboard.)") rather than a title line: S05, S06, S07, S08,
  S09, S10, S11, S12, S13, S14, S16, S17, S18, S24, S25, S26, S27, S28, S29, S36, S38, S55.
  In 7 of them (S06, S08, S10, S11, S14, S17, S36) every later item is counted. A counted
  item can be a measured problem: in S06 a yellow expansion share is behind "+two more here"
  while Today holds two missing-data items. v2 did the same thing in S48 and nobody objected,
  but it now happens far more often, because two full Today items leave less room. The
  alternative (list every title, let those notes run over and say so) was run once: 29
  notes over by the engine's estimate, the 22 extra ones at an estimated 850 to 918 px. Not
  measured in a browser. See `../decisions_v4.md`, item 16.
- **Margin.** The real note has 13 px to spare.

Its stated counts agree with the snapshot: 27 of 27 metrics have no data.

## Planted defects

Each fix was undone, one at a time, in a scratch copy of the app, and all 66 scenarios were
run against the copy. The real app was only read. Raw: `mutation_check_v3_results.json`.

| Id | Fix | Planted defect | File | S01-S50 failing | S51+ failing | Which (first few) |
|---|---|---|---|---|---|---|
| P1 | G1 | negative manual cells are not rejected (the defect the verifier found) | `snapshot.py` | 0 | 1 | S63 |
| P2 | G1 | a negative row is silently left out of the expedite sum instead of blocking it | `snapshot.py` | 0 | 1 | S63 |
| P3 | G2 | only item 1 is required in full (the v2 note): Today's second item may be a title line | `focus.py` | 36 | 5 | S01, S03, S04, S05 ... |
| P4 | G2 | the Owner line is left out of a full item | `focus.py` | 48 | 14 | S01, S02, S03, S04 ... |
| P5 | G2 | the closing line that says where the full detail is, is not written | `focus.py` | 43 | 9 | S01, S02, S03, S04 ... |
| P6 | G2 | a note that is over one screen says that it fits | `focus.py` | 6 | 1 | S03, S04, S19, S20 ... |
| P7 | G2 | later items never get their Do line, even with room | `focus.py` | 0 | 1 | S66 |
| P8 | G2 | field lines lose their FACT / JUDGMENT tags | `focus.py` | 48 | 14 | S01, S02, S03, S04 ... |

All 8 were caught. Three (P1, P2, P7) were caught by exactly one scenario each (S63, S63,
S66), so those behaviours are one edit away from being unguarded by a scenario; unit tests
also cover them. `mutation_check_v2.py` (17 plants from the last round) was not re-run:
three of its plants target note-layout lines that this round rewrote and would not apply.
The fixes it covered are still exercised by S51 to S62, which all pass.

## Browser checks

`./run_ui_check_v3.sh` serves the real root and one synthetic root (S48) on 127.0.0.1 and runs
`measure_notes_v3.js` and the unchanged `ui_check_v2.js`. Output: `v3_ui_check.txt`.
43 checks, 43 passed (`screens_v3/ui_check_v2_results.json`). No console errors, no failed
requests, no request to any host but 127.0.0.1, no sideways scroll in any state checked.

| Screenshot in `screens_v3/` | Shows |
|---|---|
| `note_plain_REAL_2026-12-30.png` | The real note as plain markdown, 390 x 844 |
| `note_panel_REAL_2026-12-30.png` | The real note in the site's focus panel, 390 x 844 |
| `note_panel_card_REAL_2026-12-30.png` | The note card alone |
| `real_focus_note.png`, `real_top.png`, `real_tile_*.png`, `real_stale_*.png` | The v2 page checks, re-run on the real board |
| `note_plain_S64.png`, `note_panel_S64.png` | SYNTHETIC: the empty board |
| `note_plain_S65.png`, `note_plain_S65_fullpage.png`, `note_panel_S65.png` | SYNTHETIC: a note that says it is over one screen; the full-page shot shows all of it |
| `note_plain_S66.png`, `note_panel_S66.png` | SYNTHETIC: later items with a Do line |
| `note_plain_S48.png`, `note_plain_S48_fullpage.png`, `note_panel_S48.png`, `synthetic_*.png` | SYNTHETIC: the fullest state |

Phone size and light mode only. Desktop and dark mode were not re-run in this round or the last.

## What this proves, and what it does not

**It shows:**
- Given the inputs in each scenario, the code produces the values, statuses, gaps and focus
  items written in that scenario, and the sixteen invariants hold on all 66.
- The two failures of the second verification are no longer produced: a negative manual
  entry is not shown as a value in any of the four cases tried, and every Today item in
  every note has Why, Owner, Do and Change.
- In Chromium on this machine, the real note and 59 of the 66 scenario notes fit 844 px at
  390 px wide and 16 px type, both ways measured. The other 7 do not, and say so.

**It does not show:**
- That any real Slip number is right. No real business number was checked in this round or
  the two before it. Every scenario input is synthetic. The real snapshot holds no value at
  all. The figures from the source prompt (section 3, and the $360K baseline from section 1)
  were not re-verified against any system.
- Independence. The scenarios encode the engine's own design (critic O-12). One builder wrote
  the engine, the scenarios, the expected answers and the invariants, and in this round also
  decided which old expectations and which invariants had to change. A pass means the code
  does what its author intended. It does not mean the intent is right. "All four new
  scenarios passed first time" should be read in that light.
- That the focus rules are the right rules, or that the open decisions (O-1, O-4, O-5, O-6,
  O-8, O-9, O-10) are settled. They were left as built.
- That any SQL query works. All ten are untested, with placeholder columns.
- That the note fits on Jeff's phone. The measurement is one browser and one font, and the
  real note's margin is 13 px. A different markdown viewer will give a different height. A
  viewer that keeps line breaks shows a full item as five lines, which is taller.
- That a manual entry is right. G1 rejects entries that cannot be true. An entry that is
  possible but wrong (4 typed for 14) is shown.
- That the page is right beyond what the 43 checks look at, or at desktop size or in dark mode.

## Not done, and why

- **Seven scenario notes are over one screen** (table above). Two full Today items with a
  measured value in one of them do not fit. Required fields were not cut.
- **Plausible-range checks** for manual entries and query results (carried over from v2).
- **`manual/README.md`** does not yet say that negative entries are rejected, or (from v2)
  that a blank late reason on a late deployment blocks the parts count. The handoff says
  `manual/` stays byte-identical. Both sentences are in `../app/README.md`.
- **The comment in `focus_rules.yaml`** still says only item 1 is always in full. The file
  was not edited in this round. `README.md` has the current rule.
- **`mutation_check_v2.py`** and **the v1 browser matrix** (desktop, dark mode) were not re-run.
- **The 22 extra notes of the "never count a title" variant** were not measured in a browser.

## Reproduce

```
cd workspace/ops-scoreboard/02-build/app
python3 -m unittest discover -s tests          # 144 tests
python3 validate.py                            # 66 scenarios; exit 0
python3 focus.py --date 2026-12-30             # rewrites the three real focus files, same bytes
cd ../validation
./run_ui_check_v3.sh                           # needs node + the preinstalled Playwright
python3 mutation_check_v3.py                   # about 8 minutes
```
