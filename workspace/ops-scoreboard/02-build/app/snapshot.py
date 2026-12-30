#!/usr/bin/env python3
"""Daily snapshot for the 2027 Ops Scoreboard.

Usage:
    python3 snapshot.py --date YYYY-MM-DD [--root PATH]

Reads   <root>/metrics.yaml
        <root>/data/raw/<date>/<metric_id>.json   (dropped by a runner with warehouse access)
        <root>/manual/<table>.csv                 (manual entry)
        <root>/data/snapshots/*.json              (earlier dates only, for trend)
Writes  <root>/data/snapshots/<date>.json
        <root>/data/latest.json                   (copy of the newest snapshot by date)

Rules enforced here:
  - No value is ever invented. Missing, malformed or stale input gives value null,
    display "no data", the source named and a gap logged.
  - A target that is not set is reported as "target not set"; the proposed_note text
    is passed through as text only and never used as a target.
  - Every value carries a derivation string showing how it was computed.
  - No network, no credentials, no writes outside <root>/data.
  - Same inputs and same --date give byte-identical output (no wall-clock time is stored).

Python standard library + PyYAML only.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import sys

import yaml

STATUSES = ("green", "yellow", "red", "no_data", "target_not_set", "not_graded")
TIERS = ("headline", "supporting", "company_goal", "data_quality")
METRIC_STATUSES = ("live", "partial", "manual")
DIRECTIONS = ("higher_better", "lower_better", "neutral")
TARGET_STATUSES = ("set", "not_set")
THRESHOLD_STATUSES = ("proposed", "derived_from_stated_target", "not_set")
UNITS = ("percent", "usd", "count", "days")
COLUMN_TYPES = ("text", "date", "month", "number", "integer", "bool", "enum")
RAW_REQUIRED_KEYS = ("metric_id", "ran_at", "source", "source_freshness", "rows", "provenance")

# Every metric entry must carry every one of these keys (value may be null where allowed).
REQUIRED_METRIC_FIELDS = (
    "id", "team", "tier", "name", "owner", "definition", "formula", "unit", "direction",
    "source", "refresh", "stale_after_days", "target", "target_status", "thresholds",
    "threshold_status", "status", "query", "tested", "catalog_draft", "compute",
)

NO_DATA = "no data"
TARGET_NOT_SET = "target not set"
NOT_GRADED = "not graded"
# Worst first. not_graded (value and target both present, no agreed way to grade) sits between
# target_not_set and green: it is not a problem signal, but it is not a pass either.
STATUS_RANK = {"red": 0, "yellow": 1, "no_data": 2, "target_not_set": 3, "not_graded": 4, "green": 5}
# Why a metric has no value. Machine-readable twin of gap_reason, read by focus.py and the UI.
GAP_CODES = ("table_error", "table_empty", "not_computable", "raw_missing", "raw_rejected",
             "raw_unusable", "stale", "parameter_not_set")
# Plain words for threshold_status, used in any text a reader sees. The code stays in the
# threshold_status field for programs.
THRESHOLD_WORDS = {
    "proposed": "bands proposed, not agreed",
    "derived_from_stated_target": "band taken from the stated target, not yet signed off",
    "not_set": "no bands set",
}
UNTESTED_QUERY = "untested query"


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def parse_date(text):
    """Return a date from 'YYYY-MM-DD' or an ISO timestamp, else None."""
    if isinstance(text, dt.datetime):
        return text.date()
    if isinstance(text, dt.date):
        return text
    if not isinstance(text, str):
        return None
    m = re.match(r"^\s*(\d{4})-(\d{2})-(\d{2})", text)
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def iso(d):
    return d.isoformat() if d else None


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def clean_number(x):
    """Round for storage; return ints as ints."""
    x = round(float(x), 4)
    return int(x) if x == int(x) else x


def format_value(value, unit):
    if value is None:
        return NO_DATA
    if unit == "percent":
        return "%.1f%%" % value
    if unit == "usd":
        return ("-" if value < 0 else "") + "$" + format(abs(value), ",.0f")
    if unit == "days":
        return "%g days" % value
    return "%g" % value


def latest_by(rows, key_fn):
    """Keep one row per key: the one with the latest as_of (later file row wins ties)."""
    best = {}
    for r in rows:
        k = key_fn(r)
        if k not in best or r["as_of"] >= best[k]["as_of"]:
            best[k] = r
    return [best[k] for k in sorted(best, key=lambda x: str(x))]


def max_as_of(rows):
    dates = [r["as_of"] for r in rows if r.get("as_of")]
    return max(dates) if dates else None


# ---------------------------------------------------------------------------
# dictionary loading and validation
# ---------------------------------------------------------------------------

def load_dictionary(root):
    with open(os.path.join(root, "metrics.yaml"), "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def validate_dictionary(d, root=None):
    """Return a list of problems; empty list means the dictionary is valid."""
    errs = []
    if not isinstance(d, dict):
        return ["metrics.yaml is not a mapping"]
    for key in ("version", "period", "teams", "manual_tables", "metrics"):
        if key not in d:
            errs.append("top level: missing '%s'" % key)
    if errs:
        return errs
    period = d["period"]
    if not parse_date(period.get("start")) or not parse_date(period.get("end")):
        errs.append("period.start and period.end must be YYYY-MM-DD strings")
    if "statuses" in d and sorted(d["statuses"]) != sorted(STATUSES):
        errs.append("statuses must list exactly: %s" % ", ".join(STATUSES))
    team_ids = [t.get("id") for t in d["teams"]]
    tables = d["manual_tables"]
    for tname, spec in tables.items():
        names = [c.get("name") for c in spec.get("columns", [])]
        if names[-2:] != ["owner", "as_of"]:
            errs.append("manual table %s: last two columns must be owner, as_of" % tname)
        for c in spec.get("columns", []):
            if c.get("type") not in COLUMN_TYPES:
                errs.append("manual table %s.%s: bad type %r" % (tname, c.get("name"), c.get("type")))
            if c.get("type") == "enum" and not c.get("values"):
                errs.append("manual table %s.%s: enum needs values" % (tname, c.get("name")))
            if not c.get("description"):
                errs.append("manual table %s.%s: description missing" % (tname, c.get("name")))
        if not spec.get("file"):
            errs.append("manual table %s: file missing" % tname)
    seen = set()
    for m in d["metrics"]:
        mid = m.get("id", "<no id>")
        for f in REQUIRED_METRIC_FIELDS:
            if f not in m:
                errs.append("%s: missing field '%s'" % (mid, f))
        if mid in seen:
            errs.append("%s: duplicate id" % mid)
        seen.add(mid)
        if any(f not in m for f in REQUIRED_METRIC_FIELDS):
            continue
        if not re.match(r"^[a-z][a-z0-9_]*$", str(mid)):
            errs.append("%s: id must be lower snake case" % mid)
        if m["team"] not in team_ids:
            errs.append("%s: unknown team %r" % (mid, m["team"]))
        if m["tier"] not in TIERS:
            errs.append("%s: bad tier %r" % (mid, m["tier"]))
        if m["unit"] not in UNITS:
            errs.append("%s: bad unit %r" % (mid, m["unit"]))
        if m["direction"] not in DIRECTIONS:
            errs.append("%s: bad direction %r" % (mid, m["direction"]))
        if m["status"] not in METRIC_STATUSES:
            errs.append("%s: bad status %r" % (mid, m["status"]))
        if m["target_status"] not in TARGET_STATUSES:
            errs.append("%s: bad target_status %r" % (mid, m["target_status"]))
        if m["threshold_status"] not in THRESHOLD_STATUSES:
            errs.append("%s: bad threshold_status %r" % (mid, m["threshold_status"]))
        if m["owner"] is None and m.get("owner_status") != "not_set":
            errs.append("%s: owner is null but owner_status is not 'not_set'" % mid)
        for f in ("name", "definition", "formula", "refresh"):
            if not isinstance(m[f], str) or not m[f].strip():
                errs.append("%s: %s must be non-empty text" % (mid, f))
        if not is_number(m["stale_after_days"]) or m["stale_after_days"] < 0:
            errs.append("%s: stale_after_days must be a number >= 0" % mid)
        if m["tested"] not in (True, False) or m["catalog_draft"] not in (True, False):
            errs.append("%s: tested and catalog_draft must be booleans" % mid)
        # targets
        if m["target_status"] == "not_set":
            if m["target"] is not None:
                errs.append("%s: target_status not_set but target is not null" % mid)
            if m["thresholds"] is not None or m["threshold_status"] != "not_set":
                errs.append("%s: no target, so thresholds must be null / not_set" % mid)
        else:
            if not is_number(m["target"]):
                errs.append("%s: target_status set but target is not a number" % mid)
            if not m.get("target_basis"):
                errs.append("%s: a set target needs target_basis (where it is stated)" % mid)
            th = m["thresholds"]
            if not isinstance(th, dict) or not is_number(th.get("green")) or "yellow" not in th:
                errs.append("%s: thresholds need numeric green and a yellow key (null allowed)" % mid)
            elif th["yellow"] is not None and not is_number(th["yellow"]):
                errs.append("%s: thresholds.yellow must be a number or null" % mid)
            if m["threshold_status"] == "not_set":
                errs.append("%s: target is set, threshold_status cannot be not_set" % mid)
            if m["direction"] == "neutral":
                errs.append("%s: a metric with a target cannot be direction neutral" % mid)
        ssd = m.get("source_stale_after_days")
        if ssd is not None and (not is_number(ssd) or ssd < 0):
            errs.append("%s: source_stale_after_days must be null or a number >= 0" % mid)
        for pname, p in (m.get("parameters") or {}).items():
            if p.get("status") not in TARGET_STATUSES:
                errs.append("%s: parameter %s has bad status" % (mid, pname))
            if p.get("status") == "not_set" and p.get("value") is not None:
                errs.append("%s: parameter %s is not_set but has a value" % (mid, pname))
        # source
        src = m["source"]
        if not isinstance(src, dict) or src.get("type") not in ("warehouse", "manual", "catalog") \
                or not src.get("label"):
            errs.append("%s: source needs type (warehouse|manual|catalog) and label" % mid)
            continue
        # compute / status / query coherence
        comp = m["compute"] or {}
        kind = comp.get("kind")
        if kind == "manual":
            if m["status"] != "manual":
                errs.append("%s: compute.kind manual requires status manual" % mid)
            if comp.get("table") not in tables:
                errs.append("%s: unknown manual table %r" % (mid, comp.get("table")))
            if comp.get("function") not in MANUAL_FUNCTIONS:
                errs.append("%s: unknown manual function %r" % (mid, comp.get("function")))
            if m["query"] is not None:
                errs.append("%s: manual metric must have query: null" % mid)
        elif kind in ("raw_scalar", "raw_ratio"):
            if m["status"] == "manual":
                errs.append("%s: raw compute cannot have status manual" % mid)
            if m.get("catalog_governed"):
                if m["query"] is not None:
                    errs.append("%s: catalog_governed metric must have query: null" % mid)
            else:
                if not m["query"]:
                    errs.append("%s: live/partial metric needs a query file" % mid)
                elif m["query"] != "queries/%s.sql" % mid:
                    errs.append("%s: query must be queries/%s.sql" % (mid, mid))
                elif root and not os.path.isfile(os.path.join(root, m["query"])):
                    errs.append("%s: query file %s not found" % (mid, m["query"]))
                if "query_verified" not in m:
                    errs.append("%s: metric with a query needs query_verified" % mid)
                if m["status"] == "live" and not (m.get("query_verified") and m["tested"]):
                    errs.append("%s: status live requires query_verified and tested" % mid)
        else:
            errs.append("%s: unknown compute.kind %r" % (mid, kind))
        if m["catalog_draft"] and m["status"] != "live":
            errs.append("%s: catalog_draft is only for live metrics" % mid)
        if m.get("catalog_confirmed"):
            errs.append("%s: catalog entries are never confirmed from this file" % mid)
        grade = m.get("grade")
        if grade and (grade.get("kind") != "plan_to_date" or grade.get("table") not in tables):
            errs.append("%s: bad grade block" % mid)
    for t in d["teams"]:
        for mid in t.get("headline", []):
            if mid not in seen:
                errs.append("team %s: headline metric %s not defined" % (t.get("id"), mid))
    return errs


# ---------------------------------------------------------------------------
# manual tables
# ---------------------------------------------------------------------------

def _parse_cell(raw, col):
    """Return (value, error). Empty optional cells give (None, None)."""
    text = (raw or "").strip()
    name, ctype = col["name"], col["type"]
    if text == "":
        if col.get("required"):
            return None, "%s is required" % name
        return None, None
    if ctype == "text":
        return text, None
    if ctype == "date":
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", text) or not parse_date(text):
            return None, "%s must be YYYY-MM-DD" % name
        return parse_date(text), None
    if ctype == "month":
        if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", text):
            return None, "%s must be YYYY-MM" % name
        return text, None
    if ctype in ("number", "integer"):
        try:
            num = float(text)
        except ValueError:
            return None, "%s must be a plain number (no $ or commas)" % name
        if not is_number(num):
            return None, "%s must be a finite number" % name
        if ctype == "integer" and num != int(num):
            return None, "%s must be a whole number" % name
        return clean_number(num), None
    if ctype == "bool":
        low = text.lower()
        if low in ("yes", "y", "true"):
            return True, None
        if low in ("no", "n", "false"):
            return False, None
        return None, "%s must be yes or no" % name
    if ctype == "enum":
        low = text.lower()
        if low not in col["values"]:
            return None, "%s must be one of %s" % (name, ", ".join(col["values"]))
        return low, None
    return None, "%s has unknown type %s" % (name, ctype)


def load_manual_table(root, name, spec, snap_date):
    """Load and validate one manual CSV.

    Returns dict: file, exists, error (table unusable), rows (valid, as_of <= snap_date),
    warnings (rejected rows), future_rows (count ignored because as_of is after snap_date).
    """
    path = os.path.join(root, spec["file"])
    out = {"name": name, "file": spec["file"], "exists": False, "error": None,
           "rows": [], "warnings": [], "future_rows": 0}
    if not os.path.isfile(path):
        out["error"] = "file %s not found" % spec["file"]
        return out
    out["exists"] = True
    expected = [c["name"] for c in spec["columns"]]
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        try:
            header = [h.strip() for h in next(reader)]
        except StopIteration:
            out["error"] = "%s is empty (no header row)" % spec["file"]
            return out
        if header != expected:
            out["error"] = "%s header does not match metrics.yaml (expected: %s)" % (
                spec["file"], ",".join(expected))
            return out
        for line_no, cells in enumerate(reader, start=2):
            if not any((c or "").strip() for c in cells):
                continue
            if len(cells) != len(expected):
                out["warnings"].append("%s row %d rejected: %d cells, expected %d" % (
                    spec["file"], line_no, len(cells), len(expected)))
                continue
            row, problems = {"_line": line_no}, []
            for col, cell in zip(spec["columns"], cells):
                value, err = _parse_cell(cell, col)
                if err:
                    problems.append(err)
                row[col["name"]] = value
            if problems:
                out["warnings"].append("%s row %d rejected: %s" % (
                    spec["file"], line_no, "; ".join(problems)))
                continue
            if row["as_of"] > snap_date:
                out["future_rows"] += 1
                continue
            out["rows"].append(row)
    return out


# ---------------------------------------------------------------------------
# manual computations
# Each takes (rows, ctx) and returns a dict with any of:
#   value, derivation, gap_reason, breakdown, details, warnings, as_of_rows,
#   param_unset (name of an unset parameter that blocks the computation)
# value None + gap_reason = no data. Never return a made-up value.
# ---------------------------------------------------------------------------

# What each manual number is, in words, for the reason shown when it is impossible.
# Every number column of every manual table is listed: none of them can be below zero.
# (Headcount OVER BASELINE can be negative, but that is a difference this file computes;
# the headcount rows themselves cannot be.)
NON_NEGATIVE_COLUMNS = {
    "paid_amount_usd": "an amount paid",
    "close_business_days": "a number of days",
    "amount_usd": "a dollar amount",
    "headcount": "a headcount",
    "value": "this measure",
    "plan_total_carr_usd": "a plan figure",
}
# Manual functions whose RESULT may rightly be below zero.
MAY_BE_NEGATIVE = ("headcount_over_baseline",)


def impossible_manual(rows, column, ctx, percent=False):
    """Gap for manual cells that cannot be true: a negative, or a percent over 100.

    `rows` are the rows a computation is about to use. Returns None when all are possible,
    else a result dict with no value and a reason naming the file, the row and the column.
    The same rule as for query results: an impossible number is never shown and never
    silently left out of a sum.
    """
    bad = []
    for r in sorted(rows, key=lambda r: r["_line"]):
        v = r.get(column)
        if v is None:
            continue
        if v < 0:
            bad.append("row %d, column %s is %g, and %s cannot be negative" % (
                r["_line"], column, v, NON_NEGATIVE_COLUMNS.get(column, "this number")))
        elif percent and v > 100:
            bad.append("row %d, column %s is %g, outside 0 to 100 for a percent" % (r["_line"], column, v))
    if not bad:
        return None
    return {"gap_reason": "manual value rejected: %s %s. Correct the entry; no value is shown until then" % (
        ctx["table_file"], "; ".join(bad))}


def _in_period(d, ctx):
    return d is not None and ctx["period_start"] <= d <= ctx["period_end"]


def _deployment_state(rows, ctx):
    snap = ctx["snap_date"]
    deps = [r for r in latest_by(rows, lambda r: r["deployment_id"]) if _in_period(r["contracted_date"], ctx)]
    out = []
    for r in deps:
        delivered = r["delivered_date"] if r["delivered_date"] and r["delivered_date"] <= snap else None
        late = (delivered is not None and delivered > r["contracted_date"]) or \
               (delivered is None and r["contracted_date"] < snap)
        due = delivered is not None or r["contracted_date"] < snap
        out.append({"row": r, "delivered": delivered, "late": late, "due": due})
    return out


def m_on_time_deployments(rows, ctx):
    state = _deployment_state(rows, ctx)
    due = [s for s in state if s["due"]]
    if not due:
        return {"gap_reason": "no deployments with a contracted date in %s to %s are due or delivered as of %s (%d in the table for the period)" % (
            iso(ctx["period_start"]), iso(ctx["period_end"]), iso(ctx["snap_date"]), len(state))}
    on_time = [s for s in due if not s["late"]]
    value = 100.0 * len(on_time) / len(due)
    return {
        "value": value,
        "derivation": "%d on time / %d due x 100 = %.1f%%. Due = delivered, or contracted date before %s. On time = delivered on or before contracted date. Deployments with contracted date in %s to %s." % (
            len(on_time), len(due), value, iso(ctx["snap_date"]), iso(ctx["period_start"]), iso(ctx["period_end"])),
        "details": [{"deployment_id": s["row"]["deployment_id"], "customer": s["row"]["customer"],
                     "site": s["row"]["site"], "contracted_date": iso(s["row"]["contracted_date"]),
                     "delivered_date": iso(s["delivered"]), "late_reason": s["row"]["late_reason"],
                     "owner": s["row"]["owner"]} for s in due if s["late"]],
        "as_of_rows": [s["row"] for s in state],
    }


def m_delivered_paid_revenue(rows, ctx):
    snap = ctx["snap_date"]
    deps = latest_by(rows, lambda r: r["deployment_id"])
    if not deps:
        return {"gap_reason": "no deployments entered"}
    bad = impossible_manual(deps, "paid_amount_usd", ctx)
    if bad:
        return bad
    paid = [r for r in deps
            if r["delivered_date"] and r["delivered_date"] <= snap
            and r["paid_date"] and r["paid_date"] <= snap and _in_period(r["paid_date"], ctx)
            and r["paid_amount_usd"] is not None]
    value = sum(r["paid_amount_usd"] for r in paid)
    return {
        "value": value,
        "derivation": "Sum of paid_amount_usd over %d delivered-and-paid deployments (of %d entered) with paid date in %s to %s and on or before %s." % (
            len(paid), len(deps), iso(ctx["period_start"]), iso(ctx["period_end"]), iso(snap)),
        "as_of_rows": deps,
    }


def m_deployments_late_parts(rows, ctx):
    state = _deployment_state(rows, ctx)
    if not state:
        return {"gap_reason": "no deployments with a contracted date in %s to %s entered" % (
            iso(ctx["period_start"]), iso(ctx["period_end"]))}
    late = [s for s in state if s["late"]]
    parts = [s for s in late if s["row"]["late_reason"] == "parts"]
    no_reason = [s for s in late if not s["row"]["late_reason"]]
    if no_reason:
        # A late deployment with no reason could be late for parts. Counting it as "not parts"
        # would show a number that may be wrong, so no number is shown until the reason is entered.
        ids = ", ".join(s["row"]["deployment_id"] for s in no_reason)
        return {
            "gap_reason": "%d late deployment(s) have no late_reason, so the count late for parts cannot be stated: %s. Enter a late_reason for each in manual/deployments.csv" % (
                len(no_reason), ids),
            "details": [{"deployment_id": s["row"]["deployment_id"], "customer": s["row"]["customer"],
                         "site": s["row"]["site"], "contracted_date": iso(s["row"]["contracted_date"]),
                         "delivered_date": iso(s["delivered"]), "late_reason": None,
                         "owner": s["row"]["owner"]} for s in no_reason],
            "as_of_rows": [s["row"] for s in state],
        }
    out = {
        "value": len(parts),
        "derivation": "%d late deployments with late_reason = parts, of %d late and %d in the period as of %s." % (
            len(parts), len(late), len(state), iso(ctx["snap_date"])),
        "details": [{"deployment_id": s["row"]["deployment_id"], "customer": s["row"]["customer"],
                     "site": s["row"]["site"], "contracted_date": iso(s["row"]["contracted_date"]),
                     "delivered_date": iso(s["delivered"]), "owner": s["row"]["owner"]} for s in parts],
        "as_of_rows": [s["row"] for s in state],
    }
    return out


def m_would_recommend_share(rows, ctx):
    answered = [r for r in rows if r["response_date"] <= ctx["snap_date"]]
    by_site = {}
    for r in answered:
        k = (r["customer"].lower(), r["site"].lower())
        if k not in by_site or (r["response_date"], r["as_of"]) >= (by_site[k]["response_date"], by_site[k]["as_of"]):
            by_site[k] = r
    sites = list(by_site.values())
    if not sites:
        return {"gap_reason": "no would-recommend responses entered"}
    yes = [r for r in sites if r["would_recommend"]]
    value = 100.0 * len(yes) / len(sites)
    return {
        "value": value,
        "derivation": "%d sites whose latest answer is yes / %d sites with an answer x 100 = %.1f%%. Sites with no answer are not counted; no deployed-site list is wired in." % (
            len(yes), len(sites), value),
        "as_of_rows": sites,
    }


def m_robots_ready_early(rows, ctx):
    snap = ctx["snap_date"]
    robots = [r for r in latest_by(rows, lambda r: r["robot_id"]) if _in_period(r["committed_ship_date"], ctx)]
    if not robots:
        return {"gap_reason": "no robots with a committed ship date in %s to %s entered" % (
            iso(ctx["period_start"]), iso(ctx["period_end"]))}
    lead = ctx["params"].get("ready_lead_days")
    if lead is None:
        return {"param_unset": "ready_lead_days", "as_of_rows": robots}
    due, on_time = [], []
    for r in robots:
        deadline = r["committed_ship_date"] - dt.timedelta(days=lead)
        ready = r["ready_date"] if r["ready_date"] and r["ready_date"] <= snap else None
        if ready is not None or deadline < snap:
            due.append(r)
            if ready is not None and ready <= deadline:
                on_time.append(r)
    if not due:
        return {"gap_reason": "no robots are ready or past their ready deadline as of %s (%d entered)" % (
            iso(snap), len(robots)), "as_of_rows": robots}
    value = 100.0 * len(on_time) / len(due)
    return {
        "value": value,
        "derivation": "%d ready on time / %d due x 100 = %.1f%%. Deadline = committed ship date - %g days. Due = ready, or deadline before %s." % (
            len(on_time), len(due), value, lead, iso(snap)),
        "as_of_rows": robots,
    }


def _no_rows(rows, ctx):
    return [r for r in latest_by(rows, lambda r: r["no_id"]) if r["opened_date"] <= ctx["snap_date"]]


def m_expansion_lost_to_quality(rows, ctx):
    snap = ctx["snap_date"]
    nos = [r for r in _no_rows(rows, ctx) if _in_period(r["opened_date"], ctx)]
    if not nos:
        return {"gap_reason": "no site 'no' entries opened in %s to %s; an empty log cannot be told apart from an unkept one" % (
            iso(ctx["period_start"]), iso(ctx["period_end"]))}
    product = [r for r in nos if r["reason"] == "product"]
    breaches, pending = [], 0
    for r in product:
        limit = r["opened_date"] + dt.timedelta(days=30)
        done = r["rca_completed_date"] if (r["root_cause"] and r["corrective_action"]
                                           and r["corrective_action_owner"] and r["rca_completed_date"]
                                           and r["rca_completed_date"] <= snap) else None
        if done is not None and done <= limit:
            continue
        if done is None and snap <= limit:
            pending += 1
            continue
        breaches.append({"no_id": r["no_id"], "customer": r["customer"], "site": r["site"],
                         "opened_date": iso(r["opened_date"]), "days_open": (snap - r["opened_date"]).days,
                         "rca_completed_date": iso(done), "owner": r["owner"]})
    return {
        "value": len(breaches),
        "derivation": "%d product-caused entries without root cause + owned corrective action inside 30 days, of %d product-caused (%d still inside their 30 days) and %d entries opened in the period." % (
            len(breaches), len(product), pending, len(nos)),
        "details": breaches,
        "as_of_rows": nos,
    }


def m_site_no_open(rows, ctx):
    snap = ctx["snap_date"]
    nos = _no_rows(rows, ctx)
    if not nos:
        return {"gap_reason": "no site 'no' entries; an empty log cannot be told apart from an unkept one"}
    open_rows = [r for r in nos if not r["closed_date"] or r["closed_date"] > snap]
    breakdown = {}
    for r in open_rows:
        breakdown[r["reason"]] = breakdown.get(r["reason"], 0) + 1
    return {
        "value": len(open_rows),
        "derivation": "%d open of %d entries logged as of %s. Open = no closed date on or before the snapshot date." % (
            len(open_rows), len(nos), iso(snap)),
        "breakdown": breakdown,
        "details": [{"no_id": r["no_id"], "customer": r["customer"], "site": r["site"], "reason": r["reason"],
                     "owner": r["owner"], "opened_date": iso(r["opened_date"]),
                     "days_open": (snap - r["opened_date"]).days} for r in open_rows],
        "as_of_rows": nos,
    }


def m_carrier_mod_gates_off_schedule(rows, ctx):
    snap = ctx["snap_date"]
    gates = latest_by(rows, lambda r: r["gate_id"])
    if not gates:
        return {"gap_reason": "no carrier-modification gates entered"}
    off = []
    for r in gates:
        held = r["actual_date"] if r["actual_date"] and r["actual_date"] <= snap else None
        passed = held is not None and r["result"] == "pass"
        why = None
        if held is not None and r["result"] == "fail":
            why = "failed"
        elif passed and held > r["planned_date"]:
            why = "passed late"
        elif not passed and r["planned_date"] < snap:
            why = "past planned date, no pass recorded"
        if why:
            off.append({"gate_id": r["gate_id"], "gate_name": r["gate_name"], "planned_date": iso(r["planned_date"]),
                        "actual_date": iso(held), "why": why, "owner": r["owner"]})
    return {
        "value": len(off),
        "derivation": "%d of %d gates failed, passed late, or are past planned date without a pass as of %s." % (
            len(off), len(gates), iso(snap)),
        "details": off,
        "as_of_rows": gates,
    }


def m_close_days(rows, ctx):
    periods = latest_by(rows, lambda r: r["period"])
    if not periods:
        return {"gap_reason": "no month-end close entered"}
    last = max(periods, key=lambda r: r["period"])
    bad = impossible_manual([last], "close_business_days", ctx)
    if bad:
        return bad
    return {
        "value": last["close_business_days"],
        "derivation": "close_business_days for %s, the latest period entered (entered by %s)." % (last["period"], last["owner"]),
        "as_of_rows": [last],
    }


def m_commitment_cash_check(rows, ctx):
    snap = ctx["snap_date"]
    cms = [r for r in latest_by(rows, lambda r: r["commitment_id"])
           if _in_period(r["signed_date"], ctx) and r["signed_date"] <= snap]
    if not cms:
        return {"gap_reason": "no commitments signed in %s to %s entered" % (
            iso(ctx["period_start"]), iso(ctx["period_end"]))}
    bad = impossible_manual(cms, "amount_usd", ctx)
    if bad:
        return bad
    limit = ctx["params"].get("commitment_threshold_usd")
    if limit is None:
        return {"param_unset": "commitment_threshold_usd", "as_of_rows": cms}
    over = [r for r in cms if r["amount_usd"] > limit]
    if not over:
        return {"gap_reason": "no logged commitments over $%s (%d logged)" % (format(limit, ",.0f"), len(cms)),
                "as_of_rows": cms}
    checked = [r for r in over if r["cash_checked"] and r["cash_check_date"] and r["cash_check_date"] <= r["signed_date"]]
    value = 100.0 * len(checked) / len(over)
    return {
        "value": value,
        "derivation": "%d cash-checked on or before signing / %d commitments over $%s x 100 = %.1f%%. Logged commitments only." % (
            len(checked), len(over), format(limit, ",.0f"), value),
        "details": [{"commitment_id": r["commitment_id"], "description": r["description"],
                     "amount_usd": r["amount_usd"], "signed_date": iso(r["signed_date"]), "owner": r["owner"]}
                    for r in over if r not in checked],
        "as_of_rows": cms,
    }


def _headcount(rows, category):
    cat = [r for r in rows if r["category"] == category]
    base = latest_by([r for r in cat if r["is_baseline"]], lambda r: r["team"].lower())
    cur = latest_by([r for r in cat if not r["is_baseline"]], lambda r: r["team"].lower())
    return base, cur


def m_headcount_over_baseline(rows, ctx):
    base, cur = _headcount(rows, "other")
    bad = impossible_manual(base + cur, "headcount", ctx)
    if bad:
        return bad
    if not base:
        return {"gap_reason": "start-of-year headcount baseline not entered"}
    if not cur:
        return {"gap_reason": "baseline entered but no current headcount rows (is_baseline = no)", "as_of_rows": base}
    cur_teams = {r["team"].lower() for r in cur}
    missing = sorted(r["team"] for r in base if r["team"].lower() not in cur_teams)
    if missing:
        return {"gap_reason": "current headcount missing for team(s) with a baseline: %s" % ", ".join(missing),
                "as_of_rows": base + cur}
    base_teams = {r["team"].lower() for r in base}
    extra = sorted(r["team"] for r in cur if r["team"].lower() not in base_teams)
    if extra:
        # Without a baseline row the whole team would count as "over baseline". That is a
        # number nobody entered, so no number is shown.
        return {"gap_reason": "team(s) with a current headcount row but no baseline row: %s. Headcount over baseline cannot be stated until each has a start-of-year baseline row (is_baseline = yes)" % ", ".join(extra),
                "as_of_rows": base + cur}
    b, c = sum(r["headcount"] for r in base), sum(r["headcount"] for r in cur)
    out = {
        "value": c - b,
        "derivation": "Current %g - baseline %g = %+g, excluding field technicians. Latest row per team; %d team(s)." % (
            c, b, c - b, len(cur)),
        "breakdown": {r["team"]: r["headcount"] for r in cur},
        "as_of_rows": base + cur,
    }
    return out


def m_field_technicians(rows, ctx):
    base, cur = _headcount(rows, "field_technician")
    bad = impossible_manual(base + cur, "headcount", ctx)
    if bad:
        return bad
    if not cur:
        return {"gap_reason": "no current field-technician headcount rows (is_baseline = no)", "as_of_rows": base}
    c = sum(r["headcount"] for r in cur)
    text = "Sum of latest field_technician headcount per team = %g (%d team(s))." % (c, len(cur))
    if base:
        text += " Start-of-year baseline entered: %g." % sum(r["headcount"] for r in base)
    else:
        text += " No start-of-year baseline entered."
    return {"value": c, "derivation": text, "breakdown": {r["team"]: r["headcount"] for r in cur},
            "as_of_rows": base + cur}


def _open_off_plan(rows, snap):
    items = [r for r in latest_by(rows, lambda r: r["item_id"]) if r["opened_date"] <= snap]
    open_items = [r for r in items if r["status"] == "open" and not (r["closed_date"] and r["closed_date"] <= snap)]
    return items, open_items


def m_off_plan_items_open(rows, ctx):
    items, open_items = _open_off_plan(rows, ctx["snap_date"])
    if not items:
        return {"gap_reason": "no off-plan items entered; leader plans are due Jan 8, and an empty table is not the same as nothing off plan"}
    breakdown = {}
    for r in open_items:
        breakdown[r["team"]] = breakdown.get(r["team"], 0) + 1
    return {
        "value": len(open_items),
        "derivation": "%d open of %d off-plan items entered as of %s." % (len(open_items), len(items), iso(ctx["snap_date"])),
        "breakdown": breakdown,
        "as_of_rows": items,
    }


def m_expedite_spend(rows, ctx):
    snap = ctx["snap_date"]
    entries = [r for r in latest_by(rows, lambda r: r["entry_id"])
               if _in_period(r["spend_date"], ctx) and r["spend_date"] <= snap]
    if not entries:
        return {"gap_reason": "no expedite spend entered for %s to %s; an empty table is not the same as zero spend" % (
            iso(ctx["period_start"]), iso(ctx["period_end"]))}
    bad = impossible_manual(entries, "amount_usd", ctx)
    if bad:
        return bad
    breakdown = {}
    for r in entries:
        key = r["reason"].strip().lower()
        breakdown[key] = clean_number(breakdown.get(key, 0) + r["amount_usd"])
    return {
        "value": sum(r["amount_usd"] for r in entries),
        "derivation": "Sum of amount_usd over %d entries with spend date in %s to %s and on or before %s, grouped by reason." % (
            len(entries), iso(ctx["period_start"]), iso(ctx["period_end"]), iso(snap)),
        "breakdown": breakdown,
        "as_of_rows": entries,
    }


def m_inventory_measure(rows, ctx):
    measure = ctx["compute"]["measure"]
    picked = [r for r in rows if r["measure"] == measure]
    if not picked:
        return {"gap_reason": "no %s entered" % measure}
    last = max(picked, key=lambda r: (r["as_of"], r["_line"]))
    bad = impossible_manual([last], "value", ctx, percent=ctx["metric"]["unit"] == "percent")
    if bad:
        return bad
    text = "Latest %s entry, as of %s. Method: %s." % (measure, iso(last["as_of"]), last["method"])
    if last["scope"]:
        text += " Scope: %s." % last["scope"]
    return {"value": last["value"], "derivation": text, "as_of_rows": [last]}


MANUAL_FUNCTIONS = {
    "on_time_deployments": m_on_time_deployments,
    "delivered_paid_revenue": m_delivered_paid_revenue,
    "deployments_late_parts": m_deployments_late_parts,
    "would_recommend_share": m_would_recommend_share,
    "robots_ready_early": m_robots_ready_early,
    "expansion_lost_to_quality": m_expansion_lost_to_quality,
    "site_no_open": m_site_no_open,
    "carrier_mod_gates_off_schedule": m_carrier_mod_gates_off_schedule,
    "close_days": m_close_days,
    "commitment_cash_check": m_commitment_cash_check,
    "headcount_over_baseline": m_headcount_over_baseline,
    "field_technicians": m_field_technicians,
    "off_plan_items_open": m_off_plan_items_open,
    "expedite_spend": m_expedite_spend,
    "inventory_measure": m_inventory_measure,
}


# ---------------------------------------------------------------------------
# raw (warehouse / catalog) results
# ---------------------------------------------------------------------------

def load_raw(root, date_str, metric):
    """Return (payload, error). payload None + error None means the file is absent."""
    rel = os.path.join("data", "raw", date_str, metric["id"] + ".json")
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        return None, None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
    except (ValueError, OSError) as exc:
        return None, "%s is not readable JSON (%s)" % (rel, exc.__class__.__name__)
    if not isinstance(payload, dict):
        return None, "%s is not a JSON object" % rel
    missing = [k for k in RAW_REQUIRED_KEYS if k not in payload]
    if missing:
        return None, "%s is missing key(s): %s" % (rel, ", ".join(missing))
    if payload["metric_id"] != metric["id"]:
        return None, "%s has metric_id %r, expected %r" % (rel, payload["metric_id"], metric["id"])
    if not isinstance(payload["rows"], list) or not all(isinstance(r, dict) for r in payload["rows"]):
        return None, "%s: rows must be a list of objects" % rel
    if not isinstance(payload["source"], str) or not payload["source"].strip():
        return None, "%s: source must name where the rows came from" % rel
    if not parse_date(payload["ran_at"]):
        return None, "%s: ran_at must be an ISO date or timestamp" % rel
    if metric.get("catalog_governed"):
        prov = payload["provenance"]
        if not isinstance(prov, dict) or not str(prov.get("catalog_metric") or "").strip():
            return None, "%s: catalog-governed metric needs provenance.catalog_metric naming the Slip-OS catalog metric used" % rel
    return payload, None


def compute_raw(metric, payload):
    comp = metric["compute"]
    rows = payload["rows"]
    if len(rows) != 1:
        return {"gap_reason": "raw file has %d rows; exactly 1 expected" % len(rows)}
    row = rows[0]
    if comp["kind"] == "raw_scalar":
        v = row.get(comp["field"])
        if not is_number(v):
            return {"gap_reason": "raw row has no numeric '%s' (query returned null or the field is missing)" % comp["field"]}
        if v < 0:
            return {"gap_reason": "query result rejected: '%s' is negative (%g), which this metric cannot be" % (comp["field"], v)}
        if metric["unit"] == "percent" and v > 100:
            return {"gap_reason": "query result rejected: '%s' is %g, outside 0 to 100 for a percent" % (comp["field"], v)}
        return {"value": v, "derivation": "Field %s from the query result, as returned." % comp["field"]}
    num, den = row.get(comp["numerator"]), row.get(comp["denominator"])
    if not is_number(num) or not is_number(den):
        return {"gap_reason": "raw row needs numeric '%s' and '%s'" % (comp["numerator"], comp["denominator"])}
    if num < 0 or den < 0:
        return {"gap_reason": "query result rejected: '%s' (%g) or '%s' (%g) is negative" % (
            comp["numerator"], num, comp["denominator"], den)}
    if den == 0:
        return {"gap_reason": "denominator '%s' is 0, so no share can be computed" % comp["denominator"]}
    if num > den:
        return {"gap_reason": "query result rejected: '%s' (%g) is greater than '%s' (%g), so the share would be over 100%%" % (
            comp["numerator"], num, comp["denominator"], den)}
    scale = comp.get("scale", 100)
    value = scale * num / den
    out = {"value": value,
           "derivation": "%s %g / %s %g x %g = %.1f" % (comp["numerator"], num, comp["denominator"], den, scale, value)}
    coverage = []
    for label, field in (comp.get("coverage_fields") or {}).items():
        cnt = row.get(field)
        if is_number(cnt) and (cnt < 0 or cnt > den):
            coverage.append({"field": label, "count": None, "total": den, "pct": None,
                             "gap_reason": "query result rejected: '%s' is %g, outside 0 to %g" % (field, cnt, den)})
        elif is_number(cnt):
            coverage.append({"field": label, "count": cnt, "total": den, "pct": clean_number(100.0 * cnt / den),
                             "derivation": "%s %g / %s %g x 100" % (field, cnt, comp["denominator"], den)})
        else:
            coverage.append({"field": label, "count": None, "total": den, "pct": None,
                             "gap_reason": "query result has no numeric '%s'" % field})
    if coverage:
        out["coverage"] = coverage
    return out


# ---------------------------------------------------------------------------
# status, trend
# ---------------------------------------------------------------------------

def evaluate_thresholds(value, direction, thresholds):
    """green / yellow / red for a value. thresholds = {green: n, yellow: n or None}."""
    green, yellow = thresholds["green"], thresholds.get("yellow")
    if direction == "lower_better":
        if value <= green:
            return "green"
        if yellow is not None and value <= yellow:
            return "yellow"
        return "red"
    if value >= green:
        return "green"
    if yellow is not None and value >= yellow:
        return "yellow"
    return "red"


def load_prior_snapshots(root, snap_date):
    """Snapshots dated strictly before snap_date, oldest first."""
    folder = os.path.join(root, "data", "snapshots")
    out = []
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        m = re.match(r"^(\d{4}-\d{2}-\d{2})\.json$", name)
        if not m or parse_date(m.group(1)) is None or parse_date(m.group(1)) >= snap_date:
            continue
        try:
            with open(os.path.join(folder, name), "r", encoding="utf-8") as fh:
                snap = json.load(fh)
        except (ValueError, OSError):
            continue
        values = {}
        for entry in snap.get("metrics", []):
            if is_number(entry.get("value")):
                values[entry["id"]] = entry["value"]
        out.append((m.group(1), values))
    return out


def compute_trend(metric, value, prior):
    """up | down | flat | none. Needs today's value and one earlier snapshot value."""
    none = {"trend": "none", "trend_vs": None, "trend_good": None}
    if value is None:
        return none
    for date_str, values in reversed(prior):
        if metric["id"] in values:
            prev = values[metric["id"]]
            tol = metric.get("trend_flat_tolerance", 0)
            if abs(value - prev) <= tol:
                trend = "flat"
            else:
                trend = "up" if value > prev else "down"
            good = None
            if trend != "flat" and metric["direction"] != "neutral":
                good = (trend == "up") == (metric["direction"] == "higher_better")
            return {"trend": trend, "trend_vs": {"date": date_str, "value": prev}, "trend_good": good}
    return none


