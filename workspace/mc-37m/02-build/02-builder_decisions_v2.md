# Decisions Log — Monte Carlo Simulator v2 (delta from v1)

Deliverable: `02-build/02-builder_simulator_v2.html`. v1 files untouched. This log records only what changed in v2 and why; everything in `02-builder_decisions_v1.md` still holds except where corrected below.

**Reference-run regression:** the verifier-approved neutral run (default config, focus 25/25/25/25, levers 1.0, no events/strategies, 50k trials, seed 1234) still produces **P(≥37.4) = 33.97%, mean 36.29, P10 32.73, P50 36.24, P90 39.89** — bit-identical to v1. None of the fixes below alters the verified engine semantics on valid, 100-point configs: normalization is the identity when focus totals 100, validation only rejects configs v1 handled silently/wrongly, and the sampling/RNG path is unchanged.

## BLOCKING fixes

### B1 — esc() now escapes single quotes (critic BLOCKING 1)
- `esc()` additionally maps `'` → `&#39;` (alongside `& < > "`). All generated attributes in the app are single-quoted, so v1 truncated any name containing an apostrophe on re-render (silent data loss + attribute injection).
- Decision: escape the quote in `esc()` rather than switching every template to double-quoted attributes — one-line fix, covers every call site (stream names, event names, custom-strategy names, lever tooltips) including future ones.
- Verified: `Jeff's "big" <deal> & co.` survives edit → re-render round-trips in all three name fields (stream, event, custom strategy) with no truncation and no injected markup; data-level round-trip test in smoketest_v2.

### B2 — focus points normalized to a 100-pt budget (critic BLOCKING 2)
- New engine function `simCore.normalizeFocusPoints(fp)`: raw allocations are clamped to ≥ 0 and **rescaled so the four areas sum to exactly 100** before effects apply; `effectiveStreams` uses only normalized points. Total ≤ 0 (or missing/non-finite entries) falls back to the 25-pt baseline.
- Consequence: an across-the-board raise is now a no-op by construction — 100/100/100/100 normalizes to 25/25/25/25 and reproduces the neutral run bit-for-bit (tested). 50/0/0/0 behaves exactly as 100/0/0/0. The v1 "free uplift" (~+30% on every stream at all-100) is gone.
- Decision: normalize in the **engine** rather than refuse to run in the UI — the engine is the trust boundary (Node-testable), and the UI stays usable mid-edit. The UI flags any raw total ≠ 100 next to the inputs ("rescaled to a 100-pt budget…") and the focus-effects panel plus the impact table display the **normalized** points (marked "(normalized)"), so what is shown is exactly what is applied. The "Rebalance to 100" button remains for making the raw inputs match.
- **Correction to decisions v1 §6:** v1 claimed focus reallocations were "zero-sum by construction." That was **false** — v1 applied (pts − 25) per area independently, so raising every area raised every stream with no offsetting cost. v2 makes the 100-point budget real via normalization. Note the budget is zero-sum **in points**, not exactly zero-sum in dollars (per-point coefficients differ across areas by design — that trade-off is the point of the control).

### B3 — mis-ordered min/likely/max is an explicit error (critic BLOCKING 3)
- Engine:
  - `samplePert` **throws** on `max < min` or non-finite bounds (v1 silently returned a constant at `min`, which for typo-swapped bounds was the *larger* value and inflated P). `min = likely = max` remains the intentional, documented constant case (needed for the constant-stream sanity test).
  - New `simCore.isValidTriple(min, likely, max)` (finite, `min ≤ likely ≤ max`) and `simCore.configErrors(config)` which checks **every stream and every event**. `runSimulation` throws `Invalid config: …` when any entry fails — a bad config can never silently produce results. A `likely` outside `[min, max]` is now flagged as invalid rather than silently clamped (the clamp inside `samplePert` remains only as a backstop for direct engine calls).
