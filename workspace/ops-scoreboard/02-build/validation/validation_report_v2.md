# Validation report v2: fixes after review, re-run
Date: 2026-12-30 (UTC). Author: builder. For: verifier, then Jeff.
Follows `validation_report_v1.md`, which is unchanged. Decisions made in this round are in
`../decisions_v3.md`.

## Result

| What | Run | Passed | Failed |
|---|---|---|---|
| Unit tests (`python3 -m unittest discover -s tests`) | 124 | 124 | 0 |
| S01 to S50, the 50 iterations, final pass | 50 | **50** | 0 |
| S51 to S62, added for the review findings, final pass | 12 | **12** | 0 |
| Browser checks at phone size (`ui_check_v2.js`) | 43 | 43 | 0 |
| Notes measured in a browser, 62 scenario notes and the real one | 63 | 63 within 844 px | 0 |
| Planted defects (`mutation_check_v2.py`) | 17 | 17 caught | 0 |

`validate.py` exit code 0. Real `data/` and `manual/` were byte-identical before and after
every validation run (19 files hashed).

The real board is unchanged in substance: 27 of 27 metrics have no data. No value was added
to `data/raw`, `manual/`, a snapshot or a focus file.

## The passes, in order

| Pass | Scenarios | Passed | Failed | What it was |
|---|---|---|---|---|
| 0 | 50 (S01 to S50) | 40 | 10 | Code fixed, expectations not yet touched, no new scenarios. Record: `v2_pass0_before_expectation_edits.txt` (console transcript; no JSON was saved) |
| 1, first full pass | 62 | 62 | 0 | After the expectation changes below and with S51 to S62 written. Record: `v2_first_pass_results.json` |
| final | 62 | 62 | 0 | After two more code changes (below). Record: `v2_final_pass_results.json` |

**Pass 0, the 10 failures.** All ten were expectations that the fixes were meant to break:
eight asserted the wrong headline count (S01, S05, S07, S09, S12, S15, S21, S32), and three
asserted note content that no longer fits one screen (S01, S37, S50; S01 is in both groups).
No failure pointed to a defect in the new code. That is weaker evidence than it sounds: the
person who changed the code also decided which expectations were wrong.

**The 12 new scenarios all passed on their first run.** A first-run pass from the author of
both sides proves little, so each fix was also undone on purpose in a scratch copy to see
whether the scenarios notice (see "Planted defects").

**Between the first full pass and the final pass, two things changed in the code.** Neither
was found by `validate.py`; both were found by measuring in a browser:
1. In the scoreboard's focus panel, the notes for S03 and S04 measured 845 px from the panel
   heading to the end of the note, 1 px over. `focus.py` was only estimating the plain
   rendering. It now estimates both, and the panel's label line was moved out of the card.
   After the change the tallest panel note is 786 px.
2. My own measuring script reported 844 px for every plain note. It read the page's scroll
   height, which is never less than the window. It now measures the content. The earlier
   figures from that script were discarded, not reported.
Also between those passes, the "cannot be computed" reason on a parameter-blocked metric was
put into plain words (fix F8), which changed one more expectation (S15).

## Expectations changed in S01 to S50

Thirteen expectation lines in ten scenarios. Each changed for one of two reasons: the
expectation itself was wrong (B-1), or a routed fix changed what is required (F5, F8).
Nothing else in S01 to S50 was edited. Inputs were not changed in any of them.

