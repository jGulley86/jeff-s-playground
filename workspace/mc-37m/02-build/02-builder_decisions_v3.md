# Decisions Log — Monte Carlo Simulator v3 (delta from v2)

Deliverable: `02-build/02-builder_simulator_v3.html`. v1/v2 files untouched. This is a **default-config restructure only** per the user's direction ("For stream splits, just separate by expansion and logos"): the default plan now has exactly **two revenue streams — New logos and Expansion**. Engine semantics (PERT sampling, RNG, focus normalization, validation, market factor) are byte-for-byte unchanged from v2; all v2 fixes (esc `'`, focus 100-pt budget, min/likely/max validation, seed validation, etc.) are intact. `simCore.version` bumped to "3.0.0" (data defaults changed, API unchanged).

## New default streams (placeholder 50/50 split)

The split **between** the two streams is still unspecified, so each gets half of $37.4M. The banner stays and now says so explicitly ("the 50/50 split ($18.7M each) … are illustrative placeholder defaults").

| Key | Name | Target | Min | Likely | Max | Rel. spread (max−min)/target |
|-----|------|-------:|----:|-------:|----:|------:|
| `new` | New logos | 18.7 | 12.0 | 18.0 | 22.5 | 56% |
| `exp` | Expansion | 18.7 | 14.8 | 18.4 | 22.5 | 41% |

- Targets sum to **exactly 37.4** (asserted in smoketest; UI shows "$37.4M … ✓").
- Spreads scale v2's relative spreads to the new targets: v2 New logos was 9/13.5/17 on 14 (ratios 0.64/0.96/1.21 → 12.0/18.0/22.5 on 18.7); v2 Expansion was 9.5/11.8/14.5 on 12 (ratios 0.79/0.98/1.21 → 14.8/18.4/22.5 on 18.7, rounded to 0.1). Expansion stays **tighter** than New logos (recurring/installed-base revenue is more predictable), same modeling stance as v2.
- Combined PERT likely-means land near v2's (neutral mean 36.25 vs v2's 36.29), so the restructure does not quietly change how hard the plan reads.

## Lever → stream weight remap

The v2 `new`/`exp` columns were already the right semantics, so they carry over unchanged; the `hw`/`svc` columns are **dropped** (those streams no longer exist). `custom` fallback for user-added streams unchanged.

| Lever | New logos | Expansion | custom |
|---|---|---|---|
| Sales capacity / quota attainment | 1.0 | 0.3 | 0.5 |
| Win rate | 1.0 | 0.2 | 0.5 |
| Pricing / ASP | 1.0 | 1.0 | 1.0 |
| Deployment / install throughput | 0.4 | 0.8 | 0.5 |
| Net retention (higher = better) | 0.0 | 1.0 | 0.3 |
| Marketing pipeline multiplier | 0.7 | 0.1 | 0.3 |
| Sales-cycle speed | 0.6 | 0.3 | 0.4 |

Per the handoff: capacity/winRate/marketing/cycleSpeed weighted to New logos; retention/deployment weighted to Expansion; pricing hits both fully. Tooltips and the banner's lever-mapping table are generated from `LEVER_WEIGHTS` + the live stream list, so they update automatically (verified in browser: table shows exactly Lever | New logos | Expansion).

## Focus-area remap (areas kept, coefficients remapped)

Decision: **keep all four focus areas** — they map cleanly onto the two streams and keep the control meaningful (newLogos vs expansion is the primary axis; enterprise/verticals are flavor-of-growth axes). Coefficients (% per normalized point vs the 25-pt baseline):

| Area | Mean effect | Spread effect | Rationale |
|---|---|---|---|
| New logos | new +0.40 | — | unchanged |
| Existing-account expansion | exp +0.40 | — | unchanged |
| Enterprise accounts | new +0.15, exp +0.25 | exp +0.40 | v2's hw effect (0.30 mean / 0.50 spread) folded into the two streams: enterprise motions land some big new logos but mostly deepen existing accounts; big-account expansion is lumpier (spread up) |
| New verticals | new +0.25 | new +0.60 | v2's svc share (0.20) folded into new (a new vertical is new-logo revenue); riskier (spread up), unchanged magnitude |

Zero-sum-in-points normalization (v2 B2) untouched.

## Department strategy catalog remap (all 7 depts)

Every `hw`/`svc` delta folded into `new`/`exp` on the rule: hardware/CapEx deals ≈ new-business → `new`; services/deployment revenue ≈ installed-base → `exp`; magnitudes folded at reduced weight (the absorbed streams were smaller than their absorbers). Costs unchanged. Full new catalog:

- **Sales** — Hire 2 enterprise AEs: new +7 mean, +5 spread, $0.4M (was new 6 + hw 3) · Verticalized pods: new +4, −5 spread (unchanged) · Channel/partner: new +6, +10 spread, $0.2M (was new 5 + hw 4) · Enterprise ABM: new +3, exp +2, $0.15M (was hw 6 + exp 2)
- **Marketing** — Demand-gen: new +5, $0.5M (unchanged) · Proof engine: new +3, exp +2, $0.1M (unchanged) · Analyst push: new +3, +4 spread, $0.2M (was new 2 + hw 2)
- **Customer Success** — all three unchanged (were already new/exp only)
- **Product/Eng** — Reliability: exp +4, spread exp −8, $0.3M (was exp 3 + svc 2) · New-vertical pack: unchanged · Self-install: exp +3, new +2, $0.25M (was svc 4 + exp 2 + new 2)
- **Mfg/Supply Chain** — Second-source: spread new −6, exp −2, $0.2M (was hw −8, new −4) · Q4 pre-build: new +3, $0.6M (was new 2 + hw 3) · Cost-down→pricing: new +3, exp +1, $0.1M (was hw 3 + new 2)
- **Field Service** — Regional teams: exp +4, $0.35M (was exp 3 + svc 3) · Remote install tooling: exp +3, spread exp −6, $0.2M (was svc) · Partner certification: new +2, exp +2, spread exp +4, $0.1M (spread was svc +4)
- **Finance/G&A** — RaaS financing: exp +3, new +1, $0.1M (was exp 3 + hw 2) · Usage billing: exp +2, $0.05M (was svc 2 + exp 1) · Deal-desk fast-track: new +3, $0 (was new 2 + hw 2)

Scenario events unchanged (additive $M, no stream references). `grep` confirms zero `hw`/`svc`/"Hardware"/"CapEx"/"Services &" occurrences remain in v3.

## Other UI deltas

- `summarizeConfig` flags a non-default stream count at `!== 2` (was `!== 4`).
- Banner: explicitly names the two streams as user direction and the **50/50 split as placeholder**; everything else in the banner unchanged.
- "Add stream" default row, custom-stream `custom` fallback weights, and all v2 validation/normalization behavior unchanged.

## v3 reference run (new baseline for regression)

Neutral engine config (`defaultConfig()`: no events, no strategies, focus 25/25/25/25, levers 1.00, market on w=0.50/vol=10%), **50,000 trials, seed 1234**:

| Metric | v3 | (v2, four streams) |
|---|---|---|
| P(≥ $37.4M) | **35.08%** | 33.97% |
| Mean | **$36.25M** | $36.29M |
| P10 | **$32.33M** | $32.73M |
| P50 | **$36.19M** | $36.24M |
| P90 | **$40.27M** | $39.89M |

Values moved slightly vs v2 because two PERT draws replace four (same RNG stream consumed differently, slightly fatter tails with fewer independent streams) — expected and documented; the headline read of the plan is essentially unchanged. Asserted exactly in `02-builder_smoketest_v3.js`. Note the UI's default *page* load also includes the "Base" scenario events (as in v2), so the on-screen headline (~49.5% at seed 1234, 10k trials) is higher than this neutral engine reference.

## Verification (2026-12-13)

- `node 02-builder_smoketest_v3.js` — **58/58 PASS**: new v3 default-structure checks (2 streams, keys/names, 18.7+18.7 = 37.4 exactly, triples valid and bracket targets, Expansion tighter than New logos, no dangling keys in LEVER_WEIGHTS/FOCUS_COEFF), all v2 engine checks adapted to two streams (determinism, constant-stream sanity at 2×20=40, PERT mean/bounds/mode, market factor mean-preserving + widening, events, ±mean shifts, cost subtraction, lever multipliers incl. retention→Expansion-only, focus shifts with the new coefficients, percentile/CDF/sensitivity shape), all v2 BLOCKING-fix regressions (B1 esc round-trip, B2 normalization incl. new expected shifts, B3 validation throws), and exact v3 reference-run assertions.
- Playwright + Chromium (file://) — **15/15 PASS, zero console errors**: default load shows the two streams with 18.7/18.7 and "$37.4M ✓" sum; lever-map table has exactly the two stream columns; enabling the CS "QBR + expansion playbooks" strategy updates the impact table ("Expansion mean +5%, Expansion spread −6%") and re-runs results; add-stream adds a third row + lever-map column and removal restores two; same-seed re-run reproduces the headline.

## Known limitations (delta)

- The 50/50 split is an explicit placeholder — the real New-logos vs Expansion composition of the $37.4M must come from the plan (banner says so).
- Folding four streams into two loses the hardware-vs-RaaS and services distinctions; users who want them back can re-add streams (custom streams take the `custom` fallback lever weights and are untouched by focus/strategy defaults).
- Everything else in decisions v1 §12 and v2 known-limitations still applies.
