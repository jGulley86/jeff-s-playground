/* 2027 Ops Scoreboard. Vanilla JS, no dependencies, no external requests.
   Reads two JSON files and renders them. It computes no metric: every number shown is a
   value, count or text that is already in those files. */
"use strict";

/* The only place paths live. To port to a SlipOS Custom App, change these two lines
   (or replace loadJson) so the snapshot and focus JSON come from wherever the scheduled
   job puts them. See site/README.md. */
const CONFIG = {
  snapshotUrl: "../data/latest.json",
  focusUrl: "../data/focus/latest.json",
  /* A snapshot older than this many days (by the viewer's own calendar date) is shown with a
     "not current" banner and muted status chips. One day allows for a run late the night before. */
  staleAfterDays: 1,
};

const STATUS = {
  red: "Off target",
  yellow: "At risk",
  green: "On target",
  not_graded: "Not graded",
  target_not_set: "Target not set",
  no_data: "No data",
};
const STATUS_ORDER = ["red", "yellow", "green", "not_graded", "target_not_set", "no_data"];
const SOURCE_STATE = { fresh: "Current", partial: "Partly current", stale: "Has a stale input", no_data: "No data" };
const SOURCE_STATE_STATUS = { fresh: "green", partial: "yellow", stale: "red", no_data: "no_data" };
const ACTION_LABEL = { message: "A message to draft", decision: "A decision", block_30: "A 30-minute block" };
const JEFF_REASON = { crosses_teams: "it crosses teams", his_decision: "it needs his decision", constraint: "it is the constraint" };

/* ---------- tiny DOM helpers (text is always set as text, never as HTML) ---------- */
function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k === "style") node.style.cssText = v;   // CSSOM, so it works under a strict CSP
      else node.setAttribute(k, v === true ? "" : String(v));
    }
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}
function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); return node; }
function byId(id) { return document.getElementById(id); }
function has(v) { return v !== null && v !== undefined && v !== ""; }
function plural(n, one, many) { return n === 1 ? one : many; }

/* ---------- how old is the snapshot, by the viewer's own date ---------- */
/* "Today" is the viewer's local calendar date. FOR TESTING ONLY it can be overridden with
   ?today=YYYY-MM-DD in the page address; the banner then says the date was overridden. */
function viewerToday() {
  const forced = new URLSearchParams(window.location.search).get("today");
  if (forced && /^\d{4}-\d{2}-\d{2}$/.test(forced) && !Number.isNaN(Date.parse(forced + "T00:00:00Z"))) {
    return { date: forced, overridden: true };
  }
  const now = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return { date: now.getFullYear() + "-" + pad(now.getMonth() + 1) + "-" + pad(now.getDate()), overridden: false };
}
function ageInDays(dateText, today) {
  const a = Date.parse(dateText + "T00:00:00Z"), b = Date.parse(today + "T00:00:00Z");
  if (Number.isNaN(a) || Number.isNaN(b)) return null;
  return Math.round((b - a) / 86400000);
}
function staleBanner(what, dateText) {
  const today = viewerToday();
  const age = ageInDays(dateText, today.date);
  if (age === null || age <= CONFIG.staleAfterDays) return null;
  return el("div", { class: "banner stale", role: "alert", "data-stale-days": age },
    el("strong", { text: what + " is " + age + " days old. Values are not current." }),
    "It is dated " + dateText + "; today is " + today.date + (today.overridden ? " (date set in the page address, for testing)" : "") +
    ". Colours and statuses below describe that day, not today. Run the snapshot again before acting on them.");
}

function chip(status, text, extraClass) {
  return el("span", { class: "chip" + (extraClass ? " " + extraClass : ""), "data-status": status },
    el("span", { class: "ico", "data-status": status, "aria-hidden": "true" }),
    el("span", { text: text || STATUS[status] || status }));
}

function kv(pairs) {
  const dl = el("dl", { class: "kv" });
  for (const [k, v] of pairs) {
    if (!has(v)) continue;
    dl.append(el("dt", { text: k }), el("dd", null, v));
  }
  return dl;
}

