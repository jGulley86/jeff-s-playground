#!/usr/bin/env python3
"""Can the v2 scenarios fail? Plant one defect at a time and see which scenarios catch it.

Usage:  python3 mutation_check_v2.py            (writes mutation_check_v2_results.json here)
        python3 mutation_check_v2.py N13 N14    (re-run some; their rows replace the saved ones)

Each defect undoes one of the fixes made after review. For each, the whole app folder is copied
to a new temp folder, the defect is planted in the COPY, and the copy's own validate.py runs
all scenarios there. The real app is only read. A defect that no scenario catches is reported
as NOT CAUGHT: it means that fix is guarded by unit tests only, or not at all.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "app")

MUTATIONS = [
    ("N1", "F3", "snapshot.py", "a late deployment with no reason is counted as 'not parts' again",
     "    if no_reason:\n        # A late deployment with no reason could be late for parts.",
     "    if False:\n        # A late deployment with no reason could be late for parts."),
    ("N2", "F7", "snapshot.py", "a team with no baseline row counts fully as over baseline again",
     "    if extra:\n        # Without a baseline row", "    if False:\n        # Without a baseline row"),
    ("N3", "F6", "snapshot.py", "a share with numerator above denominator is shown",
     "    if num > den:\n", "    if False:\n"),
    ("N4", "F6", "snapshot.py", "a percent over 100 is shown (both guards removed)",
     ['if metric["unit"] == "percent" and v > 100:', 'if value is not None and metric["unit"] == "percent" and not 0 <= value <= 100:'],
     ['if False:', 'if False:']),
    ("N5", "F6", "snapshot.py", "a query result dated after the snapshot is used",
     "            if as_of > snap:\n", "            if False:\n"),
    ("N6", "F6", "snapshot.py", "values from untested queries are not flagged",
     '    entry["query_untested"] = untested\n', '    entry["query_untested"] = False\n'),
    ("N7", "F6", "focus.py", "the focus FACT does not say 'untested query'",
     '        untested = "; untested query" if m.get("query_untested") else ""\n        return fact(',
     '        untested = ""\n        return fact('),
    ("N8", "F2", "focus.py", "the blind-headline count leaves out components already covered (the v1 defect)",
     '            blind = [m for m in self.snap["metrics"] if m["tier"] == "headline" and m["value"] is None\n                     and m["status"] == "no_data"]\n',
     '            blind = [m for m in self.snap["metrics"] if m["tier"] == "headline" and m["value"] is None\n                     and m["status"] == "no_data" and m["id"] not in self.blind_claimed]\n'),
    ("N9", "F9", "focus.py", "free text is cut at a fixed character again (the v1 clip)",
     "    if len(text) <= limit:\n        return text\n    words = text.split(\" \")",
     "    if len(text) <= limit:\n        return text\n    return text[:limit - 3].rstrip() + \"...\"\n    words = text.split(\" \")"),
    ("N10", "F9", "focus.py", "a failed self-check writes nothing again",
     "        for p in write_focus(root, focus, markdown):\n            print(\"wrote failure note %s\" % p, file=sys.stderr)\n        return 3",
     "        return 3"),
    ("N11", "F1", "snapshot.py", "the unset parameter is not named on the entry",
     '        if p.get("status") == "not_set":\n            unset.append({"name": pname, "label"',
     '        if False:\n            unset.append({"name": pname, "label"'),
    ("N12", "F11", "snapshot.py", "an unknown off-plan metric id is not flagged",
     '                item["metric_id_known"] = r["metric_id"] in known\n', '                item["metric_id_known"] = True\n'),
    ("N13", "F5", "focus.py", "the note is not limited to one screen (character cap only)",
     '        return not fit or max(measure(text), measure_panel(text)) + fit["safety_px"] <= fit["max_height_px"]', "        return True"),
    ("N14", "F5", "focus.py", "item 1 is written as a title line, not in full",
     ['    if count:\n        forms[1] = "full"\n', 'trial = {i: ("full" if i == 1 else "title" if i <= last else "cut") for i in forms}'],
     ['    if count:\n        forms[1] = "title"\n', 'trial = {i: ("title" if i <= last else "cut") for i in forms}']),
    ("N15", "F8", "snapshot.py", "the grading text shows the internal threshold code again",
     'entry["display"], entry["target_display"], THRESHOLD_WORDS[metric["threshold_status"]])',
     'entry["display"], entry["target_display"], "thresholds " + metric["threshold_status"])'),
    ("N16", "F11", "focus_rules.yaml", "the two signal gaps are not disclosed",
     "  - id: L1-EARLY\n", "  - id: L1-EARLYX\n"),
    ("N17", "F10", "focus.py", "the engine quotes another metric's number in an item's FACT",
     '                facts = [self.value_fact(m)]\n                if m.get("pct_of_plan") is not None:',
     '                facts = [self.value_fact(m), fact("Headcount is at 37,400,000.")]\n                if m.get("pct_of_plan") is not None:'),
]


def main():
    only = sys.argv[1:]                      # optional: ids to re-run; their rows replace the saved ones
    out = []
    target = os.path.join(HERE, "mutation_check_v2_results.json")
    if only and os.path.isfile(target):
        with open(target, encoding="utf-8") as fh:
            out = [row for row in json.load(fh) if row["id"] not in only]
    for mid, fix, fname, what, old, new in MUTATIONS:
        if only and mid not in only:
            continue
        tmp = tempfile.mkdtemp(prefix="scoreboard-mutation-")
        copy = os.path.join(tmp, "app")
        try:
            shutil.copytree(APP, copy, ignore=shutil.ignore_patterns("__pycache__"))
            path = os.path.join(copy, fname)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            olds, news = (old, new) if isinstance(old, list) else ([old], [new])
            if any(text.count(o) != 1 for o in olds):
                out.append({"id": mid, "fix": fix, "file": fname, "defect": what, "error": "anchor text not found exactly once"})
                print("%-4s COULD NOT PLANT (%s)" % (mid, what))
                continue
            for o, n in zip(olds, news):
                text = text.replace(o, n)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            results = os.path.join(tmp, "results.json")
            proc = subprocess.run([sys.executable, os.path.join(copy, "validate.py"), "--json", results],
                                  capture_output=True, text=True)
            with open(results, encoding="utf-8") as fh:
                data = json.load(fh)
            failed = [r["id"] for r in data["results"] if r["result"] != "PASS"]
            out.append({"id": mid, "fix": fix, "file": fname, "defect": what, "validate_exit": proc.returncode,
                        "scenarios_run": data["scenarios_run"], "failed": failed,
                        "failed_core": [i for i in failed if int(i[1:]) <= 50],
                        "failed_added": [i for i in failed if int(i[1:]) > 50],
                        "caught": bool(failed)})
            print("%-4s %-10s %2d failed  %s  (%s)" % (mid, "CAUGHT" if failed else "NOT CAUGHT", len(failed), ", ".join(failed[:8]), what))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    out.sort(key=lambda row: int(row["id"][1:]))
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
