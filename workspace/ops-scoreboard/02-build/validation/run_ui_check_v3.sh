#!/usr/bin/env bash
# v3 browser checks (second verification). Same as run_ui_check_v2.sh, except: it uses
# measure_notes_v3.js, writes to screens_v3/ and notes_height_v3.json, and screenshots the real
# note, S48 (SYNTHETIC, the fullest note) and S65 (SYNTHETIC, a note that says it is over one screen).
# v2 browser checks. Builds SYNTHETIC inputs in a new temp folder, serves the real root and one
# SYNTHETIC root (scenario S48) on 127.0.0.1, then runs:
#   measure_notes.js   every scenario note, plus the real note, rendered at 390 x 844
#   ui_check_v2.js     the fixes that live in the page (target not set, stale banner, ...)
# Writes only under validation/ (screens_v3/, notes_height_v3.json). Reads the real data/, never writes it.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP="$HERE/../app"
TMP="$(mktemp -d)"
python3 "$APP/validate.py" --notes-dir "$TMP/notes" | tail -6
python3 "$APP/validate.py" --materialize S48 --out "$TMP/mixed" | head -1
# the real note, measured with the scenario notes
REAL_DATE="$(python3 -c "import json;print(json.load(open('$APP/data/latest.json'))['snapshot_date'])")"
cp "$APP/data/focus/$REAL_DATE.md" "$TMP/notes/REAL_$REAL_DATE.md"
cp "$APP/data/focus/$REAL_DATE.json" "$TMP/notes/REAL_$REAL_DATE.focus.json"
cp "$APP/data/snapshots/$REAL_DATE.json" "$TMP/notes/REAL_$REAL_DATE.snapshot.json"
PIDS=()
python3 "$APP/serve.py" --port 8765 >/dev/null 2>&1 & PIDS+=($!)
python3 "$APP/serve.py" --port 8766 --root "$TMP/mixed" >/dev/null 2>&1 & PIDS+=($!)
sleep 1.5
cd "$HERE"
node measure_notes_v3.js "$TMP/notes" http://127.0.0.1:8765/site/ notes_height_v3.json screens_v3 "REAL_$REAL_DATE" S48 S64 S65 S66; RC=$?
echo "note measurement exit $RC"
node ui_check_v2.js screens_v3 http://127.0.0.1:8765/site/ http://127.0.0.1:8766/site/ "$TMP/notes"; RC2=$?
echo "ui check v2 exit $RC2"
kill "${PIDS[@]}" 2>/dev/null
[ "$RC" -eq 0 ] && [ "$RC2" -eq 0 ]
