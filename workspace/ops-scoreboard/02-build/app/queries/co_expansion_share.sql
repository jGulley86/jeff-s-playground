-- metric: co_expansion_share
-- status: partial | tested: false | query_verified: false
-- Read-only. One SELECT. Snowflake SQL. Written without warehouse access; never run.
-- Result goes to data/raw/<YYYY-MM-DD>/co_expansion_share.json as rows[0] (see README.md).
--
-- Every identifier beginning TODO_UNVERIFIED_ is a PLACEHOLDER, not a real column
-- or value. The query fails until each one is replaced with the real name, and
-- that is intended: it must not run by accident on a guessed column.
-- Verified names used (source prompt section 3): RAW.SUPABASE_CRM.OPPORTUNITIES (table only)
--
-- TODO(column unverified): annual value column on OPPORTUNITIES (placeholder TODO_UNVERIFIED_ANNUAL_VALUE_USD).
-- TODO(column unverified): how a won deal is marked (placeholder TODO_UNVERIFIED_IS_WON; may be a stage value instead of a flag).
-- TODO(column unverified): date the deal was won (placeholder TODO_UNVERIFIED_WON_ON).
-- TODO(column unverified): last-updated timestamp (placeholder TODO_UNVERIFIED_UPDATED_AT).
-- TODO(column unverified): how an expansion deal is marked (placeholder TODO_UNVERIFIED_IS_EXPANSION; may be a deal-type value instead of a flag).
-- The share itself is computed by snapshot.py: expansion_carr_usd / new_carr_usd x 100.
SELECT
    SUM(CASE WHEN o.TODO_UNVERIFIED_IS_EXPANSION = TRUE
             THEN o.TODO_UNVERIFIED_ANNUAL_VALUE_USD ELSE 0 END) AS expansion_carr_usd,
    SUM(o.TODO_UNVERIFIED_ANNUAL_VALUE_USD)                      AS new_carr_usd,
    COUNT(*)                                                     AS won_opportunities,
    MAX(o.TODO_UNVERIFIED_UPDATED_AT)                            AS source_freshness
FROM RAW.SUPABASE_CRM.OPPORTUNITIES o
WHERE o.TODO_UNVERIFIED_IS_WON = TRUE
  AND o.TODO_UNVERIFIED_WON_ON >= '2027-01-01'
  AND o.TODO_UNVERIFIED_WON_ON <  '2028-01-01'
