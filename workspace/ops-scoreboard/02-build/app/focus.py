#!/usr/bin/env python3
"""Daily focus note for the 2027 Ops Scoreboard.

Usage:
    python3 focus.py --date YYYY-MM-DD [--root PATH]

Reads   <root>/data/snapshots/<date>.json        (written by snapshot.py)
        <root>/focus_rules.yaml                  (falls back to the copy beside this script)
        <root>/data/context/last_known_*.json    (optional, labelled "last checked" context)
Writes  <root>/data/focus/<date>.md              (short note, sized to one phone screen)
        <root>/data/focus/<date>.json            (full detail; what the scoreboard and brief read)
        <root>/data/focus/latest.json            (copy of the newest focus JSON by date)

What it does
  - Applies the rules in focus_rules.yaml, top to bottom, to one snapshot. The rules are the
    five priority levels of source prompt Phase 4. Each item carries the id of the rule that fired.
  - Sorts items into Today (max 2), This week (max 3), This month (max 3).
  - Tags every sentence FACT (read from the snapshot) or JUDGMENT (the engine's rule or reading).

What it never does
  - Never sends, posts or drafts anything. It writes three local files.
  - Never states a number without a traceable origin. audit_numbers() checks, before anything
    is written, that a number in an item's FACT sentence is in the snapshot entry of a metric
    that item cites (or its off-plan row), or is a header count of the snapshot; that a number
    in a JUDGMENT sentence is in the rules file; and that the labelled "last checked" line
    holds only numbers from the context file.
  - Never reads the network or the clock. Same snapshot + same rules = same bytes.

Exit codes: 0 written; 2 bad input (no snapshot, bad date, bad rules; nothing written);
3 self-check failed. On 3 no recommendation is written, but the three files ARE written and
say that the note could not be produced and why, so a failed day never looks like a quiet one.

Python standard library + PyYAML only.
"""
import argparse
import glob
import json
import os
import re
import sys

import yaml

APP = os.path.dirname(os.path.abspath(__file__))
SECTIONS = ("today", "week", "month")
SECTION_TITLES = {"today": "Today", "week": "This week", "month": "This month"}
JEFF_REASONS = {
    "crosses_teams": "it crosses teams",
    "his_decision": "it needs his decision",
    "constraint": "it is the constraint",
}
# The same three reasons, in the fewest words, for the note only.
JEFF_REASONS_MD = {"crosses_teams": "crosses teams", "his_decision": "his decision", "constraint": "is the constraint"}
ACTION_TYPES = ("message", "decision", "block_30")
BASES = ("measured", "absence_of_data")
WHEN_TYPES = ("status", "no_value", "below_line", "coverage_below", "open_no", "headline_status",
              "headline_yellow_worsening", "off_plan_linked", "off_plan_other",
              "headlines_no_value", "headline_targets_not_set")
GAP_PHRASES = {
    "table_empty": "the table is empty",
    "table_error": "the table cannot be read",
    "not_computable": "rows exist but no value can be computed",
    "raw_missing": "no query result for this date",
    "raw_rejected": "the query result was rejected",
    "raw_unusable": "the query result has no usable value",
    "stale": "the last value is stale",
    "parameter_not_set": "a parameter it needs is not set",
}
ABSENCE_SENTENCE = "This is recommended because data is missing, not because a problem was measured."
LABELS = {
    "FACT": "Read from the snapshot (or the off-plan table inside it). Traceable to a named source.",
    "JUDGMENT": "The engine's rule, proposed line or reading. A proposal, not a measurement.",
}
NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


class FocusError(Exception):
    """Bad input. Exit code 2."""


class SelfCheckError(Exception):
    """The note failed its own checks. Exit code 3. A failure note is written instead."""

    def __init__(self, problems):
        self.problems = [p if isinstance(p, dict) else {"public": str(p), "detail": str(p)} for p in problems]
        Exception.__init__(self, "focus note failed its own checks:\n  " + "\n  ".join(p["detail"] for p in self.problems))


def problem(public, detail=None):
    """public: safe to print in a note (no offending number). detail: for the log and the JSON."""
    return {"public": public, "detail": detail or public}


# ---------------------------------------------------------------------------
# rules file
# ---------------------------------------------------------------------------

def load_rules(root):
    for folder in (root, APP):
        path = os.path.join(folder, "focus_rules.yaml")
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    rules = yaml.safe_load(fh)
            except yaml.YAMLError as exc:
                raise FocusError("focus_rules.yaml is not valid YAML: %s" % exc)
            errors = validate_rules(rules)
            if errors:
                raise FocusError("focus_rules.yaml is invalid:\n  " + "\n  ".join(errors))
            return rules
    raise FocusError("focus_rules.yaml not found under %s or %s" % (root, APP))


def validate_rules(cfg):
    errs = []
    if not isinstance(cfg, dict):
        return ["not a mapping"]
    for key in ("version", "caps", "markdown", "tiers", "proposed_lines", "rules"):
        if key not in cfg:
            errs.append("missing top-level key '%s'" % key)
    if errs:
        return errs
    for s in SECTIONS:
        if not isinstance(cfg["caps"].get(s), int) or cfg["caps"][s] < 0:
            errs.append("caps.%s must be a whole number" % s)
    seen, last_level = [], 0
    for r in cfg["rules"]:
        rid = r.get("id", "<no id>")
        for key in ("id", "level", "basis", "when", "horizon", "tier", "jeff", "title", "judgment", "action", "change"):
            if key not in r:
                errs.append("%s: missing '%s'" % (rid, key))
        if any(k not in r for k in ("id", "level", "basis", "when", "horizon", "tier", "jeff", "action")):
            continue
        if rid in seen:
            errs.append("%s: duplicate id" % rid)
        if r["level"] not in (1, 2, 3, 4, 5):
            errs.append("%s: level must be 1 to 5" % rid)
        elif r["level"] < last_level:
            errs.append("%s: rules must be listed in level order (the order is the priority)" % rid)
        else:
            last_level = r["level"]
        if not str(rid).startswith("L%s-" % r["level"]):
            errs.append("%s: id must start with L<level>-" % rid)
        if r["basis"] not in BASES:
            errs.append("%s: bad basis" % rid)
        if r["when"].get("type") not in WHEN_TYPES:
            errs.append("%s: unknown when.type %r" % (rid, r["when"].get("type")))
        if r["when"].get("line") is not None and r["when"]["line"] not in cfg["proposed_lines"]:
            errs.append("%s: line %r is not in proposed_lines" % (rid, r["when"]["line"]))
        if r["horizon"] not in SECTIONS:
            errs.append("%s: bad horizon" % rid)
        if r["tier"] not in cfg["tiers"]:
            errs.append("%s: unknown tier" % rid)
        variants = [r] + list((r.get("per_metric") or {}).values())
        for v in variants:
            jeff = v.get("jeff", r["jeff"])
            if jeff not in ("personal", "check_in"):
                errs.append("%s: jeff must be personal or check_in" % rid)
            if jeff == "personal" and v.get("jeff_reason", r.get("jeff_reason")) not in JEFF_REASONS:
                errs.append("%s: a personal rule needs jeff_reason (%s)" % (rid, " | ".join(JEFF_REASONS)))
            act = v.get("action", r["action"])
            if act.get("type") not in ACTION_TYPES or not act.get("text"):
                errs.append("%s: action needs type (%s) and text" % (rid, " | ".join(ACTION_TYPES)))
        if r["horizon"] == "today" and r["jeff"] != "personal":
            errs.append("%s: only a personal rule may use horizon today" % rid)
        for other in r.get("suppressed_by") or []:
            if other not in seen:
                errs.append("%s: suppressed_by %s must name an earlier rule" % (rid, other))
        seen.append(rid)
    return errs


# ---------------------------------------------------------------------------
# small text helpers
# ---------------------------------------------------------------------------

def split_sentences(text):
    return [s.strip() for s in re.split(r'(?<=[.?!])\s+(?=[A-Z"])', text.strip()) if s.strip()]


