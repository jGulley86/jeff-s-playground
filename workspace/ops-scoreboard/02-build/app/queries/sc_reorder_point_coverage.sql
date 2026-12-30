-- metric: sc_reorder_point_coverage
-- status: partial | tested: false | query_verified: false
-- Read-only. One SELECT. Snowflake SQL. Written without warehouse access; never run.
-- Result goes to data/raw/<YYYY-MM-DD>/sc_reorder_point_coverage.json as rows[0] (see README.md).
--
-- Every identifier beginning TODO_UNVERIFIED_ is a PLACEHOLDER, not a real column
-- or value. The query fails until each one is replaced with the real name, and
-- that is intended: it must not run by accident on a guessed column.
-- Verified names used (source prompt section 3): ITEM_PLANNING_PARAMETERS (table name only, no schema given)
--
-- TODO(schema unverified): ITEM_PLANNING_PARAMETERS was named without a schema;
--   RAW.SUPABASE_PURCHASING is assumed from the "Purchasing" heading.
-- TODO(column unverified): reorder-point column (placeholder TODO_UNVERIFIED_REORDER_POINT).
-- TODO(column unverified): last-updated timestamp (placeholder TODO_UNVERIFIED_UPDATED_AT).
SELECT
    COUNT(*)                               AS items,
    COUNT(p.TODO_UNVERIFIED_REORDER_POINT) AS with_reorder_point,
    MAX(p.TODO_UNVERIFIED_UPDATED_AT)      AS source_freshness
FROM RAW.SUPABASE_PURCHASING.ITEM_PLANNING_PARAMETERS p
