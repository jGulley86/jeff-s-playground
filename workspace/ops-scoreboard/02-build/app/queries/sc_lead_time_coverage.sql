-- metric: sc_lead_time_coverage
-- status: partial | tested: false | query_verified: false
-- Read-only. One SELECT. Snowflake SQL. Written without warehouse access; never run.
-- Result goes to data/raw/<YYYY-MM-DD>/sc_lead_time_coverage.json as rows[0] (see README.md).
--
-- Every identifier beginning TODO_UNVERIFIED_ is a PLACEHOLDER, not a real column
-- or value. The query fails until each one is replaced with the real name, and
-- that is intended: it must not run by accident on a guessed column.
-- Verified names used (source prompt section 3): RAW.SUPABASE_PURCHASING.AVL (table only)
--
-- TODO(column unverified): lead-time column on AVL (placeholder TODO_UNVERIFIED_LEAD_TIME_DAYS).
-- TODO(column unverified): last-updated timestamp (placeholder TODO_UNVERIFIED_UPDATED_AT).
-- TODO(grain unverified): this counts AVL rows. If a row is a part-vendor pair rather than a
--   part, count distinct parts instead (part key column was not given).
SELECT
    COUNT(*)                              AS parts,
    COUNT(a.TODO_UNVERIFIED_LEAD_TIME_DAYS) AS with_lead_time,
    MAX(a.TODO_UNVERIFIED_UPDATED_AT)     AS source_freshness
FROM RAW.SUPABASE_PURCHASING.AVL a