| Scenario | Where | Old value | New value | Reason |
|---|---|---|---|---|
| S01 | L3-BLIND fact | 10 of 11 headline components have no data. | 11 of 11 headline components have no data. | B-1: the expectation was wrong. All 11 have no data; one was left out because an earlier item covers it |
| S05 | L3-BLIND fact | 10 of 11 | 11 of 11 | B-1, same |
| S07 | L3-BLIND fact | 9 of 11 | 10 of 11 | B-1, same (fleet has a value; the other ten do not) |
| S09 | L3-BLIND fact | 9 of 11 | 10 of 11 | B-1, same |
| S12 | L3-BLIND fact | 9 of 11 | 10 of 11 | B-1, same |
| S15 | L3-BLIND fact | 9 of 11 | 10 of 11 | B-1, same |
| S21 | L3-BLIND fact | 10 of 11 | 11 of 11 | B-1, same |
| S32 | L3-BLIND fact | 10 of 11 | 11 of 11 | B-1, same |
| S01 | text expected in the note | the labelled line "Last checked Dec 21-28, 2026, not re-verified: 65 expansion deals" | that line is NOT in the note; the labelled block must be in the JSON | F5: the line only appears beside an item whose detail is shown. To fit one screen, item 2 is a title line here |
| S37 | text expected in the note | "Lowest field: forecast category, on 0 of 65." | the note carries the item's title line, "2. Expansion deals lack planning data". The sentence is still checked in the JSON (that check was already there) | F5: only item 1 is certain to be in full; this item is second |
| S37 | text expected in the note | the labelled line, in full | not in the note; labelled block in the JSON | F5, same rule as S01. New scenario S62 covers a state where the line is in the note |
| S50 | text expected in the note | "Payment terms is on 5 of 10 late-stage deals (50.0%)" | the note carries "**2. Deal terms missing on late-stage deals**"; the sentence is checked in the JSON instead | F5: the second item keeps its title and its "Do" line in the note |
| S15 | `gap_reason` contains | ready_lead_days is not set | the ready window (how many days before the committed ship date a robot must be ready) is not set; and `gap_parameter` = ready_lead_days | F8: an internal name was being shown to the reader |

S02's "8 of 11" was on the critic's list but was already true (three headline components have
values there and no earlier item covers any), so it was not changed. It still passes.

## The 50 iterations, S01 to S50

Result columns: pass 0 / first full pass / **final**. Expected and actual values for every
scenario are in `v2_final_pass_results.json`; the hand working is in `../app/tests/scenarios/`.

