WITH fx_rates AS (
    SELECT 'USD' AS currency, 1.0   AS per_usd
    UNION ALL SELECT 'EUR', 0.92
    UNION ALL SELECT 'GBP', 0.79
    UNION ALL SELECT 'JPY', 150.0
),
params AS (
    -- report date: anything resolved after this date is still open as of the report
    SELECT DATE '2026-11-30' AS as_of
),
resolved AS (
    SELECT
        r.trade_id,
        CASE WHEN CAST(r.resolved_date AS DATE) <= p.as_of
             THEN CAST(r.resolved_date AS DATE)
        END AS resolved_date
    FROM 'data/ops_resolution_log.csv' r
    CROSS JOIN params p
),
matched_amounts AS (
    SELECT
        i.trade_id,
        ABS(CAST(i.net_amount AS DOUBLE) / COALESCE(fx_i.per_usd, 1.0)
          - CAST(c.net_amount AS DOUBLE) / COALESCE(fx_c.per_usd, 1.0)) AS cash_diff_usd
    FROM 'data/internal_trade_blotter.csv' i
    INNER JOIN 'data/custodian_settlement_feed.csv' c
        ON i.trade_id = c.trade_id
    LEFT JOIN fx_rates fx_i
        ON i.currency = fx_i.currency
    LEFT JOIN fx_rates fx_c
        ON c.currency = fx_c.currency
),
all_trades AS (
    SELECT
        COALESCE(i.trade_id, c.trade_id) AS trade_id,
        COALESCE(i.counterparty_id, c.counterparty_id) AS counterparty_id,
        i.counterparty_name,
        i.asset_class,
        i.market,
        COALESCE(i.currency, c.currency) AS currency,
        i.trade_date,
        COALESCE(i.settlement_date, c.settlement_date) AS settlement_date,
        COALESCE(CAST(i.net_amount AS DOUBLE), CAST(c.net_amount AS DOUBLE)) AS raw_net_amount,
        fx.per_usd
    FROM 'data/internal_trade_blotter.csv' i
    FULL OUTER JOIN 'data/custodian_settlement_feed.csv' c
        ON i.trade_id = c.trade_id
    LEFT JOIN fx_rates fx
        ON COALESCE(i.currency, c.currency) = fx.currency
)
SELECT
    b.trade_id,
    b.break_type,
    t.counterparty_id,
    COALESCE(t.counterparty_name, t.counterparty_id) AS counterparty_name,
    COALESCE(t.asset_class, 'Unknown') AS asset_class,
    COALESCE(t.market, 'Unknown') AS market,
    t.currency,
    t.trade_date,
    t.settlement_date,
    ROUND(ABS(t.raw_net_amount) / COALESCE(t.per_usd, 1.0), 2) AS exposure_usd,
    ROUND((ABS(t.raw_net_amount) / COALESCE(t.per_usd, 1.0)) * 90.0, 2) AS exposure_inr,
    ROUND(
        CASE
            WHEN b.break_type = 'CASH_VARIANCE' THEN COALESCE(m.cash_diff_usd, 0.0)
            ELSE ABS(t.raw_net_amount) / COALESCE(t.per_usd, 1.0)
        END,
        2
    ) AS discrepancy_usd,
    ROUND(
        CASE
            WHEN b.break_type = 'CASH_VARIANCE' THEN COALESCE(m.cash_diff_usd, 0.0) * 90.0
            ELSE (ABS(t.raw_net_amount) / COALESCE(t.per_usd, 1.0)) * 90.0
        END,
        2
    ) AS discrepancy_inr,
    r.resolved_date,
    CASE
        WHEN r.resolved_date IS NULL THEN 'OPEN'
        ELSE 'RESOLVED'
    END AS break_status,
    CASE
        WHEN t.trade_date IS NULL THEN NULL
        ELSE CAST(COALESCE(r.resolved_date, (SELECT as_of FROM params)) - CAST(t.trade_date AS DATE) AS INTEGER)
    END AS aging_days,
    CASE
        WHEN t.settlement_date IS NULL THEN NULL
        ELSE CAST(COALESCE(r.resolved_date, (SELECT as_of FROM params)) - CAST(t.settlement_date AS DATE) AS INTEGER)
    END AS days_past_settlement
FROM 'output/my_breaks.csv' b
LEFT JOIN all_trades t
    ON b.trade_id = t.trade_id
LEFT JOIN matched_amounts m
    ON b.trade_id = m.trade_id
LEFT JOIN resolved r
    ON b.trade_id = r.trade_id;