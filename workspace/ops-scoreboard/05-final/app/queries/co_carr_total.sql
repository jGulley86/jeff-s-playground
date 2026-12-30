-- metric: co_carr_total
-- status: partial | tested: false | query_verified: false
-- Read-only. One SELECT. Snowflake SQL. Written without warehouse access; never run.
-- Result goes to data/raw/<YYYY-MM-DD>/co_carr_total.json as rows[0] (see README.md).
--
-- Every identifier beginning TODO_UNVERIFIED_ is a PLACEHOLDER, not a real column
-- or value. The query fails until each one is replaced with the real name, and
-- that is intended: it must not run by accident on a guessed column.
-- Verified names used (source prompt section 3): RAW.SUPABASE_CRM.OPPORTUNITIES (table only)
--
-- TODO(column unverified): annual value column on OPPORTUNITIES (placeholder TODO_UNVERIFIED_ANNUAL_VALUE_USD).
-- TODO(column unverified): how a won deal is marked (placeholder TODO_UNVERIFIED_IS_WON; may be a stage value instead of a flag).
-- TODO(column unverified): last-updated timestamp (placeholder TODO_UNVERIFIED_UPDATED_AT).
-- TODO(definition unverified): whether the sum of won annual value equals total CARR
--   (opening balance, churn and contract ends are not netted here). Needs Finance.
SELECT
    SUM(o.TODO_UNVERIFIED_ANNUAL_VALUE_USD) AS carr_signed_usd,
    COUNT(*)                                AS won_opportunities,
    MAX(o.TODO_UNVERIFIED_UPDATED_AT)       AS source_freshness
FROM RAW.SUPABASE_CRM.OPPORTUNITIES o
WHERE o.TODO_UNVERIFIED_IS_WON = TRUE