/* ---------- metric pieces ---------- */
function ownerText(m) {
  if (has(m.owner)) return m.owner + (m.owner_status === "proposed" ? " (proposed)" : "");
  return "Owner not set" + (has(m.owner_proposed_note) ? " (" + m.owner_proposed_note + ")" : "");
}

function trendNode(m) {
  if (!m.trend || m.trend === "none") return el("span", { class: "trend muted", text: "No trend yet" });
  const arrow = { up: "\u2191", down: "\u2193", flat: "\u2192" }[m.trend] || "";
  let word = { up: "Up", down: "Down", flat: "Flat" }[m.trend] || m.trend;
  if (m.trend_good === true) word += ", better";
  if (m.trend_good === false) word += ", worse";
  const since = m.trend_vs && m.trend_vs.date ? " since " + m.trend_vs.date : "";
  return el("span", { class: "trend", "data-good": m.trend_good === null || m.trend_good === undefined ? null : String(m.trend_good) },
    arrow + " " + word + since);
}

function valueText(m) {
  if (m.value === null || m.value === undefined) {
    return m.display === "target not set" ? "Not computed" : "No data";
  }
  return m.display;
}

function thresholdText(m) {
  const t = m.thresholds;
  if (!t) return null;
  const up = m.direction !== "lower_better";
  const sign = up ? "at or above " : "at or under ";
  let text = "Green " + sign + t.green;
  text += has(t.yellow) ? "; yellow " + sign + t.yellow + "; otherwise red" : "; otherwise red (no yellow band)";
  if (m.plan_to_date !== undefined) text += ". Measured as percent of plan-to-date";
  const how = { proposed: "proposed, not agreed", derived_from_stated_target: "taken from the stated target, not yet signed off" }[m.threshold_status];
  return text + (how ? " (" + how + ")" : "");
}

function rowsList(rows) {
  const ul = el("ul", { class: "rows" });
  for (const row of rows) {
    const bits = Object.entries(row).filter(([, v]) => has(v)).map(([k, v]) => k.replace(/_/g, " ") + ": " + v);
    ul.append(el("li", { text: bits.join(" \u00b7 ") }));
  }
  return ul;
}

function howDetails(m) {
  const inner = el("div", { class: "inner" });
  const lk = m.last_known;
  const base = m.baseline;
  inner.append(kv([
    ["Owner", ownerText(m)],
    ["How computed", m.derivation],
    ["Why no value", m.value === null || m.value === undefined ? m.gap_reason : null],
    ["Source", m.source],
    ["Source data as of", m.source_freshness],
    ["Target", targetText(m) + (has(m.proposed_note) && m.target_status !== "set" ? ". Note, not a target: " + m.proposed_note : "")],
    ["Grading basis", has(m.grading_basis_missing) ? "Not supplied: " + m.grading_basis_missing : null],
    ["Bands", thresholdText(m)],
    ["Grading", m.status_reason && m.status_reason !== m.gap_reason ? m.status_reason : null],
    ["Last known", lk ? lk.display + " as of " + (lk.as_of || "unknown date") + ". Stale, shown for context only" : null],
    ["Baseline", base ? baselineText(base) : null],
    ["Query", m.source_type === "manual" ? null : (m.query_untested ? "Untested query: this value comes from SQL that has not been run and checked against the warehouse" : (m.tested ? "tested" : "not yet tested against the warehouse"))],
  ]));
  if (m.breakdown && Object.keys(m.breakdown).length) {
    inner.append(el("h4", { text: "Breakdown" }), kv(Object.entries(m.breakdown).map(([k, v]) => [k, String(v)])));
  }
  if (Array.isArray(m.coverage) && m.coverage.length) {
    inner.append(el("h4", { text: "Field coverage" }), coverageRows(m.coverage));
  }
  if (Array.isArray(m.details) && m.details.length) {
    inner.append(el("h4", { text: "Rows behind this number" }), rowsList(m.details));
  }
  if (Array.isArray(m.warnings) && m.warnings.length) {
    inner.append(el("h4", { text: "Warnings" }), el("ul", { class: "rows" }, m.warnings.map((w) => el("li", { text: w }))));
  }
  return el("details", { class: "how" }, el("summary", { text: "Source and how it is computed" }), inner);
}

