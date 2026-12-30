# 2027 Ops Scoreboard

Metric dictionary, data layer, scoreboard site, focus engine, a scheduler that is switched
off, and a validation harness of 66 synthetic scenarios (S01 to S50 are the 50 iterations;
S51 to S66 were added after the two reviews).

**State on 2026-12-30:** every metric reads "no data". No query has been run (the
builder had no warehouse access; all are `tested: false`) and every manual table is
empty. Nothing in this folder is a measured number.

## Layout

| Path | What it is |
|---|---|
| `metrics.yaml` | The metric dictionary (version `1.2.0`). Teams, manual-table column specs, one entry per metric. Read by `snapshot.py`; the UI and focus engine should read it too. |
| `queries/<metric_id>.sql` | One read-only SELECT per warehouse metric. Untested. Identifiers starting `TODO_UNVERIFIED_` are placeholders, not columns. |
| `manual/<table>.csv` | Manual-entry tables, header only. Column docs in `manual/README.md`. |
| `data/raw/<YYYY-MM-DD>/<metric_id>.json` | Query results, dropped by a runner that has warehouse access. The app has no credentials and never queries anything. |
| `data/snapshots/<YYYY-MM-DD>.json` | One snapshot per day. History is what makes trend possible. |
| `data/latest.json` | Copy of the newest snapshot by date. |
| `snapshot.py` | Builds the snapshot. Standard library + PyYAML. No network. |
| `focus.py` + `focus_rules.yaml` | Builds the daily focus note from one snapshot. Rules are a readable table. Sends nothing. |
| `data/focus/<YYYY-MM-DD>.md`, `.json`, `latest.json` | The focus note. The JSON is what the site and Jeff's brief read. |
| `data/context/last_known_2026-12-28.json` | Source prompt section 3 figures, labelled "last checked Dec 21-28, 2026, not re-verified". Context only: never a metric value. |
| `site/` | The scoreboard: `index.html`, `app.css`, `app.js`. See `site/README.md`. |
| `serve.py` | Local read-only viewer for the site. |
| `scheduler/` | `run_daily.sh`, plus two scheduling options, both off. See `scheduler/OPTIONS.md`. |
| `docs/WIRING.md` | How the existing daily brief and Jots page could read the focus JSON. Not wired. |
| `validate.py` + `tests/scenarios/` | 66 synthetic end-to-end scenarios with hand-written expected results: S01 to S50 (the 50 iterations) and S51 to S66 (added after review). `validate.py` runs every file in the folder and prints the two groups separately. |
| `tests/` | `unittest` suite. `tests/fixtures/`, `tests/scenarios/` and `tests/scenario_bases/` are SYNTHETIC. |

## Run

```
cd workspace/ops-scoreboard/02-build/app
python3 snapshot.py --date 2026-12-30            # uses this folder
python3 snapshot.py --date 2026-12-30 --root /some/other/app/folder
python3 focus.py --date 2026-12-30               # after snapshot.py, same --root rule
./scheduler/run_daily.sh 2026-12-30              # both, in order
python3 serve.py                                 # then open http://127.0.0.1:8765/site/
python3 -m unittest discover -s tests
python3 validate.py                              # all 66 scenarios (S01-S50 + S51-S66) in temp folders; exit 1 on any failure
```

Exit code 0 on success, 2 if `metrics.yaml` is invalid or the date is malformed.
Running the same date twice with the same inputs writes the same bytes. Trend only
looks at snapshots dated before `--date`, so re-running an old date is safe, and
`latest.json` never moves backwards.

## How a metric gets its status

| Situation | value | display | status |
|---|---|---|---|
| No raw file / empty manual table / rejected file | null | `no data` | `no_data` |
| Input is stale | null (value kept under `last_known`, labelled) | `no data` | `no_data`, `stale: true` |
| A parameter the formula needs is not set (ready lead days, cash-check dollar threshold) | null | `target not set` | `target_not_set` |
| Value present, no target | value | value | `target_not_set` |
| Value present, target set | value | value | `green` / `yellow` / `red` from thresholds |
| CARR total with no plan row for the month | value | value | `not_graded` (year-end target still shown) |

`target_not_set` means only that: the target, or a parameter the target needs, is not set.
`not_graded` means the value and the target both exist but there is no agreed basis to grade
against. Neither is ever on the off-plan list. Every metric with no value also carries
`gap_code` (`table_empty`, `table_error`, `not_computable`, `raw_missing`, `raw_rejected`,
`raw_unusable`, `stale`, `parameter_not_set`), which the focus engine and the site read.