# ---------------------------------------------------------------------------
# one metric
# ---------------------------------------------------------------------------

def target_fields(metric):
    out = {"target": None, "target_status": metric["target_status"], "target_display": TARGET_NOT_SET,
           "proposed_note": metric.get("proposed_note")}
    if metric["target_status"] == "set":
        out["target"] = metric["target"]
        out["target_display"] = format_value(metric["target"], metric["unit"])
        if metric.get("target_kind") == "floor":
            out["target_display"] += " floor"
        if metric.get("target_due"):
            out["target_display"] += " by " + metric["target_due"]
    # A target that leans on a parameter nobody has set is not a usable target. Say which
    # parameter, in every state (including "no data"), so the tile never shows a bare target.
    unset = []
    for pname, p in (metric.get("parameters") or {}).items():
        if p.get("status") == "not_set":
            unset.append({"name": pname, "label": p.get("label") or pname.replace("_", " "),
                          "proposed_note": p.get("proposed_note")})
    out["target_parameters_not_set"] = unset
    out["target_not_set_reason"] = None
    if unset:
        bits = ["%s%s" % (u["label"], " (source prompt shows %s, which is not a decision)" % u["proposed_note"]
                          if u["proposed_note"] else "") for u in unset]
        out["target_not_set_reason"] = "; ".join(bits)
    return out


