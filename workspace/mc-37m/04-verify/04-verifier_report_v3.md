# Verifier report v3 — VERDICT: PASS (light regression)

- Smoke test v3: 58/58 PASS (rerun independently).
- Own engine run (neutral, 50k, seed 1234): P=35.08%, mean 36.25, P10/P50/P90 = 32.33/36.19/40.27 — matches builder claims; deterministic across repeat runs.
- Defaults: exactly two streams (New logos / Expansion), $18.7M each, UI sum "$37.4M ✓"; banner present and labels the 50/50 split a placeholder.
- No dangling hw/svc/Hardware/CapEx/Services references (grep + smoketest on LEVER_WEIGHTS/FOCUS_COEFF keys).
- v2 fixes intact: apostrophe names survive re-render; focus all-100 ≡ neutral; swapped bounds throw + visible red error card.
- Browser: zero console/page errors across load, run, strategy changes, add-stream, error case; strategy dropdown updates impact table; add-stream 2→3 rows.

Note: default UI load shows P≈49.5% @10k because the default Base scenario includes expansion events; neutral reference (no events) is 35.08% — expected, not a defect.