/* A target that needs a parameter nobody has set is not a usable target, so the tile never
   shows it bare. It says which parameter is missing, in every state including "no data". */
function paramsNotSet(m) { return Array.isArray(m.target_parameters_not_set) ? m.target_parameters_not_set : []; }
function targetText(m) {
  if (m.target_status !== "set") return "not set";
  if (paramsNotSet(m).length) return "not set: " + m.target_not_set_reason + ". Stated part: " + m.target_display;
  return m.target_display;
}
/* The baseline is an estimate stated in round terms, so it is shown in round terms. */
function baselineText(base) {
  const amount = has(base.display) ? base.display : "about $" + Number(base.value).toLocaleString("en-US");
  return amount + " (" + (base.label || "estimate") + ")" + (has(base.period) ? ", " + base.period : "") +
    ". Not a target." + (has(base.basis) ? " Basis: " + base.basis + "." : "");
}

function metricBlock(m) {
  const none = m.value === null || m.value === undefined;
  const unset = paramsNotSet(m);
  const meta = el("div", { class: "metric-meta" },
    unset.length ? null : el("span", null, el("span", { class: "k", text: "Target " }), targetText(m)),
    trendNode(m),
    el("span", null, el("span", { class: "k", text: "As of " }), has(m.as_of) ? m.as_of : "no date"));
  const block = el("div", { class: "metric", "data-metric": m.id },
    el("div", { class: "metric-name", text: m.name }),
    el("div", { class: "metric-main" },
      el("span", { class: "value" + (none ? " none" : ""), text: valueText(m) }),
      chip(m.status),
      m.query_untested ? el("span", { class: "pill warn", "data-untested": "true", text: "Untested query" }) : null),
    meta);
  if (unset.length) {
    block.append(el("div", { class: "target-unset", "data-target-unset": "true" },
      el("strong", { text: "Target not set: " }),
      m.target_not_set_reason + ". The stated part (" + m.target_display + ") cannot be used until it is."));
  }
  if (has(m.grading_basis_missing)) {
    block.append(el("div", { class: "reason", "data-grading-missing": "true", text: "Cannot be graded yet: " + m.grading_basis_missing + "." }));
  }
  if (m.query_untested) {
    block.append(el("div", { class: "reason", text: "Untested query: the SQL behind this value has not been run and checked against the warehouse." }));
  }
  if (none && has(m.gap_reason)) {
    block.append(el("div", { class: "reason", text: (m.stale ? "Stale: " : "") + m.gap_reason + ". Source: " + m.source }));
  } else if (m.status === "not_graded" && has(m.status_reason) && !has(m.grading_basis_missing)) {
    block.append(el("div", { class: "reason", text: m.status_reason }));
  }
  block.append(howDetails(m));
  return block;
}

function drill(label, metrics) {
  if (!metrics.length) return null;
  return el("details", { class: "drill" },
    el("summary", { text: label + " (" + metrics.length + ")" }),
    el("div", { class: "inner" }, metrics.map(metricBlock)));
}