| Id | What it is | Pass 0 | First full | Final |
|---|---|---|---|---|
| S01 | Nothing entered and no query run, every metric is no data | FAIL | PASS | **PASS** |
| S02 | Two deployments on time gives green; a value with no target is target not set | PASS | PASS | **PASS** |
| S03 | 19 of 20 on time is exactly 95, the yellow boundary | PASS | PASS | **PASS** |
| S04 | 18 of 19 on time is 94.7, just under the yellow band, so red | PASS | PASS | **PASS** |
| S05 | Expansion share of exactly 70 is green, and a first reading has no trend | FAIL | PASS | **PASS** |
| S06 | Expansion share of exactly 60 is yellow and raises a level-2 item | PASS | PASS | **PASS** |
| S07 | Fleet availability of exactly 98.5 meets the floor | FAIL | PASS | **PASS** |
| S08 | Fleet availability of 98.4 is under the floor, red with no yellow band | PASS | PASS | **PASS** |
| S09 | A product "no" answered in 19 days leaves the quality count at zero, green | FAIL | PASS | **PASS** |
| S10 | On day 30 an unanswered product "no" is still pending, not a miss | PASS | PASS | **PASS** |
| S11 | On day 31 the same unanswered product "no" is a miss, red | PASS | PASS | **PASS** |
| S12 | Close of exactly 12 days against a synthetic 10/12 band is yellow, and not recommended | FAIL | PASS | **PASS** |
| S13 | Close of exactly 10 days against a synthetic target of 10 is green | PASS | PASS | **PASS** |
| S14 | Close of 12.5 days is past the yellow band, red, and raises a level-3 item | PASS | PASS | **PASS** |
| S15 | Robots have data but the ready window is not set, so the tile says target not set | FAIL | PASS | **PASS** |
| S16 | With a synthetic 14-day window, a robot ready exactly 14 days ahead is on time | PASS | PASS | **PASS** |
| S17 | A robot ready 13 days ahead misses a 14-day window; 1 of 2 is 50, red | PASS | PASS | **PASS** |
| S18 | CARR has a value and a year-end target but no plan row, so it is not graded | PASS | PASS | **PASS** |
| S19 | CARR at exactly 90 percent of plan-to-date is yellow and takes a Today slot | PASS | PASS | **PASS** |
| S20 | CARR at 89.9 percent of plan-to-date is red | PASS | PASS | **PASS** |
| S21 | A deployments table last updated 8 days ago is stale, so its values are withheld | FAIL | PASS | **PASS** |
| S22 | A deployments table updated exactly 7 days ago is still current | PASS | PASS | **PASS** |
| S23 | A CRM query run today on data 8 days old is stale | PASS | PASS | **PASS** |
| S24 | A result from a query run 2 days ago is current; one run 3 days ago is stale | PASS | PASS | **PASS** |
| S25 | Lead-time coverage 70 then 75 trends up, which is good | PASS | PASS | **PASS** |
| S26 | Fleet availability slips 99.2 to 98.9, still green, so it is noted but not recommended | PASS | PASS | **PASS** |
| S27 | Fleet availability 99.0 on both days is flat | PASS | PASS | **PASS** |
| S28 | With no result yesterday, trend compares against the last day that had a value | PASS | PASS | **PASS** |
| S29 | Open customer-side "no"s go 1 to 2, a bad trend, but Slip cannot fix them so no item | PASS | PASS | **PASS** |
| S30 | A file that is not JSON, one with the wrong metric id and one missing a key are all rejected | PASS | PASS | **PASS** |
| S31 | A null result, a zero denominator and a two-row result are no data, never zero | PASS | PASS | **PASS** |
| S32 | A fleet availability figure that does not name its catalog metric is refused | FAIL | PASS | **PASS** |
| S33 | A bad date, a short row and a future-dated row are dropped; the good row still counts | PASS | PASS | **PASS** |
| S34 | A headcount file with the wrong columns is a logged gap, not a guess | PASS | PASS | **PASS** |
| S35 | A CRM result missing one field count still gives the share; that one field shows no data | PASS | PASS | **PASS** |
| S36 | Known answer, 169 open deals with 37, 3, 2, 1 and 150 fields filled | PASS | PASS | **PASS** |
| S37 | Known answer, 65 expansion deals with 9 units, 2 ship dates, 0 forecast categories | FAIL | PASS | **PASS** |
| S38 | Known answer, 2,149 of 3,394 parts and 2 of 797 items | PASS | PASS | **PASS** |
| S39 | Everything at target and current, so the note says nothing needs Jeff | PASS | PASS | **PASS** |
| S40 | A late deployment outranks CRM gaps, a red headline and headcount | PASS | PASS | **PASS** |
| S41 | With no threat to a contracted date, the CRM gap that blinds planning comes first | PASS | PASS | **PASS** |
| S42 | With levels 1 and 2 clear, the red headline comes first | PASS | PASS | **PASS** |
| S43 | With levels 1 to 3 clear, the cross-team dependency comes before headcount | PASS | PASS | **PASS** |
| S44 | Headcount one over baseline is the only thing wrong | PASS | PASS | **PASS** |
| S45 | Two red headlines at the same level are ordered by their place in the dictionary | PASS | PASS | **PASS** |
| S46 | Leaders' off-plan items go to the level of the metric they touch; ties break by id | PASS | PASS | **PASS** |
| S47 | Of two yellow headlines, only the one getting worse is recommended | PASS | PASS | **PASS** |
| S48 | Twelve things fire at once; the caps hold and the overflow is counted, not hidden | PASS | PASS | **PASS** |
| S49 | Expedite spend up, lead-time coverage down, a customer-side "no" and more technicians raise nothing | PASS | PASS | **PASS** |
| S50 | CRM completeness clears the level-2 line but ship dates and payment terms are thin | FAIL | PASS | **PASS** |

**Totals: pass 0, 40 passed and 10 failed; first full pass, 50 and 0; final, 50 and 0.**

## New scenarios, S51 to S62

Written for the review findings. Result columns: first run / **final**.

