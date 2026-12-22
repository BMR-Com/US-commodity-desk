"""January index rebalance: how much of each market commodity-index trackers have to buy or sell.

Weight now = last January's target x the market's rolled return since then / the index's return. Trade = new target minus
weight now, per $10bn tracking the Bloomberg Commodity Index (lots at today's price), against open interest and volume.
Inputs: data/calendar/index_weights.csv (targets and index levels, once a year), data/contracts/<SYM>.csv, data/cot_desk/<SYM>.json.
Output: data/overview/index_rebal.json. Shown until the rebalance window ends.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

D = Path(__file__).resolve().parent.parent / "data"
# BCOM lead contract at the start of each month (Jan..Dec); a trailing + means next year's contract
_g, _en, _m = "H H K K N N U U Z Z Z H+", "H H K K N N U U X X F+ F+", "H H K K N N Z Z Z Z F+ F+"
LEAD = {"CT": "H H K K N N Z Z Z Z Z H+", "KC": _g, "CC": _g, "SB": "H H K K N N V V V H+ H+ H+", "ZC": _g, "ZW": _g, "KE": _g, "HG": _g, "SI": _g,
        "ZS": "H H K K N N X X X X F+ F+", "ZM": _m, "ZL": _m, "CL": _en, "HO": _en, "RB": _en, "NG": _en,
        "LE": "G J J M M Q Q V V Z Z G+", "HE": "G J J M M N Q V V Z Z G+", "GC": "G J J M M Q Q Z Z Z Z G+"}
USD_LOT = {"CT": 500.0, "SB": 1120.0, "KC": 375.0, "CC": 10.0, "ZC": 50.0, "ZS": 50.0, "ZW": 50.0, "KE": 50.0, "ZM": 100.0, "ZL": 600.0, "CL": 1000.0, "HO": 42000.0,
           "RB": 42000.0, "NG": 10000.0, "LE": 400.0, "HE": 400.0, "GC": 100.0, "SI": 5000.0, "HG": 25000.0}
NAME = {"CT": "Cotton", "SB": "Sugar No. 11", "KC": "Coffee C", "CC": "Cocoa", "ZC": "Corn", "ZS": "Soybeans", "ZM": "Soybean meal", "ZL": "Soybean oil", "ZW": "Chicago wheat",
        "KE": "KC wheat", "CL": "WTI crude", "HO": "ULSD", "RB": "RBOB gasoline", "NG": "Natural gas", "LE": "Live cattle", "HE": "Lean hogs", "GC": "Gold", "SI": "Silver", "HG": "Copper"}
WINDOW = ("2027-01-11", "2027-01-15")


def rolled(sym, start):
    c = pd.read_csv(D / "contracts" / f"{sym}.csv", usecols=["contract", "date", "close", "volume"])
    P = c.pivot_table(index="date", columns="contract", values="close").sort_index(); P = P[P.index >= start]
    codes = LEAD[sym].split(); r = 1.0; days = list(P.index)
    def lead(y, m):
        k = codes[m - 1]; return f"{sym}{k[0]}{y + (1 if k.endswith('+') else 0)}"
    seen = {}
    for a, b in zip(days[:-1], days[1:]):
        t = pd.Timestamp(b); key = (t.year, t.month); seen[key] = seen.get(key, 0) + 1
        n = t + pd.offsets.MonthBegin(1)
        w = min(max(seen[key] - 6, 0), 5) / 5            # share already in the next contract (rolls on business days 6-10)
        g = 0.0
        for ct, x in ((lead(t.year, t.month), 1 - w), (lead(n.year, n.month), w)):
            if x:
                p0, p1 = P.at[a, ct], P.at[b, ct]
                g += x * (p1 / p0 - 1 if p0 == p0 and p1 == p1 else 0.0)
        r *= 1 + g
    hold = lead(2027, 1)
    v = c[(c.contract == hold)].sort_values("date").tail(20).volume.mean()
    return r - 1, hold, float(P[hold].dropna().iloc[-1]), days[-1], float(v)


def main():
    if str(datetime.now(timezone.utc).date()) > WINDOW[1]:
        (D / "overview" / "index_rebal.json").unlink(missing_ok=True); print("window over"); return
    W = pd.read_csv(D / "calendar" / "index_weights.csv"); out = []
    for r in W.itertuples():
        ret, ct, px, asof, vol = rolled(r.sym, r.cim_2026)
        now = r.w2026_pct * (1 + ret) / (r.bcom_now / r.bcom_cim_2026)
        lots = (r.w2027_pct - now) / 100 * 10e9 / (px * USD_LOT[r.sym])
        oi = json.loads((D / "cot_desk" / f"{r.sym}.json").read_text()).get("oi")
        out.append({"sym": r.sym, "name": NAME[r.sym], "contract": ct, "price": px, "asof": asof, "rolled_return_pct": round(100 * ret, 1), "weight_now": round(now, 2),
                    "target": round(r.w2027_pct, 2), "lots_per_10bn": int(round(lots, -1)), "pct_oi": round(100 * lots / oi, 2) if oi else None,
                    "days_volume": round(lots / vol, 2) if vol else None})
    (D / "overview" / "index_rebal.json").write_text(json.dumps({"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "window": WINDOW, "index": "Bloomberg Commodity Index",
        "index_level_date": str(W.bcom_now_date.iloc[0]), "source": W.source.iloc[0], "rows": out}, indent=0))
    for o in out:
        print(o)


if __name__ == "__main__":
    main()
