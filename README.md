# Breakpoint

**Finding out why trades fail to match, who causes it, and what to fix first.**

**Nomura, Barclays and BNP Paribas break about 1.6 times as often per trade as the other three counterparties (roughly 13 breaks per 100 trades against 8), and each has one clear main cause. Late affirmations are one break in five but 41% of the value at risk.**

Python · SQL (DuckDB) · Power BI · DAX · Figma

> **Please read this first.** Every trade in this project is synthetic. I planted the patterns on purpose so the analysis would have something real to find. The bank names are only there to make the scenario feel familiar, and nothing here describes how any of these firms actually performs.

![Overview page](images/overview.png)


https://github.com/user-attachments/assets/480949e2-c459-49da-b4e1-f97a104a3232

## The project in 30 seconds

I built a small version of a trade reconciliation desk. A Python script creates 15,000 trades and breaks 1,500 of them in five different ways. SQL rules hunt for those breaks, and a three page Power BI dashboard explains them and ends with a ranked list of fixes.

| What I measured | Result |
|:--|:--|
| Trades generated | 15,000 |
| Breaks planted | 1,500 (10 in every 100 trades) |
| Breaks caught by the SQL rules | 1,500 of 1,500, with no false alarms |
| Resolved by the report date | 73% (1,092 of 1,500) |
| Still open | 408 |
| Open for more than 30 days past settlement | 246 of those 408 |
| Oldest open break | 59 days |
| Value of the trades that broke | $14.9 billion (₹1,34,100 crore), of which $4.18 billion (₹37,620 crore) is still open |

The report date is 30 November 2026, and rupees are converted at ₹90 to the dollar. Column definitions and assumptions are in the [data dictionary](docs/data_dictionary.md).

## The problem

When two parties trade, each keeps its own record. When the two don't agree, that's a **break**. It can hold up settlement, tie up cash and eat hours of an operations team's day. This dashboard shows where the breaks come from and which ones to tackle first.

<details>
<summary><b>New to these terms?</b></summary>

| Term | Plain meaning |
|:--|:--|
| Break | Two records of the same trade that don't agree |
| Counterparty | The firm on the other side of the trade |
| Custodian | The bank that holds the securities and settles the trade |
| SSI | Standing settlement instruction: the saved details of where cash and securities should go |
| Affirmation | The confirmation that both sides agree on the trade details |
| Orphan | A trade that appears in only one of the two records |
| Value at risk | The full value of the trades that broke (not money lost) |
| Break rate | Breaks per 100 trades, so a busy counterparty isn't blamed just for trading more |

</details>

## The dashboard

**Overview** is the screenshot at the top: total and open breaks, open exposure, new breaks each week and where the open ones sit.

**Aging and Resolution:** how long do breaks wait, and how fast do we fix them?

![Aging and Resolution page](images/aging_resolution.png)

**Root Cause:** who and what is behind the breaks?

![Root Cause page](images/root_cause.png)

## What I found

### Three counterparties stand out

| Counterparty | Breaks per 100 trades | Largest cause |
|:--|--:|:--|
| Nomura | 13.8 | Late affirmations (7.3 of the 13.8) |
| Barclays | 12.9 | SSI breaks (6.2) |
| BNP Paribas | 12.6 | SSI breaks (5.9) |
| J.P. Morgan | 8.6 | Cash variances |
| Morgan Stanley | 8.3 | Cash variances |
| Goldman Sachs | 7.5 | Cash variances |

Nomura accounts for 40% of all late affirmations. Barclays and BNP Paribas together account for 66% of all SSI breaks.

### The most common break isn't the most expensive

| Break type | Share of breaks | Share of value at risk |
|:--|--:|--:|
| Cash Variance | 30% | 18% |
| SSI Break | 25% | 18% |
| Late Affirmation | 20% | **41%** |
| Quantity Mismatch | 15% | 14% |
| Orphan | 10% | 9% |

Late affirmations are one break in five, yet they carry about $6.1 billion in trade value. They only happen on DTC equity trades, and those are the largest trades in this data, so value at risk here depends as much on trade size as on the type of break.

### Some breaks are much harder to close

- Late affirmations close fastest, about 4 days past settlement, and only 20% are still open.
- Cash variances take 8.5 days (20% still open) and quantity mismatches 11 days (24%).
- SSI breaks take about 15 days, and 31% are still open.
- Orphans are the real problem: 27 days to close on average, and 61% are still open.

### Where each type lives

