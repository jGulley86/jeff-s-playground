#!/usr/bin/env bash
# Builds three SYNTHETIC roots in a new temp folder, serves them and the real root on
# 127.0.0.1, and runs ui_check.js and ui_crops.js. Writes only under validation/screens/.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP="$HERE/../app"
TMP="$(mktemp -d)"
python3 "$APP/validate.py" --materialize S48 --out "$TMP/mixed" | head -1
python3 "$APP/validate.py" --materialize S18 --out "$TMP/not_graded" | head -1
python3 "$APP/validate.py" --materialize S47 --out "$TMP/trends" | head -1
PIDS=()
python3 "$APP/serve.py" --port 8765 >/dev/null 2>&1 & PIDS+=($!)
python3 "$APP/serve.py" --port 8766 --root "$TMP/mixed" >/dev/null 2>&1 & PIDS+=($!)
python3 "$APP/serve.py" --port 8767 --root "$TMP/not_graded" >/dev/null 2>&1 & PIDS+=($!)
python3 "$APP/serve.py" --port 8768 --root "$TMP/trends" >/dev/null 2>&1 & PIDS+=($!)
sleep 1.5
TARGETS="real=http://127.0.0.1:8765/site/ synthetic_mixed=http://127.0.0.1:8766/site/ synthetic_not_graded=http://127.0.0.1:8767/site/ synthetic_trends=http://127.0.0.1:8768/site/"
cd "$HERE"
node ui_check.js screens $TARGETS; RC=$?
node ui_crops.js screens $TARGETS || RC=1
kill "${PIDS[@]}" 2>/dev/null
echo "ui check exit $RC"
exit $RC
