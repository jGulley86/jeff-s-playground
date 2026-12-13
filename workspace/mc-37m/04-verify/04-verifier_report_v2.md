# Verifier report v2 — VERDICT: PASS

- Smoke test v2: 47/47 PASS (rerun).
- Reference regression (neutral, 50k, seed 1234): engine P=33.97%, mean 36.29, P10/P50/P90 = 32.73/36.24/39.89 — identical to v1 verified run; UI matches after removing the 2 default Base-scenario events (on-load headline 49.6% @10k includes those events — expected).
- BLOCKING 1 fixed: `Jeff's "big" <deal> & co.` byte-exact in stream/event/custom-strategy names across re-renders (dept toggles, edits, add stream/event); no injected elements; no console errors; esc() maps ' → &#39;.
- BLOCKING 2 fixed: engine 100/100/100/100 bit-identical to neutral; 70/10/10/10 differs (mean 36.81, UI 40.9%); UI shows "Allocated: 400/100 — rescaled to a 100-pt budget".
- BLOCKING 3 fixed: swapped/invalid bounds (streams and events) throw "Invalid config: … needs min ≤ likely ≤ max" — no silent constants; UI flags red live, blocks results with visible card, recovers to identical headline when fixed.
- Optional fixes confirmed: tornado caption (correlation caveat + market-factor note), placeholder-threshold label on color bands, "Net retention (higher = better)", seed validation blocking non-integers on commit, histogram y-axis % legend, snapshot "Settings at run" row.
- No external resources: grep http://, https://, src=, @import, url( → zero matches.

Notes: seed blocking happens on commit (blur/Enter/Run), not per keystroke — minor UX gap, not a failure. Optional items 3/8 not independently verified (outside criteria).
