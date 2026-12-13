# Brief v1 — Monte Carlo Simulator for the $37.4M Plan

**Objective:** Interactive Monte Carlo simulation app that estimates the probability of hitting the $37.4M plan, with adjustable levers, focus areas, expansion scenarios, and per-department strategy selection (recommended dropdown + custom write-in).

**User:** Jeff (Slip Robotics). Audience may include Chris / board — numbers must be transparent, every assumption visible and editable.

**Known facts / constraints:**
- Plan target: $37.4M (user-supplied). Composition NOT available in this environment — all baseline splits are PLACEHOLDERS and must be labeled as such in the UI, with every value editable.
- Deliverable: ONE self-contained HTML file (inline CSS + vanilla JS, no external scripts/CDNs — it will be published as a Claude artifact where third-party JS is blocked). Canvas-based charts.
- No fabricated "actuals." The app must show an Assumptions panel stating defaults are placeholders.

**Functional spec:**
1. **Engine:** configurable trials (1,000–50,000, default 10,000), optional fixed seed (mulberry32 or similar) for reproducibility. Each revenue driver sampled from a PERT/triangular distribution defined by min / most-likely / max (all editable). Optional shared "market factor" correlation (one systematic factor, weight editable) so drivers don't diversify away unrealistically.
2. **Plan structure (editable):** revenue streams that sum to the plan, placeholder defaults, e.g. New logos $14M, Existing-account expansion (RaaS) $12M, Hardware/CapEx deals $7M, Services & other $4.4M → $37.4M. User can edit names, targets, and min/likely/max spreads.
3. **Levers (global sliders, each with neutral=1.0):** sales capacity / quota attainment, win rate, pricing/ASP, deployment/install throughput, churn/contraction, marketing pipeline multiplier, sales-cycle speed. Each lever maps to a multiplier on specific streams (document mapping in UI tooltip).
4. **Focus areas:** allocation control (e.g., 100 focus points split across New logos / Expansion / Enterprise accounts / New verticals) that shifts means and spreads of affected streams. Show the effect numerically.
5. **Expansion scenarios:** dropdown — None / Conservative / Base / Aggressive / Custom. Each scenario = list of discrete upside events (e.g., "Large OEM deal", "EU entry") with probability-of-landing (Bernoulli) × size (PERT). Custom scenario: user adds/edits events (name, probability, min/likely/max $).
6. **Departments:** selectable checklist — Sales, Marketing, Customer Success, Product/Engineering, Manufacturing/Supply Chain, Field Service/Deployment, Finance/G&A. Each selected department gets a **strategy dropdown** of 3–5 recommended strategies PLUS a "Custom…" option revealing a text field (strategy name/description) and editable impact parameters. Each strategy = transparent set of deltas (shift mean %, change spread %, affect which streams, optional one-time cost/risk). Impacts shown in a summary table before running.
7. **Outputs:** P(total ≥ $37.4M) headline; P10/P50/P90; mean; histogram + CDF (target line at 37.4); tornado chart of sensitivity (correlation or swing of each driver vs total); scenario comparison (save a run as snapshot A/B and compare).
8. **Quality:** numbers formatted $X.XM; responsive layout; runs instantly in browser; no console errors; simulation function pure & testable (exposed as `window.simCore` or module pattern so it can be unit-checked in Node).

**Not in scope:** real plan data, cost/EBITDA modeling (revenue attainment only, unless trivial), persistence/backends.

**Stages & owners:**
1. builder → `02-build/02-builder_simulator_v1.html` + `02-build/02-builder_decisions_v1.md`
2. critic (read-only review) + verifier (math/behavior checks via Node) in parallel
3. builder v2 if BLOCKING issues
4. orchestrator merges to `05-final/`, publishes artifact, reports.

**Done =** criteria above met, no BLOCKING critic issue, verifier PASS, artifact published.
