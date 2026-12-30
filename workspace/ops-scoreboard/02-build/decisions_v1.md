# Builder decisions v1: Phase 1 dictionary + Phase 2 data layer
Date: 2026-12-30. Scope: `02-build/app/`. Nothing here is agreed; items marked **Jeff** need his call.

## Things that differ from, or add to, the design contract
1. **`direction: neutral` added** for `hc_field_technicians` only. Field technicians are the CEO's exception to the headcount cap, so neither up nor down is "better". Contract listed higher_better / lower_better only.
2. **Three extra manual tables** beyond the handoff list, each needed by a metric with no source: `inventory_health.csv` (days on hand, inventory accuracy: no inventory table was named), `carr_plan.csv` (monthly plan, see 6), and `expedite_spend.csv` is kept as the reasoned source while a separate warehouse estimate exists (see 5).
3. **`threshold_status` has three values:** `proposed`, `derived_from_stated_target` (green = meets the stated target, everything else red, no yellow band invented) and `not_set`. Never "agreed".
4. **Stale means "no data".** A stale value is withheld from `value` and kept under `last_known`, labelled, per the hard rule that stale data shows as no data.
5. **Expedite spend is two metrics:** `sc_expedite_spend` (manual, by reason, the supporting signal) and `sc_expedite_spend_short_lead_est` (warehouse estimate using the baseline's method). The $360K baseline is stored as `baseline` with `label: estimate`, never as a target.
6. **CARR total is graded against plan-to-date, not the year-end target.** Grading year-to-date CARR against $37.4M would be red until December. With no row in `manual/carr_plan.csv` for the month, status is `target_not_set` and the $37.4M target is still displayed. **Jeff/Finance:** supply the monthly plan, or choose another rule.
7. **Staleness has two clocks:** `stale_after_days` on as_of / query run time, optional `source_stale_after_days` on source freshness. Left null for AVL and planning parameters, where an old last-edit date is normal.
8. **Python:** the machine has 3.13.18, not 3.11. Code uses nothing newer than 3.11 but was only run on 3.13.

## Targets
- Set, from the handoff list: on-time deployments 100, fleet availability floor 98.5, robots ready 100, expansion lost to quality 0, late for parts 0, CARR $37.4M by Dec 2027, expansion share 70.
- Set, stated in source prompt section 1 but **not on the handoff list** (flagging so they can be reversed): carrier-mod gates off schedule 0 ("passes every gate on schedule"), commitments cash-checked 100 ("every commitment"), headcount over baseline 0 (CEO, Dec 29).
- Not set (null, note kept as text): delivered-and-paid revenue, would-recommend, inventory days on hand `[X]`, close days `[10]`, new CARR 2027 ("about $27M" is approximate with no monthly plan), new-logo and expansion CARR, both completeness metrics, site "no"s, expedite, coverage metrics, inventory accuracy, field technicians, off-plan count.
- Not-set **parameters** that block a value: `ready_lead_days` `[2 weeks]`, `commitment_threshold_usd` `$[X]`. Until set, those two tiles read "target not set" even with data.
- Supply Chain owner is null (`[Kendricks or Lan]`). Company-goal metric owners are null (not named in the source prompt).

## Definitions I had to choose (**Jeff** to confirm)
- **Zero expansion lost to quality** is measured as the count of product-caused "no"s that missed the 30-day root-cause + owned-corrective-action rule. Entries still inside 30 days are pending, not counted.
- **On-time deployments** denominator = delivered, or contracted date passed. Not-yet-due deployments are left out. Period = contracted date in 2027.
- **Delivered-and-paid revenue** = cash received in 2027 for delivered deployments.
- **Would recommend** denominator = sites with an answer, not all deployed sites (no deployed-site list is wired in).
- **"Complete" expansion deal** = units by product + target ship date + forecast category + close date. Payment terms is reported but not required.
- **Late-stage** has no definition in the source prompt; the query has a placeholder stage list.
- **CARR total** = sum of won annual value. Whether that equals CARR (opening balance, churn) needs Finance.
- **Headcount** value = current minus baseline, non-field-technician; refuses to compute if any baseline team has no current row.
- Thresholds marked `proposed`: on-time 95 yellow, robots ready 90 yellow, expansion share 60 yellow, CARR 90% of plan yellow. Every stale limit is also a proposal. Manual-table stewards are proposals.

## SQL
- 10 query files, all `status: partial`, `tested: false`, `query_verified: false`. None can run as written: section 3 gives no column names for OPPORTUNITIES, AVL, ITEM_PLANNING_PARAMETERS or PO_LINE_DISTRIBUTIONS. Only OPPORTUNITY_LINES columns (UNITS, PRODUCT_ID, TARGET_SHIP_ON) are real names.
- Unknown columns are written as `TODO_UNVERIFIED_<MEANING>` with a `-- TODO(column unverified)` line each, so a query fails loudly rather than running on a guessed column. A test enforces that no other column names appear.
- `ITEM_PLANNING_PARAMETERS` and `PO_LINE_DISTRIBUTIONS` were named without a schema; `RAW.SUPABASE_PURCHASING` is assumed and marked `TODO(schema unverified)`.
- No metric is `live`, so `catalog_draft` is false everywhere; `catalog_note` marks five candidates for after verification.
- Fleet availability: no SQL, `catalog_governed: true`; a raw file without `provenance.catalog_metric` is rejected.
- Not used: `BUY_SUGGESTIONS`, `ANALYTICS.BOM.PARTS_SHORTAGE_VW`, `ANALYTICS.DIMENSIONS.DEVICES`, `ANALYTICS.SUPERSET.CRM_DEVICE_UNITS`, CSAT (no columns given and no named metric needs them).
- `01-research/01-research_crm_v1.md` exists but was not an input to this handoff, so it was not read or used. If it holds verified OPPORTUNITIES column names, most placeholders can be replaced quickly.

## Section 3 numbers
Kept only as `reference_check` text on the relevant metric, labelled "last known, checked Dec 21-28, not re-verified". `snapshot.py` never reads that field and no such number is in any snapshot.
