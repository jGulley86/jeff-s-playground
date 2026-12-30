# Manual-entry tables

These tables hold the metrics that have no system source yet. Each file starts with a header row only. **Do not add sample or placeholder rows**: every row is treated as a real, owned fact and shows on the scoreboard.

The column list below is generated from `manual_tables` in `../metrics.yaml`, which is the single source. If you change a column, change it there, then here and in the CSV header. `tests/test_dictionary.py` fails when they drift.

## Rules for every table

- Every row needs `owner` (who stands behind the entry) and `as_of` (the date the row was true, `YYYY-MM-DD`).
- To update a record, add a new row with the same id and a later `as_of`, or edit the row in place. Where a table has a key, the row with the latest `as_of` wins.
- Rows with an `as_of` after the snapshot date are ignored for that snapshot.
- A row that fails validation is rejected, not guessed at. It is listed under `gaps` in the snapshot with its line number.
- An empty table shows as "no data", never as zero.
- Text containing a comma must be wrapped in double quotes (standard CSV).

## Types

| Type | Format |
|---|---|
| text | free text |
| date | `YYYY-MM-DD` |
| month | `YYYY-MM` |
| number | plain number, no `$`, no commas (for example `12500.50`) |
| integer | whole number |
| bool | `yes` or `no` |
| enum | one of the listed values, lower case |

## `deployments.csv`

One row per contracted deployment. Feeds on-time deployments, delivered-and-paid revenue and deployments late for parts.

- Steward: Jeff (proposed)
- Key: `deployment_id`
- Feeds: `ops_on_time_deployments`, `ops_delivered_paid_revenue`, `sc_deployments_late_parts`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `deployment_id` | text | yes | Stable id for the deployment. Re-enter the same id to update; the row with the latest as_of wins. |
| `customer` | text | yes | Customer name. |
| `site` | text | yes | Customer site. |
| `contracted_date` | date | yes | Contracted delivery date. |
| `delivered_date` | date | no | Actual delivery date. Blank until delivered. |
| `late_reason` | enum: parts, production, quality, service, customer_side, other | no | Why it was or is late. Blank if not late. 'parts' feeds the Supply Chain headline. |
| `late_reason_note` | text | no | Free-text detail on the late reason. |
| `paid_date` | date | no | Date payment was received. Blank until paid. |
| `paid_amount_usd` | number | no | Amount received in USD. Blank until paid. |
| `owner` | text | yes | Person who owns this entry. |
| `as_of` | date | yes | Date this row was true. |

## `would_recommend_responses.csv`

One row per site-lead answer to "would you recommend Slip to another site in your company?". Replaces CSAT, which is too thin to use.

- Steward: Rasheen (proposed)
- Key: `response_id`
- Feeds: `sd_would_recommend_share`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `response_id` | text | yes | Stable id for the response. |
| `customer` | text | yes | Customer name. |
| `site` | text | yes | Deployed site. |
| `respondent_role` | text | no | Role of the person who answered (expected: site lead). |
| `response_date` | date | yes | Date the answer was given. |
| `would_recommend` | bool | yes | yes or no. |
| `comment` | text | no | What they said, in their words. |
| `collected_by` | text | no | Who asked. |
| `owner` | text | yes | Person who owns this entry. |
| `as_of` | date | yes | Date this row was true. |

## `robots_ready_early.csv`

One row per robot with a committed ship date. Feeds robots ready before ship date.

- Steward: Drew (proposed)
- Key: `robot_id`
- Feeds: `prod_robots_ready_early`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `robot_id` | text | yes | Serial number or build id. The row with the latest as_of wins. |
| `order_ref` | text | no | Order or deployment the robot is built for. |
| `customer` | text | no | Customer name. |
| `committed_ship_date` | date | yes | Committed ship date. |
| `ready_date` | date | no | Date the robot was ready to ship. Blank until ready. |
| `owner` | text | yes | Person who owns this entry. |
| `as_of` | date | yes | Date this row was true. |

## `site_no_log.csv`

One row per "no" from a site. Feeds the site "no" log and zero expansion lost to quality.

- Steward: Rasheen (proposed)
- Key: `no_id`
- Feeds: `qual_expansion_lost_to_quality`, `sd_site_no_open`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `no_id` | text | yes | Stable id for the 'no'. The row with the latest as_of wins. |
| `customer` | text | yes | Customer name. |
| `site` | text | yes | Site that said no. |
| `reason` | enum: product, service, relationship, customer_side | yes | Reason category. |
| `reason_detail` | text | no | What the site said. |
| `opened_date` | date | yes | Date the 'no' was heard. |
| `closed_date` | date | no | Date it was resolved or closed. Blank while open. |
| `root_cause` | text | no | Root cause. Required for product-caused entries within 30 days. |
| `corrective_action` | text | no | Corrective action. Required for product-caused entries within 30 days. |
| `corrective_action_owner` | text | no | Named owner of the corrective action. |
| `rca_completed_date` | date | no | Date root cause AND owned corrective action were both recorded. |
| `owner` | text | yes | Owner of this 'no'. |
| `as_of` | date | yes | Date this row was true. |

## `carrier_mod_gates.csv`

One row per carrier-modification gate. Used unless an RTM project is confirmed to track these gates.

- Steward: Marques (proposed)
- Key: `gate_id`
- Feeds: `qual_carrier_mod_gates_off_schedule`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `gate_id` | text | yes | Stable id for the gate. The row with the latest as_of wins. |
| `gate_name` | text | yes | Gate name. |
| `planned_date` | date | yes | Scheduled gate date. |
| `actual_date` | date | no | Date the gate review was held. Blank until held. |
| `result` | enum: pass, fail | no | Gate result. Blank until held. |
| `notes` | text | no | Notes. |
| `owner` | text | yes | Person who owns this entry. |
| `as_of` | date | yes | Date this row was true. |