An empty manual table is never read as zero. A null query result is never read as zero.
Every null carries `gap_reason` and a named `source`, and appears in `gaps`.

A manual entry that cannot be true is rejected the same way a query result is. A negative
number in any number column of a manual table (days, dollar amounts, headcount, a measure),
or a percent above 100, gives the metric that reads it no value, and the reason names the
file, the row and the column, for example "manual/month_end_close.csv row 2, column
close_business_days is -4". The entry is neither shown nor silently left out of a sum.
Entering the same key again with a later `as_of` and a possible value clears it. Headcount
over baseline is a difference and may be below zero; the headcount rows may not.

Thresholds: `higher_better` is green at or above `green`, yellow at or above `yellow`, else red;
`lower_better` mirrors it. `yellow: null` means no yellow band. `threshold_status` says whether
the bands are `proposed` or `derived_from_stated_target`. None are agreed.

Staleness (all limits are proposals, set per metric in `metrics.yaml`):
- `stale_after_days` is judged on `as_of`: for manual metrics the latest `as_of` among the rows used; for warehouse metrics the date the query ran (`ran_at`).
- `source_stale_after_days` (warehouse and catalog metrics, optional) is also judged on `source_freshness`. It is `null` for the AVL and planning-parameter tables, where an old last-edit date does not mean the sync is broken.

## What a runner must supply

One file per metric per day at `data/raw/<YYYY-MM-DD>/<metric_id>.json`. All six top-level
keys are required. `rows` must hold exactly one object whose field names match the aliases in
the metric's query. A file that fails any check is rejected and the metric shows "no data"
with the reason.

| Key | Meaning |
|---|---|
| `metric_id` | Must equal the file name and the id in `metrics.yaml`. |
| `ran_at` | When the query ran. ISO date or timestamp. |
| `source` | Where the rows came from, in words Jeff would recognise. Shown on the tile. |
| `source_freshness` | Newest data the source held (ideally the sync/load time), ISO, or `null` if unknown. If `null`, a `source_freshness` field in the row is used. |
| `rows` | `[ { ... } ]`, one object. |
| `provenance` | Object. Who or what ran it and the exact SQL or catalog metric. For `sd_fleet_availability`, `provenance.catalog_metric` is required. |

The shapes below use `<number>` and `<...>` where a real result goes. They are shapes, not
data. Do not put example numbers in `data/raw/`.

**Single value** (`compute.kind: raw_scalar`): `co_carr_total`, `co_carr_new_2027`,
`co_carr_new_logo_2027`, `co_carr_expansion_2027`, `sc_expedite_spend_short_lead_est`.
The field name is the metric's `compute.field`.

```
{
  "metric_id": "co_carr_total",
  "ran_at": "<YYYY-MM-DDThh:mm:ssZ>",
  "source": "RAW.SUPABASE_CRM.OPPORTUNITIES",
  "source_freshness": "<YYYY-MM-DDThh:mm:ssZ or null>",
  "rows": [ { "carr_signed_usd": <number>, "won_opportunities": <number> } ],
  "provenance": { "run_by": "<who or what>", "sql_file": "queries/co_carr_total.sql", "sql_as_run": "<the SQL after placeholders were replaced>" }
}
```

**Share** (`compute.kind: raw_ratio`): `co_expansion_share`, `sc_lead_time_coverage`,
`sc_reorder_point_coverage`. Supply the two counts; `snapshot.py` does the division and
records it in `derivation`. A zero denominator gives "no data".

```
{
  "metric_id": "sc_lead_time_coverage",
  "ran_at": "<YYYY-MM-DDThh:mm:ssZ>",
  "source": "RAW.SUPABASE_PURCHASING.AVL",
  "source_freshness": "<YYYY-MM-DDThh:mm:ssZ or null>",
  "rows": [ { "parts": <number>, "with_lead_time": <number> } ],
  "provenance": { "run_by": "<who or what>", "sql_file": "queries/sc_lead_time_coverage.sql", "sql_as_run": "<...>" }
}
```

**Share with per-field coverage** (`raw_ratio` plus `coverage_fields`):
`dq_crm_expansion_completeness`, `dq_crm_late_stage_completeness`.

