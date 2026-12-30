# Builder decisions v3: fixes after the critic and verifier reviews
Date: 2026-12-30. Scope: `02-build/app/` and `02-build/validation/`. Adds to `decisions_v1.md`
and `decisions_v2.md`, which are unchanged. Nothing here is agreed. Items marked **Jeff** need
his call. Where this file and v2 differ, this file describes what the code now does.

Inputs: `03-review/03-review_build_v1.md` (B-1 to B-4, O-1 to O-14) and
`04-verify/04-verify_build_v1.md`. Fix numbers F1 to F11 are the handoff's.

## Left exactly as built (decisions for the COO, not touched)
O-1 staleness heartbeat; O-4 CRM freshness source; O-5 CARR plan-to-date basis; O-6 trend
tolerance; O-8 a blind level-1 metric outranking measured items; O-9 the level given to
unlinked off-plan items; O-10 new rules for the two signal gaps. Only the parts the handoff
asked for were done on O-9 (validate the metric id) and O-10 (disclose the gaps).

## F1. A target that needs an unset parameter
1. **Status does not change.** On the empty board the two tiles stay `no_data`. What is new is
   that the entry also carries `target_parameters_not_set` and `target_not_set_reason`, and
   the tile shows "Target not set: ..." in place of "Target 100.0%". The stated part (100%) is
   still shown, inside that sentence, as unusable until the parameter is set.
2. **All 11 headline components and both company-goal metrics were checked.** Only two have a
   parameter: robots ready early (the ready window) and commitments cash-checked (the dollar
   threshold). One more has the same shape in a different form: **CARR signed** shows a set
   target of $37.4M but is graded against a monthly plan that does not exist yet. I added
   `grading_basis_missing` so its tile says "Cannot be graded yet" in every state. This goes
   beyond the two tiles the verifier named. It does not change how CARR is graded (O-5).
   The other ten either have a complete stated target or already say "Target not set".
3. Parameters got a plain-language `label` in `metrics.yaml`. The reader sees the label, never
   `ready_lead_days`. The internal name is kept in `gap_parameter` and `target_parameters_not_set[].name`.

## F2. The blind-headline count
4. The FACT now counts and lists **every** headline component with no data, and adds a
   sentence naming any that an earlier item already covers. The item is still only raised
   when at least one of them has no item of its own. The alternative ("N other") was not used
   because a reader comparing the note with the board would still see a different number.

## F3. Late deployment with no reason
5. **Any** late deployment with a blank `late_reason` blocks the Supply Chain count, even when
   other late deployments are known to be parts. The alternative, "at least N", would be true
   but is a different metric from the one defined. **Jeff:** say if "at least N, M unexplained"
   would be more useful than "no data".
6. `manual/README.md` was not edited (the handoff says `manual/` stays byte-identical). It
   still says the reason may be blank "if not late", which remains correct. The new effect of
   a blank on a late row is documented in `app/README.md` instead. **Follow-up:** move that
   sentence into `manual/README.md` when the folder may be touched.

## F4. Old snapshot
7. Limit is 1 day (`CONFIG.staleAfterDays`), by the viewer's own calendar date. Past it: a red
   banner first on the page, every status chip greyed and struck through, tile colours and
   bars greyed, and the same banner on the focus panel. A snapshot dated after the viewer's
   date shows no banner. Near midnight the day count can be off by one (calendar dates, no
   time zone handling).
8. `?today=YYYY-MM-DD` overrides the viewer's date, for testing. The banner then says the date
   came from the address, so a screenshot cannot be mistaken for a real one.

## F5. One phone screen
9. **Measured, then enforced.** `validation/measure_font.js` measured character widths and
   line heights in Chromium at 16 px. `focus.py` uses them to estimate the note's height two
   ways: as plain markdown and inside the scoreboard's focus panel. Both estimates plus an
   8 px safety margin must be within 844 px. The 1,600-character cap stays as a backstop only.