def judgments(text, in_md=True, md=None):
    """JUDGMENT sentences. md, if given, is a shorter wording used in the markdown note only."""
    if md is not None:
        return [{"tag": "JUDGMENT", "text": text, "md": md, "in_md": in_md}]
    return [{"tag": "JUDGMENT", "text": s, "in_md": in_md} for s in split_sentences(text)]


def fact(text, in_md=True, md=None):
    """A FACT sentence. md, if given, is a shorter wording used in the markdown note only."""
    out = {"tag": "FACT", "text": text, "in_md": in_md}
    if md is not None:
        out["md"] = md
    return out


def short_source(source):
    source = source or "source not named"
    m = re.match(r"^manual entry \((.+)\)$", source)
    return m.group(1) if m else source


def compact_source(source):
    """Shorter source name for the note: drop bracketed asides and schema prefixes."""
    s = short_source(source)
    if s.startswith("manual/"):
        return s
    s = re.sub(r"\s*\([^)]*\)", "", s)
    parts = [seg.strip().split(".")[-1] if re.match(r"^[A-Z0-9_.]+$", seg.strip()) else seg.strip()
             for seg in s.split(" + ")]
    return clip(" + ".join(parts), 40)


def trend_text(m):
    t = m.get("trend") or "none"
    if t == "none":
        return "none yet"
    if t == "flat":
        return "flat"
    if m.get("trend_good") is True:
        return t + " (better)"
    if m.get("trend_good") is False:
        return t + " (worse)"
    return t


def clip(text, limit=60):
    """Shorten free text to about `limit` characters, cutting only between words.

    A word is never cut, so a number is never printed in part. A number written in spaced
    groups ("1 250 000") is kept whole or dropped whole. If the very first word does not fit,
    nothing of it is kept unless it has no digit in it.
    """
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    words = text.split(" ")
    kept, length = [], 0
    for w in words:
        add = len(w) + (1 if kept else 0)
        if length + add > limit - 3:
            break
        kept.append(w)
        length += add
    rest = words[len(kept):]
    while kept and rest and re.search(r"\d[.,]?$", kept[-1]) and re.match(r"^\d", rest[0]):
        rest.insert(0, kept.pop())
    if not kept:
        first = words[0]
        return "..." if re.search(r"\d", first) else first[:limit - 3] + "..."
    return " ".join(kept).rstrip(",;:-") + "..."


def pct(x):
    return "%.1f%%" % x


def ensure_stop(text):
    text = text.strip()
    return text if text[-1:] in ".?!" else text + "."


# ---------------------------------------------------------------------------
# rule evaluation
# ---------------------------------------------------------------------------