## `month_end_close.csv`

One row per accounting month. Feeds month-end close days.

- Steward: Gaby, Hannah (proposed)
- Key: `period`
- Feeds: `fin_close_days`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `period` | month | yes | Accounting month closed, YYYY-MM. |
| `close_completed_date` | date | no | Date the close was completed. |
| `close_business_days` | number | yes | Business days from month end to close. |
| `owner` | text | yes | Person who owns this entry. |
| `as_of` | date | yes | Date this row was true. |

## `commitment_cash_checks.csv`

One row per commitment signed. Feeds the cash-check headline. Commitments not logged here are invisible to the metric.

- Steward: Gaby, Hannah (proposed)
- Key: `commitment_id`
- Feeds: `fin_commitment_cash_check`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `commitment_id` | text | yes | Stable id for the commitment. The row with the latest as_of wins. |
| `description` | text | yes | What was committed. |
| `counterparty` | text | no | Who it was committed to. |
| `amount_usd` | number | yes | Total commitment in USD. |
| `signed_date` | date | yes | Date signed. |
| `cash_checked` | bool | yes | yes if Finance cash-checked it. |
| `cash_check_date` | date | no | Date of the cash check. Must be on or before signed_date to count. |
| `checked_by` | text | no | Who did the cash check. |
| `owner` | text | yes | Person who owns this entry. |
| `as_of` | date | yes | Date this row was true. |

## `headcount.csv`

Headcount per team. One baseline row per team and category for the start of 2027, then a new row whenever it changes.

- Steward: Jeff (proposed)
- Key: none (every row is kept; latest `as_of` is used)
- Feeds: `hc_headcount_over_baseline`, `hc_field_technicians`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `team` | text | yes | Team name. |
| `category` | enum: field_technician, other | yes | field_technician is tracked separately (the CEO's only exception to the headcount cap). |
| `headcount` | number | yes | People on the team in this category on the as_of date. |
| `is_baseline` | bool | yes | yes for the start-of-year baseline row, no for later counts. |
| `owner` | text | yes | Person who owns this entry. |
| `as_of` | date | yes | Date this count was true. |

## `off_plan_items.csv`

What each leader reports as off plan. Starts empty; leader plans are due Jan 8.

- Steward: Each team leader (proposed)
- Key: `item_id`
- Feeds: `ops_off_plan_items_open` and the off-plan list

| Column | Type | Required | Meaning |
|---|---|---|---|
| `item_id` | text | yes | Stable id for the item. The row with the latest as_of wins. |
| `team` | enum: ops, service_delivery, production, quality, supply_chain, finance, company | yes | Team id. |
| `metric_id` | text | no | Metric id from metrics.yaml this item affects, if any. |
| `what_slipped` | text | yes | What slipped. |
| `impact` | text | yes | The impact. |
| `fix` | text | yes | The fix. |
| `fix_due_date` | date | no | When the fix lands. |
| `status` | enum: open, closed | yes | open or closed. |
| `opened_date` | date | yes | Date it went off plan. |
| `closed_date` | date | no | Date it was back on plan. |
| `owner` | text | yes | Owner of the fix. |
| `as_of` | date | yes | Date this row was true. |

## `expedite_spend.csv`

Expedite premiums paid, with a reason. Used because reason is not derivable from purchasing data.

- Steward: not set (not_set)
- Key: `entry_id`
- Feeds: `sc_expedite_spend`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `entry_id` | text | yes | Stable id for the entry. The row with the latest as_of wins. |
| `po_number` | text | no | PO the expedite relates to. |
| `supplier` | text | no | Supplier. |
| `spend_date` | date | yes | Date the expedite cost was incurred. |
| `reason` | text | yes | Why it was expedited. Reason list is not agreed yet; use short consistent labels. |
| `amount_usd` | number | yes | Expedite premium paid in USD (the extra cost, not the PO value). |
| `notes` | text | no | Notes. |
| `owner` | text | yes | Person who owns this entry. |
| `as_of` | date | yes | Date this row was true. |

## `inventory_health.csv`

Inventory days on hand and inventory accuracy. No inventory table was named in the source prompt, so both are manual until one is.

- Steward: not set (not_set)
- Key: none (every row is kept; latest `as_of` is used)
- Feeds: `sc_inventory_days_on_hand`, `sc_inventory_accuracy`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `measure` | enum: days_on_hand, inventory_accuracy_pct | yes | Which measure this row reports. |
| `value` | number | yes | Days on hand (days) or accuracy (percent, 0-100). |
| `method` | text | yes | How it was measured (for example cycle count, system report). |
| `scope` | text | no | What is covered (for example all stocked parts, one warehouse). |
| `owner` | text | yes | Person who owns this entry. |
| `as_of` | date | yes | Date this value was true. |

## `carr_plan.csv`

Planned total CARR by month end. Needed to grade CARR signed against plan; without it the CARR strip shows a value but no colour.

- Steward: Gaby, Hannah (proposed)
- Key: `month`
- Feeds: `co_carr_total`

| Column | Type | Required | Meaning |
|---|---|---|---|
| `month` | month | yes | Plan month, YYYY-MM. |
| `plan_total_carr_usd` | number | yes | Planned total CARR at the end of that month, in USD. |
| `owner` | text | yes | Person who owns this entry. |
| `as_of` | date | yes | Date this plan figure was set. |