/* ---------- sections ---------- */
function renderHeader(snap) {
  byId("asof").textContent = "Snapshot " + snap.snapshot_date + " \u00b7 dictionary " + snap.dictionary_version +
    " \u00b7 " + snap.trend_history_points + " " + plural(snap.trend_history_points, "day", "days") + " of history";
  byId("foot-source").textContent = "Read from " + CONFIG.snapshotUrl + " and " + CONFIG.focusUrl + ". This page computes no metric; it only displays what those files hold.";
  const total = snap.metrics.length;
  const blind = snap.metrics.filter((m) => m.value === null || m.value === undefined).length;
  const banner = clear(byId("banner"));
  const stale = staleBanner("Snapshot", snap.snapshot_date);
  if (stale) {
    banner.append(stale);
    document.documentElement.setAttribute("data-stale", "true");   // app.css mutes every status chip
  } else {
    document.documentElement.removeAttribute("data-stale");
  }
  if (blind === total) {
    banner.append(el("div", { class: "banner" },
      el("strong", { text: "No live data yet" }),
      "All " + total + " metrics show no data. Nothing on this page is a measured number. Each tile names the source it is waiting for."));
  } else if (blind > 0) {
    banner.append(el("div", { class: "banner" },
      el("strong", { text: blind + " of " + total + " metrics have no data" }),
      "A metric with no data cannot show as off target. See Data quality for each one and its source."));
  }
  const counts = clear(byId("counts"));
  for (const s of STATUS_ORDER) {
    const n = (snap.status_counts || {})[s] || 0;
    if (n) counts.append(chip(s, n + " " + STATUS[s].toLowerCase()));
  }
}

function renderTeams(snap, metrics) {
  const tiles = clear(byId("tiles"));
  for (const team of snap.teams.filter((t) => t.id !== "company")) {
    const who = has(team.owner) ? "Owner: " + team.owner
      : "Owner not set" + (has(team.owner_proposed_note) ? " " + team.owner_proposed_note : "");
    const tile = el("article", { class: "card tile", "data-status": team.worst_status, "data-team": team.id },
      el("div", { class: "tile-head" },
        el("h3", { text: team.name }),
        chip(team.worst_status, (team.headline.length > 1 ? "Worst: " : "") + STATUS[team.worst_status]),
        el("span", { class: "who", text: who })),
      team.headline.map((id) => metricBlock(metrics[id])),
      drill("Supporting signals", team.supporting.map((id) => metrics[id])));
    tiles.append(tile);
  }
}

function progressBar(m) {
  if (m.value === null || m.value === undefined || !has(m.target) || m.target <= 0) return null;
  const pct = Math.max(0, Math.min(100, (100 * m.value) / (m.unit === "percent" ? 100 : m.target)));
  const bar = el("div", { class: "bar", role: "img", "aria-label": m.display + " against " + m.target_display },
    el("div", { class: "fill", "data-status": m.status, style: "width:" + pct.toFixed(1) + "%" }));
  let cap = m.display + " of " + m.target_display;
  if (m.unit === "percent") {
    bar.append(el("div", { class: "mark", style: "left:" + Math.min(100, m.target) + "%" }));
    cap = "Bar is 0 to 100%. Line marks the " + m.target_display + " target";
  }
  return el("div", null, bar, el("div", { class: "bar-cap", text: cap }));
}

function renderCompany(snap, metrics) {
  const host = clear(byId("company-strip"));
  const team = snap.teams.find((t) => t.id === "company");
  if (!team) { host.append(el("p", { class: "muted", text: "No company-goal metrics in this snapshot." })); return; }
  const strip = el("div", { class: "strip" });
  for (const id of team.headline) {
    const m = metrics[id];
    const block = metricBlock(m);
    const bar = progressBar(m);
    if (bar) block.insertBefore(bar, block.querySelector("details"));
    strip.append(el("div", { class: "card", "data-status": m.status }, block));
  }
  host.append(strip);
  const more = drill("Supporting signals: CARR split and CRM data completeness", team.supporting.map((id) => metrics[id]));
  if (more) host.append(el("div", { class: "card mt" }, more));
}