class Engine:
    def __init__(self, snapshot, cfg):
        self.snap = snapshot
        self.cfg = cfg
        self.metrics = {m["id"]: m for m in snapshot["metrics"]}
        self.order = {m["id"]: i for i, m in enumerate(snapshot["metrics"])}
        self.teams = {t["id"]: t for t in snapshot.get("teams", [])}
        self.off_metric = {o["metric_id"]: o for o in snapshot.get("off_plan", []) if o.get("kind") == "metric"}
        self.off_items = sorted((o for o in snapshot.get("off_plan", []) if o.get("kind") == "manual_item"),
                                key=lambda o: (o.get("opened_date") or "", o["item_id"]))
        self.claimed = set()        # metric ids already used by a measured rule
        self.blind_claimed = set()  # metric ids already used by an absence-of-data rule
        self.items_claimed = set()  # off-plan item ids already used
        self.matched = set()        # rule ids whose condition matched (even if suppressed)
        self.suppressed = []
        self.derived = []           # numbers the engine counted itself, with how
        self.items = []
        # metrics whose off-plan items belong to a specific off_plan_linked rule
        self.reserved_item_metrics = {mid for r in cfg["rules"] if r["when"]["type"] == "off_plan_linked"
                                      for mid in r["when"]["metrics"]}

    # -- helpers ----------------------------------------------------------
    def short(self, mid):
        return self.cfg.get("short_names", {}).get(mid) or self.metrics[mid]["name"]

    def metric_block(self, m):
        keys = ("id", "name", "team", "tier", "value", "display", "target_display", "status", "status_reason",
                "trend", "trend_vs", "trend_good", "as_of", "source", "source_freshness", "stale",
                "gap_reason", "gap_code", "threshold_status")
        return {k: m.get(k) for k in keys}

    def value_fact(self, m, note=None):
        has_target = m.get("target_status") == "set"
        middle = " vs target %s" % m["target_display"] if has_target else " (no target is set)"
        trend = trend_text(m)
        untested = "; untested query" if m.get("query_untested") else ""
        return fact(
            "%s: %s%s, trend %s, as of %s (source: %s%s)." % (
                self.short(m["id"]), m["display"], middle, trend, m["as_of"], short_source(m["source"]), untested),
            md="%s: %s%s, %s, as of %s, %s%s." % (
                self.short(m["id"]), m["display"], " vs %s" % m["target_display"] if has_target else ", no target set",
                "no trend yet" if trend == "none yet" else "trend " + trend, m["as_of"], compact_source(m["source"]),
                untested.replace(";", ",")))

    def count(self, n, how):
        self.derived.append({"value": n, "how": how})
        return n

    # -- conditions: each returns a list of matches -------------------------
    def match(self, rule):
        w = rule["when"]
        kind = w["type"]
        out = []
        if kind == "status":
            m = self.metrics.get(w["metric"])
            if m and m["status"] in w["in"]:
                facts = [self.value_fact(m)]
                if m.get("pct_of_plan") is not None:
                    facts.append(fact(ensure_stop("Grading: " + m["status_reason"])))
                if w.get("details_label") and m.get("details") is not None:
                    n = self.count(len(m["details"]), "rows in %s details" % m["id"])
                    facts.append(fact("%d %s." % (n, w["details_label"])))
                out.append({"metric": m, "facts": facts})
        elif kind == "no_value":
            m = self.metrics.get(w["metric"])
            if m and m["value"] is None and m["status"] == "no_data" and \
                    (not w.get("codes") or m.get("gap_code") in w["codes"]):
                out.append({"metric": m, "facts": [self.gap_fact(m)]})
        elif kind == "below_line":
            m = self.metrics.get(w["metric"])
            line = self.cfg["proposed_lines"][w["line"]]
            if m and m["value"] is not None and m["value"] < line:
                facts = [self.value_fact(m)]
                if w.get("show_lowest_coverage"):
                    low = self.lowest_coverage(m)
                    if low:
                        facts.append(fact("Lowest field: %s, on %g of %g." % (
                            low["field"].replace("_", " "), low["count"], low["total"])))
                out.append({"metric": m, "facts": facts,
                            "extra_judgment": "The proposed line is %g%%." % line})
        elif kind == "coverage_below":
            m = self.metrics.get(w["metric"])
            line = self.cfg["proposed_lines"][w["line"]]
            cov = None
            if m and m["value"] is not None:
                cov = next((c for c in m.get("coverage") or [] if c["field"] == w["field"]), None)
            if cov and cov.get("pct") is not None and cov["pct"] < line:
                untested = "; untested query" if m.get("query_untested") else ""
                out.append({"metric": m, "facts": [fact(
                    "%s is on %g of %g %s (%s), as of %s (source: %s%s)." % (
                        w["label"], cov["count"], cov["total"], w["noun"], pct(cov["pct"]), m["as_of"],
                        short_source(m["source"]), untested),
                    md="%s is on %g of %g %s (%s), as of %s, %s%s." % (
                        w["label"], cov["count"], cov["total"], w["noun"], pct(cov["pct"]), m["as_of"],
                        compact_source(m["source"]), untested.replace(";", ",")))],
                    "extra_judgment": "The proposed line is %g%%." % line})
        elif kind == "open_no":
            m = self.metrics.get(w["metric"])
            if m and m["value"] is not None:
                rows = [d for d in m.get("details") or [] if d.get("reason") not in (w.get("exclude_reasons") or [])]
                if rows:
                    n = self.count(len(rows), "open rows in %s details, excluding %s" % (
                        m["id"], ", ".join(w.get("exclude_reasons") or []) or "nothing"))
                    oldest = max(rows, key=lambda d: (d["days_open"], d["no_id"]))
                    plural = "" if n == 1 else "s"
                    out.append({"metric": m, "facts": [fact(
                        "%d open site \"no\"%s that Slip can act on; the oldest (%s) has been open %d days, as of %s (source: %s)." % (
                            n, plural, oldest["no_id"], oldest["days_open"], m["as_of"], short_source(m["source"])),
                        md="%d open \"no\"%s Slip can act on; oldest (%s) open %d days, as of %s, %s." % (
                            n, plural, oldest["no_id"], oldest["days_open"], m["as_of"], compact_source(m["source"])))]})
        elif kind in ("headline_status", "headline_yellow_worsening"):
            for m in self.snap["metrics"]:
                if m["tier"] != "headline" or m["id"] in self.claimed:
                    continue
                if kind == "headline_status" and m["status"] in w["in"]:
                    out.append({"metric": m, "facts": [self.value_fact(m)]})
                if kind == "headline_yellow_worsening" and m["status"] == "yellow" and m.get("trend_good") is False:
                    out.append({"metric": m, "facts": [self.value_fact(m)]})
        elif kind in ("off_plan_linked", "off_plan_other"):
            for it in self.off_items:
                if it["item_id"] in self.items_claimed:
                    continue
                if kind == "off_plan_linked" and it.get("metric_id") not in w["metrics"]:
                    continue
                if kind == "off_plan_other" and it.get("metric_id") in self.reserved_item_metrics:
                    continue  # a later off_plan_linked rule (for example the carrier modification) owns it
                if it.get("metric_id") in self.claimed:
                    # the metric itself already has an item, which carries this impact and fix
                    self.items_claimed.add(it["item_id"])
                    continue
                out.append({"item": it, "facts": [self.item_fact(it)]})
        elif kind == "headlines_no_value":
            # The count and the list are of EVERY headline component with no data. A component
            # that an earlier NO DATA item already covers is still counted and still listed
            # (and named as covered), so the number stated is the true number. The item is
            # only raised when at least one of them has no item of its own.
            blind = [m for m in self.snap["metrics"] if m["tier"] == "headline" and m["value"] is None
                     and m["status"] == "no_data"]
            uncovered = [m for m in blind if m["id"] not in self.blind_claimed]
            total = [m for m in self.snap["metrics"] if m["tier"] == "headline"]
            if uncovered:
                n = self.count(len(blind), "headline metrics with status no_data")
                t = self.count(len(total), "headline metrics in the snapshot")
                facts = [fact("%d of %d headline components have no data." % (n, t)),
                         fact("They are: %s." % "; ".join(self.short(m["id"]) for m in blind), in_md=False)]
                covered = [m for m in blind if m["id"] in self.blind_claimed]
                if covered:
                    facts.append(fact("Already covered by an item above: %s." % "; ".join(self.short(m["id"]) for m in covered),
                                      in_md=False))
                out.append({"group": [m["id"] for m in blind], "facts": facts})
        elif kind == "headline_targets_not_set":
            rows = [t for t in self.snap.get("targets_not_set", [])
                    if self.metrics.get(t["metric_id"], {}).get("tier") == "headline"]
            if rows:
                n = self.count(len(rows), "targets_not_set rows whose metric is a headline")
                names = "; ".join("%s (%s%s)" % (self.short(t["metric_id"]), t.get("label") or t["what"].replace("_", " "),
                                                 ", note: " + t["proposed_note"] if t.get("proposed_note") else "")
                                  for t in rows)
                out.append({"group": sorted({t["metric_id"] for t in rows}, key=lambda i: self.order[i]), "facts": [
                    fact("%d headline target%s or parameter%s %s not set." % (
                        n, "" if n == 1 else "s", "" if n == 1 else "s", "is" if n == 1 else "are")),
                    fact("They are: %s." % names, in_md=False)]})
        return out

    def gap_fact(self, m):
        phrase = GAP_PHRASES.get(m.get("gap_code"), "no value could be computed")
        return fact("%s: no data, %s (source: %s)." % (self.short(m["id"]), phrase, short_source(m["source"])),
                    md="%s: no data, %s (%s)." % (self.short(m["id"]), phrase, compact_source(m["source"])))

    def item_fact(self, it):
        return fact("%s (%s, opened %s): %s Impact: %s Fix: %s" % (
            it["item_id"], it["team"].replace("_", " "), it["opened_date"], ensure_stop(clip(it["what"])),
            ensure_stop(clip(it["impact"])), ensure_stop(clip(it["fix"]))))

    def lowest_coverage(self, m):
        rows = [c for c in m.get("coverage") or [] if c.get("pct") is not None]
        return min(rows, key=lambda c: c["pct"]) if rows else None

    # -- build one item -----------------------------------------------------
    def build_item(self, rule, match):
        m, it = match.get("metric"), match.get("item")
        variant = dict(rule)
        if m and m["id"] in (rule.get("per_metric") or {}):
            variant.update(rule["per_metric"][m["id"]])
        horizon, jeff, reason = variant["horizon"], variant["jeff"], variant.get("jeff_reason")

        owner_note = None
        if it:
            owner_name, owner_is_fact = it.get("owner"), True
        elif rule.get("owner"):
            owner_name, owner_is_fact = rule["owner"], False
        else:
            owner_name, owner_is_fact = m.get("owner"), True
            owner_note = m.get("owner_proposed_note")
        action = variant["action"]
        if jeff == "check_in" and (owner_name is None or owner_name == "Jeff"):
            jeff, reason = "personal", "his_decision"
            if rule["level"] <= 2:
                horizon = "today"
            if owner_name is None:
                action = variant.get("action_owner_unset") or {
                    "type": "decision", "text": "Decide who owns this, then ask that person for the fix and its date."}
            else:
                action = {"type": "block_30", "text": "30-minute block on your own metric: " + action["text"].split(": ", 1)[-1]}

        subject_id = it["item_id"] if it else (m["id"] if m else rule["id"])
        fmt = {
            "short": self.short(m["id"]) if m else "",
            "owner": owner_name or "the owner",
            "item_id": it["item_id"] if it else "",
        }
        why = list(match["facts"])
        linked = self.off_metric.get(m["id"]) if m else None
        if linked and linked.get("impact"):
            why.append(fact("The owner reports (%s): impact: %s Fix: %s" % (
                ", ".join(linked.get("linked_items") or []), ensure_stop(linked["impact"]),
                ensure_stop(linked.get("fix") or "none entered")), in_md=False))
        why += judgments(variant["judgment"].format(**fmt))
        if match.get("extra_judgment"):
            why += judgments(match["extra_judgment"])
        if rule["basis"] == "absence_of_data":
            why += judgments(ABSENCE_SENTENCE, in_md=False)

        if owner_name is None:
            owner_sentences = [fact("No owner is named." if not owner_note else "No owner is named (note in the dictionary: %s)." % owner_note,
                                    md="No owner named.")]
        elif owner_is_fact:
            owner_sentences = [fact("%s owns it." % owner_name, md="%s." % owner_name)]
        else:
            owner_sentences = []
        if jeff == "personal":
            owner_sentences += judgments("Jeff acts himself: %s." % JEFF_REASONS[reason],
                                         md="Jeff acts: %s." % JEFF_REASONS_MD[reason])
        else:
            owner_sentences += judgments("The owner acts; Jeff's part is a check-in only.", md="Jeff: check-in only.")

        return {
            "rule_id": rule["id"],
            "level": rule["level"],
            "basis": rule["basis"],
            "tier_code": rule["tier"],
            "tier": self.cfg["tiers"][rule["tier"]],
            "horizon": horizon,
            "title": variant["title"].format(**fmt),
            "subject": {"kind": "off_plan_item" if it else ("metric" if m else "group"), "id": subject_id,
                        "metric_ids": [m["id"]] if m else (match.get("group") or ([it["metric_id"]] if it and it.get("metric_id") else []))},
            "metric": self.metric_block(m) if m else None,
            "off_plan_item": it,
            "why": why,
            "owner": {"name": owner_name, "note": owner_note, "jeff_role": jeff,
                      "jeff_reason": reason if jeff == "personal" else None, "sentences": owner_sentences},
            "action": {"type": action["type"], "by": "Jeff", "sends_anything": False,
                       "sentences": judgments(action["text"].format(**fmt))},
            "change": judgments(variant["change"].format(**fmt)),
        }

    def run(self):
        for rule in self.cfg["rules"]:
            matches = self.match(rule)
            if not matches:
                continue
            self.matched.add(rule["id"])
            blockers = [r for r in rule.get("suppressed_by") or [] if r in self.matched]
            if blockers:
                self.suppressed.append({"rule_id": rule["id"], "by": blockers[0],
                                        "reason": "one ask covers both; see %s" % blockers[0]})
                continue
            for match in matches:
                item = self.build_item(rule, match)
                self.items.append(item)
                if match.get("metric"):
                    (self.claimed if rule["basis"] == "measured" else self.blind_claimed).add(match["metric"]["id"])
                if match.get("item"):
                    self.items_claimed.add(match["item"]["item_id"])
        for rank, item in enumerate(self.items, start=1):
            item["rank"] = rank
        return self.items

    def not_recommended(self):
        """Signals that look off but have no item, with the Theory of Constraints reason."""
        used = set()
        for item in self.items:
            used.update(item["subject"]["metric_ids"])
        out = []
        for m in self.snap["metrics"]:
            if m["id"] in used:
                continue
            reason = None
            if m["status"] == "yellow":
                reason = "Yellow but not trending worse (trend: %s). Level 3 only raises yellow headlines that are getting worse." % trend_text(m) \
                    if m["tier"] == "headline" else "Yellow, and no level 1 to 5 rule covers it."
            elif m["status"] == "red":
                reason = "Red, but no level 1 to 5 rule covers this metric. Add a rule if it limits the goal."
            elif m.get("trend_good") is False:
                reason = "Moving the wrong way (%s) but not limiting the goal today: no target is missed and no level 1 to 5 rule covers it." % trend_text(m)
            if reason:
                out.append({"metric_id": m["id"], "name": m["name"], "status": m["status"], "display": m["display"],
                            "reason": {"tag": "JUDGMENT", "text": reason}})
        return out


