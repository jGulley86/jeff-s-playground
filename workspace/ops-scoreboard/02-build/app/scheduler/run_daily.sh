#!/usr/bin/env bash
# Daily scoreboard run: snapshot, then focus note, for one date.
#
#   ./run_daily.sh                # today's date in UTC
#   ./run_daily.sh 2026-12-30     # a given date
#   ROOT=/some/root ./run_daily.sh 2026-12-30
#
# Reads only local files under the app root. Makes no network call, holds no credential,
# sends nothing. Whoever has warehouse access must already have dropped today's query results
# in data/raw/<date>/ (see ../README.md); without them the snapshot honestly shows "no data".
#
# Nothing calls this script on a schedule. See OPTIONS.md.
set -euo pipefail

APP="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT="${ROOT:-$APP}"
DATE="${1:-$(date -u +%Y-%m-%d)}"

if ! [[ "$DATE" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
  echo "ERROR: date must be YYYY-MM-DD, got '$DATE'" >&2
  exit 2
fi

python3 "$APP/snapshot.py" --date "$DATE" --root "$ROOT"
python3 "$APP/focus.py" --date "$DATE" --root "$ROOT"
echo "done: $ROOT/data/latest.json and $ROOT/data/focus/latest.json are for $DATE"
