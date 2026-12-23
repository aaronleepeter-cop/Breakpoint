WITH fx_rates AS (
    SELECT 'USD' AS currency, 1.0   AS per_usd
    UNION ALL SELECT 'EUR', 0.92
    UNION ALL SELECT 'GBP', 0.79
    UNION ALL SELECT 'JPY', 150.0
),
matched_cash AS (
    SELECT
        i.trade_id,
        CAST(i.quantity AS DOUBLE) AS qty_i,
        CAST(c.quantity AS DOUBLE) AS qty_c,
        CAST(i.net_amount AS DOUBLE) / COALESCE(fx_i.per_usd, 1.0) AS net_usd_i,
        CAST(c.net_amount AS DOUBLE) / COALESCE(fx_c.per_usd, 1.0) AS net_usd_c
    FROM 'data/internal_trade_blotter.csv' i
    INNER JOIN 'data/custodian_settlement_feed.csv' c
        ON i.trade_id = c.trade_id
    LEFT JOIN fx_rates fx_i
        ON i.currency = fx_i.currency
    LEFT JOIN fx_rates fx_c
        ON c.currency = fx_c.currency
)
-- 1. Orphan: trade_id exists in only one feed
SELECT
    COALESCE(i.trade_id, c.trade_id) AS trade_id,
    'ORPHAN' AS break_type
FROM 'data/internal_trade_blotter.csv' i
FULL OUTER JOIN 'data/custodian_settlement_feed.csv' c
    ON i.trade_id = c.trade_id
WHERE i.trade_id IS NULL
   OR c.trade_id IS NULL

UNION ALL

-- 2. Quantity mismatch: matched trades where quantity differs
SELECT
    i.trade_id AS trade_id,
    'QTY_MISMATCH' AS break_type
FROM 'data/internal_trade_blotter.csv' i
INNER JOIN 'data/custodian_settlement_feed.csv' c
    ON i.trade_id = c.trade_id
WHERE CAST(i.quantity AS DOUBLE) IS DISTINCT FROM CAST(c.quantity AS DOUBLE)

UNION ALL

-- 3. Cash variance: same quantity, USD-normalized net_amount diff > USD 5 (~₹450)
SELECT
    trade_id,
    'CASH_VARIANCE' AS break_type
FROM matched_cash
WHERE qty_i = qty_c
  AND ABS(net_usd_i - net_usd_c) > 5.0

UNION ALL

-- 4. SSI break: missing or invalid SSI match for counterparty, currency, and settlement_date
SELECT
    c.trade_id AS trade_id,
    'SSI_BREAK' AS break_type
FROM 'data/custodian_settlement_feed.csv' c
WHERE c.ssi_code IS NULL
   OR TRIM(c.ssi_code) = ''
   OR NOT EXISTS (
        SELECT 1
        FROM 'data/ref_ssi.csv' s
        WHERE s.ssi_code = c.ssi_code
          AND s.counterparty_id = c.counterparty_id
          AND s.currency = c.currency
          AND CAST(c.settlement_date AS DATE) >= CAST(s.valid_from AS DATE)
          AND CAST(c.settlement_date AS DATE) <= CAST(s.valid_to AS DATE)
    )

UNION ALL

-- 5. Late affirmation: DTC trade affirmed after 21:00 ET on the trade date
SELECT
    i.trade_id AS trade_id,
    'LATE_AFFIRMATION' AS break_type
FROM 'data/internal_trade_blotter.csv' i
INNER JOIN 'data/custodian_settlement_feed.csv' c
    ON i.trade_id = c.trade_id
WHERE i.market = 'DTC'
  AND c.affirmation_ts_et IS NOT NULL
  AND c.affirmation_ts_et > CAST(CAST(i.trade_date AS VARCHAR) || ' 21:00:00' AS TIMESTAMP);