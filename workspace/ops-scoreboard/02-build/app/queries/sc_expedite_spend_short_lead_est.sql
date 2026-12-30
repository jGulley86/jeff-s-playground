-- metric: sc_expedite_spend_short_lead_est
-- status: partial | tested: false | query_verified: false
-- Read-only. One SELECT. Snowflake SQL. Written without warehouse access; never run.
-- Result goes to data/raw/<YYYY-MM-DD>/sc_expedite_spend_short_lead_est.json as rows[0] (see README.md).
--
-- Every identifier beginning TODO_UNVERIFIED_ is a PLACEHOLDER, not a real column
-- or value. The query fails until each one is replaced with the real name, and
-- that is intended: it must not run by accident on a guessed column.
-- Verified names used (source prompt section 3): PO_LINE_DISTRIBUTIONS (table name only, no schema given)
--
-- Method follows the baseline in source prompt section 1: POs issued with under 14 days
-- to their need date. This is exposure (PO value), not premium actually paid.
-- TODO(schema unverified): PO_LINE_DISTRIBUTIONS was named without a schema;
--   RAW.SUPABASE_PURCHASING is assumed from the "Purchasing" heading.
-- TODO(column unverified): PO issue date (placeholder TODO_UNVERIFIED_ISSUED_ON).
-- TODO(column unverified): need-by or promise date (placeholder TODO_UNVERIFIED_NEED_BY_ON).
-- TODO(column unverified): line amount in USD (placeholder TODO_UNVERIFIED_AMOUNT_USD).
-- TODO(column unverified): last-updated timestamp (placeholder TODO_UNVERIFIED_UPDATED_AT).
SELECT
    SUM(d.TODO_UNVERIFIED_AMOUNT_USD) AS short_lead_po_spend_usd,
    COUNT(*)                          AS short_lead_po_lines,
    MAX(d.TODO_UNVERIFIED_UPDATED_AT) AS source_freshness
FROM RAW.SUPABASE_PURCHASING.PO_LINE_DISTRIBUTIONS d
WHERE DATEDIFF('day', d.TODO_UNVERIFIED_ISSUED_ON, d.TODO_UNVERIFIED_NEED_BY_ON) < 14
  AND d.TODO_UNVERIFIED_ISSUED_ON >= '2027-01-01'
  AND d.TODO_UNVERIFIED_ISSUED_ON <  '2028-01-01'
