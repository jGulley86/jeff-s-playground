# Decisions Log — Monte Carlo Simulator v1 ($37.4M Plan)

Deliverable: `02-build/02-builder_simulator_v1.html` (single self-contained file, 58 KB, no external resources).
Built from `00-brief/brief_v1.md`. Everything numeric below is a **placeholder** — the real plan composition was not available. The UI states this in an always-visible banner and every value is editable.

## 1. Distribution choice & sampling method

- **Per-stream and per-event sizes: beta-PERT**, lambda = 4.
  - Shape parameters: `alpha = 1 + 4(mode−min)/(max−min)`, `beta = 1 + 4(max−mode)/(max−min)`.
  - Beta variates sampled as `X/(X+Y)` with `X~Gamma(alpha)`, `Y~Gamma(beta)` using **Marsaglia–Tsang (2000)** gamma sampling (normal + rejection); shape < 1 handled by the standard boost `Gamma(a) = Gamma(a+1)·U^(1/a)` (not reached for PERT since alpha, beta ≥ 1). This is exact beta-PERT, not the sum/triangular approximation.
  - Degenerate case `min = likely = max` returns the constant (used for the sanity test).
  - Mode outside [min, max] is clamped into bounds before shaping.
- **PRNG: mulberry32** (32-bit seed). Deterministic for a fixed seed + config: rejection sampling consumes a variable number of uniforms, but the consumption pattern is itself a deterministic function of seed + config, so repeat runs are bit-identical. Blank seed → random seed, reported in the UI ("Last run: seed N").
- **Normals**: Box–Muller (one variate per call), used by the gamma sampler and the market factor.
- **Events**: Bernoulli(p) gate (one uniform) × PERT size when the event lands.

## 2. Correlation model (shared market factor)

One systematic factor per trial: `Z ~ N(0,1)`, market multiplier `M = exp(σZ − σ²/2)` with `σ = weight × vol` (defaults: weight 0.5, vol 10% → σ = 5%). M is **mean-preserving** (E[M] = 1) and multiplies every stream draw and every landed event, so streams co-move instead of diversifying away. Weight (0–1) and vol are editable; checkbox disables it entirely.
- This is a multiplicative common-shock model, **not** a Gaussian copula on the PERT marginals: it slightly widens effective stream ranges beyond [min, max] (≈ ±2σ tails at default settings). Chosen for transparency and testability over copula exactness; documented in the UI impact table. Verified mean-neutral within 0.11% at 50k trials and verified to widen the P10–P90 band (5.49 → 10.77 at weight 1.0).

## 3. Modifier pipeline (order of application, per stream)

1. **Mean shift** (focus + strategies, summed %): scales min/likely/max by `(1 + shift/100)`.
2. **Spread change** (summed %): re-widens min/max around the (shifted) likely by `(1 + spread/100)`; floor at 0.
3. **PERT sample** from the effective min/likely/max.
4. **Lever multiplier**: product over levers of `(1 + (L−1)·weight)` — see table below.
5. **Market factor** M.
6. Events added; **one-time strategy costs** subtracted deterministically from every trial.

The "Effective stream distributions" table in the UI shows the post-step-2 parameters, the lever multiplier, and the summed shifts, so every applied number is visible before running.

## 4. Lever → stream mapping (placeholder weights)

Multiplier on a stream for lever value L: `1 + (L−1) × w`. Slider range 0.7–1.3, neutral 1.0.

| Lever | New logos | Expansion (RaaS) | Hardware/CapEx | Services | added streams |
|---|---|---|---|---|---|
| Sales capacity / quota attainment | 1.0 | 0.3 | 0.6 | 0.2 | 0.5 |
| Win rate | 1.0 | 0.2 | 0.8 | 0.3 | 0.5 |
| Pricing / ASP | 1.0 | 1.0 | 1.0 | 0.7 | 1.0 |
| Deployment / install throughput | 0.4 | 0.8 | 0.5 | 0.9 | 0.5 |
| Churn / contraction (net retention) | 0.0 | 1.0 | 0.0 | 0.5 | 0.3 |
| Marketing pipeline multiplier | 0.7 | 0.1 | 0.3 | 0.0 | 0.3 |
| Sales-cycle speed | 0.6 | 0.3 | 0.6 | 0.2 | 0.4 |

Shown in the UI in the banner's expandable table and in each slider's tooltip; per-stream multipliers for the current setting are printed under each slider.

## 5. Baseline plan split (placeholders, $M)

