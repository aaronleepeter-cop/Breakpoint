"""Simulated trade reconciliation data. All trades are synthetic.
  python generate_trades.py                      -> creates the CSV files
  python generate_trades.py score my_breaks.csv  -> scores your results
my_breaks.csv needs columns trade_id, break_type, using:
CASH_VARIANCE, QTY_MISMATCH, SSI_BREAK, LATE_AFFIRMATION, ORPHAN

Seeded patterns (so the dashboard has real root causes to find):
  - SSI breaks cluster at Barclays and BNP Paribas
  - Late affirmations cluster at Nomura
  - Cash variances cluster in bonds (accrued interest errors)
  - Resolution speed and rate differ by break type (orphans are slowest)
"""
import sys
import numpy as np
import pandas as pd

def score(path):
    key, mine = pd.read_csv("answer_key.csv"), pd.read_csv(path).drop_duplicates()
    for b in sorted(key.break_type.unique()):
        k = set(key.trade_id[key.break_type == b])
        m = set(mine.trade_id[mine.break_type == b])
        print(f"{b:18} caught {len(k & m)}/{len(k)}   false alarms {len(m - k)}")

def generate():
    rng = np.random.default_rng(42)
    N = 15000
    # Fixed, illustrative rates (not live). Update if you like.
    usd = {"USD": 1.0, "EUR": 1.085, "GBP": 1.27, "JPY": 1 / 153.2}
    USD_INR = 90.0
    # id, name, class, market, currency, price, settle days, coupon, weight
    # SIM- ids are made up
    secs = [
        ("US78462F1030", "SPY", "US Equities", "DTC", "USD", 580, 1, 0, .22),
        ("US4642872000", "IVV", "US Equities", "DTC", "USD", 585, 1, 0, .15),
        ("US78463V1070", "GLD", "US Equities", "DTC", "USD", 242, 1, 0, .10),
        ("SIM-UST10Y", "UST 10Y", "US Treasuries", "Fedwire", "USD", 98.5, 1, .04, .18),
        ("DE0001102580", "BUND 2032", "EU Govt Bonds", "Euroclear/Clearstream", "EUR", 88, 2, 0, .12),
        ("GB0007188757", "RIO LN", "UK Equities", "CREST", "GBP", 51.4, 2, 0, .08),
        ("SIM-EURUSD", "EUR/USD", "G10 FX", "CLS", "USD", 1.085, 2, 0, .08),
        ("SIM-USDJPY", "USD/JPY", "G10 FX", "CLS", "JPY", 153.2, 2, 0, .07),
    ]
    cps = ["CP-01", "CP-02", "CP-03", "CP-04", "CP-05", "CP-06"]
    names = ["Goldman Sachs", "J.P. Morgan", "Morgan Stanley", "Barclays", "BNP Paribas", "Nomura"]

    ssi = []
    for c in cps:
        for ccy in usd:
            ssi.append((f"SSI-{c}-{ccy}", c, ccy, "2026-01-01", "2027-12-31"))
            ssi.append((f"SSI-{c}-{ccy}-OLD", c, ccy, "2024-01-01", "2026-09-30"))

    rows = []
    for i in range(N):
        s = secs[rng.choice(len(secs), p=[x[8] for x in secs])]
        c = rng.choice(len(cps), p=[.22, .22, .18, .14, .13, .11])
        # weekends skipped; market holidays are ignored
        td = np.busday_offset("2026-10-01", int(rng.integers(0, 30)))
        sd = np.busday_offset(td, s[6])
        qty = int(rng.choice([5000, 10000, 25000, 50000, 100000]))
        price = round(float(s[5] * rng.uniform(.98, 1.02)), 4)
        accrued = 0.0
        if "Bonds" in s[2] or "Treasuries" in s[2]:   # qty = face value
            days = int((sd - np.datetime64("2026-08-15")).astype(int))
            accrued = round(qty * s[7] / 2 * days / 184, 2)
            net = qty * price / 100 + accrued
        else:
            net = qty * price
        aff = ""
        if s[3] == "DTC":   # affirmation rule applied to DTC trades only
            aff = f"{td} {rng.integers(13, 21):02d}:{rng.integers(0, 60):02d}:00"
        rows.append(dict(
            trade_id=f"TRD-2026-{i+1:06d}", security_id=s[0], ticker=s[1],
            asset_class=s[2], market=s[3], currency=s[4], counterparty_id=cps[c],
            counterparty_name=names[c], side=rng.choice(["BUY", "SELL"]),
            trade_date=str(td), settlement_date=str(sd), quantity=qty, price=price,
            accrued_interest=accrued, net_amount=round(net, 2),
            ssi_code=f"SSI-{cps[c]}-{s[4]}", affirmation_ts_et=aff))
    internal = pd.DataFrame(rows)
    cust = internal[["trade_id", "security_id", "counterparty_id", "settlement_date",
                     "currency", "quantity", "price", "net_amount", "ssi_code",
                     "affirmation_ts_et"]].copy()
    internal = internal.drop(columns="affirmation_ts_et")

    # harmless rounding noise: should NOT be flagged
    noise = rng.choice(N, 600, replace=False)
    cust.loc[noise, "net_amount"] += rng.uniform(-1, 1, 600).round(2)

    free, key = set(range(N)), []
    def pick(n, label, pool=None, weight=None):
        pool = np.array(sorted(free if pool is None else free & set(pool)))
        p = None
        if weight is not None:
            p = weight[pool] / weight[pool].sum()
        got = rng.choice(pool, n, replace=False, p=p)
        free.difference_update(got)
        key.extend((internal.trade_id[j], label) for j in got)
        return got

    # Seeded weights: how much more likely a trade is to be picked for a break type
    w_late = np.where(internal.counterparty_id == "CP-06", 6.0, 1.0)            # Nomura
    w_ssi = np.where(internal.counterparty_id.isin(["CP-04", "CP-05"]), 6.0, 1.0)  # Barclays, BNP
    w_cash = np.where(internal.asset_class.isin(["US Treasuries", "EU Govt Bonds"]), 4.0, 1.0)  # bonds

    # 10% breaks in total: 450 cash, 225 qty, 375 SSI, 300 late, 150 orphan
    for j in pick(300, "LATE_AFFIRMATION", cust.index[cust.affirmation_ts_et != ""], w_late):
        cust.loc[j, "affirmation_ts_et"] = (
            f"{internal.trade_date[j]} {rng.integers(21, 24):02d}:{rng.integers(1, 60):02d}:00")
    for j in pick(375, "SSI_BREAK", weight=w_ssi):
        c, ccy = cust.counterparty_id[j], cust.currency[j]
        other = "EUR" if ccy != "EUR" else "USD"
        cust.loc[j, "ssi_code"] = rng.choice(["", f"SSI-{c}-{ccy}-OLD", f"SSI-{c}-{other}"])
    for j in pick(450, "CASH_VARIANCE", weight=w_cash):
        diff = rng.uniform(25, 2000) * rng.choice([-1, 1]) / usd[cust.currency[j]]
        cust.loc[j, "net_amount"] = internal.net_amount[j] + diff
    for j in pick(225, "QTY_MISMATCH"):
        q = int(cust.quantity[j] * rng.uniform(.5, .95))
        cust.loc[j, "net_amount"] = internal.net_amount[j] * q / cust.quantity[j]
        cust.loc[j, "quantity"] = q
    missing = pick(110, "ORPHAN")             # internal only
    extra = cust.loc[pick(40, "TEMP")].copy()  # source rows for custodian-only
    key = [k for k in key if k[1] != "TEMP"]
    extra["trade_id"] = [f"TRD-2026-99{i:04d}" for i in range(40)]
    key += [(t, "ORPHAN") for t in extra.trade_id]
    cust = pd.concat([cust.drop(missing), extra], ignore_index=True)
    cust["net_amount"] = cust.net_amount.round(2)

    # ops resolves breaks at different speeds and rates by type
    sdates = dict(zip(internal.trade_id, internal.settlement_date))
    sdates.update(zip(extra.trade_id, extra.settlement_date))
    # (chance of being resolved, fastest and slowest business days to resolve)
    res = {"LATE_AFFIRMATION": (.80, 0, 6), "CASH_VARIANCE": (.80, 2, 10),
           "QTY_MISMATCH": (.78, 4, 12), "SSI_BREAK": (.70, 6, 16), "ORPHAN": (.55, 14, 25)}
    log = []
    for t, b in key:
        p, lo, hi = res[b]
        if rng.random() < p:
            log.append((t, str(np.busday_offset(sdates[t], int(rng.integers(lo, hi + 1))))))

    internal.to_csv("internal_trade_blotter.csv", index=False)
    cust.sample(frac=1, random_state=1).to_csv("custodian_settlement_feed.csv", index=False)
    pd.DataFrame(ssi, columns=["ssi_code", "counterparty_id", "currency", "valid_from",
                               "valid_to"]).to_csv("ref_ssi.csv", index=False)
    pd.DataFrame([(c, r, round(r * USD_INR, 4)) for c, r in usd.items()],
                 columns=["currency", "to_usd", "to_inr"]).to_csv("ref_fx.csv", index=False)
    pd.DataFrame(log, columns=["trade_id", "resolved_date"]).to_csv("ops_resolution_log.csv", index=False)
    pd.DataFrame(key, columns=["trade_id", "break_type"]).to_csv("answer_key.csv", index=False)
    print("Done.")

if __name__ == "__main__":
    score(sys.argv[2]) if sys.argv[1:2] == ["score"] else generate()