```
{
  "metric_id": "dq_crm_expansion_completeness",
  "ran_at": "<YYYY-MM-DDThh:mm:ssZ>",
  "source": "RAW.SUPABASE_CRM.OPPORTUNITIES + RAW.SUPABASE_CRM.OPPORTUNITY_LINES",
  "source_freshness": "<YYYY-MM-DDThh:mm:ssZ or null>",
  "rows": [ { "opportunities": <number>, "complete": <number>, "with_units": <number>, "with_target_ship": <number>, "with_forecast_category": <number>, "with_payment_terms": <number>, "with_close_date": <number> } ],
  "provenance": { "run_by": "<who or what>", "sql_file": "queries/dq_crm_expansion_completeness.sql", "sql_as_run": "<...>" }
}
```

**Catalog-governed** (`catalog_governed: true`, no SQL in this repo): `sd_fleet_availability`.
The value must come from the Slip-OS metrics catalog definition found with `find_metric`,
unchanged. Name it in `provenance.catalog_metric` or the file is rejected.

```
{
  "metric_id": "sd_fleet_availability",
  "ran_at": "<YYYY-MM-DDThh:mm:ssZ>",
  "source": "Slip-OS metrics catalog: <catalog metric name>",
  "source_freshness": "<YYYY-MM-DDThh:mm:ssZ or null>",
  "rows": [ { "availability_pct": <number 0-100> } ],
  "provenance": { "run_by": "<who or what>", "catalog_metric": "<catalog metric id or name>", "window": "<period the figure covers>", "device_scope": "<which device types>" }
}
```

**Manual metrics** need no raw file. They are read from `manual/*.csv`.

## Before a query can be trusted

1. Replace every `TODO_UNVERIFIED_` placeholder with the real column (read the Slip Lens `guide` first) and resolve each `-- TODO(...)` line.
2. Run it read-only and compare with the `reference_check` text on the metric in `metrics.yaml` (last known, Dec 21-28).
3. Only then set `query_verified: true` and `tested: true`, and `status: live` if coverage is good. The validator refuses `live` without both flags.
4. Catalog drafts: `catalog_note` marks candidates. `catalog_draft` stays `false` until a metric is live. Confirming a catalog entry needs Jeff.

## Snapshot file, top level

`snapshot_date`, `dictionary_version`, `period`, `status_counts`, `teams` (tile groups with
`headline` ids, `supporting` ids and `worst_status`), `metrics` (one entry each, in dictionary
order), `off_plan` (red/yellow metrics, then open rows from `manual/off_plan_items.csv`),
`data_quality` (`sources` with freshness and state, `crm_field_coverage.expansion` and
`.late_stage`, `lead_time_coverage`, `reorder_point_coverage`, `no_data_metrics`,
`untested_queries`), `gaps`, `targets_not_set`, `trend_history_points`.

Per metric: `value`, `display`, `unit`, `target`, `target_display`, `target_status`,
`proposed_note`, `status`, `status_reason`, `as_of`, `source`, `source_type`,
`source_freshness`, `stale`, `last_known`, `derivation`, `trend` (`up`/`down`/`flat`/`none`),
`trend_vs`, `trend_good`, `gap_reason`, `gap_kind`, `warnings`, `thresholds`,
`threshold_status`, `direction`, `metric_status` (live/partial/manual), `tested`, `owner`,
`owner_status`, plus `breakdown`, `details`, `coverage`, `baseline`, `parameters`,
`plan_to_date`, `pct_of_plan`, `provenance` where they apply.

Added in dictionary 1.2.0 (after review):
- `target_parameters_not_set`, `target_not_set_reason`: when a target leans on a parameter
  nobody has set (the ready window, the cash-check threshold), the entry says which, in every
  state including "no data". The page shows "Target not set: ..." instead of a bare target.
- `grading_basis_missing`: CARR is graded against a monthly plan; when there is no plan row
  the entry says so, with or without a value.
- `query_untested`: true when the value came from one of our SQL files marked `tested: false`
  or `query_verified: false`. Shown on the tile and in the focus FACT as "untested query".
- `baseline.display`: the round wording of the source ("about $360K"), shown with its label
  (estimate) and basis.
- Off-plan rows from `manual/off_plan_items.csv` carry `metric_id_known`; an id that is not in
  the dictionary adds `metric_id_warning` and a `warning` gap. The item is still listed.