function renderOffPlan(snap, metrics) {
  const host = clear(byId("offplan-list"));
  const items = snap.off_plan || [];
  const total = snap.metrics.length;
  const blind = snap.metrics.filter((m) => m.value === null || m.value === undefined).length;
  const notGraded = snap.metrics.filter((m) => m.status === "target_not_set" || m.status === "not_graded").length;
  if (!items.length) {
    const card = el("div", { class: "card" }, el("p", { class: "empty", text: "Nothing off plan reported." }));
    if (blind) {
      card.append(el("p", { class: "reason", text: blind + " of " + total + " metrics have no data, so they cannot show as off plan. An empty list here is not a clean bill of health." }));
    }
    if (notGraded) {
      card.append(el("p", { class: "reason", text: notGraded + " " + plural(notGraded, "metric", "metrics") + " cannot be graded yet (target not set, or not graded)." }));
    }
    const log = metrics.ops_off_plan_items_open;
    if (log && (log.value === null || log.value === undefined) && has(log.gap_reason)) {
      card.append(el("p", { class: "reason", text: "Leaders' off-plan table: " + log.gap_reason + "." }));
    }
    host.append(card);
    return;
  }
  const list = el("div", { class: "list" });
  for (const it of items) {
    if (it.kind === "metric") {
      const m = metrics[it.metric_id] || {};
      list.append(el("div", { class: "card", "data-offplan": it.metric_id },
        el("div", { class: "item-head" }, el("span", { class: "item-title", text: it.what }), chip(it.status)),
        kv([
          ["Owner", ownerText(m)],
          ["Graded as", m.status_reason],
          ["Impact", it.impact || "Not entered by the owner"],
          ["Fix", it.fix || "Not entered by the owner"],
          ["Trend", trendNode(m)],
          ["As of", it.as_of],
          ["Source", it.source],
          ["Bands", it.threshold_status === "proposed" ? "Proposed, not agreed" : null],
        ])));
    } else {
      list.append(el("div", { class: "card", "data-offplan": it.item_id },
        el("div", { class: "item-head" },
          el("span", { class: "item-title", text: it.what }),
          el("span", { class: "pill", text: "Reported by owner" })),
        kv([
          ["Owner", it.owner],
          ["Team", (it.team || "").replace(/_/g, " ")],
          ["Impact", it.impact],
          ["Fix", it.fix + (has(it.fix_due_date) ? " (due " + it.fix_due_date + ")" : "")],
          ["Open", it.days_open + " " + plural(it.days_open, "day", "days") + ", since " + it.opened_date],
          ["As of", it.as_of],
          ["Source", it.source],
          ["Check", has(it.metric_id_warning) ? it.metric_id_warning : null],
        ])));
    }
  }
  host.append(list);
  if (blind) {
    host.append(el("p", { class: "reason", text: "Also: " + blind + " of " + total + " metrics have no data and cannot show as off plan." }));
  }
}

function sentences(list) {
  return (list || []).map((s) => el("span", { class: "sentence" }, el("span", { class: "tag " + s.tag, text: s.tag }), s.text));
}

function focusItem(item) {
  const jeff = item.owner.jeff_role === "personal"
    ? "Jeff acts: " + (JEFF_REASON[item.owner.jeff_reason] || item.owner.jeff_reason)
    : "Owner acts, Jeff checks in";
  return el("div", { class: "card focus-item", "data-rule": item.rule_id },
    el("div", { class: "item-head" }, el("span", { class: "item-title", text: (item.number ? item.number + ". " : "") + item.title })),
    el("div", { class: "tags" },
      el("span", { class: "pill", text: item.tier }),
      el("span", { class: "pill", text: "Rule " + item.rule_id }),
      el("span", { class: "pill", text: jeff }),
      item.basis === "absence_of_data" ? el("span", { class: "pill nodata", text: "No data: not a measured problem" }) : null),
    el("div", { class: "part" }, el("span", { class: "label", text: "Why" }), sentences(item.why)),
    el("div", { class: "part" }, el("span", { class: "label", text: "Owner" }), sentences(item.owner.sentences)),
    el("div", { class: "part" }, el("span", { class: "label", text: "Next action: " + (ACTION_LABEL[item.action.type] || item.action.type) }), sentences(item.action.sentences)),
    el("div", { class: "part" }, el("span", { class: "label", text: "What would change this" }), sentences(item.change)));
}

/* The short note (data/focus/<date>.md), shown as written. Handles only the markdown the
   engine writes: paragraphs, "## " headings, "- " and "1. " lists, **bold**. Text is set as
   text, never as HTML. */
