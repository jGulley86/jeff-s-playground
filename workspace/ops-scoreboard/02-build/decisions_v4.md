# Builder decisions v4: four fixes after the second verification
Date: 2026-12-30. Scope: `02-build/app/` and `02-build/validation/`. Adds to `decisions_v1.md`,
`decisions_v2.md` and `decisions_v3.md`, which are unchanged. Nothing here is agreed. Items
marked **Jeff** need his call. Where this file and v3 differ, this file describes what the code
now does.

Input: `04-verify/04-verify_build_v2.md` (failures 1 and 2, two minor defects). Fix numbers G1
to G4 are the handoff's.

Not touched: ranking, thresholds, staleness rules, trend logic, rule levels, `metrics.yaml`,
`focus_rules.yaml`, the three site code files, real `manual/`, the real snapshot.

## G1. Impossible manual entries

1. **A negative number in any number column of a manual table is rejected.** There are seven
   such columns and none can be below zero: `paid_amount_usd`, `close_business_days`,
   `amount_usd` (commitments), `amount_usd` (expedite), `headcount`, `value` (inventory days
   on hand and inventory accuracy) and `plan_total_carr_usd`. A unit test fails if a number
   column is ever added without a rule.
2. **The metric that reads the entry gets no value.** The reason names the file, the row and
   the column, for example "manual value rejected: manual/month_end_close.csv row 2, column
   close_business_days is -4, and a number of days cannot be negative. Correct the entry; no
   value is shown until then". Row 1 is the header, so the first entry is row 2.
3. **The entry is not dropped and the rest summed.** One negative expedite entry among good
   ones gives "no data" for expedite spend, not the sum of the others and not the sum with
   it. Either would be a number nobody entered.
4. **Only rows the computation actually uses can block it.** The tables are "latest `as_of`
   wins". If a bad entry is entered again later with a possible value, the later row is used
   and the metric has a value. A bad paid amount blocks delivered-and-paid revenue only;
   on-time deployments does not read that column and is unaffected. The stricter alternative
   (any bad cell anywhere in the file blocks every metric on that file) was not used: it
   would keep a metric blank after the owner had corrected the entry the documented way.
5. **Manual percent above 100** (inventory accuracy) was already rejected. The reason now
   names the file, row and column as well, and still contains the words the v2 scenario
   checks.
6. **Headcount over baseline may still be negative** (8 people against a baseline of 10 is
   -2, and green). It is a difference this code computes. The headcount rows may not be
   negative. A backstop rejects a negative result from any other manual metric.
7. **CARR plan at or below zero** was already unusable ("not graded"). The reason now names
   the file, row and column.
8. `gap_code` is still `not_computable`, as for the other manual rejections. No new code was
   added, so no focus rule changes which states it fires on.
9. **Not done, as before:** a value that is possible but wrong (4 close days typed for 14)
   cannot be caught by range. That needs a plausible range per metric (v3, item 18). **Jeff.**
10. `manual/README.md` was not edited (the folder stays byte-identical). The rule is in
    `app/README.md`. **Follow-up:** copy the sentence into `manual/README.md` when that
    folder may be touched, together with the one left over from v3 (item 6 there).

## G2. The focus note

11. **Every item under Today is always in full:** its own Why, Owner, Do and Change line,
    each starting with FACT or JUDGMENT. A required field is never dropped from a Today item
    to make the note fit. Item 1 is also always in full when Today is empty (as in v3).