def build_metric(metric, ctx):
    """Return the snapshot entry for one metric."""
    snap = ctx["snap_date"]
    comp = metric["compute"]
    entry = {
        "id": metric["id"], "team": metric["team"], "tier": metric["tier"], "name": metric["name"],
        "owner": metric["owner"], "owner_status": metric.get("owner_status", "set"),
        "owner_proposed_note": metric.get("owner_proposed_note"),
        "unit": metric["unit"], "direction": metric["direction"],
        "metric_status": metric["status"], "tested": metric["tested"],
        "source": metric["source"]["label"], "source_type": metric["source"]["type"],
        "thresholds": metric["thresholds"], "threshold_status": metric["threshold_status"],
        "stale_after_days": metric["stale_after_days"],
        "source_stale_after_days": metric.get("source_stale_after_days"),
        "value": None, "display": NO_DATA, "status": "no_data", "status_reason": None,
        "as_of": None, "source_freshness": None, "stale": False, "last_known": None,
        "derivation": None, "gap_reason": None, "gap_code": None, "warnings": [],
    }
    entry.update(target_fields(metric))
    entry["query_untested"] = False
    entry["grading_basis_missing"] = None
    if metric.get("grade"):
        plan_now = plan_to_date(ctx["tables"][metric["grade"]["table"]], snap)
        if plan_now["value"] is None:
            entry["grading_basis_missing"] = "plan-to-date not supplied (%s), so progress against the target cannot be graded" % plan_now["gap_reason"]
    if metric.get("baseline"):
        entry["baseline"] = metric["baseline"]
    params = {k: p.get("value") for k, p in (metric.get("parameters") or {}).items()}
    if metric.get("parameters"):
        entry["parameters"] = metric["parameters"]

    result, as_of, freshness, gap_code = {}, None, None, None
    if comp["kind"] == "manual":
        table = ctx["tables"][comp["table"]]
        entry["warnings"].extend(table["warnings"])
        if table["future_rows"]:
            entry["warnings"].append("%d row(s) in %s ignored: as_of is after %s" % (
                table["future_rows"], table["file"], iso(snap)))
        if table["error"]:
            result = {"gap_reason": table["error"]}
            gap_code = "table_error"
        elif not table["rows"]:
            result = {"gap_reason": "%s has no usable rows on or before %s" % (table["file"], iso(snap))}
            gap_code = "table_empty"
        else:
            gap_code = "not_computable"
            fn = MANUAL_FUNCTIONS[comp["function"]]
            result = fn(table["rows"], dict(ctx, params=params, compute=comp, metric=metric,
                                            table_file=table["file"]))
            as_of = max_as_of(result.get("as_of_rows") or [])
            freshness = as_of
    else:
        payload, err = load_raw(ctx["root"], ctx["date_str"], metric)
        if err:
            result = {"gap_reason": "raw file rejected: " + err}
            gap_code = "raw_rejected"
        elif payload is None:
            result = {"gap_reason": "no query result at data/raw/%s/%s.json" % (ctx["date_str"], metric["id"])}
            gap_code = "raw_missing"
        else:
            gap_code = "raw_unusable"
            entry["source"] = payload["source"]
            entry["provenance"] = payload["provenance"]
            as_of = parse_date(payload["ran_at"])
            freshness = parse_date(payload["source_freshness"])
            row0 = payload["rows"][0] if len(payload["rows"]) == 1 else {}
            if freshness is None and parse_date(row0.get("source_freshness")):
                freshness = parse_date(row0.get("source_freshness"))
            if freshness is None:
                entry["warnings"].append("source_freshness not supplied by the runner")
            if not metric["tested"]:
                entry["warnings"].append("query is marked tested: false in metrics.yaml")
            if metric.get("query_verified") is False:
                entry["warnings"].append("query is marked query_verified: false in metrics.yaml (column names were placeholders)")
            if as_of > snap:
                # A result dated after the snapshot date cannot be a reading of that day.
                result = {"gap_reason": "query result rejected: ran_at is %s, after the snapshot date %s" % (iso(as_of), iso(snap))}
                as_of, freshness = None, None
            else:
                result = compute_raw(metric, payload)

    entry["warnings"].extend(result.get("warnings") or [])
    entry["as_of"] = iso(as_of)
    entry["source_freshness"] = iso(freshness)
    for extra in ("breakdown", "details", "coverage"):
        if result.get(extra) is not None:
            entry[extra] = result[extra]

    value = result.get("value")
    if value is not None and metric["unit"] == "percent" and not 0 <= value <= 100:
        result = dict(result, gap_reason="computed value %g is outside 0 to 100 for a percent; rejected, not shown" % value)
        value = None
    if value is not None and comp["kind"] == "manual" and value < 0 and comp["function"] not in MAY_BE_NEGATIVE:
        # Backstop. Each manual computation rejects the negative cells it reads (impossible_manual);
        # this catches a negative result that reached here some other way.
        result = dict(result, gap_reason="computed value %g is negative, which this metric cannot be; rejected, not shown" % value)
        value = None
    # "Untested query": the value came from one of our own SQL files that nobody has run
    # against the warehouse (tested: false) or whose column names are placeholders.
    untested = comp["kind"] != "manual" and bool(metric.get("query")) and \
        (not metric["tested"] or metric.get("query_verified") is False)
    if value is not None:
        value = clean_number(value)
        # Staleness. stale_after_days is judged on as_of (manual: latest row date; raw: when the
        # query ran). source_stale_after_days, where set, is judged on source_freshness as well.
        checks = [("as_of", as_of, metric["stale_after_days"])]
        if metric.get("source_stale_after_days") is not None and comp["kind"] != "manual":
            checks.append(("source_freshness", freshness, metric["source_stale_after_days"]))
        problem, judged_on = None, None
        for label, when, limit in checks:
            if when is None:
                problem = "freshness unknown: no %s date supplied, so the value cannot be shown as current" % label
                break
            if (snap - when).days > limit:
                judged_on = when
                problem = "stale: %s is %s, %d days before %s; limit is %g days" % (
                    label, iso(when), (snap - when).days, iso(snap), limit)
                break
        if problem:
            entry["stale"] = True
            entry["gap_reason"] = problem
            entry["last_known"] = {"value": value, "display": format_value(value, metric["unit"]),
                                   "as_of": iso(judged_on), "derivation": result.get("derivation"),
                                   "query_untested": untested}
            value = None

    if value is None:
        if result.get("param_unset"):
            name = result["param_unset"]
            spec = (metric.get("parameters") or {}).get(name, {})
            note = spec.get("proposed_note")
            entry["status"] = "target_not_set"
            entry["display"] = TARGET_NOT_SET
            # Plain words for the reader; the parameter's own name stays in gap_parameter.
            entry["gap_parameter"] = name
            entry["gap_reason"] = "cannot be computed: %s is not set%s" % (
                spec.get("label") or name.replace("_", " "),
                " (source prompt shows %s, which is not a decision)" % note if note else "")
            entry["status_reason"] = entry["gap_reason"]
            entry["gap_kind"] = "parameter_not_set"
            entry["gap_code"] = "parameter_not_set"
        else:
            entry["gap_reason"] = entry["gap_reason"] or result.get("gap_reason") or "no value could be computed"
            entry["gap_kind"] = "stale" if entry["stale"] else "no_data"
            entry["gap_code"] = "stale" if entry["stale"] else gap_code
        entry.update(compute_trend(metric, None, ctx["prior"]))
        return entry

    entry["value"] = value
    entry["display"] = format_value(value, metric["unit"])
    entry["derivation"] = result.get("derivation")
    entry["query_untested"] = untested
    entry.update(compute_trend(metric, value, ctx["prior"]))

    if metric["target_status"] != "set":
        entry["status"] = "target_not_set"
        entry["status_reason"] = "target not set" + (": " + metric["proposed_note"] if metric.get("proposed_note") else "")
        return entry

    grade = metric.get("grade")
    if grade:
        plan = plan_to_date(ctx["tables"][grade["table"]], snap)
        entry["plan_to_date"] = plan
        if plan["value"] is None:
            # Value and target both exist; what is missing is an agreed basis for grading.
            entry["status"] = "not_graded"
            entry["status_reason"] = "not graded: plan-to-date not supplied (%s); year-end target %s is shown but progress cannot be graded" % (
                plan["gap_reason"], entry["target_display"])
            return entry
        pct = clean_number(100.0 * value / plan["value"])
        entry["pct_of_plan"] = pct
        entry["status"] = evaluate_thresholds(pct, "higher_better", metric["thresholds"])
        entry["status_reason"] = "%.1f%% of plan-to-date (%s for %s)" % (
            pct, format_value(plan["value"], metric["unit"]), plan["month"])
        return entry

    entry["status"] = evaluate_thresholds(value, metric["direction"], metric["thresholds"])
    entry["status_reason"] = "%s vs target %s (%s)" % (
        entry["display"], entry["target_display"], THRESHOLD_WORDS[metric["threshold_status"]])
    return entry