| Id | Fix | What it checks | First run | Final |
|---|---|---|---|---|
| S51 | F1 | Empty board. Both parameter tiles are "no data" and name the unset parameter; CARR says its grading basis is missing; on-time and close days are not flagged. | PASS | **PASS** |
| S52 | F1 | Rows entered, cash-check threshold unset: no value, "target not set", threshold named in plain words. Ready window set (synthetic): robots computes, no flag. | PASS | **PASS** |
| S53 | F3 | One late deployment with no reason, one late for parts: the parts count is "no data", the reason names SYN-D3 only. On-time is 2 of 4 = 50.0, red. | PASS | **PASS** |
| S54 | F6 | 985 "percent", a 1200/1000 share, -5 CARR, -3 parts, 140% accuracy: all "no data" with reasons. A field count of 12 of 10 blanks that field only. | PASS | **PASS** |
| S55 | F6 | A result stamped the day after the snapshot is rejected; one stamped 23:59 on the day is used (80.0). | PASS | **PASS** |
| S56 | F6 | CARR from an untested query is flagged on the metric and in the FACT. A query patched to tested, the catalog fleet value and a manual value are not. | PASS | **PASS** |
| S57 | F7 | Team B has 4 people and no baseline row: headcount over baseline is "no data", naming Team B. The no-data headcount item is raised, not the measured one. | PASS | **PASS** |
| S58 | F8 | Baseline carried as "about $360K", estimate, with basis. Grading text in plain words. Last-checked block cites section 1 for the baseline. | PASS | **PASS** |
| S59 | F9 | 78- and 68-character off-plan texts holding 1250000 and "1 250 000": cut between words, neither number printed in part; full text stays on the off-plan list. | PASS | **PASS** |
| S60 | F9 | Rules patched so no note can pass. Exit code 3, and a note is written that says it could not be produced, why, and that it is not a quiet day. No item. | PASS | **PASS** |
| S61 | F11 | Off-plan item with a mistyped metric id: listed, marked not linked, warning in the gap list. The three things the engine cannot raise are in the JSON. | PASS | **PASS** |
| S62 | F5 | Three items, context present: item 1 (the CRM item) in full and the labelled last-checked line in the note, word for word; no other section 3 figure in the note. | PASS | **PASS** |

**Totals: 12 run, 12 passed, 0 failed, on the first run and on the final run.**

Invariants I1 and I4 were rewritten and I11 to I14 added. They run on all 62:

| Id | Checked on every run |
|---|---|
| I1 | the note is within the character cap, its estimated height plus the safety margin is within one phone screen, and the note text in the JSON is the note file |
| I3 | (added to it) item 1 is written in full in the note |
| I4 | see "What the number audit enforces" |
| I11 | a metric whose target needs a parameter that is not set says which one, in every state, and is never graded |
| I12 | the "N of T headline components have no data" fact states the true N and T, recounted from the snapshot, and its list has N entries |
| I13 | a value from a query marked untested is flagged on the metric and in any FACT that quotes it; no percent outside 0 to 100; no query value dated after the snapshot |
| I14 | a failed self-check still leaves a note that says so, with a reason and no item |

## Status of each fix

