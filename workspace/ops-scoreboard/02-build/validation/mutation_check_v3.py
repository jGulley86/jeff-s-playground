#!/usr/bin/env python3
"""Planted defects for the v3 fixes (G1 to G3). SYNTHETIC inputs only.

For each plant: copy the app to a new temp folder, undo one fix there by a text replacement,
run that copy's validate.py over all scenarios and record which fail. The real app is only
read. A plant that no scenario notices is a fix nobody is guarding.

    python3 mutation_check_v3.py            # writes mutation_check_v3_results.json beside this file

Standard library only. Takes about a minute per plant.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "app")

PLANTS = [
    ("P1", "G1", "snapshot.py", "negative manual cells are not rejected (the defect the verifier found)",
     '''    if not bad:
        return None
    return {"gap_reason": "manual value rejected''',
     '''    if True:
        return None
    return {"gap_reason": "manual value rejected'''),
    ("P2", "G1", "snapshot.py", "a negative row is silently left out of the expedite sum instead of blocking it",
     '''    bad = impossible_manual(entries, "amount_usd", ctx)
    if bad:
        return bad
    breakdown = {}''',
     '''    entries = [r for r in entries if r["amount_usd"] >= 0]
    breakdown = {}'''),
    ("P3", "G2", "focus.py", "only item 1 is required in full (the v2 note): Today's second item may be a title line",
     '''    must = {i for i, (s, _) in enumerate(flat, start=1) if s == "today"}''',
     '''    must = set()'''),
    ("P4", "G2", "focus.py", "the Owner line is left out of a full item",
     '''        lines.append(field_line("Owner", item["owner"]["sentences"]))''',
     '''        pass'''),
    ("P5", "G2", "focus.py", "the closing line that says where the full detail is, is not written",
     '''        if any(forms[i] != "full" for i in later):
            parts.append("\\n" + POINTER_LINE + "\\n")''',
     '''        if False:
            parts.append("\\n" + POINTER_LINE + "\\n")'''),
    ("P6", "G2", "focus.py", "a note that is over one screen says that it fits",
     '''        "fits_one_screen": fits if fit else None,
        "forms"''',
     '''        "fits_one_screen": True if fit else None,
        "forms"'''),
    ("P7", "G2", "focus.py", "later items never get their Do line, even with room",
     '''        for i in later:                                     # 2. the "Do" line
            upgrade(i, "do")''',
     '''        for i in []:                                        # 2. the "Do" line
            upgrade(i, "do")'''),
    ("P8", "G2", "focus.py", "field lines lose their FACT / JUDGMENT tags",
     '''    return "**%s:** %s" % (label, tagged(sentences))''',
     '''    return "**%s:** %s" % (label, " ".join(s.get("md") or s["text"] for s in sentences if s.get("in_md", True)))'''),
]


def main():
    rows = []
    for pid, fix, file, what, old, new in PLANTS:
        tmp = tempfile.mkdtemp(prefix="scoreboard-mutation-v3-")
        copy = os.path.join(tmp, "app")
        shutil.copytree(APP, copy, ignore=shutil.ignore_patterns("__pycache__"))
        path = os.path.join(copy, file)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        row = {"id": pid, "fix": fix, "file": file, "planted": what}
        if text.count(old) != 1:
            row.update({"applied": False, "caught": None, "note": "the text to replace was found %d times" % text.count(old)})
        else:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text.replace(old, new))
            out = os.path.join(tmp, "results.json")
            proc = subprocess.run([sys.executable, os.path.join(copy, "validate.py"), "--json", out], capture_output=True, text=True)
            with open(out, encoding="utf-8") as fh:
                res = json.load(fh)
            failed = [r for r in res["results"] if r["result"] != "PASS"]
            row.update({"applied": True, "exit": proc.returncode, "caught": bool(failed),
                        "core_failing": [r["id"] for r in failed if r["group"] == "core"],
                        "added_failing": [r["id"] for r in failed if r["group"] != "core"],
                        "first_reasons": sorted({(r["mismatches"] + r["invariant_failures"])[0][:140] for r in failed})[:4]})
        shutil.rmtree(tmp, ignore_errors=True)
        rows.append(row)
        print("%s %s caught=%s core=%d added=%d  %s" % (pid, fix, row.get("caught"), len(row.get("core_failing") or []),
                                                      len(row.get("added_failing") or []), what))
    with open(os.path.join(HERE, "mutation_check_v3_results.json"), "w", encoding="utf-8") as fh:
        json.dump({"plants": len(rows), "caught": sum(1 for r in rows if r.get("caught")), "results": rows}, fh, indent=2)
    return 0 if all(r.get("caught") for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