def assign_sections(items, caps):
    """Rank order inside each section; overflow moves down; past month means not shown."""
    sections = {s: [] for s in SECTIONS}
    carry = []
    for s in SECTIONS:
        pool = sorted(carry + [i for i in items if i["horizon"] == s], key=lambda i: i["rank"])
        sections[s], carry = pool[:caps[s]], pool[caps[s]:]
    for s in SECTIONS:
        for item in sections[s]:
            item["section"] = s
    for item in carry:
        item["section"] = None
    return sections, carry


# ---------------------------------------------------------------------------
# context ("last checked") block
# ---------------------------------------------------------------------------

def load_context(root):
    files = sorted(glob.glob(os.path.join(root, "data", "context", "last_known_*.json")))
    if not files:
        return None
    try:
        with open(files[-1], "r", encoding="utf-8") as fh:
            ctx = json.load(fh)
    except (ValueError, OSError):
        return None
    if not isinstance(ctx, dict) or not ctx.get("label") or not isinstance(ctx.get("facts"), list):
        return None
    ctx["file"] = "data/context/" + os.path.basename(files[-1])
    return ctx


def context_line(ctx, items):
    """One labelled line for the note, only when an item shown in full is about the same thing."""
    if not ctx:
        return None
    shown = [i["rule_id"] for i in items]
    for f in ctx["facts"]:
        if f.get("focus_line") and any(r in shown for r in f.get("focus_rules") or []):
            return "%s: %s" % (ctx["label"], f["focus_line"])
    return None


# ---------------------------------------------------------------------------
# markdown
# ---------------------------------------------------------------------------

def tagged(sentences):
    return " ".join("%s %s" % (s["tag"], s.get("md") or s["text"]) for s in sentences if s.get("in_md", True))


def item_suffix(item, flag_no_data=True):
    flag = ", NO DATA" if flag_no_data and item["basis"] == "absence_of_data" else ""
    return "(%s, %s%s)" % (item["rule_id"], item["tier_code"], flag)


def title_line(n, item, flag_no_data=True):
    return "**%d. %s** %s" % (n, item["title"], item_suffix(item, flag_no_data))


def stub_line(n, item, flag_no_data=True):
    """Title-only form: number and title on one ordered-list line. The rule id and tier are
    left to the scoreboard and the JSON. NO DATA is still marked, unless the note's first
    line already says that every item is a no-data item."""
    flag = " (NO DATA)" if flag_no_data and item["basis"] == "absence_of_data" else ""
    return "%d. %s%s" % (n, item["title"], flag)


FIELD_RE = r"^(?:- )?\*{0,2}(Why|Owner|Do|Change):\*{0,2} "


def field_line(label, sentences):
    return "**%s:** %s" % (label, tagged(sentences))


def item_markdown(n, item, form="full", flag_no_data=True):
    """form: full (title + why, owner, do, change) | do (title + the next action) | title.

    A full or do item is one markdown paragraph: the title line, then one line per field, each
    starting with its bold label, with no blank line between them. A markdown viewer runs them
    together as one paragraph (which is what lets two full items fit a phone screen); a plain
    text viewer shows one field per line. Either way every field keeps its label and its tags.
    NO DATA is marked in the title unless the note's first line already says that every item
    is a no-data item."""
    if form == "title":
        return stub_line(n, item, flag_no_data)
    lines = [title_line(n, item, flag_no_data)]
    if form == "full":
        lines.append(field_line("Why", item["why"]))
        lines.append(field_line("Owner", item["owner"]["sentences"]))
    lines.append(field_line("Do", item["action"]["sentences"]))
    if form == "full":
        lines.append(field_line("Change", item["change"]))
    return "\n".join(lines)


def headline_sentences(snapshot, items):
    total = len(snapshot["metrics"])
    blind = sum(1 for m in snapshot["metrics"] if m["value"] is None)
    measured = [i for i in items if i["basis"] == "measured"]
    out = []
    if not items:
        out += judgments("Nothing needs you today: no rule fired on this snapshot.")
        if blind:
            out.append(fact("%d of %d metrics have no data, so quiet is not the same as healthy." % (blind, total)))
    elif not measured:
        if blind == total:
            out.append(fact("No metric has a value in this snapshot (%d of %d have no data)." % (blind, total),
                            md="%d of %d metrics have no data." % (blind, total)))
        else:
            out.append(fact("No rule fired on a measured problem; %d of %d metrics have no data." % (blind, total)))
        out += judgments("Every item below is recommended because data is missing, not because a problem was measured.",
                         md="Every item below is about missing data, not a measured problem.")
    elif len(measured) < len(items):
        out += judgments("Items marked NO DATA are recommended because data is missing, not because a problem was measured.")
    return out, {"metrics_total": total, "metrics_no_value": blind}


# -- how tall the note is on a phone ---------------------------------------------------
# The note has to fit one phone screen. focus.py cannot open a browser, so it estimates the
# rendered height from text metrics that WERE measured in a browser (validation/
# measure_font.js; the numbers are copied into focus_rules.yaml under markdown.fit). The model
# is the browser's default rendering of plain markdown at 16 px: paragraphs, "## " headings,
# "- " and "1. " lists, **bold**. validation/measure_notes.js then measures real notes in
# Chromium and checks the estimate against them.

