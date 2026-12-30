"""Shared helpers: build a throwaway app root so tests never touch the real data/ or manual/."""
import json
import os
import shutil
import sys
import tempfile

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(APP, "tests", "fixtures")
if APP not in sys.path:
    sys.path.insert(0, APP)

import snapshot  # noqa: E402


def make_root(manual=(), raw_dates=()):
    """Temp root with the real metrics.yaml, queries/ and header-only manual/ tables.

    manual: fixture table names to overlay; raw_dates: fixture raw date folders to copy in.
    """
    root = tempfile.mkdtemp(prefix="scoreboard-test-")
    shutil.copy(os.path.join(APP, "metrics.yaml"), root)
    shutil.copytree(os.path.join(APP, "queries"), os.path.join(root, "queries"))
    os.makedirs(os.path.join(root, "manual"))
    for name in os.listdir(os.path.join(APP, "manual")):
        if name.endswith(".csv"):
            # header line only, whatever the real file holds
            with open(os.path.join(APP, "manual", name), encoding="utf-8") as fh:
                header = fh.readline()
            with open(os.path.join(root, "manual", name), "w", encoding="utf-8") as fh:
                fh.write(header)
    for table in manual:
        shutil.copy(os.path.join(FIXTURES, "manual", table + ".csv"), os.path.join(root, "manual"))
    for date in raw_dates:
        shutil.copytree(os.path.join(FIXTURES, "raw", date), os.path.join(root, "data", "raw", date))
    return root


def run(root, date):
    snap = snapshot.build_snapshot(root, date)
    snapshot.write_snapshot(root, snap)
    return snap


def by_id(snap):
    return {m["id"]: m for m in snap["metrics"]}


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