| Fix | Status | What was done | Evidence |
|---|---|---|---|
| F1 target needs an unset parameter | Done | Entry says which parameter, in every state. Tile shows "No data" and "Target not set: ...". All 11 headline components and both company-goal metrics checked: two have a parameter; CARR had the same shape (no plan row) and now says "Cannot be graded yet" | `screens_v2/real_tile_robots_ready.png`, `real_tile_cash_check.png`; S51, S52; I11; browser checks on both tiles; unit tests `TargetParameterTests` |
| F2 blind-headline count | Done | Counts and lists every headline component with no data; names the ones an earlier item covers. Real note: 11 of 11 | S01 and 7 more; I12; unit test; `../app/data/focus/2026-12-30.json` |
| F3 late with no reason | Done | No value; reason names the deployment ids; tile shows it | S53; 3 unit tests |
| F4 old snapshot | Done | Banner and muted chips past 1 day, on the page and on the focus panel; `?today=` override for testing; documented in `site/README.md` | `screens_v2/real_stale_banner.png`, `real_stale_focus_note.png`; browser checks at 0, 1, 2 and 6 days old |
| F5 one phone screen | Done, with a cost | Measured, then enforced by an estimate built on the measurement. Real note: 787 px plain, 700 px in the panel, limit 844. The cost: only item 1 is in full; today's second item is a title line | `notes_height_v2.json`; `screens_v2/note_plain_REAL_2026-12-30.png`, `real_focus_note.png`; I1; S62; 3 unit tests |
| F6 out-of-range and untested | Partly | Done: percent outside 0 to 100, numerator above denominator, negatives, future-dated `ran_at`, "untested query" on the tile and in the FACT. Not done: a fraction sent as a percent (0.99 for 99) cannot be told from a real 0.99% by range | S54, S55, S56; I13; 6 unit tests; `screens_v2/synthetic_tile_untested_query.png` |
| F7 headcount without baseline | Done | No value; reason names the team | S57; unit test |
| F8 baseline, citation, plain words | Done | "about $360K (estimate)" with basis; context file cites section 1; internal codes replaced in reader text | S58; S15; browser checks; unit tests |
| F9 clipping and failed self-check | Done | Text cut between words, numbers never in part; a failed check writes a note that says so and why | S59, S60; `screens_v2/synthetic_failure_note.png`; unit tests `ClipTests`, 2 failure-note tests |
| F10 number audit | Done, one loose spot | Per-item audit in `focus.py` and, written separately, in `validate.py`. Still loose: a "count of rows" accepts any whole number up to the number of rows on the cited metric | unit tests that doctor a note (`NumberAuditTests`, and one in `test_validate.py`); planted defect N17; no scenario of its own |
| F11 metric id check, disclosed gaps | Done | Unknown id: item listed, marked, warning in the data-quality panel. Two gaps added to `rules_without_signal`; no rule added | S61; browser checks; unit tests |

Decisions left for the COO were not touched: O-1, O-4, O-5, O-6, O-8, the level in O-9, new
rules for O-10.

## The focus note and its height

The regenerated real note, `../app/data/focus/2026-12-30.md`, 857 characters:

```
**Focus 2026-12-30.** FACT No metric has a value in this snapshot (27 of 27 have no data). JUDGMENT Every item below is recommended because data is missing, not because a problem was measured.

## Today
**1. List the contracted deployments** (L1-BLIND, P1, NO DATA)
- Why: FACT On-time deployments: no data, the table is empty (manual/deployments.csv). JUDGMENT Until listed, a threatened date cannot be seen.
- Owner: FACT Jeff. JUDGMENT Jeff acts: needs his decision.
- Do: JUDGMENT 30-minute block: enter each contracted deployment and date, or name who keeps the table.
- Change: JUDGMENT Drops when the table is current.

2. Get the expansion-deal CRM check run

## This week
3. Get the headline tables started

## This month
4. Set the open headline targets
5. Record the headcount baseline

Items shown as a title only are in full on the scoreboard.
```

Measured in Chromium at 390 x 844, 16 px type, device scale 1 (`measure_notes.js`):

| Note | Characters | Plain: estimate | Plain: measured px | Panel: estimate | Panel: measured px |
|---|---|---|---|---|---|
| REAL_2026-12-30 | 857 | 786.5 | 787 | 700 | 700 |
| S03 | 948 | 822.5 | 823 | 806 | 786 |
| S04 | 948 | 822.5 | 823 | 806 | 786 |
| S42 | 875 | 822.5 | 823 | 768 | 748 |
| S56 | 903 | 822.5 | 823 | 768 | 768 |

The first row is the real note; the others are the four tallest of the 62 scenario notes.
Limit: 844. "Plain" is the `.md` file with the browser's default styles for headings,
paragraphs and lists, 16 px sans-serif, 8 px page margin; height is the whole document.
"Panel" is the scoreboard's focus panel, from the top of the "Today's focus" heading to the
bottom of the note card. All 63 notes are within 844 both ways. The engine's estimate was
never below the measured height; it was above it by at most 20 px (one line).

By the same plain measure the v1 note was 1,208 px. (The verifier measured 1,118 px with a
different renderer; the two are not directly comparable.)

What it cost to fit: the title is a bold line, not a heading; only item 1 has Why, Owner, Do
and Change in the note; other items are a numbered title line; the labelled last-checked line
is in the note only when there is room beside the item it supports. Every item is complete
in the JSON and on the scoreboard.

