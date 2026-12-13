// Smoke test v2 for simCore engine extracted from the single-file app.
// = all v1 checks + regression tests for the three v2 BLOCKING fixes:
//   1. esc() escapes apostrophes (data-level attribute round-trip)
//   2. focus points normalized to a 100-pt budget (no free uplift)
//   3. max < min / mis-ordered triples are explicit errors, never silent constants
"use strict";
const fs = require("fs");
const assert = require("assert");

const htmlPath = process.argv[2] || "/home/user/jeff-s-playground/workspace/mc-37m/02-build/02-builder_simulator_v2.html";
const html = fs.readFileSync(htmlPath, "utf8");
const m = html.match(/<script id="sim-engine">([\s\S]*?)<\/script>/);
assert(m, "sim-engine script block not found");
eval(m[1]);
const sc = globalThis.simCore;
assert(sc && typeof sc.runSimulation === "function", "simCore not exposed");

let pass = 0;
function check(name, cond, detail) {
  if (!cond) { console.error("FAIL: " + name + (detail ? " — " + detail : "")); process.exit(1); }
  console.log("PASS: " + name + (detail ? " — " + detail : ""));
  pass++;
}

// ================= v1 regression checks =================

// 1. Determinism: same seed + config -> identical results
const cfg = sc.defaultConfig();
cfg.events = [{ name: "OEM", prob: 0.35, min: 1, likely: 2, max: 4 }];
cfg.deptMods = [{ label: "t", mean: { new: 5 }, spread: { exp: -5 }, cost: 0.3 }];
const r1 = sc.runSimulation(cfg, 10000, 1234);
const r2 = sc.runSimulation(cfg, 10000, 1234);
check("determinism (seed 1234, 10k trials)",
  r1.pTarget === r2.pTarget && r1.mean === r2.mean && r1.p10 === r2.p10 && r1.p90 === r2.p90,
  `pTarget=${r1.pTarget.toFixed(4)} mean=${r1.mean.toFixed(4)}`);

const r3 = sc.runSimulation(cfg, 10000, 99);
check("different seed gives different result", r3.mean !== r1.mean);

// 2. Constant streams summing above target -> P = 100%
const cfg2 = sc.defaultConfig();
cfg2.streams = cfg2.streams.map(s => ({ ...s, min: 10, likely: 10, max: 10 })); // 4x10 = 40 > 37.4
cfg2.market.enabled = false;
cfg2.events = [];
const r4 = sc.runSimulation(cfg2, 5000, 7);
check("constant streams (sum 40 > 37.4) -> P(>=target) = 100%", r4.pTarget === 1, `pTarget=${r4.pTarget}`);
check("constant streams -> mean = 40 exactly", Math.abs(r4.mean - 40) < 1e-9, `mean=${r4.mean}`);

