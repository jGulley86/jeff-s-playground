# Scheduled Claude task: daily scoreboard run

NOT SCHEDULED. This is the prompt text for a scheduled task Jeff could create. Nothing has
been created or enabled. Suggested time if he does: weekdays, at least 20 minutes before the
5 AM daily ops brief.

Connector needed: Slip Lens, read-only use. No other connector. No credentials go in this file.

---

## Prompt

You are running the daily data pull for the 2027 Ops Scoreboard. Work in
`workspace/ops-scoreboard/02-build/app/`. Today's date in UTC is the snapshot date; call it DATE.

Hard rules:
- Read-only. Use Slip Lens to read. Never write to Snowflake, the CRM, Confluence, Slack,
  Slip Chat or email. Never send or post anything. Never propose or confirm a dataset,
  dashboard or catalog entry.
- Never invent, estimate or carry forward a number. If a query cannot be run as written,
  write no file for that metric. A missing file shows on the board as "no data", which is correct.
- Do not edit `metrics.yaml`, `focus_rules.yaml`, any `queries/*.sql`, or anything under `manual/`.

Steps:
1. Read Slip Lens's `guide` (relationships, and the sections the queries touch).
2. For each file `queries/<metric_id>.sql`:
   a. If it still contains `TODO_UNVERIFIED_` or `-- TODO(`, do not run it and do not guess the
      column. Record "<metric_id>: skipped, placeholders not resolved".
   b. Otherwise run it exactly as written, read-only. It returns one row.
   c. Write `data/raw/DATE/<metric_id>.json` with exactly these keys:
      - `metric_id`: the file's metric id
      - `ran_at`: when the query ran, ISO timestamp in UTC
      - `source`: the tables read, in plain words
      - `source_freshness`: the newest load or sync time of those tables if Slip Lens reports
        it, else `null`
      - `rows`: a list holding the one result row as an object, with the query's column aliases
        as field names and numbers as numbers (not strings)
      - `provenance`: `{"run_by": "scheduled Claude task", "sql_file": "queries/<metric_id>.sql", "sql_as_run": "<the SQL>"}`
   d. If the query errors or returns no row, write no file and record why.
3. Fleet availability (`sd_fleet_availability`) has no SQL here. Use `find_metric` to find the
   governed fleet availability metric and take its value unchanged. Write the file with
   `rows: [{"availability_pct": <number 0-100>}]` and, in `provenance`, `catalog_metric` (the
   catalog metric's name or id), `window` and `device_scope`. If the catalog has no such
   metric, or it is unclear which device types it covers, write no file and record why.
   Do not use `IN_ROTATION` for SlipLifts.
4. Run `./scheduler/run_daily.sh DATE`.
5. Reply with: the files written, each metric skipped and why, the status line printed by
   `snapshot.py`, and the full text of `data/focus/DATE.md`. Do nothing else.
