#!/usr/bin/env python3
"""Validation of the scoreboard pipeline: the 50 iterations of brief v2, Task 5b (S01 to S50),
plus the scenarios added after the two reviews for the defects they found (S51 onward).

Usage:
    python3 validate.py                              run every scenario, print one line each, totals
    python3 validate.py --only S07 [--only S12]      run some
    python3 validate.py --json PATH                  also write the full results as JSON
    python3 validate.py --notes-dir DIR              also save each scenario's note, snapshot and
                                                     focus JSON to DIR (for validation/measure_notes.js)
    python3 validate.py --materialize S48 --out DIR  build one scenario's root at DIR and leave it
                                                     there (for: python3 serve.py --root DIR)

Each scenario in tests/scenarios/ is SYNTHETIC input plus an expected result that was written by
hand, worked out from the rules, not produced by running the engine. One iteration is:

    build a throwaway root  ->  snapshot.py (each date)  ->  focus.py  ->  compare with `expect`

snapshot.py and focus.py are run as separate processes with --root, exactly as a scheduler would.

On top of each scenario's own expectations, the same invariants are checked on every run
(see INVARIANTS). They are written here independently of focus.py's own self-check.

Safety: scenario roots are temp folders outside the app. Every file under the app's real data/
and manual/ is hashed before and after; any difference is a failure and exit code 1.

What a pass proves: given these inputs, the code computes the values, statuses, trends,
off-plan list and focus priorities the scenario author expected, and prints no number it was
not given. What it does not prove: that any real Slip number is right. No real data is used.
The expectations were written by the same builder who wrote the engine and they encode the
engine's own design, so a pass shows the code does what its author intended, not that the
intent is right.

Exit code: 0 all passed and real data untouched; 1 otherwise; 2 bad arguments or scenario files.
Python standard library + PyYAML only.
"""
import argparse
import copy
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import yaml

APP = os.path.dirname(os.path.abspath(__file__))
SCENARIOS = os.path.join(APP, "tests", "scenarios")
BASES = os.path.join(APP, "tests", "scenario_bases")
SYN_SOURCE = "SYNTHETIC SCENARIO (not a real source)"
SECTIONS = ("today", "week", "month")
CORE_IDS = ["S%02d" % i for i in range(1, 51)]      # the 50 iterations of brief v2

INVARIANTS = {
    "I1": "note is within the hard character cap, and its estimated height (plus the safety margin) is within one phone screen, as plain markdown and in the panel. One exception (v3, fix G2): a note with two Today items, both in full, may be over one screen if it says so (fits_one_screen false, height recorded), every later item is a title line and nothing optional was added",
    "I2": "section caps hold: today <= 2, week <= 3, month <= 3",
    "I3": "every item has why, owner, action and change in the JSON; every sentence is tagged FACT or JUDGMENT; why has a FACT; item 1 and every Today item is in full in the note, each with its own Why, Owner, Do and Change line, each starting with a tag",
    "I4": "a number in an item's FACT sentence is in the snapshot entry of a metric that item cites (or its off-plan or open-target rows), a count of rows in such an entry, or a snapshot header count; a number in a JUDGMENT sentence or a title is in the rules file; no other line of the note holds a number",
    "I5": "every Today item is one Jeff acts on personally, for one of the three allowed reasons",
    "I6": "the engine sends nothing (sends_anything false everywhere) and every rule id exists in the rules file",
    "I7": "ranked items are in level order 1 to 5",
    "I8": "every metric without a value shows 'no data' or 'target not set', has a reason and a named source; every value has a derivation and an as-of date",
    "I9": "the off-plan list holds exactly the red and yellow metrics, plus open manual items",
    "I10": "no value comes from a non-synthetic source, and status counts add up to the number of metrics",
    "I11": "a metric whose target needs a parameter that is not set says which one, in every state",
    "I12": "the 'N of T headline components have no data' fact states the true N and T, and its list has N entries",
    "I13": "a value from a query marked tested: false or query_verified: false is flagged untested, on the metric and in any focus FACT that quotes it; percents are within 0 to 100",
    "I14": "a failed self-check still leaves a note that says it could not be produced, with no item in it",
    "I15": "no metric shows a negative value, except headcount over baseline (a difference, which can be below zero)",
    "I16": "a This week or This month item is in the note as a title line, a title with one Do line, or in full, or is counted in a '+N more here' line; when any of them is not in full the note says where the full detail is (scoreboard and JSON)",
}
MAY_BE_NEGATIVE = ("hc_headcount_over_baseline",)
POINTER = "Full detail for This week and This month is on the scoreboard and in the JSON."


class ScenarioError(Exception):
    pass


# ---------------------------------------------------------------------------
# loading scenarios
# ---------------------------------------------------------------------------

def load_yaml(path):
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    if "SYNTHETIC" not in text.split("\n", 1)[0]:
        raise ScenarioError("%s: first line must say SYNTHETIC" % os.path.basename(path))
    return yaml.safe_load(text)


def list_scenarios():
    names = sorted(n for n in os.listdir(SCENARIOS) if n.endswith(".yaml"))
    out = []
    for name in names:
        sc = load_yaml(os.path.join(SCENARIOS, name))
        for key in ("id", "synthetic", "title", "tests", "date", "expect"):
            if key not in sc:
                raise ScenarioError("%s: missing '%s'" % (name, key))
        if sc["synthetic"] is not True:
            raise ScenarioError("%s: synthetic must be true" % name)
        if not name.startswith(sc["id"] + "_"):
            raise ScenarioError("%s: file name must start with the id %s" % (name, sc["id"]))
        sc["file"] = name
        out.append(sc)
    ids = [s["id"] for s in out]
    if len(set(ids)) != len(ids):
        raise ScenarioError("duplicate scenario ids")
    for sid in ids:
        if not re.match(r"^S\d{2,3}$", sid):
            raise ScenarioError("scenario id %s must be S followed by a number" % sid)
    return out


def is_core(scenario_id):
    return scenario_id in CORE_IDS