function inlineMd(text) {
  return text.split("**").map((part, i) => (i % 2 ? el("strong", { text: part }) : part));
}
function noteFromMarkdown(md) {
  const box = el("div", { class: "note", "data-note": "short" });
  let para = [], list = null;
  const flushPara = () => { if (para.length) { box.append(el("p", null, inlineMd(para.join(" ")))); para = []; } };
  const flushList = () => { list = null; };
  for (const line of String(md || "").split("\n")) {
    const ordered = /^(\d+)\. (.*)$/.exec(line);
    if (line.startsWith("## ")) { flushPara(); flushList(); box.append(el("h4", { text: line.slice(3) })); }
    else if (line.startsWith("- ") || ordered) {
      const kind = ordered ? "ol" : "ul";
      if (para.length || !list || list.tagName.toLowerCase() !== kind) {
        flushPara();
        list = el(kind, ordered ? { start: ordered[1] } : null);
        box.append(list);
      }
      list.append(el("li", null, inlineMd(ordered ? ordered[2] : line.slice(2))));
    }
    else if (!line.trim()) { flushPara(); flushList(); }
    else { flushList(); para.push(line); }
  }
  flushPara();
  return box;
}

function renderFocus(focus, snap, error) {
  const host = clear(byId("focus-note"));
  if (!focus) {
    host.append(el("div", { class: "banner error" }, el("strong", { text: "No focus note found" }),
      "Expected " + CONFIG.focusUrl + (error ? " (" + error + ")" : "") + ". Run focus.py after snapshot.py."));
    return;
  }
  const stale = staleBanner("Focus note", focus.focus_date);
  if (stale) host.append(stale);
  if (focus.focus_date !== snap.snapshot_date) {
    host.append(el("div", { class: "banner error" }, el("strong", { text: "Focus note and snapshot are for different days" }),
      "Focus note: " + focus.focus_date + ". Snapshot: " + snap.snapshot_date + "."));
  }
  if (focus.failed) {
    const why = (focus.failure && focus.failure.reasons) || [];
    host.append(el("div", { class: "banner error", "data-focus-failed": "true" },
      el("strong", { text: "The focus note could not be produced" }),
      "It failed its own checks, so no recommendation is shown. This is a fault in the tool, not a quiet day.",
      why.length ? el("ul", { class: "rows" }, why.map((r) => el("li", { text: r }))) : null));
    return;
  }
  if (focus.markdown && has(focus.markdown.text)) {
    host.append(el("div", { class: "card note-card", "data-focus-short": "true", "aria-label": "Short note" },
      noteFromMarkdown(focus.markdown.text)));
    host.append(el("p", { class: "reason", text: "Above: the short note, as written to " + focus.markdown.file + ". Below: every item in full." }));
    host.append(el("h3", { class: "focus-full-h", text: "Every item in full" }));
  }
  if ((focus.headline || []).length) host.append(el("div", { class: "card" }, sentences(focus.headline)));
  for (const key of ["today", "week", "month"]) {
    const sec = focus.sections[key];
    const box = el("div", { class: "focus-section", "data-section": key }, el("h3", { text: sec.title + " (up to " + sec.cap + ")" }));
    if (!sec.items.length) {
      box.append(el("div", { class: "card" }, el("p", { class: "muted", text: key === "today" ? "Nothing needs you personally today." : "Nothing here." })));
    } else {
      box.append(el("div", { class: "list" }, sec.items.map(focusItem)));
    }
    host.append(box);
  }
  const extras = el("div", { class: "card mt" });
  if ((focus.not_shown || []).length) {
    extras.append(el("details", null,
      el("summary", { text: "Fired but over the section caps (" + focus.not_shown.length + ")" }),
      el("ul", { class: "rows" }, focus.not_shown.map((x) => el("li", { text: "Rank " + x.rank + ": " + x.title + " (rule " + x.rule_id + ")" })))));
  }
  if ((focus.not_recommended || []).length) {
    extras.append(el("details", null,
      el("summary", { text: "Looked at and not recommended (" + focus.not_recommended.length + ")" }),
      el("ul", { class: "rows" }, focus.not_recommended.map((x) => el("li", null, el("strong", { text: x.name + ": " + x.display + ". " }), sentences([x.reason]))))));
  }
  if ((focus.suppressed || []).length) {
    extras.append(el("details", null,
      el("summary", { text: "Folded into another item (" + focus.suppressed.length + ")" }),
      el("ul", { class: "rows" }, focus.suppressed.map((x) => el("li", { text: "Rule " + x.rule_id + ": " + x.reason })))));
  }
  if ((focus.rules_without_signal || []).length) {
    extras.append(el("details", null,
      el("summary", { text: "What the engine cannot raise yet (" + focus.rules_without_signal.length + ")" }),
      el("ul", { class: "rows" }, focus.rules_without_signal.map((x) => el("li", { text: x.what + ". " + x.needs })))));
  }
  extras.append(el("p", { class: "reason", text: "FACT is read from the snapshot. JUDGMENT is the engine's rule or reading; the rules are proposals. The engine sends nothing." }));
  host.append(extras);
}