- Late affirmations are 43% of US Equity breaks.
- Cash variances are 58% of US Treasury breaks and 56% of EU Government Bond breaks.
- SSI breaks are the biggest share in G10 FX (41%) and UK Equities (42%).
- The 40 orphans that exist only in the custodian's feed have no asset class in my records, so the dashboard groups them as "Not in our records".

## What I'd fix first

I ranked these by value at risk across all breaks, since that shows where the biggest trades fail.

| Order | Fix | Why |
|:--:|:--|:--|
| 1 | **Late affirmations at Nomura.** Move its affirmation cut off earlier. | 120 of the 300 late affirmations, with $2.6 billion at risk |
| 2 | **SSI data at Barclays and BNP Paribas.** Refresh the standing instructions and add an expiry check before settlement. | 249 of the 375 SSI breaks, $1.7 billion at risk, 82 still open |
| 3 | **Orphans.** Give each one a named owner and a daily rule to match it or escalate it. | Slowest to close, 61% still open, $0.8 billion of open value |
| 4 | **Cash variances in bonds.** Automate the accrued interest check. | 295 small cash gaps on much smaller trades, so this one is mainly about saving analyst time |

Ranked by what's open today, orphans would come first, because they hold the most open value. These are suggestions based on the patterns in this dataset, not something I've tested in a real operation.

## How I built it

```mermaid
flowchart LR
    A[Python generator] --> B[Trade, custodian and ops files]
    B --> C[SQL break rules]
    C --> D[Power BI model]
    D --> E[Three page dashboard]
    A --> F[Answer key]
    F --> G[Score check]
    C --> G
```

### 1. Creating the data

`generate_trades.py` builds two views of the same trades: my internal trade blotter and the custodian's settlement feed. It also writes an operations log showing when breaks were resolved, reference files for FX and settlement instructions, and an answer key.

The trades cover six counterparties and five asset classes: US Equities, UK Equities, US Treasuries, EU Government Bonds and G10 FX.

<details>
<summary><b>Patterns I planted, and how fast each type closes</b></summary>

| Pattern | How it's planted |
|:--|:--|
| SSI breaks cluster at Barclays and BNP Paribas | Their trades are six times as likely to be picked |
| Late affirmations cluster at Nomura | Its trades are six times as likely to be picked |
| Cash variances cluster in bonds | Treasuries and EU bonds are four times as likely to be picked |
| Types differ in how fast they close | Each type has its own chance of being resolved and its own speed |

| Break type | Chance of being resolved | Business days to resolve |
|:--|--:|--:|
| Late Affirmation | 80% | 0 to 6 |
| Cash Variance | 80% | 2 to 10 |
| Quantity Mismatch | 78% | 4 to 12 |
| SSI Break | 70% | 6 to 16 |
| Orphan | 55% | 14 to 25 |

</details>

### 2. Detecting the breaks

Five rules in `sql/detect.sql`, run with DuckDB, compare the two sides:

| Break type | Planted | Detection rule |
|:--|--:|:--|
| Cash Variance | 450 | Same quantity, but net amounts differ by more than $5 |
| SSI Break | 375 | Custodian's instruction code is blank, or not valid for that counterparty, currency and settlement date |
| Late Affirmation | 300 | DTC trade affirmed after 9 PM ET on the trade date |
| Quantity Mismatch | 225 | Matched trades with different quantities |
| Orphan | 150 | Trade ID exists in only one of the two files |

Here's the cash rule. The $5 tolerance keeps harmless rounding differences (519 trades) from raising alarms:

```sql
SELECT trade_id, 'CASH_VARIANCE' AS break_type
FROM matched_cash
WHERE qty_i = qty_c
  AND ABS(net_usd_i - net_usd_c) > 5.0
```

`sql/enrich.sql` then adds counterparty, value, age and status to each break. A break counts as resolved only if it was resolved on or before the report date.

Because the generator keeps an answer key, I could score the rules. All 1,500 planted breaks were caught, with no false alarms for any of the five types. A perfect score is expected on clean, generated data, and real feeds would be much messier.

`test_rules.py` also checks that there are no duplicate rows, no missing key fields, no overlap between cash variances and quantity mismatches, that late affirmations only appear on DTC trades, and that no resolution is dated after the report date.

### 3. Modelling and measures

In Power BI, the `Breaks` and `Trades` tables are linked to two shared lookup tables:

- `DimCounterparty`, one row per counterparty
- `DimAssetClass`, a table I built in DAX from the asset classes in both tables