def plan_to_date(table, snap):
    month = snap.strftime("%Y-%m")
    out = {"value": None, "month": month, "source": "manual entry (%s)" % table["file"], "as_of": None, "gap_reason": None}
    if table["error"]:
        out["gap_reason"] = table["error"]
        return out
    rows = [r for r in table["rows"] if r["month"] == month]
    if not rows:
        out["gap_reason"] = "no plan row for %s in %s" % (month, table["file"])
        return out
    last = max(rows, key=lambda r: (r["as_of"], r["_line"]))
    if last["plan_total_carr_usd"] <= 0:
        out["gap_reason"] = "plan for %s is not above zero (%s row %d, column plan_total_carr_usd is %g)" % (
            month, table["file"], last["_line"], last["plan_total_carr_usd"])
        return out
    out.update({"value": last["plan_total_carr_usd"], "as_of": iso(last["as_of"]), "owner": last["owner"]})
    return out


# ---------------------------------------------------------------------------
# whole snapshot
# ---------------------------------------------------------------------------

def build_off_plan(entries, tables, snap, warnings=None):
    """Off-plan list. `warnings`, if given, collects problems with the leaders' items."""
    known = {e["id"] for e in entries}
    by_metric = {}
    table = tables.get("off_plan_items")
    manual_items = []
    if table and not table["error"]:
        _, open_items = _open_off_plan(table["rows"], snap)
        for r in open_items:
            item = {"kind": "manual_item", "item_id": r["item_id"], "team": r["team"], "metric_id": r["metric_id"],
                    "owner": r["owner"], "what": r["what_slipped"], "impact": r["impact"], "fix": r["fix"],
                    "fix_due_date": iso(r["fix_due_date"]), "opened_date": iso(r["opened_date"]),
                    "days_open": (snap - r["opened_date"]).days, "as_of": iso(r["as_of"]),
                    "source": "manual entry (%s)" % table["file"], "metric_id_known": None}
            manual_items.append(item)
            if r["metric_id"]:
                item["metric_id_known"] = r["metric_id"] in known
                if not item["metric_id_known"]:
                    # Listed all the same, but it cannot be linked to a metric or routed by one.
                    item["metric_id_warning"] = "metric_id '%s' is not a metric in metrics.yaml, so this item is listed but is not linked to any metric" % r["metric_id"]
                    if warnings is not None:
                        warnings.append({"item_id": r["item_id"], "team": r["team"], "owner": r["owner"],
                                         "source": item["source"], "reason": item["metric_id_warning"]})
                    continue
                by_metric.setdefault(r["metric_id"], []).append(item)
    out = []
    for e in entries:
        if e["status"] not in ("red", "yellow"):
            continue
        linked = by_metric.get(e["id"], [])
        out.append({
            "kind": "metric", "metric_id": e["id"], "team": e["team"], "owner": e["owner"],
            "status": e["status"], "what": "%s: %s vs target %s" % (e["name"], e["display"], e["target_display"]),
            "impact": "; ".join(i["impact"] for i in linked) or None,
            "fix": "; ".join(i["fix"] for i in linked) or None,
            "impact_fix_note": None if linked else "no impact or fix entered by the owner in manual/off_plan_items.csv",
            "linked_items": [i["item_id"] for i in linked],
            "trend": e["trend"], "as_of": e["as_of"], "source": e["source"], "threshold_status": e["threshold_status"],
        })
    out.sort(key=lambda x: (STATUS_RANK[x["status"]], x["metric_id"]))
    return out + manual_items