| Stream | Target | Min | Likely | Max |
|---|---|---|---|---|
| New logos | 14.0 | 9.0 | 13.5 | 17.0 |
| Existing-account expansion (RaaS) | 12.0 | 9.5 | 11.8 | 14.5 |
| Hardware / CapEx deals | 7.0 | 4.0 | 6.8 | 9.5 |
| Services & other | 4.4 | 3.2 | 4.3 | 5.4 |

Sum of targets = 37.4 (UI shows live sum vs target with a check/delta). "Likely" set slightly below target per stream on the reasoning that plans are usually stretch goals; spreads widest for new logos and hardware (lumpy deals), narrowest for services. Streams can be added/removed; added streams use the fallback lever weights above and are untouched by focus/catalog strategies until targeted via a Custom strategy.

## 6. Focus areas (100 points, baseline 25 each)

Effect per point above/below the 25-pt baseline (zero-sum reallocations by construction):

| Focus area | Mean effect per pt | Spread effect per pt |
|---|---|---|
| New logos | New logos +0.40% | — |
| Expansion | Expansion +0.40% | — |
| Enterprise accounts | Hardware +0.30%, Expansion +0.20% | Hardware +0.50% (bigger, lumpier deals) |
| New verticals | New logos +0.20%, Services +0.20% | New logos +0.60% (exploratory risk) |

Computed effects are printed numerically in the panel and in the impact summary table.

## 7. Expansion scenario presets (placeholder events, $M)

| Scenario | Events (P × PERT min/likely/max) |
|---|---|
| None | — |
| Conservative | Large OEM pilot converts: 25% × (0.5, 1.0, 2.0) |
| Base (default) | Large OEM production deal: 35% × (1, 2, 4); EU market entry: 25% × (0.5, 1.5, 3) |
| Aggressive | OEM deal: 45% × (1, 2.5, 5); EU entry: 40% × (1, 2, 4); Mega 3PL rollout: 20% × (2, 4, 8) |
| Custom | fully editable rows (add/remove); editing any preset row flips the dropdown to Custom |

## 8. Department strategy catalogs (placeholder deltas)

Each selected department gets a dropdown (3–4 recommended strategies + "Custom…"). Deltas are mean-shift % / spread-change % on named streams plus a one-time $M cost subtracted from every trial. Custom reveals a free-text strategy name plus editable mean %, spread %, cost, and stream checkboxes.

**Sales**: Hire 2 enterprise AEs (New +6%, HW +3%, New spread +5%, $0.4M) · Verticalized sales pods (New +4%, New spread −5%) · Channel/partner program (New +5%, HW +4%, New spread +10%, $0.2M) · Enterprise ABM + exec sponsorship (HW +6%, Exp +2%, $0.15M)

**Marketing**: Demand-gen scale-up (New +5%, $0.5M) · Customer proof engine (New +3%, Exp +2%, $0.1M) · Category/analyst push (New +2%, HW +2%, New spread +4%, $0.2M)

**Customer Success**: QBR + expansion playbooks (Exp +5%, Exp spread −6%, $0.1M) · Health-score churn program (Exp +3%, Exp spread −10%, $0.15M) · Customer advisory board (Exp +2%, New +1%, $0.05M)

**Product/Engineering**: Reliability/uptime program (Exp +3%, Svc +2%, Exp spread −8%, $0.3M) · New-vertical feature pack (New +4%, New spread +8%, $0.3M) · Deployment-time reduction (Svc +4%, Exp +2%, New +2%, $0.25M)

**Manufacturing/Supply Chain**: Second-source components (HW spread −8%, New spread −4%, $0.2M) · Capacity pre-build for Q4 (New +2%, HW +3%, $0.6M) · Cost-down → pricing flexibility (HW +3%, New +2%, $0.1M)

**Field Service/Deployment**: Regional deployment teams (Exp +3%, Svc +3%, $0.35M) · Remote install tooling (Svc +4%, Svc spread −6%, $0.2M) · Install-partner certification (New +2%, Exp +2%, Svc spread +4%, $0.1M)

**Finance/G&A**: Flexible RaaS financing (Exp +3%, HW +2%, $0.1M) · Usage-based billing accuracy (Svc +2%, Exp +1%, $0.05M) · Deal-desk fast-track (New +2%, HW +2%, $0)

All active strategies appear verbatim in the "Active modifiers" impact table before running.

## 9. Outputs & sensitivity