Its stated counts agree with the snapshot: 27 of 27 metrics have no data. "10 of 11" appears
nowhere in the note or the JSON; the JSON says 11 of 11.

## What the number audit enforces (replaces the v1 claim)

v1 said: "the note contains no number that is not in the snapshot, the rules file or a count
of snapshot rows". That let any number from anywhere in the snapshot pass in any sentence,
and any whole number up to 27.

What is enforced now:
- A number in an item's FACT sentence must be in the snapshot entry of a metric that item
  cites, in the off-plan or open-target rows tied to it, be a whole number from 0 to the
  number of rows in a list on such an entry, or be one of the snapshot's header counts
  (metrics, metrics without a value, headline components, headline components with no data,
  open targets, status counts).
- A number in a JUDGMENT sentence or a title must be in the rules file.
- The labelled last-checked line may hold only numbers from the context file.
- No other line of the note may hold a number.
- The same holds for every sentence stored in the JSON, which is what the scoreboard shows.

What is not enforced: that a number is the right field of the right metric (a FACT could
quote the metric's target where it means its value and pass), and an exact recount of rows.

## Planted defects

Each fix was undone, one at a time, in a scratch copy of the app, and all 62 scenarios were
run against the copy. The real app was only read. Raw: `mutation_check_v2_results.json`.

| Id | Fix | Planted defect | File | S01-S50 failing | S51+ failing | Which |
|---|---|---|---|---|---|---|
| N1 | F3 | a late deployment with no reason is counted as 'not parts' again | `snapshot.py` | 0 | 1 | S53 |
| N2 | F7 | a team with no baseline row counts fully as over baseline again | `snapshot.py` | 0 | 1 | S57 |
| N3 | F6 | a share with numerator above denominator is shown | `snapshot.py` | 0 | 1 | S54 |
| N4 | F6 | a percent over 100 is shown (both guards removed) | `snapshot.py` | 0 | 1 | S54 |
| N5 | F6 | a query result dated after the snapshot is used | `snapshot.py` | 0 | 1 | S55 |
| N6 | F6 | values from untested queries are not flagged | `snapshot.py` | 24 | 10 | S05, S06, S18, S19 ... |
| N7 | F6 | the focus FACT does not say 'untested query' | `focus.py` | 8 | 2 | S06, S19, S20, S36 ... |
| N8 | F2 | the blind-headline count leaves out components already covered (the v1 defect) | `focus.py` | 33 | 3 | S01, S05, S06, S07 ... |
| N9 | F9 | free text is cut at a fixed character again (the v1 clip) | `focus.py` | 0 | 1 | S59 |
| N10 | F9 | a failed self-check writes nothing again | `focus.py` | 0 | 1 | S60 |
| N11 | F1 | the unset parameter is not named on the entry | `snapshot.py` | 38 | 5 | S01, S02, S03, S04 ... |
| N12 | F11 | an unknown off-plan metric id is not flagged | `snapshot.py` | 0 | 1 | S61 |
| N13 | F5 | the note is not limited to one screen (character cap only) | `focus.py` | 46 | 6 | S01, S02, S03, S04 ... |
| N14 | F5 | item 1 is written as a title line, not in full | `focus.py` | 41 | 6 | S01, S02, S03, S04 ... |
| N15 | F8 | the grading text shows the internal threshold code again | `snapshot.py` | 0 | 1 | S58 |
| N16 | F11 | the two signal gaps are not disclosed | `focus_rules.yaml` | 0 | 1 | S61 |
| N17 | F10 | the engine quotes another metric's number in an item's FACT | `focus.py` | 12 | 3 | S03, S04, S06, S08 ... |

All 17 were caught. Ten of them were caught by exactly one scenario, so those fixes are one
edit away from being unguarded. On the first attempt two plants were not real defects (a
second guard, or a later line, undid them) and one did not apply after a code change; the
three were corrected and re-run. Those first-attempt rows are not in the results file.

## Browser checks

`./run_ui_check_v2.sh` serves the real root and one synthetic root (S48) on 127.0.0.1 and runs
`measure_notes.js` and `ui_check_v2.js`. 43 checks, 43 passed (`screens_v2/ui_check_v2_results.json`).
No console errors, no failed requests, no request to any host but 127.0.0.1, no sideways
scroll in any state checked.

| Screenshot in `screens_v2/` | Shows |
|---|---|
| `real_top.png` | Real board, top of page, viewed on the snapshot date |
| `real_tile_robots_ready.png` | "No data" and "Target not set: the ready window ..." |
| `real_tile_cash_check.png` | "No data" and "Target not set: the dollar threshold ..." |
| `real_stale_banner.png` | The same page viewed 6 days later: banner and muted chips |
| `real_stale_focus_note.png` | The focus panel 6 days later |
| `real_focus_note.png`, `note_panel_REAL_2026-12-30.png` | The real note in the focus panel |
| `note_plain_REAL_2026-12-30.png` | The real note as plain markdown |
| `synthetic_mixed_top.png`, `synthetic_mixed_focus_note.png`, `note_*_S48.png` | SYNTHETIC S48 state |
| `synthetic_tile_untested_query.png` | SYNTHETIC: a CARR value marked "Untested query" |
| `synthetic_failure_note.png` | SYNTHETIC S60: the panel when the self-check failed |

Phone size and light mode only. Desktop, dark mode and the other v1 states were not re-run,
so the v1 screenshots in `screens/` were not overwritten and do not show the new elements.

## What this proves, and what it does not

**It shows:**
- Given the inputs in each scenario, the code produces the values, statuses, gaps and focus
  items written in that scenario, and the fourteen invariants hold on all 62.
- The specific wrong or unsourced numbers the reviews found are no longer produced: the
  wrong headline count, a green or a count from an unexplained late deployment, a headcount
  figure from a missing baseline, out-of-range and future-dated query results, a number cut
  in half, a bare target that needs an unset parameter.
- In Chromium on this machine, every scenario note and the real note fit 844 px at 390 px
  wide and 16 px type, both ways measured.

**It does not show:**
- That any real Slip number is right. No real business number was checked in this round or
  the last. Every scenario input is synthetic. The real snapshot holds no value at all. The
  figures from the source prompt (section 3, and the $360K baseline from section 1) were not
  re-verified against any system.
- Independence. The scenarios encode the engine's own design (critic O-12). One builder wrote
  the engine, the scenarios, the expected answers and the invariants, and in this round also
  decided which old expectations were wrong. A pass means the code does what its author
  intended. It does not mean the intent is right. The v1 report's "49 of 50" history and this
  report's "all 12 passed first time" should both be read in that light.
- That the focus rules are the right rules, or that the open decisions (O-1, O-4, O-5, O-6,
  O-8, O-9, O-10) are settled. They were left as built.
- That any SQL query works. All ten are untested, with placeholder columns.
- That the note fits on Jeff's phone. The measurement is one browser and one font. A
  different markdown viewer will give a different height.
- That the page is right beyond what the 43 checks look at, or at desktop size or in dark mode.

## Not done, and why

- **Telling 0.99 from 99** (part of O-2). A range check cannot do it; it needs a plausible
  range per metric, which nobody has set. See `../decisions_v3.md`, item 18.
- **`manual/README.md`** was not updated to say a blank late reason on a late deployment now
  blocks the parts count. The handoff says `manual/` stays byte-identical. The sentence is in
  `../app/README.md`.
- **One file in `data/` changed beyond the regenerated ones:**
  `data/context/last_known_2026-12-28.json`. F8 asked for it to cite section 1; completion
  criterion 6 says only the regenerated files change. The edit is one added `source` line on
  one fact; no number changed. Flagged for the orchestrator.
- **The v1 browser matrix** (desktop, dark mode) was not re-run.

## Reproduce

```
cd workspace/ops-scoreboard/02-build/app
python3 -m unittest discover -s tests          # 124 tests
python3 validate.py                            # 62 scenarios; exit 0
python3 snapshot.py --date 2026-12-30 && python3 focus.py --date 2026-12-30   # byte-identical re-run
cd ../validation
./run_ui_check_v2.sh                           # needs node + the preinstalled Playwright
python3 mutation_check_v2.py                   # about 6 minutes
```