def build_data_quality(entries, by_id_metric):
    sources = {}
    for e in entries:
        s = sources.setdefault(e["source"], {"source": e["source"], "source_type": e["source_type"], "metrics": [],
                                             "as_of": None, "source_freshness": None, "states": set()})
        s["metrics"].append(e["id"])
        for k in ("as_of", "source_freshness"):
            if e[k] and (s[k] is None or e[k] > s[k]):
                s[k] = e[k]
        s["states"].add("stale" if e["stale"] else ("no_data" if e["value"] is None and e.get("gap_kind") != "parameter_not_set" else "fresh"))
    source_list = []
    for name in sorted(sources):
        s = sources[name]
        states = s.pop("states")
        s["state"] = "stale" if "stale" in states else ("fresh" if "fresh" in states else "no_data")
        if states == {"fresh", "no_data"}:
            s["state"] = "partial"
        s["freshness_display"] = s["source_freshness"] or s["as_of"] or NO_DATA
        source_list.append(s)

    def panel(key):
        for e in entries:
            if by_id_metric[e["id"]].get("dq_panel") == key:
                return {"metric_id": e["id"], "name": e["name"], "value": e["value"], "display": e["display"],
                        "coverage": e.get("coverage"), "as_of": e["as_of"], "source": e["source"],
                        "source_freshness": e["source_freshness"], "stale": e["stale"],
                        "derivation": e["derivation"], "gap_reason": e["gap_reason"], "tested": e["tested"]}
        return None

    return {
        "sources": source_list,
        "crm_field_coverage": {"expansion": panel("crm_expansion"), "late_stage": panel("crm_late_stage")},
        "lead_time_coverage": panel("lead_time_coverage"),
        "reorder_point_coverage": panel("reorder_point_coverage"),
        "no_data_metrics": [{"metric_id": e["id"], "name": e["name"], "tier": e["tier"], "owner": e["owner"],
                             "source": e["source"], "reason": e["gap_reason"], "code": e.get("gap_code")}
                            for e in entries if e["value"] is None],
        "untested_queries": sorted(m["id"] for m in by_id_metric.values() if m["query"] and not m["tested"]),
    }