- UI:
  - Streams **and events** re-validate on **every input event**, not just at render: the row's min/likely/max inputs get a visible red `.invalid` flag immediately (new `flagTriple` helper; v1 only styled streams at render time and never validated events).
  - While any violation exists, results are **blocked**: a red "Results blocked — fix invalid inputs" card lists each offending stream/event with its values, headline stats show "–", and the charts are cleared. Fixing the value restores results (same seed → identical headline, verified in browser).
  - Blank/unparsable min/likely/max fields now store `NaN` (flagged + blocking) instead of v1's silent reuse of the previous value. Stream `target` keeps v1 behavior (display-only field, not simulated).
  - Validity styling moved off the `target` input (v1 reddened it with the triple; it is not part of the triple).

## OPTIONAL fixes included (critic #1, #2, #4, #5, #6, #7 — plus #3 and #8, which were one-liners)

1. **Tornado caption** reworded: a longer bar means the driver "co-moves more strongly with the outcome — correlation, not share of variance explained", with an explicit market-factor caveat (stream bars include systematic co-movement; the factor has its own bar).
2. **Headline color bands** now labeled under the hero stat: "Color bands (≥70% green / 40–70% amber / <40% red) are placeholder thresholds, not company policy."
3. *(critic #3, trivial so included)* One-line note under the effective-streams table: spread changes re-widen around the likely value and are **not mean-neutral** on skewed streams.
4. **A/B snapshots**: each run now stores a one-line settings summary (`summarizeConfig`: non-neutral levers, normalized focus split, event/strategy counts, market settings, non-default target/stream count) and its modifier count **at run time**. Snapshots copy these from the run; the "Current (last run)" column reads only run-time values — no more mixing stale stats with the live `modCount`. New "Settings at run" row in the compare table.
5. **Retention lever** renamed "Net retention (higher = better)" (engine label; weights unchanged), making the slider's direction unambiguous.
6. **Seed field** validated: any non-empty value that is not an integer (`3.7`, `abc`) is flagged red live and blocks the run with an explicit message ("enter an integer or leave blank for a random seed"). v1 silently truncated `3.7`→3 and treated `abc` as random. Label updated to "Seed (whole number; blank = random)". Decision: block rather than silently coerce — consistent with B3's "nothing silent" rule; blank still means random, so casual use is unaffected.
7. **Histogram y-axis**: horizontal gridlines labeled in **% of trials per bin**; legend notes the unit. Bar geometry unchanged.
8. *(critic #8, trivial so included)* Tornado label gutter is now `min(190, max(80, 35% of width))` with truncation length adapted to the gutter, so narrow layouts keep a usable plot.

## Engine API delta

`simCore` v2.0.0 adds `normalizeFocusPoints`, `isValidTriple`, `configErrors`; `runSimulation` and `samplePert` now throw on invalid input (see B3). All other exports and semantics unchanged.

## Verification (2026-12-13)

- `node 02-builder_smoketest_v2.js` — **47/47 PASS**: all 24 v1 engine checks (unchanged values, e.g. determinism pTarget 0.4796 / mean 37.3236; market factor mean-preserving within 0.11%) + new regressions for B1 (esc round-trip, no truncation/injection), B2 (all-100 ≡ neutral bit-identical; 50/0/0/0 ≡ 100/0/0/0; all-zero → baseline), B3 (samplePert/runSimulation throw; configErrors flags streams, events, likely-out-of-range, NaN), and exact reference-run assertions (33.97% / 36.29 / 32.73 / 36.24 / 39.89).
- Playwright + Chrome (file://) — **38/38 PASS, zero console errors**: auto-run, UI determinism, hostile-name round-trips in all three name fields, focus normalization message + no-free-uplift at all-100, live red flags and blocked-results card for stream and event `max < min` (with recovery to the exact prior headline), seed `abc`/`3.7` flagged and blocked / `1234` resumes, retention rename visible, lever edits move results, A/B settings row + "Current (last run)" column + B−A delta, all three canvases render, trials clamp at 50,000.

## Known limitations (delta)

- Focus normalization is proportional rescaling; it shows normalized points rather than forcing the user to fix the raw inputs (the Rebalance button does that on request).
- The focus budget is zero-sum in points, not in expected dollars (differing per-point coefficients — by design, documented above).
- Everything else in decisions v1 §12 still applies (all numbers remain placeholders).