10. **"Plain markdown" is defined** as: the browser's default styles for paragraphs, headings
    and lists, 16 px sans-serif, default 8 px page margin, 390 px wide. Other viewers (chat
    apps, Confluence, a phone's notes app) will differ. **Jeff:** if the note is read somewhere
    specific, that is the rendering to measure.
11. **The note's format changed to fit.** These are format decisions, not content decisions:
    - The title is a bold first line ("**Focus 2026-12-30.**"), not a "# " heading. A heading
      that size costs about a tenth of the screen.
    - Item 1 is always in full: Why, Owner, Do, Change.
    - Other items are, in this order of preference: a title line for each (number and title
      only); then full text or the "Do" line for Today's second item if it fits; then the
      labelled last-checked line; then more detail on later items.
    - A title line drops the rule id and tier (they are in the JSON and on the scoreboard). It
      keeps "(NO DATA)" unless the first line already says every item is a no-data item.
    - When even title lines do not all fit, the rest of a section is counted: "(+two more
      here: see the scoreboard.)".
12. **Consequence for today's real note:** only item 1 is in full. Today's second item (the
    CRM check) is a title line, and the labelled last-checked line is not in the note. Both
    are complete in the JSON and on the scoreboard. v1 showed both Today items in full and
    was 1,208 px tall by the same measure.
13. **If item 1 alone does not fit,** the note is still written with item 1 in full and the
    JSON says `fits_one_screen: false`. Required content is not cut to pass. No scenario hits
    this; a unit test forces it with a 300 px limit.
14. **The scoreboard's focus panel now opens with the short note,** as written to the `.md`
    file, at 16 px. This is an addition to the page: the handoff asked for the note to be
    measured "in the site's focus panel", and the panel did not show the note before. The
    full item cards are still there, under it. The JSON carries the note text (`markdown.text`).
15. The estimate is for one machine's font (Chromium maps system-ui to Inter here, which is
    wide). A phone's own font is usually narrower, so the real note should be a little
    shorter. That was not checked on a phone.
16. The per-section 180-word target from v2 is still applied when adding detail. It no longer
    decides anything in practice: the screen runs out first.

## F6. Out-of-range values and untested queries
17. Rejected as "no data" with the reason: a percent outside 0 to 100 (query or manual); a
    share whose numerator is above its denominator; a negative query result; a query result
    whose `ran_at` date is after the snapshot date. A field count outside 0 to the total blanks
    that one field only.
18. **Not done: telling 0.99 from 99.** A fraction sent where a percent is expected is a valid
    percent (0.99%) and cannot be rejected by range. It would show as a very low value, not be
    hidden. Catching it needs a per-metric plausible range, which is a target-like number
    nobody has set. **Jeff:** say if plausible ranges should be added to the dictionary.
19. Negative values are rejected for query results only. Headcount over baseline is manual and
    can rightly be negative.
20. `ran_at` is compared with the snapshot date as calendar dates, as written. A runner in a
    time zone ahead of the snapshot's calendar would be rejected. The runner must stamp
    `ran_at` in the same calendar as `--date`.
