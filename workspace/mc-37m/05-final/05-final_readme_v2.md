# Final v2 — Monte Carlo Simulator for the $37.4M Plan

**Current app:** `05-final_simulator_v2.html` (= verified `02-build/02-builder_simulator_v3.html`). Supersedes `05-final_simulator_v1.html`. Single self-contained file — open in any browser, no network needed.

**Change from final v1 (user direction 2026-12-13):** default plan is now exactly two streams — **New logos $18.7M** and **Expansion $18.7M** (50/50 split is a labeled placeholder; edit in the UI). Levers, focus areas, and all 7 department strategy catalogs remapped to the two streams. Engine semantics unchanged.

**Everything else:** see `05-final_readme_v1.md` for the feature description, placeholder warning, and model notes.

**Verification trail (v3):** builder 58/58 node + 15/15 browser; verifier light regression PASS — `04-verify/04-verifier_report_v3.md`. Neutral reference run (50k, seed 1234, no scenario events): P(≥$37.4M)=35.08%, mean $36.25M, P10/P50/P90 = $32.33M/$36.19M/$40.27M. Default UI load (Base scenario events on, 10k trials) shows ≈49.5% — the difference is the expansion-event upside, visible in the impact table.