function coverageRows(coverage) {
  const wrap = el("div");
  for (const c of coverage) {
    const label = c.field.replace(/_/g, " ");
    if (c.pct === null || c.pct === undefined) {
      wrap.append(el("div", { class: "cov-row" }, label + ": no data" + (has(c.gap_reason) ? " (" + c.gap_reason + ")" : "")));
      continue;
    }
    wrap.append(el("div", { class: "cov-row" },
      label + ": " + c.count + " of " + c.total + " (" + Number(c.pct).toFixed(1) + "%)",
      el("div", { class: "bar", role: "img", "aria-label": label + " " + Number(c.pct).toFixed(1) + " percent" },
        el("div", { class: "fill", style: "width:" + Math.max(0, Math.min(100, c.pct)).toFixed(1) + "%" }))));
  }
  return wrap;
}

function coveragePanel(title, p) {
  const card = el("div", { class: "card", "data-dq": title });
  card.append(el("h3", { text: title }));
  if (!p) { card.append(el("p", { class: "reason", text: "Not in this snapshot." })); return card; }
  const none = p.value === null || p.value === undefined;
  card.append(el("div", { class: "metric-main" },
    el("span", { class: "value" + (none ? " none" : ""), text: none ? "No data" : p.display }),
    chip(none ? "no_data" : "target_not_set", none ? (p.stale ? "Stale" : "No data") : "No target set")));
  if (none) card.append(el("p", { class: "reason", text: (p.gap_reason || "no value") + ". Source: " + p.source }));
  else card.append(el("p", { class: "reason", text: p.derivation + ". As of " + p.as_of + ". Source: " + p.source }));
  if (!none && Array.isArray(p.coverage) && p.coverage.length) card.append(coverageRows(p.coverage));
  if (!p.tested) card.append(el("p", { class: "reason", text: "Query not yet tested against the warehouse." }));
  return card;
}