12. **The note's layout changed to make two full items fit. This is the main decision in
    this round.** In v3 a full item was a title paragraph and four bullets. With two of
    those the real note was estimated at 1,083 px, and at 1,043 px after shortening the
    wording as in item 13 (the engine's estimates; not measured in a browser).
    I did not find a rewording that kept the four fields and the tags and fit 844 with
    bullets. A full item is now consecutive lines with no blank line between them and a bold
    label on each:

        **1. Title** (L1-BLIND, P1)
        **Why:** FACT ... JUDGMENT ...
        **Owner:** FACT ... JUDGMENT ...
        **Do:** JUDGMENT ...
        **Change:** JUDGMENT ...

    A markdown viewer joins those lines into one paragraph, with the labels in bold. That
    removes the bullet indent and the half-empty last line of each bullet, which is what
    saves the space. A viewer that keeps line breaks (plain text, most chat apps) shows one
    field per line. Nothing is removed either way. The handoff said to fit "by tightening
    sentences"; this tightens the layout as well. **Jeff:** if a run-in paragraph is harder
    to read than bullets, the alternative is bullets and a note about one screen and a
    quarter long.
13. **Sentences tightened, in the note only.** The JSON keeps the full wording, which is
    what the scoreboard shows:
    - first line when every metric is blind: "27 of 27 metrics have no data." (was "No
      metric has a value in this snapshot (27 of 27 have no data).");
    - "Every item below is about missing data, not a measured problem." (was "... is
      recommended because data is missing, not because a problem was measured.");
    - "Jeff acts: his decision." (was "Jeff acts: needs his decision.");
    - the title of a full item no longer repeats "NO DATA" when the first line already says
      every item is about missing data. v3 already did this for title-only lines.
    The first line used when some items are measured ("Items marked NO DATA are ...") was
    left as it was: shortening it did not bring any note within one screen.
14. **This week and This month, in order of preference:** a title line each; then a Do line
    under each, in reading order, while it fits; then the labelled last-checked line; then
    the rest of an item's detail while it fits. Whenever one of them is not in full the note
    ends: "Full detail for This week and This month is on the scoreboard and in the JSON."
15. **Kept from v3, beyond what the handoff asked:** a later item can still be shown in full
    when there is room (for example a day with nothing under Today). The handoff says "title
    plus one Do line when space allows". Cutting detail that fits would have removed text
    the v2 notes already showed and changed four more S01 to S50 expectations for no gain.
    Every Do line is added before any later item gets more than that.
16. **When the title lines do not all fit, the tail is counted** ("(+two more here: see the
    scoreboard.)"), as in v3, as few as it takes to fit. This is how the handoff's "must
    still fit 844" is met on days with two Today items and several later ones. **It has a
    cost Jeff should know:** in 22 of the 66 scenario notes at least one This week or This
    month item is a count, not a title, and in 7 of those every later item is. A counted
    item can be a measured problem (in S06 a yellow expansion share is behind "+two more
    here") while Today holds two missing-data items. The alternative is to list every title
    and let those notes run over one screen. I ran it that way once
    (`validation/v3_first_full_pass_results.json`): 29 notes said they were over, the 7 of
    item 17 and 22 more, the 22 estimated at 850 to 918 px against 844. Those are the
    engine's estimates, which ran up to 40 px above the browser's measurement; the 22 were
    not measured in a browser. **Jeff:** say which you prefer. The switch is one loop in
    `render_markdown`.
17. **When two full Today items cannot fit even with every later item counted,** both stay
    in full, every later item is listed by title (counting would hide content and still not
    fit), nothing optional is added, and the JSON says `fits_one_screen: false` with the
    estimated heights. Seven scenario notes are in this state. They are listed with measured
    heights in `validation/validation_report_v3.md`. The real note is not one of them.
18. **The real note fits with 13 px to spare** (831 of 844, measured). That is one line of
    text. A wider font, or one more word in either Today item, would put it over; it would
    then say so rather than drop a field. **Jeff:** the measure that matters is the viewer
    you read it in (v3, item 10).
19. **The character cap (1,600) was left alone.** The longest scenario note is 1,394. With
    two full Today items there is less headroom than before. If a note ever exceeds the cap
    after every later item is counted, the engine writes the failure note (exit 3), as
    before.
20. **`validate.py` invariants changed because the required behaviour changed** (listed in
    the report): I1 accepts a note over one screen only when it has two Today items, both in
    full, every later item is a title line, the last-checked line is absent, the JSON says
    it does not fit and the estimate really is over. I3 now requires the four tagged lines
    under every Today item, not only item 1. I15 (no negative value shown) and I16 (form of
    later items, and the closing line) are new. I1 also checks the panel estimate now.
21. `focus_rules.yaml` was not edited. Its comment "Item 1 is always written in full; lower
    items are shortened to fit" is now incomplete. `README.md` has the current rule.
    **Follow-up:** correct the comment when that file is next opened.

## G3. serve.py
22. The redirect from `/` or `/site` to `/site/` keeps the query string, so
    `/?today=2027-01-05` lands on `/site/?today=2027-01-05`. Without a query nothing changes.

## G4. README
23. `app/README.md` now says 66 scenarios in the three places it gave a count, and a unit
    test compares those sentences with the number of scenario files, so it cannot drift
    again. "Fourteen invariants" became "sixteen". `docs/WIRING.md` and `site/README.md` each
    had one sentence describing the old note and were corrected.

## Tests and scenarios
24. Four scenarios added: S63 (G1, the verifier's four entries), S64 (G2, the empty board,
    both Today items in full, fits), S65 (G2, two full Today items that cannot fit: said, not
    hidden), S66 (G2, later items with a Do line). 62 became 66.
25. One scenario in S01 to S50 had expectations changed: S01, three lines, all because of
    item 13. Old and new values are in the report. No input changed in any scenario.
26. Unit tests: 124 became 144 (8 for G1, 2 for the note layout, 7 for the harness, 3 for
    `serve.py`). Six existing tests in `test_focus.py` were edited because they asserted the
    old note format or "item 1 only", and three in `test_validate.py` (two for the label
    format, one for the scenario count). The edits in `test_focus.py` are commented "v3". One of them,
    the character-cap test, now lifts the height limit and uses a cap of 1,300 (was 820),
    because the shortest note with two full Today items is longer than 820.
27. Three new expectation keys in `validate.py`, used by S01 and S63 to S66:
    `headline_contains` (the first line as stored in the JSON), `fits_one_screen`, and
    `md_item_fields` (which labelled lines an item has in the note).
28. `validation/mutation_check_v3.py` plants eight defects for G1 and G2 in a scratch copy.
    `mutation_check_v2.py` was not re-run: three of its plants target note-layout lines that
    this round rewrote.

## Not done
- No change to any decision left for the COO in v3 (O-1, O-4, O-5, O-6, O-8, O-9, O-10).
- Plausible-range checks (item 9).
- `manual/README.md` (item 10) and the `focus_rules.yaml` comment (item 21).
- The v1 browser matrix (desktop, dark mode) was not re-run. The v2 phone-size checks were
  re-run and pass.
- No schedule enabled, no credential, no network call, no commit.