def deep_merge(base, patch):
    out = copy.deepcopy(base)
    for k, v in (patch or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_base(name):
    if not name or name == "empty":
        return {"manual": {}, "raw": {}, "dictionary_patch": {}}
    base = load_yaml(os.path.join(BASES, name + ".yaml"))
    for key in ("manual", "raw", "dictionary_patch"):
        base.setdefault(key, {})
    return base


# ---------------------------------------------------------------------------
# building a throwaway root
# ---------------------------------------------------------------------------

def cell(value):
    if value is None:
        return ""
    if value is True:
        return "yes"
    if value is False:
        return "no"
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return str(value)


def write_manual(root, dictionary, tables, texts, run_date):
    """Every table gets its header. `tables` holds rows (dicts, or raw CSV strings for broken rows)."""
    os.makedirs(os.path.join(root, "manual"), exist_ok=True)
    for name, spec in dictionary["manual_tables"].items():
        path = os.path.join(root, spec["file"])
        if name in (texts or {}):
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(texts[name])
            continue
        columns = [c["name"] for c in spec["columns"]]
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(columns)
        text = buf.getvalue()
        for row in (tables or {}).get(name) or []:
            if isinstance(row, str):
                text += row + "\n"
                continue
            unknown = set(row) - set(columns)
            if unknown:
                raise ScenarioError("table %s: unknown column(s) %s" % (name, ", ".join(sorted(unknown))))
            full = dict(row)
            full.setdefault("owner", "SYN Owner")
            full.setdefault("as_of", run_date)
            buf = io.StringIO()
            csv.writer(buf, lineterminator="\n").writerow([cell(full.get(c)) for c in columns])
            text += buf.getvalue()
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)


def write_raw(root, dictionary, raw, run_date):
    folder = os.path.join(root, "data", "raw", run_date)
    ids = {m["id"]: m for m in dictionary["metrics"]}
    for metric_id, spec in (raw or {}).items():
        if spec is None:
            continue
        if metric_id not in ids:
            raise ScenarioError("raw: unknown metric %s" % metric_id)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, metric_id + ".json")
        if "text" in spec:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(spec["text"])
            continue
        provenance = {"synthetic": True, "note": "validation scenario, not real data"}
        if ids[metric_id].get("catalog_governed") and not spec.get("omit_catalog"):
            provenance["catalog_metric"] = "SYNTHETIC-catalog-metric"
        payload = {
            "metric_id": spec.get("metric_id", metric_id),
            "ran_at": spec.get("ran_at", run_date + "T06:00:00Z"),
            "source": SYN_SOURCE,
            "source_freshness": spec["source_freshness"] if "source_freshness" in spec else run_date + "T05:00:00Z",
            "rows": spec["rows"] if "rows" in spec else [spec["row"]],
            "provenance": provenance,
        }
        for key in spec.get("omit_keys") or []:
            payload.pop(key, None)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)


def build_root(scenario, root):
    """Write dictionary, queries and day-by-day inputs. Returns the list of (date, runner) steps."""
    if os.path.commonpath([os.path.abspath(root), APP]) == APP:
        raise ScenarioError("refusing to build a scenario root inside the app folder")
    base = load_base(scenario.get("base"))
    with open(os.path.join(APP, "metrics.yaml"), "r", encoding="utf-8") as fh:
        dictionary = yaml.safe_load(fh)
    patch = deep_merge(base["dictionary_patch"], scenario.get("dictionary_patch"))
    by_id = {m["id"]: m for m in dictionary["metrics"]}
    for metric_id, fields in patch.items():
        if metric_id not in by_id:
            raise ScenarioError("dictionary_patch: unknown metric %s" % metric_id)
        merged = deep_merge(by_id[metric_id], fields)
        by_id[metric_id].clear()
        by_id[metric_id].update(merged)
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "metrics.yaml"), "w", encoding="utf-8") as fh:
        fh.write("# SYNTHETIC copy of metrics.yaml for one validation scenario. Any patched target is not a Slip decision.\n")
        yaml.safe_dump(dictionary, fh, sort_keys=False, allow_unicode=True)
    shutil.copytree(os.path.join(APP, "queries"), os.path.join(root, "queries"))
    if scenario.get("context"):
        shutil.copytree(os.path.join(APP, "data", "context"), os.path.join(root, "data", "context"))
    if scenario.get("rules_patch"):
        # A doctored copy of the rules, used only to force a state (for example a self-check failure).
        with open(os.path.join(APP, "focus_rules.yaml"), "r", encoding="utf-8") as fh:
            rules = yaml.safe_load(fh)
        with open(os.path.join(root, "focus_rules.yaml"), "w", encoding="utf-8") as fh:
            fh.write("# SYNTHETIC copy of focus_rules.yaml, patched for one validation scenario.\n")
            yaml.safe_dump(deep_merge(rules, scenario["rules_patch"]), fh, sort_keys=False, allow_unicode=True)

    days = []
    for day in scenario.get("history") or []:
        manual = {**base["manual"], **(scenario.get("manual") or {})}
        raw = {**base["raw"], **(scenario.get("raw") or {})}
        for t in day.get("manual_from_base") or []:
            manual[t] = copy.deepcopy(base["manual"].get(t))
        for r in day.get("raw_from_base") or []:
            raw[r] = copy.deepcopy(base["raw"].get(r))
        manual.update(copy.deepcopy(day.get("manual") or {}))
        raw.update(copy.deepcopy(day.get("raw") or {}))
        days.append({"date": cell(day["date"]), "manual": manual, "raw": raw, "texts": day.get("manual_text")})
    days.append({"date": cell(scenario["date"]),
                 "manual": {**base["manual"], **(scenario.get("manual") or {})},
                 "raw": {**base["raw"], **(scenario.get("raw") or {})},
                 "texts": scenario.get("manual_text")})
    return dictionary, days


def run_scenario(scenario, root):
    """Run the pipeline in `root`. Returns dict with exit codes, snapshot, focus, markdown, logs."""
    dictionary, days = build_root(scenario, root)
    out = {"snapshot_exit": None, "focus_exit": None, "snapshot": None, "focus": None, "markdown": None, "log": [],
           "dictionary": dictionary}
    for day in days:
        write_manual(root, dictionary, day["manual"], day["texts"], day["date"])
        write_raw(root, dictionary, day["raw"], day["date"])
        proc = subprocess.run([sys.executable, os.path.join(APP, "snapshot.py"), "--date", day["date"], "--root", root],
                              capture_output=True, text=True)
        out["snapshot_exit"] = proc.returncode
        out["log"].append(proc.stdout.strip() + proc.stderr.strip())
        if proc.returncode != 0:
            return out
    date = days[-1]["date"]
    proc = subprocess.run([sys.executable, os.path.join(APP, "focus.py"), "--date", date, "--root", root],
                          capture_output=True, text=True)
    out["focus_exit"] = proc.returncode
    out["log"].append(proc.stdout.strip() + proc.stderr.strip())
    with open(os.path.join(root, "data", "snapshots", date + ".json"), encoding="utf-8") as fh:
        out["snapshot"] = json.load(fh)
    # exit 3 (self-check failed) must still leave a note that says so; read it if it is there
    if proc.returncode in (0, 3) and os.path.isfile(os.path.join(root, "data", "focus", date + ".json")):
        with open(os.path.join(root, "data", "focus", date + ".json"), encoding="utf-8") as fh:
            out["focus"] = json.load(fh)
        with open(os.path.join(root, "data", "focus", date + ".md"), encoding="utf-8") as fh:
            out["markdown"] = fh.read()
    return out