- Headline P(total ≥ target) with color banding (≥70% green / 40–70% amber / <40% red), mean, P10/P50/P90.
- Histogram (40 bins) and CDF (downsampled to ≤200 points) with target line; A/B snapshot CDFs overlaid as dashed lines.
- **Tornado = Pearson correlation** of each driver's per-trial sampled value (streams, events, market factor Z) with total, sorted by |corr|, top 10 shown. Chosen over one-at-a-time swing analysis because it falls out of the same simulation run (no re-simulation), handles the correlated market factor honestly, and is explained in a caption.
- Snapshot A/B stores summary stats + CDF + modifier count; compare table shows A, B, current, and B−A deltas.

## 10. Engine / architecture

- Pure engine in `<script id="sim-engine">` with **zero DOM references**, exported via `root.simCore = {...}` on `globalThis`, so Node can eval just that block. UI layer in a separate `<script id="app">`.
- `simCore` API: `runSimulation(config, trials, seed)`, `samplePert`, `sampleBeta`, `sampleGamma`, `randNormal`, `mulberry32`, `effectiveStreams`, `pearson`, `percentileSorted`, `defaultConfig`, `LEVER_WEIGHTS`, `FOCUS_COEFF`, `leverWeight`.
- Trials clamped to 1,000–50,000 in the UI (engine accepts up to 200k for testing). 50k trials run in well under a second.
- No external fonts/scripts/fetches; system font stack; all charts hand-drawn on `<canvas>` with devicePixelRatio scaling. CSP-safe.

## 11. Verification results (Node, 2026-12-13)

All 24 engine checks passed (`test_simcore.js`, run with Node 22):

- **Determinism**: seed 1234 + same config → identical pTarget/mean/P10/P90 across runs (pTarget 0.4796, mean 37.3236 with test config); different seed → different result.
- **Constant-stream sanity**: all four streams min=likely=max=10 (sum 40 > 37.4), market off, no events → **P(≥target) = 100% exactly**, mean = 40 exactly.
- **PERT mean**: PERT(10,12,16) at 50k samples → mean 12.3383 vs theoretical 12.3333 (**rel. err 0.040%**, well within 1%); skewed PERT(0,1,10) → 2.3274 vs 2.3333 (**0.252%**). Bounds respected in all 100k draws; histogram mode of PERT(10,12,16) at ≈11.9 (≈ the 12 mode).
- Market factor mean-preserving within 0.11%; widens P10–P90 as intended.
- P=1 constant event adds ≈ its size; P=0 adds ≈ nothing (within MC noise — Bernoulli draws shift the RNG sequence so runs aren't trial-paired).
- +10% mean shift on all streams → total mean ratio 1.1000 (exact, paired trials); $1.5M cost shifts mean by exactly −1.5.
- Lever and focus arithmetic spot-checked exactly (capacity 1.2 → New ×1.200, Svc ×1.040; enterprise +20 pts → HW mean +6%, spread +10%).
- Percentile ordering, CDF monotonicity, sensitivity entry counts verified.
- Reference run for reviewers: default config (Base scenario removed, no strategies), 50k trials, seed 1234 → P(≥37.4) = 33.97%, mean 36.29, P10 32.73, P50 36.24, P90 39.89.

Browser check (Playwright + Chrome, file:// URL): 18/18 interaction checks passed with **zero console errors** — auto-run on load, UI determinism, lever/focus/scenario/department/custom-strategy edits reflected in the impact table and results, event editing flips scenario to Custom, stream add/remove, trials clamped to 50,000, all three canvases render, blank-seed random run works, A/B compare renders.

## 12. Known limitations (by design or scope)

1. **Every number is a placeholder** — splits, spreads, lever weights, focus coefficients, strategy deltas, scenario events. The tool's value is the machinery + transparency, not the defaults.
2. Market factor is a multiplicative common shock, not a copula — effective stream values can slightly exceed the stated PERT max in strong-market trials (and dip below min); lever multipliers also intentionally move values outside base bounds.
3. Lever effects are linear in (L−1) and independent across levers (multiplicative stacking); no diminishing returns or lever-lever interactions.
4. Strategy impacts stack additively (two strategies shifting the same stream sum their %); no diminishing returns; costs are deterministic revenue deductions (no cost/EBITDA model, per brief).
5. Focus/strategy catalogs target the four default streams; user-added streams respond to levers (fallback weights) and Custom strategies only.
6. Tornado uses correlation, not variance decomposition — with the market factor enabled, stream bars include systematic co-movement (the market factor's own bar makes this visible).
7. Snapshots live in memory only (no persistence, per brief); a page reload clears them.
8. Trials capped at 50k in the UI; sensitivity shows top 10 drivers.
