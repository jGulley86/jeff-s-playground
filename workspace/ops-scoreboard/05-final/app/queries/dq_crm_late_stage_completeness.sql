-- metric: dq_crm_late_stage_completeness
-- status: partial | tested: false | query_verified: false
-- Read-only. One SELECT. Snowflake SQL. Written without warehouse access; never run.
-- Result goes to data/raw/<YYYY-MM-DD>/dq_crm_late_stage_completeness.json as rows[0] (see README.md).
--
-- Every identifier beginning TODO_UNVERIFIED_ is a PLACEHOLDER, not a real column
-- or value. The query fails until each one is replaced with the real name, and
-- that is intended: it must not run by accident on a guessed column.
-- Verified names used (source prompt section 3): RAW.SUPABASE_CRM.OPPORTUNITIES (table), RAW.SUPABASE_CRM.OPPORTUNITY_LINES (table; UNITS, PRODUCT_ID, TARGET_SHIP_ON)
--
-- TODO(column unverified): opportunity primary key (placeholder o.TODO_UNVERIFIED_OPPORTUNITY_ID).
-- TODO(column unverified): line-to-opportunity key on OPPORTUNITY_LINES (placeholder l.TODO_UNVERIFIED_OPPORTUNITY_ID).
-- TODO(column unverified): how an open deal is marked (placeholder TODO_UNVERIFIED_IS_OPEN; may be a stage list).
-- TODO(column unverified): forecast category (placeholder TODO_UNVERIFIED_FORECAST_CATEGORY).
-- TODO(column unverified): payment terms (placeholder TODO_UNVERIFIED_PAYMENT_TERMS).
-- TODO(column unverified): close date (placeholder TODO_UNVERIFIED_CLOSE_DATE).
-- TODO(column unverified): last-updated timestamp (placeholder TODO_UNVERIFIED_UPDATED_AT).
-- TODO(column unverified): stage column (placeholder TODO_UNVERIFIED_STAGE).
-- TODO(definition unverified): which stage values count as late-stage is not defined in the
--   source prompt (placeholder value 'TODO_UNVERIFIED_LATE_STAGE_VALUE'). Needs Sales.
-- "complete" (a proposal): units by product, target ship date, forecast category and close date all present.
-- Completeness and per-field coverage percentages are computed by snapshot.py.
SELECT
    COUNT(*)                                                             AS opportunities,
    SUM(CASE WHEN x.has_units = 1 THEN 1 ELSE 0 END)                     AS with_units,
    SUM(CASE WHEN x.has_target_ship = 1 THEN 1 ELSE 0 END)               AS with_target_ship,
    SUM(CASE WHEN x.forecast_category IS NOT NULL THEN 1 ELSE 0 END)     AS with_forecast_category,
    SUM(CASE WHEN x.payment_terms IS NOT NULL THEN 1 ELSE 0 END)         AS with_payment_terms,
    SUM(CASE WHEN x.close_date IS NOT NULL THEN 1 ELSE 0 END)            AS with_close_date,
    SUM(CASE WHEN x.has_units = 1 AND x.has_target_ship = 1
              AND x.forecast_category IS NOT NULL
              AND x.close_date IS NOT NULL THEN 1 ELSE 0 END)            AS complete,
    MAX(x.updated_at)                                                    AS source_freshness
FROM (
    SELECT
        o.TODO_UNVERIFIED_OPPORTUNITY_ID    AS opportunity_id,
        o.TODO_UNVERIFIED_FORECAST_CATEGORY AS forecast_category,
        o.TODO_UNVERIFIED_PAYMENT_TERMS     AS payment_terms,
        o.TODO_UNVERIFIED_CLOSE_DATE        AS close_date,
        o.TODO_UNVERIFIED_UPDATED_AT        AS updated_at,
        MAX(CASE WHEN l.UNITS IS NOT NULL AND l.PRODUCT_ID IS NOT NULL THEN 1 ELSE 0 END) AS has_units,
        MAX(CASE WHEN l.TARGET_SHIP_ON IS NOT NULL THEN 1 ELSE 0 END)                     AS has_target_ship
    FROM RAW.SUPABASE_CRM.OPPORTUNITIES o
    LEFT JOIN RAW.SUPABASE_CRM.OPPORTUNITY_LINES l
           ON l.TODO_UNVERIFIED_OPPORTUNITY_ID = o.TODO_UNVERIFIED_OPPORTUNITY_ID
    WHERE o.TODO_UNVERIFIED_IS_OPEN = TRUE
      AND o.TODO_UNVERIFIED_STAGE IN ('TODO_UNVERIFIED_LATE_STAGE_VALUE')
    GROUP BY 1, 2, 3, 4, 5
) x