def _blocks(markdown):
    """Split the note into blocks the way a markdown renderer does (only the forms we write)."""
    blocks, para, items, kind = [], [], [], None

    def flush():
        nonlocal para, items, kind
        if para:
            blocks.append(("p", [" ".join(para)]))
            para = []
        if items:
            blocks.append((kind, items))
            items, kind = [], None

    for line in markdown.split("\n"):
        if line.startswith("## "):
            flush()
            blocks.append(("h2", [line[3:]]))
        elif line.startswith("# "):
            flush()
            blocks.append(("h1", [line[2:]]))
        elif line.startswith("- ") or re.match(r"^\d+\. ", line):
            this = "ul" if line.startswith("- ") else "ol"
            if para or (items and kind != this):
                flush()
            kind = this
            items.append(line[2:] if this == "ul" else line.split(". ", 1)[1])
        elif not line.strip():
            flush()
        else:
            if items:
                flush()
            para.append(line)
    flush()
    return blocks


def _wrapped_lines(text, width_px, fit, scale=1.0, all_bold=False):
    """Greedy word wrap using measured character widths. Breaks at spaces only."""
    widths = fit["char_widths"]
    widest = {k: max(v) for k, v in widths.items()}

    def w(ch, bold):
        table = widths["bold" if bold else "regular"]
        code = ord(ch) - 32
        return (table[code] if 0 <= code < len(table) else widest["bold" if bold else "regular"]) * scale

    words, bold = [], all_bold
    for part in re.split(r"(\*\*)", text):
        if part == "**":
            bold = not bold if not all_bold else True
            continue
        for i, piece in enumerate(part.split(" ")):
            if i > 0:
                words.append(None)                  # a space, a place the line may break
            if piece:
                words.append((sum(w(ch, bold) for ch in piece), bold))
    lines, cur, pending_space = 1, 0.0, 0.0
    for tok in words:
        if tok is None:
            pending_space = w(" ", False)
            continue
        width, _ = tok
        if cur and cur + pending_space + width > width_px:
            lines += 1
            cur = width
        else:
            cur += (pending_space if cur else 0.0) + width
        if cur > width_px:
            # one word wider than the line: the scoreboard breaks it across lines
            extra = int(cur // width_px)
            lines += extra
            cur -= extra * width_px
        pending_space = 0.0
    return lines


def estimate_panel_height(markdown, fit):
    """Estimated height in px of the note inside the scoreboard's focus panel, from the top of
    the "Today's focus" heading to the bottom of the note card. The sizes mirror site/app.css
    (.note); each block has a top gap and nothing collapses."""
    panel = fit["panel"]
    total = panel["overhead_px"]
    for kind, parts in _blocks(markdown):
        if kind in ("h1", "h2"):
            total += panel["heading_gap"] + panel["line_px"] * _wrapped_lines(parts[0], panel["content_width"], fit, all_bold=True)
        elif kind == "p":
            total += panel["p_gap"] + panel["line_px"] * _wrapped_lines(parts[0], panel["content_width"], fit)
        else:
            total += panel["list_gap"] + panel["line_px"] * sum(
                _wrapped_lines(x, panel["content_width"] - panel["list_indent"], fit) for x in parts)
    return total


def estimate_height(markdown, fit):
    """Estimated rendered height in px of the note as plain markdown, 16 px type, on a screen
    fit['viewport_width'] wide. Vertical margins between blocks collapse to the larger one."""
    content = fit["viewport_width"] - 2 * fit["body_margin"]
    total, prev_margin = 0.0, fit["body_margin"]
    for kind, parts in _blocks(markdown):
        if kind == "h1":
            margin, height = fit["h1_margin"], fit["h1_line_px"] * _wrapped_lines(parts[0], content, fit, scale=2.0, all_bold=True)
        elif kind == "h2":
            margin, height = fit["h2_margin"], fit["h2_line_px"] * _wrapped_lines(parts[0], content, fit, scale=1.5, all_bold=True)
        elif kind == "p":
            margin, height = fit["p_margin"], fit["line_px"] * _wrapped_lines(parts[0], content, fit)
        else:
            margin = fit["list_margin"]
            height = fit["line_px"] * sum(_wrapped_lines(x, content - fit["list_indent"], fit) for x in parts)
        total += max(prev_margin, margin) + height
        prev_margin = margin
    return total + max(prev_margin, fit["body_margin"])


POINTER_LINE = "Full detail for This week and This month is on the scoreboard and in the JSON."
REQUIRED_FIELDS = ("Why", "Owner", "Do", "Change")


def render_markdown(date, headline, sections, hidden_count, ctx, hard_cap, target_words, fit=None):
    """Build the note. Returns (text, forms, context_line_or_None, layout).

    forms maps item number -> "full" | "do" | "title" | "cut". layout says how it was chosen.

    Two limits apply to every layout:
      - height: the estimated rendered height plus fit.safety_px must be at most
        fit.max_height_px, one phone screen, both as plain markdown (estimate_height) and in the
        scoreboard's focus panel (estimate_panel_height). Skipped when `fit` is None.
      - characters: at most hard_cap.

    Always in full (why, owner, do, change), whether or not it fits: every item under Today,
    and item 1 when Today is empty. A required field is never dropped from these to make the
    note fit. Items under This week and This month, in this order of preference:
      1. a title line each (number and title, one line), in reading order. If the note does
         not fit with a title line for every one of them, the tail is counted instead, in a
         "(+N more here: see the scoreboard.)" line per section, as few as it takes to fit;
      2. the "Do" line under each, in reading order, while it fits;
      3. the labelled last-checked line, when it supports an item whose detail is shown;
      4. the rest of an item's detail (why, owner, change), in reading order, while it fits.
    Whenever a This week or This month item is not in full, the note ends with POINTER_LINE.

    If the always-in-full items do not fit one screen even with every later item counted, the
    note is written with them in full and a title line for every later item (counting would
    hide content and still not fit), and layout["fits_one_screen"] is False: the overflow is
    reported, a required field is never dropped. If the note cannot be brought within hard_cap
    even with every later item counted, that is a self-check failure.
    """
    first = "**Focus %s.**" % date
    if headline:
        first += " " + tagged(headline)
    empty = {"today": "JUDGMENT Nothing needs you personally today.",
             "week": "JUDGMENT Nothing for this week.",
             "month": "JUDGMENT Nothing for this month."}
    flat = [(s, item) for s in SECTIONS for item in sections[s]]
    count = len(flat)
    # When every item is a no-data item the first line says so, and item lines need no flag.
    flag_no_data = any(item["basis"] != "absence_of_data" for _, item in flat)
    first_in_section, n = set(), 0
    for s in SECTIONS:
        if sections[s]:
            first_in_section.add(n + 1)
        n += len(sections[s])
    must = {i for i, (s, _) in enumerate(flat, start=1) if s == "today"}
    if count:
        must.add(1)
    later = [i for i in range(1, count + 1) if i not in must]

    def build(forms, with_ctx):
        parts, n = [first + "\n"], 0
        for s in SECTIONS:
            parts.append("\n## %s\n" % SECTION_TITLES[s])
            if not sections[s]:
                parts.append(empty[s] + "\n")
            cut, prev = 0, None
            for item in sections[s]:
                n += 1
                form = forms[n]
                if form == "cut":
                    cut += 1
                    continue
                if prev is not None and not (prev == "title" and form == "title"):
                    parts.append("\n")          # blank line, except between two title-only lines
                parts.append(item_markdown(n, item, form, flag_no_data) + "\n")
                prev = form
            if cut:
                parts.append("%s(+%s more here: see the scoreboard.)\n" % ("\n" if prev else "", cut_word(cut)))
        if hidden_count:
            parts.append("\n(%s more item%s did not fit the section caps: see the scoreboard.)\n" % (
                cut_word(hidden_count).capitalize(), "" if hidden_count == 1 else "s"))
        if any(forms[i] != "full" for i in later):
            parts.append("\n" + POINTER_LINE + "\n")
        detailed = [flat[i - 1][1] for i in sorted(forms) if forms[i] in ("full", "do")]
        line = context_line(ctx, detailed) if with_ctx else None
        if line:
            parts.append("\n" + line + "\n")
        return "".join(parts), line

    def measure(text):
        return estimate_height(text, fit) if fit else 0.0

    def measure_panel(text):
        return estimate_panel_height(text, fit) if fit and fit.get("panel") else 0.0

    def ok(text):
        if len(text) > hard_cap:
            return False
        return not fit or max(measure(text), measure_panel(text)) + fit["safety_px"] <= fit["max_height_px"]

    def words_ok(forms, n):
        """The per-section word target: a section's first item is always allowed its detail."""
        if n in first_in_section:
            return True
        text, _ = build(forms, False)
        s = flat[n - 1][0]
        return section_words(text)[s] <= target_words

    forms = {i: ("full" if i in must else "title") for i in range(1, count + 1)}
    fits = ok(build(forms, False)[0])
    if not fits:
        for keep in range(len(later) - 1, -1, -1):          # count the tail, as little as it takes
            trial = dict(forms)
            for i in later[keep:]:
                trial[i] = "cut"
            if ok(build(trial, False)[0]):
                forms, fits = trial, True
                break
    if not fits:
        for keep in range(len(later) - 1, -1, -1):          # over the screen either way: only the
            if len(build(forms, False)[0]) <= hard_cap:     # character cap may still count the tail
                break
            forms[later[keep]] = "cut"
    floor_text = build(forms, False)[0]
    if len(floor_text) > hard_cap:
        raise SelfCheckError([problem("even the shortest note, with item 1 in full, is over the character cap",
                                      "shortest note is %d characters, cap %d" % (len(floor_text), hard_cap))])
    with_ctx = False
    if fits:
        def upgrade(i, form):
            nonlocal forms
            if forms[i] not in ("title", "do") or forms[i] == form:
                return
            trial = dict(forms)
            trial[i] = form
            if ok(build(trial, with_ctx)[0]) and words_ok(trial, i):
                forms = trial

        for i in later:                                     # 2. the "Do" line
            upgrade(i, "do")
        if build(forms, True)[1] and ok(build(forms, True)[0]):
            with_ctx = True                                 # 3. the labelled last-checked line
        for i in later:                                     # 4. the rest of the detail
            upgrade(i, "full")
        if not with_ctx and build(forms, True)[1] and ok(build(forms, True)[0]):
            with_ctx = True
    text, line = build(forms, with_ctx)
    layout = {
        "est_height_px": round(measure(text), 1) if fit else None,
        "est_panel_height_px": round(measure_panel(text), 1) if fit and fit.get("panel") else None,
        "max_height_px": fit["max_height_px"] if fit else None,
        "fits_one_screen": fits if fit else None,
        "forms": {str(i): forms[i] for i in sorted(forms)},
        "required_in_full": sorted(must),
    }
    return text, forms, line, layout


def section_words(markdown):
    """Words under each section heading of the note."""
    out, current = {s: 0 for s in SECTIONS}, None
    by_title = {SECTION_TITLES[s]: s for s in SECTIONS}
    for line in markdown.splitlines():
        if line.startswith("## "):
            current = by_title.get(line[3:].strip())
        elif current and not line.startswith("(") and line != POINTER_LINE:
            out[current] += len(line.split())
    return out


def cut_word(n):
    words = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
    return words[n] if n < len(words) else "several"


# ---------------------------------------------------------------------------
# self-checks
# ---------------------------------------------------------------------------

def numbers_in(obj, out=None):
    """Every number in a JSON-like object: numeric leaves plus numbers written inside strings."""
    out = [] if out is None else out
    if isinstance(obj, bool) or obj is None:
        return out
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, str):
        for tok in NUM_RE.findall(obj):
            try:
                out.append(float(tok.replace(",", "")))
            except ValueError:
                pass
    elif isinstance(obj, dict):
        for v in obj.values():
            numbers_in(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            numbers_in(v, out)
    return out


def dates_in(obj, out=None):
    out = set() if out is None else out
    if isinstance(obj, str):
        out.update(DATE_RE.findall(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            dates_in(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            dates_in(v, out)
    return out


def _token_ok(tok, allowed):
    clean = tok.replace(",", "")
    decimals = len(clean.split(".")[1]) if "." in clean else 0
    value = float(clean)
    return any(abs(round(a, decimals) - value) < 1e-9 for a in allowed)


def header_counts(snapshot):
    """The snapshot-wide counts a FACT may state: how many metrics, how many have no value,
    how many are in each status, and the same for headline components and open targets."""
    metrics = snapshot["metrics"]
    heads = [m for m in metrics if m.get("tier") == "headline"]
    head_ids = {m["id"] for m in heads}
    unset = snapshot.get("targets_not_set") or []
    out = [len(metrics), sum(1 for m in metrics if m["value"] is None), len(heads),
           sum(1 for m in heads if m["value"] is None and m["status"] == "no_data"),
           len(unset), sum(1 for t in unset if t.get("metric_id") in head_ids)]
    out += list((snapshot.get("status_counts") or {}).values())
    return [float(x) for x in out]


def item_sources(item, snapshot, cfg):
    """What one item's FACT sentences may quote: (numbers, dates).

    Numbers: anything in the snapshot entry of a metric the item cites (subject.metric_ids),
    in the off-plan rows tied to the item or to those metrics, in the open-target rows of those
    metrics, a count of rows listed in one of those entries, the metric's short name, or a
    header count. Nothing from any other metric.
    """
    by_id = {m["id"]: m for m in snapshot["metrics"]}
    ids = [i for i in item["subject"]["metric_ids"] if i in by_id]
    cited = [by_id[i] for i in ids]
    pool = [cited, item.get("off_plan_item"), item["subject"]["id"],
            [o for o in snapshot.get("off_plan") or []
             if o.get("metric_id") in ids or o.get("item_id") == item["subject"]["id"]],
            [t for t in snapshot.get("targets_not_set") or [] if t.get("metric_id") in ids],
            [(cfg.get("short_names") or {}).get(i) for i in ids]]
    numbers = numbers_in(pool) + header_counts(snapshot)
    for m in cited:
        for value in m.values():
            if isinstance(value, list):
                numbers += [float(k) for k in range(len(value) + 1)]   # a count of some of its rows
    return numbers, dates_in(pool) | {snapshot.get("snapshot_date")}


def judgment_sources(item, cfg):
    """What a JUDGMENT sentence or a title may quote: numbers written in the rules (the rule
    texts and the proposed lines), plus digits inside this item's own id or owner name."""
    own = [] if item is None else [item["subject"]["id"], (item.get("owner") or {}).get("name")]
    return numbers_in([cfg.get("rules"), cfg.get("proposed_lines"), cfg.get("short_names"), own])


def _check_text(text, tag, numbers, dates, judgment_numbers, where, problems):
    for d in DATE_RE.findall(text):
        if d not in dates:
            problems.append(problem("%s: a date in a %s sentence has no traceable origin" % (where, tag),
                                    "%s: date %s in a %s sentence is not in what this item cites" % (where, d, tag)))
    rest = DATE_RE.sub(" ", text)
    allowed = numbers if tag == "FACT" else judgment_numbers
    origin = "the metric(s) this item cites, the snapshot header counts" if tag == "FACT" else "the rules file"
    for tok in NUM_RE.findall(rest):
        if not _token_ok(tok, allowed):
            problems.append(problem("%s: a number in a %s sentence has no traceable origin" % (where, tag),
                                    "%s: number %s in a %s sentence is not in %s" % (where, tok, tag, origin)))


TAG_SPLIT = re.compile(r"\b(FACT|JUDGMENT) ")


def _segments(text):
    """[(tag or None, text)] for a line written as 'FACT ... JUDGMENT ...'."""
    parts = TAG_SPLIT.split(text)
    out = [(None, parts[0])] if parts[0].strip() else []
    for i in range(1, len(parts) - 1, 2):
        out.append((parts[i], parts[i + 1]))
    return out


def audit_numbers(markdown, snapshot, cfg, ctx, items, headline=None):
    """Return a list of problems (see problem()): numbers or dates with no traceable origin.

    `items` are the items shown, in note order (item 1 first). Two passes:
      1. every sentence of every item, as stored in the JSON and shown on the scoreboard
         (both the full wording and the shorter note wording);
      2. the note itself, line by line: each line belongs to an item (by its number), to the
         headline, or to neither. A line that belongs to neither may hold no number at all.
    FACT numbers must come from item_sources(); JUDGMENT and title numbers from
    judgment_sources(); headline FACT numbers from header_counts(); the labelled
    "last checked" line from the context file.
    """
    problems = []
    sources = {n: item_sources(item, snapshot, cfg) for n, item in enumerate(items, start=1)}
    judg = {n: judgment_sources(item, cfg) for n, item in enumerate(items, start=1)}
    head_numbers, head_dates = header_counts(snapshot), {snapshot.get("snapshot_date")}
    no_numbers = judgment_sources(None, cfg)

    # pass 1: the stored sentences
    for n, item in enumerate(items, start=1):
        where = "item %d (%s)" % (n, item["rule_id"])
        for x in item["why"] + item["owner"]["sentences"] + item["action"]["sentences"] + item["change"]:
            for text in {x.get("text") or "", x.get("md") or ""}:
                _check_text(text, x.get("tag"), sources[n][0], sources[n][1], judg[n], where, problems)
        _check_text(item["title"], "JUDGMENT", [], sources[n][1], judg[n], where + " title", problems)
    for x in headline or []:
        _check_text(x.get("md") or x["text"], x["tag"], head_numbers, head_dates, no_numbers, "headline", problems)

    # pass 2: the note as written
    label = ctx["label"] if ctx else None
    current = 0                     # 0 = the first paragraph (headline); None = no owner
    for line in markdown.splitlines():
        if label and line.startswith(label):
            block_text = line.replace(label, " ")
            allowed_ctx = numbers_in(ctx.get("facts"))
            for tok in NUM_RE.findall(block_text):
                if not _token_ok(tok, allowed_ctx):
                    problems.append(problem("the last-checked line holds a number that is not in the context file",
                                            "number %s in the last-checked block is not in the context file" % tok))
            continue
        m = re.match(r"^(?:\*\*)?(\d+)\. ", line)
        if m:
            current = int(m.group(1)) if int(m.group(1)) in sources else None
            body = line[m.end():]
            body = re.sub(r"\((L[1-5]-[A-Z]+(?:-[A-Z]+)*), P[123](, NO DATA)?\)\s*$", " ", body)   # rule id and tier code
            where = "note line for item %s" % m.group(1)
            if current is None:
                problems.append(problem("the note numbers an item that is not in the list", "no item %s" % m.group(1)))
            else:
                _check_text(body, "JUDGMENT", [], sources[current][1], judg[current], where, problems)
            continue
        if line.startswith("## ") or not line.strip():
            if line.startswith("## "):
                current = None
            continue
        body = re.sub(FIELD_RE, "", line)
        if current == 0:
            body = re.sub(r"^\*\*Focus \d{4}-\d{2}-\d{2}\.\*\*", " ", body)
        for tag, text in _segments(body):
            if current and tag:
                _check_text(text, tag, sources[current][0], sources[current][1], judg[current],
                            "note line for item %d" % current, problems)
            elif current == 0 and tag:
                _check_text(text, tag, head_numbers, head_dates, no_numbers, "note headline", problems)
            else:
                _check_text(text, "untagged", [], set(), [], "a note line outside any item", problems)
    # the same problem can be seen in both passes; report each once
    seen, unique = set(), []
    for p in problems:
        if p["detail"] not in seen:
            seen.add(p["detail"])
            unique.append(p)
    return unique


def check_items(sections, caps):
    problems = []
    for s in SECTIONS:
        if len(sections[s]) > caps[s]:
            problems.append("section %s has %d items, cap %d" % (s, len(sections[s]), caps[s]))
        for item in sections[s]:
            for part in ("why", "change"):
                if not item[part]:
                    problems.append("%s: empty %s" % (item["rule_id"], part))
            if not any(x["tag"] == "FACT" for x in item["why"]):
                problems.append("%s: why has no FACT sentence" % item["rule_id"])
            sentences = item["why"] + item["owner"]["sentences"] + item["action"]["sentences"] + item["change"]
            for x in sentences:
                if x.get("tag") not in LABELS or not x.get("text"):
                    problems.append("%s: untagged sentence" % item["rule_id"])
            if item["action"]["type"] not in ACTION_TYPES:
                problems.append("%s: bad action type" % item["rule_id"])
            if s == "today" and item["owner"]["jeff_role"] != "personal":
                problems.append("%s: a check-in item is in Today" % item["rule_id"])
            if item["owner"]["jeff_role"] == "personal" and item["owner"]["jeff_reason"] not in JEFF_REASONS:
                problems.append("%s: personal without one of the three reasons" % item["rule_id"])
    return problems


# ---------------------------------------------------------------------------
# main build
# ---------------------------------------------------------------------------

def load_snapshot(root, date_str):
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str or ""):
        raise FocusError("--date must be YYYY-MM-DD")
    rel = os.path.join("data", "snapshots", date_str + ".json")
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        raise FocusError("no snapshot at %s. Run snapshot.py --date %s first." % (rel, date_str))
    try:
        with open(path, "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
    except (ValueError, OSError) as exc:
        raise FocusError("%s is not readable JSON (%s)" % (rel, exc.__class__.__name__))
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("metrics"), list) \
            or snapshot.get("snapshot_date") != date_str:
        raise FocusError("%s is not a snapshot for %s" % (rel, date_str))
    return snapshot, rel.replace(os.sep, "/")


def build_focus(root, date_str):
    snapshot, rel = load_snapshot(root, date_str)
    cfg = load_rules(root)
    ctx = load_context(root)

    engine = Engine(snapshot, cfg)
    items = engine.run()
    sections, hidden = assign_sections(items, cfg["caps"])
    shown = [i for s in SECTIONS for i in sections[s]]
    headline, counts = headline_sentences(snapshot, items)
    cap = cfg["markdown"]["hard_cap_chars"]
    fit = cfg["markdown"].get("fit")
    markdown, forms, ctx_line, layout = render_markdown(date_str, headline, sections, len(hidden), ctx, cap,
                                                        cfg["markdown"]["target_words"], fit)
    for n, item in enumerate(shown, start=1):
        item["number"] = n
        item["markdown_form"] = forms[n]
        item["in_markdown_in_full"] = forms[n] == "full"

    derived = engine.derived + [
        {"value": counts["metrics_total"], "how": "metrics in the snapshot"},
        {"value": counts["metrics_no_value"], "how": "metrics in the snapshot with value null"},
    ]
    problems = [problem(p) for p in check_items(sections, cfg["caps"])]
    problems += audit_numbers(markdown, snapshot, cfg, ctx, shown, headline)
    if len(markdown) > cap:
        problems.append(problem("the note is over the character cap", "note is %d characters, cap %d" % (len(markdown), cap)))
    if problems:
        raise SelfCheckError(problems)

    words = len(markdown.split())
    top = items[0] if items else None
    in_full = [n for n in forms if forms[n] == "full"]
    focus = {
        "focus_date": date_str,
        "snapshot_date": snapshot["snapshot_date"],
        "generated_from": rel,
        "dictionary_version": snapshot.get("dictionary_version"),
        "rules_version": cfg["version"],
        "labels": LABELS,
        "sends_anything": False,
        "failed": False,
        "quiet": not items,
        "all_items_are_absence_of_data": bool(items) and all(i["basis"] == "absence_of_data" for i in items),
        "counts": counts,
        "headline": headline,
        "constraint_of_the_day": None if not top else {
            "rule_id": top["rule_id"], "level": top["level"], "tier": top["tier"], "basis": top["basis"],
            "title": top["title"], "subject_id": top["subject"]["id"],
            "action": " ".join(s["text"] for s in top["action"]["sentences"]),
            "note": "Top-ranked focus item. Proposed input for the brief's Constraint of the Day; the brief decides.",
        },
        "sections": {s: {"title": SECTION_TITLES[s], "cap": cfg["caps"][s], "items": sections[s]} for s in SECTIONS},
        "ranked": [{"rank": i["rank"], "rule_id": i["rule_id"], "level": i["level"], "basis": i["basis"],
                    "subject_id": i["subject"]["id"], "section": i["section"], "tier": i["tier"]} for i in items],
        "not_shown": [{"rank": i["rank"], "rule_id": i["rule_id"], "title": i["title"], "subject_id": i["subject"]["id"],
                       "reason": "over the section caps"} for i in hidden],
        "suppressed": engine.suppressed,
        "not_recommended": engine.not_recommended(),
        "rules_without_signal": cfg.get("rules_without_signal") or [],
        "derived_counts": derived,
        "last_checked": last_checked_block(ctx, ctx_line),
        "markdown": {
            "file": "data/focus/%s.md" % date_str, "text": markdown, "chars": len(markdown), "words": words,
            "hard_cap_chars": cap, "target_words": cfg["markdown"]["target_words"],
            "target_words_applies_to": "each section",
            "words_by_section": section_words(markdown),
            "sections_within_target_words": all(w <= cfg["markdown"]["target_words"] for w in section_words(markdown).values()),
            "items_in_full": len(in_full),
            "items_with_do_line_only": sum(1 for f in forms.values() if f == "do"),
            "items_as_title_only": sum(1 for f in forms.values() if f == "title"),
            "items_counted_only": sum(1 for f in forms.values() if f == "cut"),
            "est_height_px": layout["est_height_px"], "est_panel_height_px": layout["est_panel_height_px"],
            "max_height_px": layout["max_height_px"],
            "fits_one_screen": layout["fits_one_screen"],
            "height_basis": None if not fit else "est_height_px: the note as plain markdown at %d px wide, 16 px type. est_panel_height_px: the note in the scoreboard's focus panel, heading to end of note. Text metrics: %s" % (
                fit["viewport_width"], fit.get("measured")),
        },
    }
    return focus, markdown


def last_checked_block(ctx, ctx_line):
    if not ctx:
        return None
    return {
        "label": ctx["label"], "source": ctx.get("source"), "file": ctx.get("file"), "use": ctx.get("use"),
        "reverified": bool(ctx.get("reverified")), "reverify_attempt": ctx.get("reverify_attempt"),
        "facts": [{"id": f.get("id"), "topic": f.get("topic"), "text": f.get("text"), "source": f.get("source"),
                   "related_metrics": f.get("related_metrics") or []} for f in ctx["facts"]],
        "line_in_markdown": ctx_line,
    }


FAILURE_FACT = "The focus note for %s could not be produced: it failed its own checks, so no recommendation is shown."
FAILURE_JUDGMENT = "Treat this as a fault in the tool, not as a quiet day. Read the scoreboard directly."


def build_failure(root, date_str, problems):
    """What is written when the self-check fails: a note that says so and why. No item, no
    recommendation, and none of the numbers that failed the check."""
    snapshot, rel = load_snapshot(root, date_str)
    try:
        cfg = load_rules(root)
    except FocusError:
        cfg = {"version": None, "caps": {s: 0 for s in SECTIONS}}
    ctx = load_context(root)
    reasons = []
    for p in problems:
        if p["public"] not in reasons:
            reasons.append(p["public"])
    headline = [fact(FAILURE_FACT % date_str)] + judgments(FAILURE_JUDGMENT)
    lines = ["**Focus %s.** %s" % (date_str, tagged(headline)), "", "Why it failed:"]
    lines += ["- %s." % r.rstrip(".") for r in reasons]
    markdown = "\n".join(lines) + "\n"
    total = len(snapshot["metrics"])
    focus = {
        "focus_date": date_str,
        "snapshot_date": snapshot["snapshot_date"],
        "generated_from": rel,
        "dictionary_version": snapshot.get("dictionary_version"),
        "rules_version": cfg.get("version"),
        "labels": LABELS,
        "sends_anything": False,
        "failed": True,
        "failure": {"message": FAILURE_FACT % date_str, "reasons": reasons,
                    "problems_detail": [p["detail"] for p in problems],
                    "note": "reasons are safe to show; problems_detail may quote the text that failed the check"},
        "quiet": False,
        "all_items_are_absence_of_data": False,
        "counts": {"metrics_total": total, "metrics_no_value": sum(1 for m in snapshot["metrics"] if m["value"] is None)},
        "headline": headline,
        "constraint_of_the_day": None,
        "sections": {s: {"title": SECTION_TITLES[s], "cap": (cfg.get("caps") or {}).get(s, 0), "items": []} for s in SECTIONS},
        "ranked": [], "not_shown": [], "suppressed": [], "not_recommended": [],
        "rules_without_signal": cfg.get("rules_without_signal") or [],
        "derived_counts": [],
        "last_checked": last_checked_block(ctx, None),
        "markdown": {"file": "data/focus/%s.md" % date_str, "text": markdown, "chars": len(markdown),
                     "words": len(markdown.split()), "items_in_full": 0, "items_as_title_only": 0,
                     "fits_one_screen": None},
    }
    return focus, markdown


def write_focus(root, focus, markdown):
    folder = os.path.join(root, "data", "focus")
    os.makedirs(folder, exist_ok=True)
    date = focus["focus_date"]
    md_path = os.path.join(folder, date + ".md")
    json_path = os.path.join(folder, date + ".json")
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write(markdown)
    with open(json_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(focus, indent=2, sort_keys=True, ensure_ascii=True) + "\n")
    dated = sorted(n for n in os.listdir(folder) if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", n))
    latest = os.path.join(folder, "latest.json")
    with open(os.path.join(folder, dated[-1]), "r", encoding="utf-8") as src, open(latest, "w", encoding="utf-8") as dst:
        dst.write(src.read())
    return md_path, json_path, latest


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write the daily focus note from a snapshot. Sends nothing.")
    parser.add_argument("--date", required=True, help="snapshot date, YYYY-MM-DD")
    parser.add_argument("--root", default=APP, help="app folder holding data/ (default: this script's folder)")
    args = parser.parse_args(argv)
    root = os.path.abspath(args.root)
    try:
        focus, markdown = build_focus(root, args.date)
    except FocusError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    except SelfCheckError as exc:
        # Never silently nothing: write a note that says the note could not be produced, and why.
        print("SELF-CHECK FAILED, no recommendation written: %s" % exc, file=sys.stderr)
        focus, markdown = build_failure(root, args.date, exc.problems)
        for p in write_focus(root, focus, markdown):
            print("wrote failure note %s" % p, file=sys.stderr)
        return 3
    paths = write_focus(root, focus, markdown)
    md = focus["markdown"]
    print("focus %s: today %d, week %d, month %d, not shown %d | %d chars (cap %d) | est. height %s px plain, %s px in the panel, of %s (fits one screen: %s) | %d words; by section %s (target %d each) | %d in full, %d do-line, %d title only, %d counted only" % (
        focus["focus_date"], len(focus["sections"]["today"]["items"]), len(focus["sections"]["week"]["items"]),
        len(focus["sections"]["month"]["items"]), len(focus["not_shown"]), md["chars"], md["hard_cap_chars"],
        md["est_height_px"], md["est_panel_height_px"], md["max_height_px"], md["fits_one_screen"],
        md["words"], "/".join(str(md["words_by_section"][s]) for s in SECTIONS), md["target_words"],
        md["items_in_full"], md["items_with_do_line_only"], md["items_as_title_only"], md["items_counted_only"]))
    for p in paths:
        print("wrote %s" % p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