// 3. PERT sample mean ~= (min + 4*likely + max)/6 within 1% at 50k samples
function pertMeanTest(min, mode, max, seed) {
  const rng = sc.mulberry32(seed);
  const n = 50000;
  let sum = 0, lo = Infinity, hi = -Infinity;
  for (let i = 0; i < n; i++) {
    const v = sc.samplePert(min, mode, max, rng);
    sum += v;
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  const mean = sum / n;
  const expected = (min + 4 * mode + max) / 6;
  return { mean, expected, relErr: Math.abs(mean - expected) / Math.abs(expected), lo, hi };
}
const t1 = pertMeanTest(10, 12, 16, 42);
check("PERT(10,12,16) mean within 1% of (min+4m+max)/6",
  t1.relErr < 0.01, `mean=${t1.mean.toFixed(4)} expected=${t1.expected.toFixed(4)} relErr=${(t1.relErr * 100).toFixed(3)}%`);
check("PERT(10,12,16) respects bounds", t1.lo >= 10 && t1.hi <= 16, `observed [${t1.lo.toFixed(3)}, ${t1.hi.toFixed(3)}]`);

const t2 = pertMeanTest(0, 1, 10, 43); // strongly skewed
check("PERT(0,1,10) skewed mean within 1%",
  t2.relErr < 0.01, `mean=${t2.mean.toFixed(4)} expected=${t2.expected.toFixed(4)} relErr=${(t2.relErr * 100).toFixed(3)}%`);
check("PERT(0,1,10) respects bounds", t2.lo >= 0 && t2.hi <= 10, `observed [${t2.lo.toFixed(3)}, ${t2.hi.toFixed(3)}]`);

// Mode check: histogram peak of PERT(10,12,16) should be near 12
{
  const rng = sc.mulberry32(5);
  const nb = 30, counts = new Array(nb).fill(0);
  for (let i = 0; i < 50000; i++) {
    const v = sc.samplePert(10, 12, 16, rng);
    counts[Math.min(nb - 1, Math.floor((v - 10) / 6 * nb))]++;
  }
  const peak = counts.indexOf(Math.max(...counts));
  const peakX = 10 + (peak + 0.5) * 6 / nb;
  check("PERT(10,12,16) mode near 12", Math.abs(peakX - 12) < 0.5, `histogram peak at ${peakX.toFixed(2)}`);
}

// Degenerate: min == likely == max remains a valid constant (intentional)
check("PERT degenerate (5,5,5) returns 5", sc.samplePert(5, 5, 5, sc.mulberry32(1)) === 5);

// 4. Market factor is mean-preserving (E[M] ~ 1): compare means with/without correlation
{
  const cA = sc.defaultConfig(); cA.market.enabled = false;
  const cB = sc.defaultConfig(); cB.market = { enabled: true, weight: 1.0, vol: 0.10 };
  const rA = sc.runSimulation(cA, 50000, 11);
  const rB = sc.runSimulation(cB, 50000, 11);
  const relErr = Math.abs(rB.mean - rA.mean) / rA.mean;
  check("market factor mean-preserving (means within 1%)", relErr < 0.01,
    `off=${rA.mean.toFixed(3)} on=${rB.mean.toFixed(3)} relErr=${(relErr * 100).toFixed(3)}%`);
  const wA = rA.p90 - rA.p10, wB = rB.p90 - rB.p10;
  check("market factor widens P10-P90 band", wB > wA, `off=${wA.toFixed(3)} on=${wB.toFixed(3)}`);
}

// 5. Events: P=1 event adds ~PERT mean; P=0 adds nothing
{
  const c = sc.defaultConfig(); c.market.enabled = false;
  const base = sc.runSimulation(c, 50000, 21).mean;
  const c1 = sc.defaultConfig(); c1.market.enabled = false;
  c1.events = [{ name: "sure", prob: 1, min: 2, likely: 2, max: 2 }];
  const m1 = sc.runSimulation(c1, 50000, 21).mean;
  check("P=1 constant event adds ~ its size ($2M)", Math.abs(m1 - base - 2) < 0.05, `delta=${(m1 - base).toFixed(4)}`);
  const c0 = sc.defaultConfig(); c0.market.enabled = false;
  c0.events = [{ name: "never", prob: 0, min: 2, likely: 2, max: 2 }];
  const m0 = sc.runSimulation(c0, 50000, 21).mean;
  check("P=0 event adds ~nothing", Math.abs(m0 - base) < 0.05, `delta=${(m0 - base).toFixed(4)}`);
}

// 6. Dept modifier mean shift: +10% on all streams raises total mean ~10%
{
  const c = sc.defaultConfig(); c.market.enabled = false;
  const base = sc.runSimulation(c, 50000, 31).mean;
  const c2 = sc.defaultConfig(); c2.market.enabled = false;
  c2.deptMods = [{ label: "x", mean: { new: 10, exp: 10, hw: 10, svc: 10 }, spread: {}, cost: 0 }];
  const up = sc.runSimulation(c2, 50000, 31).mean;
  const ratio = up / base;
  check("+10% mean shift on all streams -> total mean ~ +10%", Math.abs(ratio - 1.10) < 0.005, `ratio=${ratio.toFixed(4)}`);
}

// 7. Cost subtracts deterministically
{
  const c = sc.defaultConfig(); c.market.enabled = false;
  const base = sc.runSimulation(c, 10000, 41).mean;
  const c2 = sc.defaultConfig(); c2.market.enabled = false;
  c2.deptMods = [{ label: "cost", mean: {}, spread: {}, cost: 1.5 }];
  const withCost = sc.runSimulation(c2, 10000, 41).mean;
  check("one-time cost $1.5M shifts mean by exactly -1.5", Math.abs(base - withCost - 1.5) < 1e-9);
}

// 8. Lever mapping: capacity lever 1.2 multiplies 'new' stream by 1.2 (weight 1.0)
{
  const c = sc.defaultConfig();
  c.levers.capacity = 1.2;
  const eff = sc.effectiveStreams(c);
  const newS = eff.find(e => e.key === "new");
  check("capacity=1.2 -> New logos lever multiplier = 1.200", Math.abs(newS.leverMult - 1.2) < 1e-9, `leverMult=${newS.leverMult}`);
  const svcS = eff.find(e => e.key === "svc");
  check("capacity=1.2 -> Services multiplier = 1.04 (w=0.2)", Math.abs(svcS.leverMult - 1.04) < 1e-9, `leverMult=${svcS.leverMult}`);
}

// 9. Focus: enterprise 45 pts (+20) -> hw mean +6%, exp mean +4%, hw spread +10%
//    (total = 100, so normalization leaves the allocation untouched)
{
  const c = sc.defaultConfig();
  c.focusPoints = { newLogos: 25, expansion: 25, enterprise: 45, verticals: 5 };
  const eff = sc.effectiveStreams(c);
  const hw = eff.find(e => e.key === "hw");
  check("focus enterprise +20pts -> HW mean shift +6%", Math.abs(hw.meanShiftPct - 6) < 1e-9, `meanShiftPct=${hw.meanShiftPct}`);
  check("focus enterprise +20pts -> HW spread +10%", Math.abs(hw.spreadShiftPct - 10) < 1e-9, `spreadShiftPct=${hw.spreadShiftPct}`);
  const nw = eff.find(e => e.key === "new");
  check("focus verticals -20pts -> New logos mean -4%, spread -12%",
    Math.abs(nw.meanShiftPct - (-4)) < 1e-9 && Math.abs(nw.spreadShiftPct - (-12)) < 1e-9,
    `mean=${nw.meanShiftPct} spread=${nw.spreadShiftPct}`);
}

// 10. Percentile ordering and CDF shape
{
  const r = sc.runSimulation(sc.defaultConfig(), 20000, 55);
  check("P10 <= P50 <= P90 and within [min,max]",
    r.minTotal <= r.p10 && r.p10 <= r.p50 && r.p50 <= r.p90 && r.p90 <= r.maxTotal);
  check("CDF has <=200 points, monotone x", r.cdf.length <= 200 && r.cdf.every((p, i, a) => i === 0 || p.x >= a[i - 1].x));
  check("sensitivity entries present (4 streams + market)", r.sensitivity.length === 5, r.sensitivity.map(s => `${s.name}:${s.corr.toFixed(2)}`).join(", "));
}

// ================= v2 BLOCKING-fix regression checks =================

// B1. esc() escapes apostrophes: attribute round-trip at the data level.
//     Extract the UI layer's esc() and simulate render -> parse -> decode.
{
  const appMatch = html.match(/<script id="app">([\s\S]*?)<\/script>/);
  assert(appMatch, "app script block not found");
  const escSrc = appMatch[1].match(/function esc\(s\)[\s\S]*?\n  \}/);
  assert(escSrc, "esc() not found in app script");
  const esc = eval("(function(){ " + escSrc[0] + "; return esc; })()");

  const name = `Jeff's "big" <deal> & co.`;
  const attr = esc(name);
  check("esc() output contains no raw ' \" < > &",
    !/['"<>]/.test(attr) && !/&(?!(amp|lt|gt|quot|#39);)/.test(attr), `escaped="${attr}"`);

  // Simulate the generated single-quoted attribute and a browser-style parse.
  const rendered = "<input type='text' value='" + attr + "'>";
  const parsed = rendered.match(/value='([^']*)'/)[1];
  check("single-quoted attribute not truncated by apostrophe", parsed === attr, `parsed="${parsed}"`);
  const decoded = parsed
    .replace(/&#39;/g, "'").replace(/&quot;/g, '"')
    .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
  check("name survives edit -> re-render round-trip exactly", decoded === name, `decoded="${decoded}"`);
  // No injection: the rendered string contains exactly one input tag.
  check("no attribute/element injection from hostile name", (rendered.match(/</g) || []).length === 1);
}

// B2. Focus points normalized to a 100-pt budget.
{
  check("normalizeFocusPoints exported", typeof sc.normalizeFocusPoints === "function");
  const all100 = sc.normalizeFocusPoints({ newLogos: 100, expansion: 100, enterprise: 100, verticals: 100 });
  check("all-areas-100 normalizes to 25/25/25/25",
    ["newLogos", "expansion", "enterprise", "verticals"].every(k => Math.abs(all100[k] - 25) < 1e-12),
    JSON.stringify(all100));

  // All-100 run is bit-identical to the neutral run: no free uplift.
  const cN = sc.defaultConfig();
  const cI = sc.defaultConfig();
  cI.focusPoints = { newLogos: 100, expansion: 100, enterprise: 100, verticals: 100 };
  const rN = sc.runSimulation(cN, 20000, 1234);
  const rI = sc.runSimulation(cI, 20000, 1234);
  check("all-areas-100 run identical to neutral run (no free uplift)",
    rN.pTarget === rI.pTarget && rN.mean === rI.mean && rN.p10 === rI.p10 && rN.p90 === rI.p90,
    `neutral mean=${rN.mean.toFixed(4)} all-100 mean=${rI.mean.toFixed(4)}`);

  // Under-allocated totals rescale: 50/0/0/0 behaves as 100/0/0/0.
  const half = sc.normalizeFocusPoints({ newLogos: 50, expansion: 0, enterprise: 0, verticals: 0 });
  check("50/0/0/0 normalizes to 100/0/0/0",
    Math.abs(half.newLogos - 100) < 1e-12 && half.expansion === 0 && half.enterprise === 0 && half.verticals === 0,
    JSON.stringify(half));
  const cH = sc.defaultConfig();
  cH.focusPoints = { newLogos: 50, expansion: 0, enterprise: 0, verticals: 0 };
  const effH = sc.effectiveStreams(cH);
  const nwH = effH.find(e => e.key === "new");
  // new meanShift = (100-25)*0.40 [newLogos] + (0-25)*0.20 [verticals] = 30 - 5 = 25
  check("normalized 100/0/0/0 -> New logos mean shift +25%", Math.abs(nwH.meanShiftPct - 25) < 1e-9, `meanShiftPct=${nwH.meanShiftPct}`);
  // new spreadShift = (0-25)*0.60 [verticals] = -15
  check("normalized 100/0/0/0 -> New logos spread -15%", Math.abs(nwH.spreadShiftPct - (-15)) < 1e-9, `spreadShiftPct=${nwH.spreadShiftPct}`);

  // Total 0 falls back to the neutral baseline.
  const zero = sc.normalizeFocusPoints({ newLogos: 0, expansion: 0, enterprise: 0, verticals: 0 });
  check("all-zero allocation falls back to 25/25/25/25 baseline",
    ["newLogos", "expansion", "enterprise", "verticals"].every(k => zero[k] === 25), JSON.stringify(zero));
}

// B3. max <= min / mis-ordered triples are explicit errors, never silent constants.
{
  check("isValidTriple exported & correct",
    sc.isValidTriple(1, 2, 3) && sc.isValidTriple(5, 5, 5) &&
    !sc.isValidTriple(3, 2, 1) && !sc.isValidTriple(1, 5, 3) && !sc.isValidTriple(NaN, 2, 3));

  let threw = false;
  try { sc.samplePert(5, 4, 3, sc.mulberry32(1)); } catch (e) { threw = /max/.test(e.message); }
  check("samplePert throws on max < min (no silent constant-at-min)", threw);

  const bad = sc.defaultConfig();
  bad.streams[0] = { ...bad.streams[0], min: 10, likely: 8, max: 6 }; // typo-swapped bounds
  const errs = sc.configErrors(bad);
  check("configErrors flags the mis-ordered stream", errs.length === 1 && errs[0].where === "stream" && errs[0].index === 0,
    errs.map(e => e.message).join("; "));
  let threw2 = false;
  try { sc.runSimulation(bad, 1000, 1); } catch (e) { threw2 = /Invalid config/.test(e.message); }
  check("runSimulation throws on mis-ordered stream bounds", threw2);

  const badEv = sc.defaultConfig();
  badEv.events = [{ name: "swapped", prob: 0.5, min: 4, likely: 2, max: 1 }];
  const errsE = sc.configErrors(badEv);
  check("configErrors flags the mis-ordered event", errsE.length === 1 && errsE[0].where === "event",
    errsE.map(e => e.message).join("; "));
  let threw3 = false;
  try { sc.runSimulation(badEv, 1000, 1); } catch (e) { threw3 = /Invalid config/.test(e.message); }
  check("runSimulation throws on mis-ordered event bounds", threw3);

  // likely outside [min,max] is also flagged (no silent clamping into bounds)
  const badL = sc.defaultConfig();
  badL.streams[1] = { ...badL.streams[1], min: 1, likely: 5, max: 3 };
  check("configErrors flags likely > max", sc.configErrors(badL).length === 1);

  // NaN (e.g. blanked UI field) is flagged
  const badN = sc.defaultConfig();
  badN.streams[2] = { ...badN.streams[2], min: NaN };
  check("configErrors flags non-finite bound (blank field)", sc.configErrors(badN).length === 1);

  // Valid default config has zero errors
  check("default config has zero configErrors", sc.configErrors(sc.defaultConfig()).length === 0);
}

// ================= v2 reference-run regression =================
// Verifier-approved v1 reference: 50k trials, seed 1234, neutral defaults
// -> P(>=37.4) = 33.97%, mean 36.29, p10 32.73, p50 36.24, p90 39.89.
{
  const r = sc.runSimulation(sc.defaultConfig(), 50000, 1234);
  console.log(`INFO: default config (no events/strategies), 50k trials, seed 1234 -> P(>=37.4)=${(r.pTarget * 100).toFixed(2)}% mean=${r.mean.toFixed(2)} p10=${r.p10.toFixed(2)} p50=${r.p50.toFixed(2)} p90=${r.p90.toFixed(2)}`);
  check("reference run P(>=target) = 33.97%", (r.pTarget * 100).toFixed(2) === "33.97", `${(r.pTarget * 100).toFixed(2)}%`);
  check("reference run mean = 36.29", r.mean.toFixed(2) === "36.29", r.mean.toFixed(2));
  check("reference run p10/p50/p90 = 32.73/36.24/39.89",
    r.p10.toFixed(2) === "32.73" && r.p50.toFixed(2) === "36.24" && r.p90.toFixed(2) === "39.89",
    `${r.p10.toFixed(2)}/${r.p50.toFixed(2)}/${r.p90.toFixed(2)}`);
}

console.log(`\nALL ${pass} CHECKS PASSED`);
