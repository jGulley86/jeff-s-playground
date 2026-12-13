# Verifier report v1 — VERDICT: PASS

Reproduced independently (scripts in session scratchpad, no workspace files modified):

- Smoke test rerun: 24/24 PASS.
- Determinism: seed 555, 10k trials → P=0.3405 twice (bit-identical).
- Constant streams: sum $40M → P=1, mean=40; sum $35M → P=0, mean=35 (market off, no events).
- PERT(2,10,24): 50k-sample mean 10.946 vs expected 11.0 (~0.5%, within tolerance); all samples within [2,24].
- Each of 7 levers at 1.2 strictly raises mean total vs base 36.309 (range 38.82–43.31).
- Market factor mean-preserving: mean flat (36.287→36.291) across weights 0/0.5/1.0; P90−P10 widens 5.47→7.13→10.72.
- Browser (own Playwright script, file://): zero console/page errors; Run works (P=48.9% with default Base scenario); placeholder banner visible; Sales strategy dropdown (4 strategies + Custom…) updates impact table; Custom reveals text field and name flows to impact table; scenario dropdown yields 0/1/2/3 event rows for None/Conservative/Base/Aggressive; A/B snapshot table renders with deltas (e.g., P +17.9 pp, mean +$1.8M).
- Decisions-file claims spot-checked: reference run (50k, seed 1234) P=33.97%, mean 36.29, P10 32.73, P50 36.24, P90 39.89 — matches builder exactly; market-factor spread figures match within seed noise.

Notes:
- Builder's own 18/18 browser-check script not rerun; replaced by verifier's independent checks.
- Market factor shock can push a sampled stream slightly outside [min,max] — documented as builder limitation 2.