def build_snapshot(root, date_str):
    snap = parse_date(date_str)
    if snap is None or iso(snap) != date_str:
        raise ValueError("--date must be YYYY-MM-DD")
    try:
        dictionary = load_dictionary(root)
    except OSError as exc:
        raise ValueError("cannot read metrics.yaml under %s (%s)" % (root, exc.__class__.__name__))
    except yaml.YAMLError as exc:
        raise ValueError("metrics.yaml is not valid YAML: %s" % exc)
    errors = validate_dictionary(dictionary, root)
    if errors:
        raise ValueError("metrics.yaml is invalid:\n  " + "\n  ".join(errors))
    tables = {name: load_manual_table(root, name, spec, snap)
              for name, spec in dictionary["manual_tables"].items()}
    ctx = {
        "root": root, "date_str": date_str, "snap_date": snap,
        "period_start": parse_date(dictionary["period"]["start"]),
        "period_end": parse_date(dictionary["period"]["end"]),
        "tables": tables, "prior": load_prior_snapshots(root, snap),
    }
    entries = [build_metric(m, ctx) for m in dictionary["metrics"]]
    by_id = {e["id"]: e for e in entries}
    by_id_metric = {m["id"]: m for m in dictionary["metrics"]}

    teams = []
    for t in dictionary["teams"]:
        comps = [by_id[i] for i in t["headline"]]
        teams.append({
            "id": t["id"], "name": t["name"], "owner": t["owner"], "owner_status": t.get("owner_status", "set"),
            "owner_proposed_note": t.get("owner_proposed_note"), "headline": t["headline"],
            "worst_status": min((c["status"] for c in comps), key=lambda s: STATUS_RANK[s]),
            "supporting": [e["id"] for e in entries if e["team"] == t["id"] and e["id"] not in t["headline"]],
        })

    gaps = []
    for e in entries:
        if e["value"] is None:
            gaps.append({"metric_id": e["id"], "name": e["name"], "tier": e["tier"], "team": e["team"],
                         "owner": e["owner"], "source": e["source"], "kind": e.get("gap_kind", "no_data"),
                         "reason": e["gap_reason"]})
        for w in e["warnings"]:
            gaps.append({"metric_id": e["id"], "name": e["name"], "tier": e["tier"], "team": e["team"],
                         "owner": e["owner"], "source": e["source"], "kind": "warning", "reason": w})
    for name in sorted(tables):
        t = tables[name]
        if t["error"]:
            gaps.append({"metric_id": None, "name": "manual table " + name, "tier": None, "team": None, "owner": None,
                         "source": "manual entry (%s)" % t["file"], "kind": "table_error", "reason": t["error"]})

    off_plan_warnings = []
    off_plan = build_off_plan(entries, tables, snap, off_plan_warnings)
    for w in off_plan_warnings:
        gaps.append({"metric_id": None, "name": "Off-plan item %s" % w["item_id"], "tier": None, "team": w["team"],
                     "owner": w["owner"], "source": w["source"], "kind": "warning", "reason": w["reason"]})

    targets_not_set = []
    for m in dictionary["metrics"]:
        if m["target_status"] == "not_set":
            targets_not_set.append({"metric_id": m["id"], "name": m["name"], "what": "target", "label": "target",
                                    "proposed_note": m.get("proposed_note")})
        for pname, p in (m.get("parameters") or {}).items():
            if p.get("status") == "not_set":
                targets_not_set.append({"metric_id": m["id"], "name": m["name"], "what": pname,
                                        "label": p.get("label") or pname.replace("_", " "),
                                        "proposed_note": p.get("proposed_note")})

    counts = {s: 0 for s in STATUSES}
    for e in entries:
        counts[e["status"]] += 1

    return {
        "snapshot_date": date_str,
        "dictionary_version": dictionary["version"],
        "period": dictionary["period"],
        "status_counts": counts,
        "teams": teams,
        "metrics": entries,
        "off_plan": off_plan,
        "data_quality": build_data_quality(entries, by_id_metric),
        "gaps": gaps,
        "targets_not_set": targets_not_set,
        "trend_history_points": len(ctx["prior"]) + 1,
    }


