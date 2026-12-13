# Final — Monte Carlo Simulator for the $37.4M Plan

**App:** `05-final_simulator_v1.html` (identical to verified `02-build/02-builder_simulator_v2.html`). Single self-contained file — open in any browser, no network needed.

**What it does:** samples each revenue stream from a beta-PERT distribution (min/likely/max, all editable), applies global levers, a 100-pt focus-area budget (normalized, zero-sum in points), discrete expansion-scenario events (probability × PERT size), and per-department strategy deltas; runs 1k–50k trials (seedable, deterministic) and reports P(≥ $37.4M), P10/P50/P90, mean, histogram + CDF with target line, correlation tornado, and A/B snapshot comparison.

**Departments & strategies:** Sales, Marketing, Customer Success, Product/Engineering, Manufacturing/Supply Chain, Field Service/Deployment, Finance/G&A — each with a dropdown of 3–4 recommended strategies (transparent numeric deltas shown in the impact table) plus "Custom…" with a free-text name and editable impact parameters.

**IMPORTANT — placeholders:** the plan's real composition was not available in this session. Default streams (New logos $14M / Expansion $12M / Hardware $7M / Services $4.4M), spreads, strategy impacts, scenario events, and the green/amber/red thresholds are labeled placeholders. Replace them with plan actuals in the UI before using any output for a real decision.

**Verification trail:**
- Critic review: `03-review/03-critic_review_v1.md` (3 blocking → all fixed in v2)
- Verifier v1 (math): PASS — `04-verify/04-verifier_report_v1.md`
- Verifier v2 (regression + fixes): PASS — `04-verify/04-verifier_report_v2.md`
- Smoke test: `node 02-build/02-builder_smoketest_v2.js` → 47/47
- Builder decisions: `02-build/02-builder_decisions_v1.md`, `_v2.md`