# ---------------------------------------------------------------------------
# comparing with the hand-written expectation
# ---------------------------------------------------------------------------

def same(expected, actual):
    if isinstance(expected, bool) or isinstance(actual, bool) or expected is None or actual is None:
        return expected is actual
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return abs(expected - actual) < 1e-4
    if isinstance(expected, (dt.date, dt.datetime)):
        return expected.isoformat() == actual
    if isinstance(expected, dict) and isinstance(actual, dict):
        return set(expected) == set(actual) and all(same(expected[k], actual[k]) for k in expected)
    if isinstance(expected, list) and isinstance(actual, list):
        return len(expected) == len(actual) and all(same(e, a) for e, a in zip(expected, actual))
    return expected == actual


def item_key(item):
    return "%s %s" % (item["rule_id"], item["subject"]["id"])


def compare(expect, result):
    """Return (mismatches, actual_summary). mismatches is a list of plain sentences."""
    bad = []
    want_snap_exit = expect.get("snapshot_exit", 0)
    want_focus_exit = expect.get("focus_exit", 0)
    if result["snapshot_exit"] != want_snap_exit:
        bad.append("snapshot.py exit %s, expected %s (%s)" % (result["snapshot_exit"], want_snap_exit, result["log"][-1][-200:]))
    if result["snapshot_exit"] == 0 and result["focus_exit"] != want_focus_exit:
        bad.append("focus.py exit %s, expected %s (%s)" % (result["focus_exit"], want_focus_exit, result["log"][-1][-300:]))
    snap, focus, md = result["snapshot"], result["focus"], result["markdown"]
    actual = {}
    if snap is None:
        return bad, actual
    metrics = {m["id"]: m for m in snap["metrics"]}

    if "status_counts" in expect:
        want = {s: 0 for s in snap["status_counts"]}
        want.update(expect["status_counts"])
        if not same(want, snap["status_counts"]):
            bad.append("status_counts: expected %s, got %s" % (json.dumps(want, sort_keys=True), json.dumps(snap["status_counts"], sort_keys=True)))
    for metric_id, fields in (expect.get("metrics") or {}).items():
        m = metrics.get(metric_id)
        if m is None:
            bad.append("%s: not in snapshot" % metric_id)
            continue
        got = {}
        for field, want in fields.items():
            if field.endswith("_not_contains"):
                real = field[:-len("_not_contains")]
                hay = m.get(real)
                hay = " | ".join(hay) if isinstance(hay, list) else (hay or "")
                got[field] = want not in hay
                if want in hay:
                    bad.append("%s.%s: %r must not appear in %r" % (metric_id, real, want, hay[:160]))
                continue
            if field.endswith("_contains"):
                real = field[:-len("_contains")]
                hay = m.get(real)
                hay = " | ".join(hay) if isinstance(hay, list) else (hay or "")
                got[field] = want in hay
                if want not in hay:
                    bad.append("%s.%s: %r not found in %r" % (metric_id, real, want, hay[:160]))
                continue
            if field == "last_known_value":
                have = (m.get("last_known") or {}).get("value")
            else:
                have = m.get(field)
            got[field] = have
            if not same(want, have):
                bad.append("%s.%s: expected %r, got %r" % (metric_id, field, cell(want) if isinstance(want, dt.date) else want, have))
        actual[metric_id] = got
    for metric_id, fields in (expect.get("coverage") or {}).items():
        cov = {c["field"]: c.get("pct") for c in metrics[metric_id].get("coverage") or []}
        for field, want in fields.items():
            if field not in cov:
                bad.append("%s coverage: no field %s" % (metric_id, field))
            elif not same(want, cov[field]):
                bad.append("%s coverage %s: expected %r, got %r" % (metric_id, field, want, cov[field]))
        actual[metric_id + " coverage"] = cov
    if "off_plan_metrics" in expect:
        got = [o["metric_id"] for o in snap["off_plan"] if o["kind"] == "metric"]
        actual["off_plan_metrics"] = got
        if got != expect["off_plan_metrics"]:
            bad.append("off_plan metrics: expected %s, got %s" % (expect["off_plan_metrics"], got))
    if "off_plan_items" in expect:
        got = [o["item_id"] for o in snap["off_plan"] if o["kind"] == "manual_item"]
        actual["off_plan_items"] = got
        if got != expect["off_plan_items"]:
            bad.append("off_plan items: expected %s, got %s" % (expect["off_plan_items"], got))
    dq = expect.get("data_quality") or {}
    if "no_data_count" in dq and len(snap["data_quality"]["no_data_metrics"]) != dq["no_data_count"]:
        bad.append("data_quality no_data count: expected %s, got %s" % (dq["no_data_count"], len(snap["data_quality"]["no_data_metrics"])))
    for source, state in (dq.get("source_state") or {}).items():
        got = {s["source"]: s["state"] for s in snap["data_quality"]["sources"]}.get(source)
        if got != state:
            bad.append("data_quality source %r: expected state %s, got %s" % (source, state, got))
    for kind in dq.get("gap_kinds") or []:
        if not any(g["kind"] == kind for g in snap["gaps"]):
            bad.append("gaps: expected a gap of kind %s" % kind)
    for want in dq.get("warnings_contain") or []:
        if not any(g["kind"] == "warning" and want in (g["reason"] or "") for g in snap["gaps"]):
            bad.append("gaps: no warning containing %r" % want)
    for item_id, fields in (expect.get("off_plan_item_fields") or {}).items():
        row = next((o for o in snap["off_plan"] if o.get("item_id") == item_id), None)
        if row is None:
            bad.append("off_plan item %s: not listed" % item_id)
            continue
        for field, want in fields.items():
            if field.endswith("_contains"):
                if want not in (row.get(field[:-len("_contains")]) or ""):
                    bad.append("off_plan item %s.%s: %r not found" % (item_id, field[:-len("_contains")], want))
            elif not same(want, row.get(field)):
                bad.append("off_plan item %s.%s: expected %r, got %r" % (item_id, field, want, row.get(field)))

    fx = expect.get("focus")
    if fx is not None and want_focus_exit == 3:
        # A failed self-check: there must be a note, it must say so, and it must hold no item.
        if focus is None or md is None:
            bad.append("focus.py exit 3 left no note at all")
            return bad, actual
        if focus.get("failed") is not True:
            bad.append("focus failed: expected true, got %r" % focus.get("failed"))
        for s in SECTIONS:
            got = [item_key(i) for i in focus["sections"][s]["items"]]
            actual["focus." + s] = got
            if got != (fx.get(s) or []):
                bad.append("focus %s: expected %s, got %s" % (s, fx.get(s) or [], got))
        for want in fx.get("md_contains") or []:
            if want not in md:
                bad.append("note: expected text not found: %r" % want)
        for want in fx.get("md_not_contains") or []:
            if want in md:
                bad.append("note: text that must not appear was found: %r" % want)
        return bad, actual
    if fx is not None and focus is not None:
        if focus.get("failed"):
            bad.append("focus note is a failure note, which was not expected")
        for s in SECTIONS:
            if s not in fx:
                bad.append("scenario defect: expect.focus.%s is missing (all three sections must be stated)" % s)
                continue
            got = [item_key(i) for i in focus["sections"][s]["items"]]
            actual["focus." + s] = got
            if got != fx[s]:
                bad.append("focus %s: expected %s, got %s" % (s, fx[s], got))
        got_hidden = ["%s %s" % (x["rule_id"], x["subject_id"]) for x in focus["not_shown"]]
        actual["focus.not_shown"] = got_hidden
        if got_hidden != (fx.get("not_shown") or []):
            bad.append("focus not_shown: expected %s, got %s" % (fx.get("not_shown") or [], got_hidden))
        if "suppressed" in fx:
            got = sorted(x["rule_id"] for x in focus["suppressed"])
            actual["focus.suppressed"] = got
            if got != sorted(fx["suppressed"]):
                bad.append("focus suppressed: expected %s, got %s" % (sorted(fx["suppressed"]), got))
        if "not_recommended" in fx:
            got = sorted(x["metric_id"] for x in focus["not_recommended"])
            actual["focus.not_recommended"] = got
            if got != sorted(fx["not_recommended"]):
                bad.append("focus not_recommended: expected %s, got %s" % (sorted(fx["not_recommended"]), got))
        if "quiet" in fx and focus["quiet"] is not fx["quiet"]:
            bad.append("focus quiet: expected %s, got %s" % (fx["quiet"], focus["quiet"]))
        if "all_absence" in fx and focus["all_items_are_absence_of_data"] is not fx["all_absence"]:
            bad.append("focus all_items_are_absence_of_data: expected %s, got %s" % (fx["all_absence"], focus["all_items_are_absence_of_data"]))
        if "top" in fx:
            got = (focus["constraint_of_the_day"] or {}).get("rule_id")
            actual["focus.top"] = got
            if got != fx["top"]:
                bad.append("focus top-ranked rule: expected %s, got %s" % (fx["top"], got))
        items = {item_key(i): i for s in SECTIONS for i in focus["sections"][s]["items"]}
        for key, want in (fx.get("jeff") or {}).items():
            it = items.get(key)
            got = None if it is None else (it["owner"]["jeff_role"] if it["owner"]["jeff_role"] == "check_in"
                                           else "personal:" + str(it["owner"]["jeff_reason"]))
            if got != want:
                bad.append("focus jeff role for %s: expected %s, got %s" % (key, want, got))
        for key, want in (fx.get("tier") or {}).items():
            got = items.get(key, {}).get("tier")
            if got != want:
                bad.append("focus tier for %s: expected %s, got %s" % (key, want, got))
        for key, want in (fx.get("basis") or {}).items():
            got = items.get(key, {}).get("basis")
            if got != want:
                bad.append("focus basis for %s: expected %s, got %s" % (key, want, got))
        for key, want in (fx.get("action_type") or {}).items():
            got = items.get(key, {}).get("action", {}).get("type")
            if got != want:
                bad.append("focus action type for %s: expected %s, got %s" % (key, want, got))
        for key, wants in (fx.get("fact_contains") or {}).items():
            it = items.get(key)
            text = "" if it is None else " ".join(x["text"] for x in it["why"] if x["tag"] == "FACT")
            for want in ([wants] if isinstance(wants, str) else wants):
                if want not in text:
                    bad.append("focus facts for %s: %r not found in %r" % (key, want, text[:200]))
        for key, wants in (fx.get("fact_not_contains") or {}).items():
            it = items.get(key)
            text = "" if it is None else " ".join(x["text"] for x in it["why"] if x["tag"] == "FACT")
            for want in ([wants] if isinstance(wants, str) else wants):
                if it is None or want in text:
                    bad.append("focus facts for %s: %r must not appear, in %r" % (key, want, text[:200]))
        for key, want in (fx.get("md_form") or {}).items():
            got = items.get(key, {}).get("markdown_form")
            if got != want:
                bad.append("focus note form for %s: expected %s, got %s" % (key, want, got))
        lc = focus.get("last_checked") or {}
        if fx.get("last_checked_in_json") and not (lc.get("label") and lc.get("facts") and lc.get("reverified") is False):
            bad.append("focus last_checked: expected the labelled block in the JSON")
        if "last_checked_line_in_note" in fx:
            present = bool(lc.get("label")) and any(l.startswith(lc["label"]) for l in md.splitlines())
            if present is not fx["last_checked_line_in_note"] or (lc.get("line_in_markdown") is not None) is not present:
                bad.append("focus last-checked line in the note: expected %s, got %s" % (fx["last_checked_line_in_note"], present))
        for fact_id, want in (fx.get("last_checked_fact_source_contains") or {}).items():
            got = next((f.get("source") for f in lc.get("facts") or [] if f.get("id") == fact_id), None)
            if want not in (got or ""):
                bad.append("focus last_checked fact %s: source %r does not contain %r" % (fact_id, got, want))
        if "without_signal" in fx:
            got = sorted(x["id"] for x in focus.get("rules_without_signal") or [])
            if got != sorted(fx["without_signal"]):
                bad.append("focus rules_without_signal: expected %s, got %s" % (sorted(fx["without_signal"]), got))
        for want in fx.get("md_contains") or []:
            if want not in md:
                bad.append("note: expected text not found: %r" % want)
        for want in fx.get("md_not_contains") or []:
            if want in md:
                bad.append("note: text that must not appear was found: %r" % want)
        # v3: the full wording of the first line, as stored in the JSON (the note may use a shorter one)
        head_text = " ".join(x["text"] for x in focus.get("headline") or [])
        for want in fx.get("headline_contains") or []:
            if want not in head_text:
                bad.append("focus headline (JSON): expected text not found: %r" % want)
        if "fits_one_screen" in fx:
            got = (focus.get("markdown") or {}).get("fits_one_screen")
            actual["focus.fits_one_screen"] = got
            if got is not fx["fits_one_screen"]:
                bad.append("focus fits_one_screen: expected %s, got %s" % (fx["fits_one_screen"], got))
        for key, labels in (fx.get("md_item_fields") or {}).items():
            it = items.get(key)
            block = "" if it is None else note_block(md, it["number"])
            got = re.findall(r"(?m)^\*\*(Why|Owner|Do|Change):\*\* (?:FACT|JUDGMENT) ", block)
            if got != labels:
                bad.append("note fields for %s: expected %s, got %s" % (key, labels, got))
    return bad, actual