def write_snapshot(root, snapshot):
    folder = os.path.join(root, "data", "snapshots")
    os.makedirs(folder, exist_ok=True)
    text = json.dumps(snapshot, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    path = os.path.join(folder, snapshot["snapshot_date"] + ".json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    # latest.json is always the newest snapshot by date, so re-running an old date never moves it back.
    dated = sorted(n for n in os.listdir(folder) if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", n))
    latest_path = os.path.join(root, "data", "latest.json")
    with open(os.path.join(folder, dated[-1]), "r", encoding="utf-8") as src, \
            open(latest_path, "w", encoding="utf-8") as dst:
        dst.write(src.read())
    return path, latest_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write the daily Ops Scoreboard snapshot.")
    parser.add_argument("--date", required=True, help="snapshot date, YYYY-MM-DD")
    parser.add_argument("--root", default=os.path.dirname(os.path.abspath(__file__)),
                        help="app folder holding metrics.yaml, manual/ and data/ (default: this script's folder)")
    args = parser.parse_args(argv)
    try:
        snapshot = build_snapshot(os.path.abspath(args.root), args.date)
    except ValueError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    path, latest = write_snapshot(os.path.abspath(args.root), snapshot)
    c = snapshot["status_counts"]
    print("snapshot %s: %d metrics | green %d, yellow %d, red %d, no data %d, target not set %d, not graded %d | %d gaps" % (
        snapshot["snapshot_date"], len(snapshot["metrics"]), c["green"], c["yellow"], c["red"],
        c["no_data"], c["target_not_set"], c["not_graded"], len(snapshot["gaps"])))
    print("wrote %s" % path)
    print("wrote %s" % latest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
