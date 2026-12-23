# Data dictionary

This file explains the output of the Breakpoint project. All trades are synthetic.

## `output/breaks_enriched.csv`

One row per break, 1,500 rows in total.

| Column | Meaning |
|:--|:--|
| `trade_id` | Trade identifier |
| `break_type` | One of `CASH_VARIANCE`, `QTY_MISMATCH`, `SSI_BREAK`, `LATE_AFFIRMATION`, `ORPHAN` |
| `counterparty_id` | The firm on the other side of the trade, for example `CP-04` |
| `counterparty_name` | The firm's name. For the 40 orphans that exist only in the custodian's feed it holds the ID, and the Power BI model maps it back to the name |
| `asset_class` | Type of security. The same 40 orphans show `Unknown`, which the dashboard displays as "Not in our records" |
| `market` | Where the trade settles, for example DTC or Fedwire |
| `currency` | Trade currency |
| `trade_date` | When the trade was made |
| `settlement_date` | When the trade should settle |
| `exposure_usd`, `exposure_inr` | Full value of the trade in dollars and rupees. The dashboard calls this value at risk |
| `discrepancy_usd`, `discrepancy_inr` | The cash gap for cash variances. For the other four types it equals the full trade value, so the dashboard uses `exposure_usd` instead |
| `resolved_date` | When operations closed the break. Blank if it was still open at the report date |
| `break_status` | `OPEN` or `RESOLVED` as of the report date |
| `aging_days` | Days from trade date to resolution, or to the report date if open. Blank for the 40 custodian only orphans, which have no internal trade date |
| `days_past_settlement` | Days from settlement date to resolution, or to the report date if open |

## Other files

| File | Meaning |
|:--|:--|
| `output/my_breaks.csv` | The breaks found by the SQL rules, with only `trade_id` and `break_type` |
| `data/internal_trade_blotter.csv` | My internal record of each trade |
| `data/custodian_settlement_feed.csv` | The custodian's record of the same trades |
| `data/ops_resolution_log.csv` | When operations resolved each break |
| `data/ref_ssi.csv` | The valid settlement instructions for each counterparty and currency |
| `data/ref_fx.csv` | Exchange rates written by the generator. The SQL does not read this file |
| `answer_key.csv` | The break type planted on each trade, used to score the rules |

## Assumptions

- The report date is 30 November 2026. A break resolved after that date counts as open.
- Settlement dates run from 2 October to 13 November 2026, on business days only, with no market holidays.
- Cash differences up to $5 are treated as rounding.
- A late affirmation is one after 9 PM ET on the trade date, and only DTC trades are checked.
- Exchange rates are fixed and illustrative, and rupees are converted at 90 to the dollar.
- Value at risk is the gross value of the trade that broke. It is not a loss.