```mermaid
erDiagram
    DimCounterparty ||--o{ Breaks : "has"
    DimCounterparty ||--o{ Trades : "has"
    DimAssetClass ||--o{ Breaks : "has"
    DimAssetClass ||--o{ Trades : "has"
```

Sharing those two tables means one slicer filters both breaks and trades, which is what keeps the break rate correct.

```dax
DimAssetClass =
FILTER (
    DISTINCT (
        UNION (
            VALUES ( Trades[asset_class] ),
            VALUES ( Breaks[asset_class] )
        )
    ),
    NOT ISBLANK ( [asset_class] ) && [asset_class] <> ""
)
```

The most important measure is the break rate, because busy counterparties shouldn't look bad just for trading more:

```dax
Breaks per 100 Trades = DIVIDE(COUNTROWS(Breaks), COUNTROWS(Trades)) * 100
```

The share measures divide by the total across all break types, so each type adds up to 100%:

```dax
Share of Breaks =
DIVIDE(
    [Total Breaks],
    CALCULATE([Total Breaks], ALLSELECTED(Breaks[Break Type Label], Breaks[Break Type Sort]))
)
```

### 4. Designing the dashboard

I designed the page backgrounds in Figma and kept one rule: coral marks problems and money at risk, while the five break types use a blue family. The backgrounds only hold the layout, so every number on the dashboard is live from the data.

## Problems I hit and how I solved them

- **Flat data.** My first version looked almost the same for every counterparty and break type, so the charts had nothing to say. I reworked the generator so problems cluster and types close at different speeds.
- **Raw counts misled me.** The busiest counterparty had the longest bar just because it trades more. Breaks per 100 trades fixed that.
- **Every percentage showed 100%.** The labels were sorted by a second column and my measure only cleared one filter. `ALLSELECTED` on both fixed it.
- **The break rate fell apart under a slicer.** Picking US Equities divided US Equity breaks by all trades, so 10.0 became 4.7. I patched it with `TREATAS`, then replaced that with the shared `DimAssetClass` table, which is simpler.
- **Some resolutions came after the report date.** 31 breaks (21 orphans and 10 SSI breaks) had resolved dates up to 10 December, though the report is as of 30 November. Fixing the rule in `enrich.sql` moved open breaks from 377 to 408 and orphans still open from 47% to 61%.
- **`discrepancy_usd` meant two things.** It was a real gap for cash variances but the full trade value for everything else, so I used `exposure_usd` for comparisons.

## Run it yourself

Requires Python 3.11 or newer.

```bash
pip install -r requirements.txt
mkdir -p data output
python generate_trades.py
```

The generator writes its CSV files next to the script. Copy `internal_trade_blotter.csv`, `custodian_settlement_feed.csv`, `ops_resolution_log.csv` and `ref_ssi.csv` into `data/`, and leave `answer_key.csv` where it is. Then, from the main folder:

```bash
python run_sql.py
python generate_trades.py score output/my_breaks.csv
python test_rules.py
```

Finally, open the `.pbix` file in `dashboard/` and click **Refresh**. You may need to point the data source settings at your own folder.

<details>
<summary><b>What's in the repo</b></summary>

```
Breakpoint/
  generate_trades.py   creates the synthetic data and the answer key
  run_sql.py           runs the SQL break rules
  test_rules.py        checks the rules
  audit_output.py      summarises the output by break type and status
  check_meta.py        lists the currencies, asset classes and markets
  sql/                 detect.sql and enrich.sql
  data/                generated input files
  output/              detected and enriched breaks
  dashboard/           Power BI file
  docs/                data dictionary and assumptions
  images/              screenshots used in this README
```

</details>

## Limitations and next steps

1. Value at risk depends heavily on trade size. Equity trades are far larger than bond trades in this data, which is part of why late affirmations carry so much.
2. The exchange rates are fixed inside the SQL and differ slightly from the generator's rates, so yen amounts are about 2% off. A cleaner version would read `ref_fx.csv`.
3. The action text on the Root Cause page is typed by hand and won't update with the data.
4. `aging_days` is blank for the 40 orphans that exist only in the custodian's feed.
5. Next I want to add messier inputs, like duplicates and missing fields, and see which rules survive.

## About me

I'm Aaron, a BCA graduate from Coimbatore looking for data analyst and business analyst roles.

[LinkedIn](https://www.linkedin.com/in/aaronpeter-10dsd) · [GitHub](https://github.com/aaronleepeter-cop) · aaronleepeter47@gmail.com
