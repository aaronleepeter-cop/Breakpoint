import duckdb

# 1. No duplicate (trade_id, break_type) pairs
dupes = duckdb.sql("""
    SELECT COUNT(*)
    FROM (
        SELECT trade_id, break_type
        FROM 'output/my_breaks.csv'
        GROUP BY trade_id, break_type
        HAVING COUNT(*) > 1
    )
""").fetchall()[0][0]
assert dupes == 0, f"Found {dupes} duplicate break rows"

# 2. No critical nulls in enriched output
nulls = duckdb.sql("""
    SELECT COUNT(*)
    FROM 'output/breaks_enriched.csv'
    WHERE trade_id IS NULL
       OR break_type IS NULL
       OR days_past_settlement IS NULL
""").fetchall()[0][0]
assert nulls == 0, f"Found {nulls} rows with critical nulls"

# 3. Cash variance must not overlap with quantity mismatch
overlap = duckdb.sql("""
    SELECT COUNT(*)
    FROM 'output/my_breaks.csv' a
    JOIN 'output/my_breaks.csv' b
      ON a.trade_id = b.trade_id
    WHERE a.break_type = 'CASH_VARIANCE'
      AND b.break_type = 'QTY_MISMATCH'
""").fetchall()[0][0]
assert overlap == 0, f"Found {overlap} overlapping CASH_VARIANCE and QTY_MISMATCH rows"

# 4. Late affirmation applies only to DTC trades
non_dtc_late = duckdb.sql("""
    SELECT COUNT(*)
    FROM 'output/breaks_enriched.csv'
    WHERE break_type = 'LATE_AFFIRMATION'
      AND market <> 'DTC'
""").fetchall()[0][0]
assert non_dtc_late == 0, f"Found {non_dtc_late} non-DTC LATE_AFFIRMATION rows"

# 5. Count near-miss cash differences filtered out by the $5.00 USD tolerance
near_misses = duckdb.sql("""
    WITH fx AS (
        SELECT 'USD' AS ccy, 1.0 AS r UNION ALL SELECT 'EUR', 0.92
        UNION ALL SELECT 'GBP', 0.79 UNION ALL SELECT 'JPY', 150.0
    )
    SELECT COUNT(*)
    FROM 'data/internal_trade_blotter.csv' i
    JOIN 'data/custodian_settlement_feed.csv' c ON i.trade_id = c.trade_id
    LEFT JOIN fx fi ON i.currency = fi.ccy
    LEFT JOIN fx fc ON c.currency = fc.ccy
    WHERE CAST(i.quantity AS DOUBLE) = CAST(c.quantity AS DOUBLE)
      AND ABS((CAST(i.net_amount AS DOUBLE)/fi.r) - (CAST(c.net_amount AS DOUBLE)/fc.r)) BETWEEN 0.01 AND 5.0
""").fetchall()[0][0]

# 6. No resolutions dated after the report date (2026-11-30)
late = duckdb.sql("""
    SELECT COUNT(*)
    FROM 'output/breaks_enriched.csv'
    WHERE resolved_date > DATE '2026-11-30'
""").fetchall()[0][0]
assert late == 0, f"{late} resolutions after the report date"

print(f"All assertions passed! Near-miss cash variances filtered out (<= $5.00 USD): {near_misses}")
