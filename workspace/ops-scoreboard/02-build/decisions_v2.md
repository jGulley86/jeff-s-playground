# Builder decisions v2: not_graded, scoreboard UI, focus engine, scheduler, validation
Date: 2026-12-30. Scope: `02-build/app/` and `02-build/validation/`. Adds to `decisions_v1.md`,
which is unchanged. Nothing here is agreed; items marked **Jeff** need his call.

## A. Status and snapshot
1. **`not_graded` added** as a sixth status: value present, target set, no agreed grading basis.
   Today only CARR total with no plan row. `target_not_set` now means only that the target, or
   a parameter it needs, is not set. Rank, worst first: red, yellow, no_data, target_not_set,
   not_graded, green. Dictionary version 1.0.0 to 1.1.0.
2. **`gap_code` added** to every metric (and `code` in `data_quality.no_data_metrics`): a
   machine-readable reason for no value. Not asked for; added so the focus engine can tell
   "table empty" from "nothing due yet" without parsing prose. Keys were added, none renamed.
3. Two existing tests were edited for `not_graded`; none was removed.

## B. Scoreboard UI
4. **Two files fetched, not three.** The "last checked" block reaches the page through
   `data/focus/latest.json` (`last_checked`), which `focus.py` copies from
   `data/context/last_known_2026-12-28.json`. The snapshot stays free of those figures. Cost:
   the block is missing if `focus.py` has not run.
5. **Team status chip says "Worst: ..."** for the tile, using the snapshot's `worst_status`.
   With all eleven components at no data it reads "Worst: No data".
6. **"Freshness by source" marks a source "Has a stale input"** when any metric from it is
   stale, as the v1 snapshot computes it. One stale query marks the whole source.
7. **Progress bars** on the company strip show value against the year-end target for CARR and
   0 to 100% with a target line for expansion share. Display only.
8. **SlipOS Custom App draft not created.** The builder tool was not callable in this session
   and creating an app is Jeff's decision. `site/README.md` lists the port steps. **Jeff:**
   hosting (Custom App draft or static site).
9. **`serve.py` sends a strict Content-Security-Policy**, so the browser check also shows
   the page needs no inline script or style and nothing external.

## C. Focus engine
10. **Rules live in `focus_rules.yaml`**, 25 rules, checked top to bottom. Order is priority.
    Every rule, trigger line and wording is a proposal. **Jeff** to review.
11. **Missing data gets its own rules** (`basis: absence_of_data`) at levels 1, 2, 3 and 5,
    always after the measured rules of the same level. The handoff allowed a level-2 gap item;
    I extended it to level 1 (empty deployments table), level 3 (headlines with no data, as
    one item) and level 5 (no headcount baseline), because a blind level-1 metric is at least
    as serious as a blind level-2 one. Consequence: a blind level-1 metric outranks a
    measured red headline at level 3. **Jeff:** keep or restrict to level 2.
12. **"Set the open headline targets" is a level-3, this-month item** (rule L3-TARGETS). It is
    not one of the five named levels; it is there because a headline with no target cannot
    go red. It will repeat daily until the six open targets and parameters are set.
13. **Company-goal metrics are level 2.** CARR behind plan or expansion share under target
    raises an item whose action is to ask Sales what Ops can remove from its path, with Jeff
    acting because it is the constraint. Reading "blocks Sales" this broadly is a judgment.
14. **Focus-only trigger lines** (`proposed_lines`): CRM completeness 50%, ship-date coverage
    80%, payment-terms coverage 80%, inventory accuracy 95%. These metrics have no target, so
    the engine needs a line to fire on. They are labelled JUDGMENT in every item and never
    grade a tile. **Jeff** to set or remove.
15. **Open site "no"s raise a level-1 item** whenever one is open for a reason other than
    customer-side. No day threshold.
16. **Jeff acts personally** only where the rule says crosses teams, his decision or the
    constraint. Two automatic cases: no owner named (naming one is his decision; Supply Chain
    today) and owner is Jeff. Everything else is a check-in message to the owner and never
    appears under Today.
17. **Level-4 coverage is partial.** Expansion timing, deal terms, carrier modification (via an
    off-plan item, or a red gate at level 3 naming Dennis) and inventory accuracy have rules.
    The Solutions Engineering to Service Delivery handoff has no metric or table, so no rule
    can fire; it is listed under `rules_without_signal`.
18. **P1 Drum / P2 Buffer / P3 Release mapping is a guess**: levels 1-2, 3-4, 5 plus open
    decisions. The Jots page was not read. **Jeff** to confirm.
19. **Note length.** Hard cap 1,600 characters, enforced and tested. A full item needs about
    300 characters, so eight items cannot all fit. Items are written in full in rank order
    while they fit; the rest keep a title line and point to the scoreboard, where every item
    is in full. I read "target <= 180 words per section set" as per section. On the real
    note the sections are 141 / 14 / 49 words and the whole note is 246. If the target was
    for the whole note, it is missed; meeting it would mean Today's two items could not both
    be shown in full.
20. **Overflow keeps rank order**, so on a very bad day a level-2 item can land under "This
    month" behind level-1 check-ins (scenario S48). The section then means "next in line",
    not a time frame.
21. **The labelled last-checked line** appears in the note only when an item shown in full is
    about the same thing (the expansion CRM items), and only if it fits.
22. **Self-check before writing.** Every number in the note must be in the snapshot, the rules
    file, or a count the engine made of snapshot rows. Otherwise nothing is written (exit 3).

## D. Scheduler
23. Two options written, neither enabled; no file under `.github/`. Recommendation: the
    scheduled Claude task (no new credential, no new code, can read the governed fleet
    metric). The GitHub Action option references a query runner that is **not written**.
    **Jeff:** choose, and note the real blocker for both is the unverified SQL columns.
24. The cron time in the disabled workflow is an example. The brief's time zone was not known.

## E. Validation
25. "50 iterations" was built as 50 distinct synthetic scenarios (brief v2's assumption).
26. Focus scenarios use a shared synthetic "healthy" base with invented targets, in
    `tests/scenario_bases/`. Those targets are never written to the real `metrics.yaml`.
27. Section 3 figures are used as scenario inputs for the known-answer arithmetic checks
    (S36 to S38), marked synthetic. Where section 3 gave no figure (for example "complete"),
    the scenario says its value is an assumption.
28. A mutation check (eight planted defects, in scratch copies) was added beyond the brief, to
    show the harness can fail.

## Not done
- No SlipOS Custom App draft, no catalog drafts, no schedule enabled, no brief or Jots edit.
- No live data: every real metric is still "no data", and no section 3 figure was re-verified.
- `scheduler/run_queries.py` for the GitHub Action option.
- The page was not tried on a real phone, with a screen reader, or inside SlipOS.
- `MORNING_REPORT.md` (orchestrator's task).