21. **"Untested query"** is shown when the value comes from one of our SQL files marked
    `tested: false` or `query_verified: false`. Fleet availability comes from the Slip-OS
    catalog, not from our SQL, so it is not marked (its details still say "not yet tested
    against the warehouse"). Today every SQL file is untested, so every query value would be marked.

## F7. Headcount
22. A team with a current row and no baseline row gives no value, naming the team. The focus
    engine then raises the existing no-data headcount item (L5-BLIND), not the measured one.

## F8. Baseline, citations, plain words
23. The dictionary's baseline gained `display: "about $360K"`. The number 360000 stays for
    programs. The page shows "about $360K (estimate), last year. Not a target. Basis: ...".
24. **One more file in `data/` changed than the handoff's criterion 6 allows:**
    `data/context/last_known_2026-12-28.json`. F8 requires that file to cite section 1 for the
    expedite baseline; criterion 6 says `data/` changes only in the regenerated files. I
    followed the specific instruction. The change is one added `source` line on one fact. No
    number in the file changed.
25. Internal codes removed from reader text: the grading sentence now says "bands proposed,
    not agreed" or "band taken from the stated target, not yet signed off"; the reason on a
    parameter-blocked metric uses the parameter's label; team ids lose their underscores in
    the focus FACT. Codes remain in fields meant for programs (`threshold_status`, `gap_code`).
26. Dictionary version 1.1.0 to 1.2.0 (fields added, none renamed or removed).

## F9. Free text and failed self-checks
27. Free text is cut between words at about 60 characters. A number written in spaced groups
    ("1 250 000") is kept whole or dropped whole. The full text is on the off-plan list.
28. A failed self-check now writes all three focus files. They say the note could not be
    produced, why (in words, without repeating the number that failed), and that it is a tool
    fault and not a quiet day. Exit code is still 3. The detail, including the failing token,
    is in the JSON under `failure.problems_detail` and on stderr. `scheduler/run_daily.sh`
    stops at exit 3 as before; the failure note is on disk by then.

## F10. The number audit
29. What is enforced now, in `focus.py` and again, written separately, in `validate.py` (I4):
    - a number in an item's FACT must be in the snapshot entry of a metric that item cites, in
      the off-plan or open-target rows tied to it, be a count of rows in a list on such an
      entry, or be a snapshot header count (metrics, metrics without a value, headline
      components, headline components with no data, open targets, status counts);
    - a number in a JUDGMENT sentence or a title must be in the rules file;
    - no other line of the note may hold a number, except the labelled last-checked line,
      which may only hold numbers from the context file.
30. **Still loose in one place:** "a count of rows" accepts any whole number from 0 to the
    number of rows in a list on the cited metric. That is far narrower than v1 (any whole
    number up to 27, on any item) but it is not an exact recount.
31. The engine's own list of counts (`derived_counts`) is still written to the JSON but is no
    longer something the audit trusts.

## F11. Off-plan metric ids and disclosed gaps
32. An off-plan item naming an id that is not in the dictionary is still listed, marked not
    linked, with a warning in the data-quality panel. It is routed as an unlinked item, at the
    level O-9 leaves as built.
33. `rules_without_signal` gained two entries: no early warning before a contracted date is
    missed, and no rule for CARR or expansion share with no data. No rule was added. The page
    heading for that list changed to "What the engine cannot raise yet".

## Tests and scenarios
34. One fixture changed: `tests/fixtures/manual/deployments.csv`, SYN-D3 now has
    `late_reason: production`. It was blank, which under F3 would have blanked the parts count
    for every test that uses the shared fixture. The blank case has its own tests.
35. Existing unit tests rewritten because the behaviour they asserted was the defect or was
    changed by a fix: the unexplained-late warning test (F3); "self-check failure writes
    nothing" (F9, now asserts a failure note); the labelled-line tests (F5); the 700-character
    cap test (F5, cap raised to 820 because item 1 is always in full); "exactly fifty
    scenarios" (now S01 to S50 plus S51 onward); the audit tests (F10, new signature); the
    parameter-name assertion (F8). 91 tests became 124.
36. Twelve scenarios added, S51 to S62. Thirteen expectations in S01 to S50 changed; each is
    listed with old value, new value and reason in `validation/validation_report_v2.md`.
37. F4 (the stale banner) and the F1 tile text live in the page, which `validate.py` does not
    open. They are checked by `validation/ui_check_v2.js` in a browser, not by a scenario.
38. F10 has no scenario of its own: a scenario cannot make the engine quote the wrong metric.
    It is covered by unit tests that doctor a note, and by one planted defect in the mutation check.

## Not done
- No change to any O-item listed at the top.
- 0.99-versus-99 detection (item 18).
- `manual/README.md` (item 6).
- The v1 browser check (`run_ui_check.sh`: desktop, dark mode, three more synthetic states)
  was not re-run, so the v1 screenshots were not overwritten. The new page elements were
  checked at phone size in light mode only.
- `__pycache__` folders (verifier note) were left in place; nothing was committed.
- No schedule enabled, no credential, no network call, no commit.