def note_block(md, number):
    """The lines of the note that belong to item `number`: from its title line to the next blank line."""
    out, inside = [], False
    for line in md.splitlines():
        if re.match(r"^\*\*%d\. " % number, line):
            inside = True
        elif inside and not line.strip():
            break
        if inside:
            out.append(line)
    return "\n".join(out)


# ---------------------------------------------------------------------------
# invariants, checked on every run (written independently of focus.py)
# ---------------------------------------------------------------------------

def _numbers(obj, out):
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        out.add(float(obj))
    elif isinstance(obj, str):
        for tok in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", obj):
            out.add(float(tok.replace(",", "")))
    elif isinstance(obj, dict):
        for v in obj.values():
            _numbers(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _numbers(v, out)


def check_invariants(result, rules, scenario):
    bad = []
    snap, focus, md = result["snapshot"], result["focus"], result["markdown"]
    if snap is None:
        return ["no snapshot to check"]
    metrics = snap["metrics"]
    # I8
    for m in metrics:
        if m["value"] is None:
            if m["display"] not in ("no data", "target not set") or not m["gap_reason"] or not m["source"] or not m["gap_code"]:
                bad.append("I8 %s: no value but display=%r reason=%r" % (m["id"], m["display"], m["gap_reason"]))
            if m["status"] not in ("no_data", "target_not_set"):
                bad.append("I8 %s: no value but status %s" % (m["id"], m["status"]))
        else:
            if not m["derivation"] or not m["as_of"] or not m["source"]:
                bad.append("I8 %s: value without derivation, as-of or source" % m["id"])
            if m["status"] in ("green", "yellow", "red") and m["target"] is None:
                bad.append("I8 %s: graded without a target" % m["id"])
    # I9
    off = sorted(o["metric_id"] for o in snap["off_plan"] if o["kind"] == "metric")
    want = sorted(m["id"] for m in metrics if m["status"] in ("red", "yellow"))
    if off != want:
        bad.append("I9 off-plan metrics %s != red/yellow metrics %s" % (off, want))
    # I10
    for m in metrics:
        if m["value"] is not None and m["source_type"] != "manual" and "SYNTHETIC" not in m["source"]:
            bad.append("I10 %s: value from a source not marked SYNTHETIC: %s" % (m["id"], m["source"]))
    if sum(snap["status_counts"].values()) != len(metrics):
        bad.append("I10 status counts do not add up")
    bad += check_new_invariants(result, rules)
    if focus is None:
        return bad
    if focus.get("failed"):
        # I14
        if "could not be produced" not in md:
            bad.append("I14 failure note does not say the note could not be produced")
        if any(focus["sections"][s]["items"] for s in SECTIONS) or re.search(r"(?m)^(\*\*)?\d+\. ", md):
            bad.append("I14 failure note holds an item")
        if not (focus.get("failure") or {}).get("reasons"):
            bad.append("I14 failure note gives no reason")
        return bad
    cap = rules["markdown"]["hard_cap_chars"]
    if len(md) > cap:
        bad.append("I1 note is %d characters, cap %d" % (len(md), cap))
    fit = rules["markdown"].get("fit") or {}
    info = focus.get("markdown") or {}
    if fit:
        later = [it for s in ("week", "month") for it in focus["sections"][s]["items"]]
        label = (focus.get("last_checked") or {}).get("label")
        if info.get("fits_one_screen") is True:
            for key in ("est_height_px", "est_panel_height_px"):
                if key == "est_panel_height_px" and not fit.get("panel"):
                    continue
                if info.get(key) is None or info[key] + fit["safety_px"] > fit["max_height_px"]:
                    bad.append("I1 estimated note height (%s) %r px plus safety is over %d" % (key, info.get(key), fit["max_height_px"]))
        elif (info.get("fits_one_screen") is False and len(focus["sections"]["today"]["items"]) == 2
              and all(it.get("markdown_form") == "full" for it in focus["sections"]["today"]["items"])
              and all(it.get("markdown_form") == "title" for it in later)
              and not (label and any(l.startswith(label) for l in md.splitlines()))
              and isinstance(info.get("est_height_px"), (int, float))
              and max(info["est_height_px"], info.get("est_panel_height_px") or 0) + fit["safety_px"] > fit["max_height_px"]):
            pass    # v3, fix G2: two full Today items that cannot fit. Said, measured, nothing optional added.
        else:
            bad.append("I1 note is not marked as fitting one screen (fits_one_screen=%r, est. height %r)" % (
                info.get("fits_one_screen"), info.get("est_height_px")))
    if info.get("text") != md:
        bad.append("I1 the note text inside the JSON is not the note file")
    rule_ids = {r["id"] for r in rules["rules"]}
    for s in SECTIONS:
        items = focus["sections"][s]["items"]
        if len(items) > rules["caps"][s]:
            bad.append("I2 %s has %d items" % (s, len(items)))
        for it in items:
            key = item_key(it)
            groups = {"why": it["why"], "owner": it["owner"]["sentences"], "action": it["action"]["sentences"], "change": it["change"]}
            for name, sentences in groups.items():
                if not sentences:
                    bad.append("I3 %s: %s is empty" % (key, name))
                for x in sentences:
                    if x.get("tag") not in ("FACT", "JUDGMENT") or not x.get("text"):
                        bad.append("I3 %s: untagged sentence in %s" % (key, name))
            if not any(x["tag"] == "FACT" for x in it["why"]):
                bad.append("I3 %s: why has no FACT" % key)
            if it["action"]["type"] not in ("message", "decision", "block_30"):
                bad.append("I3 %s: action type %s" % (key, it["action"]["type"]))
            if s == "today" and not (it["owner"]["jeff_role"] == "personal"
                                     and it["owner"]["jeff_reason"] in ("crosses_teams", "his_decision", "constraint")):
                bad.append("I5 %s is in Today but is not a personal item" % key)
            if it["action"].get("sends_anything") is not False:
                bad.append("I6 %s: sends_anything is not false" % key)
            if it["rule_id"] not in rule_ids:
                bad.append("I6 %s: rule id not in the rules file" % key)
            if it["basis"] == "absence_of_data" and it.get("metric") and it["metric"]["value"] is not None:
                bad.append("I3 %s: labelled absence of data but the metric has a value" % key)
            if it.get("number") == 1 or s == "today":
                n = it.get("number")
                if it.get("markdown_form") != "full":
                    bad.append("I3 item %s is not written in full in the note" % n)
                block = note_block(md, n) if isinstance(n, int) else ""
                for label in ("Why", "Owner", "Do", "Change"):
                    if len(re.findall(r"(?m)^\*\*%s:\*\* (?:FACT|JUDGMENT) \S" % label, block)) != 1:
                        bad.append("I3 item %s is missing its own tagged %r line in the note" % (n, label + ":"))
            elif it.get("section") in ("week", "month"):
                # I16
                form, block = it.get("markdown_form"), note_block(md, it["number"])
                got = re.findall(r"(?m)^\*\*(Why|Owner|Do|Change):\*\* (?:FACT|JUDGMENT) ", block)
                want = {"full": ["Why", "Owner", "Do", "Change"], "do": ["Do"], "title": [], "cut": []}.get(form)
                if want is None or got != want:
                    bad.append("I16 %s: note form %r but its lines in the note are %s" % (key, form, got))
                if form == "title" and not re.search(r"(?m)^%d\. " % it["number"], md):
                    bad.append("I16 %s: marked as a title line but no such line is in the note" % key)
                if form == "cut" and "more here: see the scoreboard.)" not in md:
                    bad.append("I16 %s is left out of the note and the note does not count it" % key)
                if form != "full" and POINTER not in md:
                    bad.append("I16 %s is not in full and the note does not say where the full detail is" % key)
    for line in md.splitlines():
        m = re.match(FIELD + r"(.*)$", line)
        if m and not re.match(r"^(FACT|JUDGMENT) ", m.group(2)):
            bad.append("I3 note line does not start with a tag: %r" % line[:60])
    if focus.get("sends_anything") is not False:
        bad.append("I6 focus.sends_anything is not false")
    levels = [x["level"] for x in focus["ranked"]]
    if levels != sorted(levels):
        bad.append("I7 ranked levels out of order: %s" % levels)
    bad += check_numbers(snap, focus, md, rules)
    return bad


NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
# A field line of the note: "**Why:** ..." (v3 format). The v2 form "- Why: ..." is still read.
FIELD = r"^(?:- )?\*{0,2}(Why|Owner|Do|Change):\*{0,2} "
ISO_DATE = r"\d{4}-\d{2}-\d{2}"


def _known(tok, known):
    value = float(tok.replace(",", ""))
    places = len(tok.split(".")[1]) if "." in tok else 0
    return any(abs(round(k, places) - value) < 1e-9 for k in known)


def _header_counts(snap):
    metrics = snap["metrics"]
    heads = [m for m in metrics if m["tier"] == "headline"]
    head_ids = {m["id"] for m in heads}
    out = {len(metrics), len([m for m in metrics if m["value"] is None]), len(heads),
           len([m for m in heads if m["value"] is None and m["status"] == "no_data"]),
           len(snap["targets_not_set"]), len([t for t in snap["targets_not_set"] if t["metric_id"] in head_ids])}
    out.update(snap["status_counts"].values())
    return {float(x) for x in out}


def _fact_pool(item, snap, rules):
    """Numbers and dates one item's FACT sentences may quote. Written without reference to focus.py."""
    by_id = {m["id"]: m for m in snap["metrics"]}
    ids = [i for i in item["subject"]["metric_ids"] if i in by_id]
    sources = [[by_id[i] for i in ids], item.get("off_plan_item"), item["subject"]["id"],
               [o for o in snap["off_plan"] if o.get("metric_id") in ids or o.get("item_id") == item["subject"]["id"]],
               [t for t in snap["targets_not_set"] if t["metric_id"] in ids],
               [(rules.get("short_names") or {}).get(i) for i in ids]]
    numbers = set()
    _numbers(sources, numbers)
    numbers |= _header_counts(snap)
    for i in ids:
        for value in by_id[i].values():
            if isinstance(value, list):
                numbers |= {float(k) for k in range(len(value) + 1)}
    dates = set(re.findall(ISO_DATE, json.dumps(sources, default=str))) | {snap["snapshot_date"]}
    return numbers, dates


def _judgment_pool(item, rules):
    numbers = set()
    _numbers([rules["rules"], rules["proposed_lines"], rules.get("short_names")], numbers)
    if item is not None:
        _numbers([item["subject"]["id"], item["owner"].get("name")], numbers)
    return numbers


def _scan(text, tag, numbers, dates, judgment, where, bad):
    for d in re.findall(ISO_DATE, text):
        if d not in dates:
            bad.append("I4 %s: date %s in a %s sentence is not in what the item cites" % (where, d, tag))
    rest = re.sub(ISO_DATE, " ", text)
    allowed = numbers if tag == "FACT" else judgment
    for tok in re.findall(NUM, rest):
        if not _known(tok, allowed):
            bad.append("I4 %s: number %s in a %s sentence has no allowed origin" % (where, tok, tag))


def check_numbers(snap, focus, md, rules):
    """I4. The stored sentences of every item, then the note line by line."""
    bad = []
    shown = [i for s in SECTIONS for i in focus["sections"][s]["items"]]
    pools = {i["number"]: _fact_pool(i, snap, rules) for i in shown}
    judg = {i["number"]: _judgment_pool(i, rules) for i in shown}
    plain = _judgment_pool(None, rules)
    head = _header_counts(snap)
    for it in shown:
        n = it["number"]
        for x in it["why"] + it["owner"]["sentences"] + it["action"]["sentences"] + it["change"]:
            for text in {x.get("text") or "", x.get("md") or ""}:
                _scan(text, x["tag"], pools[n][0], pools[n][1], judg[n], "item %d" % n, bad)
        _scan(it["title"], "JUDGMENT", set(), pools[n][1], judg[n], "item %d title" % n, bad)
    for x in focus.get("headline") or []:
        _scan(x.get("md") or x["text"], x["tag"], head, {snap["snapshot_date"]}, plain, "headline", bad)

    label = (focus.get("last_checked") or {}).get("label")
    current = 0
    for line in md.splitlines():
        if label and line.startswith(label):
            ctx_known = set()
            _numbers((focus.get("last_checked") or {}).get("facts"), ctx_known)
            for tok in re.findall(NUM, line.replace(label, " ")):
                if float(tok.replace(",", "")) not in ctx_known:
                    bad.append("I4 number %s in the last-checked block is not in the context file" % tok)
            continue
        m = re.match(r"^(?:\*\*)?(\d+)\. (.*)$", line)
        if m:
            current = int(m.group(1))
            if current not in pools:
                bad.append("I4 the note numbers an item %d that is not in the JSON" % current)
                current = None
                continue
            body = re.sub(r"\(L[1-5]-[A-Z-]+, P[123](, NO DATA)?\)\s*$", " ", m.group(2))
            _scan(body, "JUDGMENT", set(), pools[current][1], judg[current], "note line for item %d" % current, bad)
            continue
        if line.startswith("## "):
            current = None
            continue
        if not line.strip():
            continue
        body = re.sub(FIELD, "", line)
        if current == 0:
            body = re.sub(r"^\*\*Focus " + ISO_DATE + r"\.\*\*", " ", body)
        pieces = re.split(r"\b(FACT|JUDGMENT) ", body)
        if pieces[0].strip():
            _scan(pieces[0], "untagged", set(), set(), set(), "an untagged part of the note", bad)
        for k in range(1, len(pieces) - 1, 2):
            tag, text = pieces[k], pieces[k + 1]
            if current:
                _scan(text, tag, pools[current][0], pools[current][1], judg[current], "note line for item %d" % current, bad)
            elif current == 0:
                _scan(text, tag, head, {snap["snapshot_date"]}, plain, "note headline", bad)
            else:
                _scan(text, "untagged", set(), set(), set(), "a note line outside any item", bad)
    return sorted(set(bad))


def check_new_invariants(result, rules):
    """I11 to I13, added after review."""
    bad = []
    snap, focus = result["snapshot"], result["focus"]
    metrics = {m["id"]: m for m in snap["metrics"]}
    spec = {m["id"]: m for m in (result.get("dictionary") or {}).get("metrics", [])}
    # I11
    for mid, d in spec.items():
        unset = [k for k, p in (d.get("parameters") or {}).items() if p.get("status") == "not_set"]
        got = [u["name"] for u in metrics[mid].get("target_parameters_not_set") or []]
        if sorted(unset) != sorted(got):
            bad.append("I11 %s: parameters not set %s, but the snapshot entry lists %s" % (mid, sorted(unset), sorted(got)))
        if unset and not metrics[mid].get("target_not_set_reason"):
            bad.append("I11 %s: a needed parameter is not set but the entry does not say which" % mid)
        if unset and metrics[mid]["status"] in ("green", "yellow", "red"):
            bad.append("I11 %s: graded although a parameter its target needs is not set" % mid)
    # I13
    for mid, d in spec.items():
        m = metrics[mid]
        risky = bool(d.get("query")) and (d.get("tested") is not True or d.get("query_verified") is False)
        if m["value"] is not None and m.get("query_untested") is not risky:
            bad.append("I13 %s: query_untested is %r, expected %r" % (mid, m.get("query_untested"), risky))
        if m["value"] is not None and m["unit"] == "percent" and not 0 <= m["value"] <= 100:
            bad.append("I13 %s: percent value %r is outside 0 to 100" % (mid, m["value"]))
        if m["value"] is not None and m["value"] < 0 and mid not in MAY_BE_NEGATIVE:
            bad.append("I15 %s: negative value %r is shown" % (mid, m["value"]))
        if m["value"] is not None and m["source_type"] != "manual" and m["as_of"] and m["as_of"] > snap["snapshot_date"]:
            bad.append("I13 %s: value dated %s, after the snapshot date" % (mid, m["as_of"]))
    if focus is None or focus.get("failed"):
        return bad
    heads = [m for m in snap["metrics"] if m["tier"] == "headline"]
    blind = [m for m in heads if m["value"] is None and m["status"] == "no_data"]
    for s in SECTIONS:
        for it in focus["sections"][s]["items"]:
            facts = [x for x in it["why"] if x["tag"] == "FACT"]
            # I13: a FACT that quotes an untested value says so
            m = it.get("metric")
            if m and m.get("value") is not None and metrics[m["id"]].get("query_untested"):
                first = facts[0]
                for text in (first["text"], first.get("md") or first["text"]):
                    if "untested query" not in text:
                        bad.append("I13 %s: FACT quotes an untested value without saying so" % item_key(it))
            # I12
            if it["rule_id"] == "L3-BLIND":
                got = re.match(r"^(\d+) of (\d+) headline components have no data\.$", facts[0]["text"])
                if not got or (int(got.group(1)), int(got.group(2))) != (len(blind), len(heads)):
                    bad.append("I12 L3-BLIND says %r; the snapshot has %d of %d headline components with no data" % (
                        facts[0]["text"], len(blind), len(heads)))
                listed = facts[1]["text"][len("They are: "):].rstrip(".").split("; ") if len(facts) > 1 else []
                if len(listed) != len(blind):
                    bad.append("I12 L3-BLIND lists %d components, states %d" % (len(listed), len(blind)))
    return bad


# ---------------------------------------------------------------------------
# real-data guard
# ---------------------------------------------------------------------------

def tree_hash(folder):
    out = {}
    for base, _, files in os.walk(folder):
        for name in sorted(files):
            path = os.path.join(base, name)
            with open(path, "rb") as fh:
                out[os.path.relpath(path, APP)] = hashlib.sha256(fh.read()).hexdigest()
    return out


def real_data_state():
    state = {}
    for sub in ("data", "manual"):
        state.update(tree_hash(os.path.join(APP, sub)))
    return state


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def load_rules_for(root, default):
    """The rules the scenario actually ran with (a scenario may carry a patched copy)."""
    path = os.path.join(root, "focus_rules.yaml")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            return yaml.safe_load(fh)
    return default


def expected_summary(scenario):
    ex = scenario["expect"]
    parts = []
    for mid, f in (ex.get("metrics") or {}).items():
        bits = ["%s=%s" % (k, cell(v) if not isinstance(v, (dict, list)) else json.dumps(v, default=str)) for k, v in f.items()
                if k in ("value", "status", "trend", "stale", "gap_code", "display")]
        parts.append("%s: %s" % (mid, ", ".join(bits)))
    for mid, f in (ex.get("coverage") or {}).items():
        parts.append("%s coverage: %s" % (mid, ", ".join("%s=%s" % kv for kv in f.items())))
    fx = ex.get("focus") or {}
    for s in SECTIONS:
        if s in fx:
            parts.append("%s: %s" % (s, "; ".join(fx[s]) or "none"))
    return " | ".join(parts)


def actual_summary(scenario, actual):
    ex = scenario["expect"]
    parts = []
    for mid in (ex.get("metrics") or {}):
        got = actual.get(mid) or {}
        bits = ["%s=%s" % (k, got.get(k)) for k in ("value", "status", "trend", "stale", "gap_code", "display") if k in got]
        parts.append("%s: %s" % (mid, ", ".join(bits)))
    for mid in (ex.get("coverage") or {}):
        got = actual.get(mid + " coverage") or {}
        parts.append("%s coverage: %s" % (mid, ", ".join("%s=%s" % (k, got.get(k)) for k in ex["coverage"][mid])))
    for s in SECTIONS:
        if ("focus." + s) in actual:
            parts.append("%s: %s" % (s, "; ".join(actual["focus." + s]) or "none"))
    return " | ".join(parts)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the synthetic validation scenarios end to end.")
    parser.add_argument("--only", action="append", help="scenario id to run (repeatable)")
    parser.add_argument("--json", help="write full results to this file")
    parser.add_argument("--materialize", help="scenario id to build and keep")
    parser.add_argument("--out", help="folder for --materialize (must not exist, or be empty)")
    parser.add_argument("--notes-dir", help="also save each scenario's note, snapshot and focus JSON here")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    try:
        scenarios = list_scenarios()
        with open(os.path.join(APP, "focus_rules.yaml"), encoding="utf-8") as fh:
            rules = yaml.safe_load(fh)
    except (ScenarioError, OSError, yaml.YAMLError) as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2

    if args.materialize:
        chosen = [s for s in scenarios if s["id"] == args.materialize]
        if not chosen or not args.out:
            print("ERROR: --materialize needs a known scenario id and --out DIR", file=sys.stderr)
            return 2
        out = os.path.abspath(args.out)
        if os.path.exists(out) and os.listdir(out):
            print("ERROR: %s exists and is not empty" % out, file=sys.stderr)
            return 2
        try:
            result = run_scenario(chosen[0], out)
        except ScenarioError as exc:
            print("ERROR: %s" % exc, file=sys.stderr)
            return 2
        with open(os.path.join(out, "SYNTHETIC_README.txt"), "w", encoding="utf-8") as fh:
            fh.write("SYNTHETIC. Built from tests/scenarios/%s by validate.py --materialize.\n"
                     "Nothing in this folder is real Slip data. Safe to delete.\n" % chosen[0]["file"])
        print("built %s at %s (snapshot exit %s, focus exit %s)" % (chosen[0]["id"], out, result["snapshot_exit"], result["focus_exit"]))
        print("view it: python3 serve.py --root %s" % out)
        return 0

    if args.only:
        scenarios = [s for s in scenarios if s["id"] in args.only]
    elif [s["id"] for s in scenarios if is_core(s["id"])] != CORE_IDS:
        print("ERROR: the 50 core scenarios S01 to S50 must all be present, once each", file=sys.stderr)
        return 2
    if args.notes_dir:
        os.makedirs(args.notes_dir, exist_ok=True)

    before = real_data_state()
    results = []
    for sc in scenarios:
        root = tempfile.mkdtemp(prefix="scoreboard-validate-%s-" % sc["id"])
        try:
            result = run_scenario(sc, root)
            mismatches, actual = compare(sc["expect"], result)
            broken = check_invariants(result, load_rules_for(root, rules), sc)
            if args.notes_dir and result["snapshot"] is not None:
                for suffix, payload in ((".snapshot.json", result["snapshot"]), (".focus.json", result["focus"])):
                    if payload is not None:
                        with open(os.path.join(args.notes_dir, sc["id"] + suffix), "w", encoding="utf-8") as fh:
                            json.dump(payload, fh)
                if result["markdown"] is not None:
                    with open(os.path.join(args.notes_dir, sc["id"] + ".md"), "w", encoding="utf-8") as fh:
                        fh.write(result["markdown"])
        except ScenarioError as exc:
            mismatches, actual, broken = ["scenario defect: %s" % exc], {}, []
        except Exception as exc:  # a crash in the harness or the pipeline is a failure, not a skip
            mismatches, actual, broken = ["crashed: %s: %s" % (exc.__class__.__name__, exc)], {}, []
        finally:
            shutil.rmtree(root, ignore_errors=True)
        passed = not mismatches and not broken
        note = None
        try:
            info = (result["focus"] or {}).get("markdown") or {}
            if result["focus"] and not result["focus"].get("failed"):
                note = {"chars": info.get("chars"), "est_height_px": info.get("est_height_px"),
                        "est_panel_height_px": info.get("est_panel_height_px"), "fits_one_screen": info.get("fits_one_screen"),
                        "forms": "".join({"full": "F", "do": "D", "title": "t", "cut": "x"}.get(i.get("markdown_form"), "?")
                                         for s in SECTIONS for i in result["focus"]["sections"][s]["items"])}
        except Exception:
            note = None
        results.append({"id": sc["id"], "group": "core" if is_core(sc["id"]) else "added", "file": sc["file"], "title": sc["title"], "tests": sc["tests"],
                        "note": note,
                        "expected": expected_summary(sc), "actual": actual_summary(sc, actual),
                        "result": "PASS" if passed else "FAIL", "mismatches": mismatches, "invariant_failures": broken})
        print("%s  %-4s %s" % ("PASS" if passed else "FAIL", sc["id"], sc["title"]))
        for line in mismatches + broken:
            print("        - %s" % line)
        if args.verbose and passed:
            print("        %s" % results[-1]["actual"])
    after = real_data_state()
    untouched = before == after
    passed = sum(1 for r in results if r["result"] == "PASS")
    groups = {}
    for name, label in (("core", "S01 to S50 (the 50 iterations)"), ("added", "S51 onward (added after review)")):
        rows = [r for r in results if r["group"] == name]
        groups[name] = {"run": len(rows), "passed": sum(1 for r in rows if r["result"] == "PASS"),
                        "failed": sum(1 for r in rows if r["result"] != "PASS")}
    print("-" * 72)
    print("S01 to S50 (the 50 iterations):   run %(run)d | passed %(passed)d | failed %(failed)d" % groups["core"])
    print("S51 onward (added after review):  run %(run)d | passed %(passed)d | failed %(failed)d" % groups["added"])
    print("scenarios run: %d | passed: %d | failed: %d" % (len(results), passed, len(results) - passed))
    over = [r for r in results if r.get("note") and r["note"]["fits_one_screen"] is False]
    print("notes that say they are over one screen (two full Today items; estimate, px plain/panel): %s" % (
        ", ".join("%s %s/%s" % (r["id"], r["note"]["est_height_px"], r["note"]["est_panel_height_px"]) for r in over) or "none"))
    print("invariants checked on every run: %s" % ", ".join(sorted(INVARIANTS, key=lambda k: int(k[1:]))))
    print("real data/ and manual/ byte-identical before and after: %s (%d files hashed)" % (
        "YES" if untouched else "NO", len(before)))
    if not untouched:
        changed = sorted(set(before.items()) ^ set(after.items()))
        print("  changed: %s" % ", ".join(sorted({c[0] for c in changed})))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"scenarios_run": len(results), "passed": passed, "failed": len(results) - passed, "groups": groups,
                       "real_data_untouched": untouched, "files_hashed": len(before),
                       "invariants": INVARIANTS, "results": results}, fh, indent=2, default=str)
    return 0 if (passed == len(results) and untouched) else 1


if __name__ == "__main__":
    sys.exit(main())