function renderQuality(snap, focus) {
  const host = clear(byId("quality-panel"));
  const dq = snap.data_quality || {};
  const grid = el("div", { class: "dq-grid" });
  const total = snap.metrics.length;
  const noData = dq.no_data_metrics || [];

  const sources = el("div", { class: "card wide", "data-dq": "sources" }, el("h3", { text: "Freshness by source" }));
  for (const s of dq.sources || []) {
    const date = s.source_freshness || s.as_of;
    sources.append(el("div", { class: "source-row" },
      el("span", { class: "name", text: s.source }),
      el("span", { class: "muted", text: (has(date) ? "as of " + date : "no date") + " \u00b7 " + s.metrics.length + " " + plural(s.metrics.length, "metric", "metrics") }),
      chip(SOURCE_STATE_STATUS[s.state] || "no_data", SOURCE_STATE[s.state] || s.state)));
  }
  grid.append(sources);

  const crm = dq.crm_field_coverage || {};
  grid.append(coveragePanel("CRM fields on expansion deals", crm.expansion));
  grid.append(coveragePanel("CRM fields on late-stage deals", crm.late_stage));
  grid.append(coveragePanel("Supplier lead-time coverage", dq.lead_time_coverage));
  grid.append(coveragePanel("Reorder-point coverage", dq.reorder_point_coverage));

  const missing = el("div", { class: "card wide", "data-dq": "no-data" },
    el("h3", { text: "Metrics with no data: " + noData.length + " of " + total }));
  if (noData.length) {
    missing.append(el("details", { open: noData.length <= 6 },
      el("summary", { text: "Each one, with its source and reason" }),
      el("ul", { class: "rows" }, noData.map((g) => el("li", null,
        el("strong", { text: g.name }), " \u00b7 " + (g.reason || "no reason recorded") + " \u00b7 Source: " + g.source)))));
  } else {
    missing.append(el("p", { class: "reason", text: "Every metric has a current value." }));
  }
  const untested = dq.untested_queries || [];
  if (untested.length) {
    missing.append(el("p", { class: "reason", text: untested.length + " warehouse " + plural(untested.length, "query has", "queries have") + " not been run against the warehouse yet, so " + plural(untested.length, "its result", "their results") + " would carry a warning." }));
  }
  const warnings = (snap.gaps || []).filter((g) => g.kind === "warning" || g.kind === "table_error");
  if (warnings.length) {
    missing.append(el("details", null,
      el("summary", { text: "Warnings on the inputs (" + warnings.length + ")" }),
      el("ul", { class: "rows" }, warnings.map((g) => el("li", { text: g.name + ": " + g.reason })))));
  }
  const unset = snap.targets_not_set || [];
  if (unset.length) {
    missing.append(el("details", null,
      el("summary", { text: "Targets and parameters not set (" + unset.length + ")" }),
      el("ul", { class: "rows" }, unset.map((t) => el("li", { text: t.name + ": " + (t.label || t.what.replace(/_/g, " ")) + " not set" + (has(t.proposed_note) ? ". Note: " + t.proposed_note : "") })))));
  }
  grid.append(missing);

  const lc = focus && focus.last_checked;
  if (lc) {
    grid.append(el("div", { class: "card wide lastknown", "data-dq": "last-checked" },
      el("h3", { text: lc.label }),
      el("p", { class: "reason", text: (lc.use || "Context only.") + (has(lc.reverify_attempt) ? " " + lc.reverify_attempt : "") }),
      el("ul", null, lc.facts.map((f) => el("li", null, el("strong", { text: f.topic + ": " }), f.text + (has(f.source) ? " (Source: " + f.source + ")" : "")))),
      el("p", { class: "reason", text: "Source, unless an item names its own: " + lc.source })));
  }
  host.append(grid);
}

/* ---------- load and go ---------- */
async function loadJson(url) {
  try {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) return { data: null, error: "HTTP " + res.status };
    return { data: await res.json(), error: null };
  } catch (err) {
    return { data: null, error: String((err && err.message) || err) };
  }
}

async function main() {
  const [snapRes, focusRes] = await Promise.all([loadJson(CONFIG.snapshotUrl), loadJson(CONFIG.focusUrl)]);
  const snap = snapRes.data;
  if (!snap || !Array.isArray(snap.metrics)) {
    byId("asof").textContent = "No snapshot";
    clear(byId("banner")).append(el("div", { class: "banner error" },
      el("strong", { text: "No snapshot could be read" }),
      "Expected " + CONFIG.snapshotUrl + (snapRes.error ? " (" + snapRes.error + ")" : "") +
      ". Run snapshot.py, and open this page through serve.py rather than as a file."));
    return;
  }
  const metrics = {};
  for (const m of snap.metrics) metrics[m.id] = m;
  renderHeader(snap);
  renderTeams(snap, metrics);
  renderCompany(snap, metrics);
  renderOffPlan(snap, metrics);
  renderFocus(focusRes.data, snap, focusRes.error);
  renderQuality(snap, focusRes.data);
  document.documentElement.setAttribute("data-ready", "true");
}

main();