Inputs that cannot be true readings give "no data" with the reason, never a number:
a percent outside 0 to 100; a share whose numerator is above its denominator; a negative
query result; a query result whose `ran_at` date is after the snapshot date (dates are compared
as written, so a runner must stamp `ran_at` in the same calendar as `--date`); a late
deployment with no `late_reason` (the Supply Chain "late for parts" count then cannot be
stated; the reason names the deployment ids); a team with a current headcount row and no
baseline row. `manual/README.md` still says `late_reason` may be blank "if not late"; that
remains true, but a blank on a LATE deployment now blocks the parts count. The manual folder
was left untouched in this round, so that sentence is here rather than there.

`trend` is the raw direction of the number. `trend_good` says whether that direction is good
for this metric (null when flat, neutral, or no trend).

## Focus note

`focus.py` reads one snapshot and `focus_rules.yaml` and writes three files under `data/focus/`.

- Rules are checked top to bottom; that order is the priority: level 1 (contracted dates,
  customer trust), 2 (blocks Sales, including CRM data that blinds build and buy), 3 (red
  headlines, then yellow ones getting worse), 4 (cross-team dependencies), 5 (headcount).
  Inside a level, measured problems come before missing data.
- Sections: Today (max 2, only things Jeff acts on himself), This week (max 3), This month
  (max 3). Overflow moves down; what does not fit is listed under `not_shown`.
- Each item has Why, Owner, a next physical action for Jeff (a message to draft, a decision,
  or a 30-minute block) and what would change it. Every sentence is tagged FACT (read from the
  snapshot) or JUDGMENT (the engine's rule or reading). Each item carries its rule id and a
  P1 Drum / P2 Buffer / P3 Release tier.
- An item raised because data is missing is marked NO DATA and says it is not a measured problem.
- Signals that look off but are not limiting the goal are listed under `not_recommended`
  with the reason, and never recommended.
- The markdown note is sized to one phone screen: 844 px tall at 390 px wide, 16 px type,
  rendered as plain markdown. `focus.py` estimates the height from text metrics measured in
  Chromium (`focus_rules.yaml`, `markdown.fit`) and keeps the estimate plus a safety margin
  within 844. Every item under Today (at most two) is always written in full: its own
  **Why:**, **Owner:**, **Do:** and **Change:** line, each starting with FACT or JUDGMENT.
  (So is item 1 when Today is empty.) Items under This week and This month get a title line,
  then a **Do:** line each while it fits, then the rest while it fits. If even the title lines
  do not all fit, the tail is counted ("(+two more here: see the scoreboard.)"). When any of them is not
  in full the note ends "Full detail for This week and This month is on the scoreboard and in
  the JSON." A full item is written as consecutive lines with no blank line between them, so
  a markdown viewer shows it as one paragraph and a plain-text viewer shows one field per
  line. Every item is in full in the JSON and on the scoreboard. If two full Today items do
  not fit one screen, the note is still written with both in full and a title line for every
  later item, and `markdown.fits_one_screen` is false: a required field is never dropped to
  fit. A 1,600-character cap remains as a backstop. `../validation/measure_notes_v3.js`
  measures real notes in a browser.
- Before writing, the engine checks every number. A number in an item's FACT sentence must be
  in the snapshot entry of a metric that item cites (or its off-plan or open-target rows), be
  a count of rows in such an entry, or be a snapshot header count. A number in a JUDGMENT
  sentence or a title must be in the rules file. No other line of the note may hold a number,
  except the labelled last-checked line, which may only hold numbers from the context file.
- If a check fails, no recommendation is written, the exit code is 3, and the three files ARE
  written: they say the note could not be produced and why (`failed: true` in the JSON). A
  failed day never looks like a quiet day or a day with no run.
- Free text from the off-plan table is shortened between words; a number is never printed in part.
- `rules_without_signal` lists what the engine cannot raise: the Solutions Engineering to
  Service Delivery handoff, a contracted date that is threatened but not yet missed, and CARR
  or expansion share with no data. They are disclosed, not fixed; adding rules is Jeff's call.

## Validation

`python3 validate.py` builds each scenario in a temp folder (S01 to S50 are the 50 iterations;
S51 onward were added after review), runs `snapshot.py` then `focus.py` as separate processes,
compares with the scenario's hand-written `expect` block, and checks sixteen invariants on
every run. It hashes the real `data/` and `manual/` before and after and fails if a byte
changed. Results: `../validation/validation_report_v3.md` (v1 and v2 are kept beside it).
A pass shows the code does what the scenario author expected from synthetic inputs. The same
builder wrote the engine and the expectations, so they encode the engine's own design. It
does not show that any real Slip number is right.
