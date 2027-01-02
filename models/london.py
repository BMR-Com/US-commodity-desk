"""London and European benchmarks beside the US contracts, for the energy and metals pages.

Reads data/contracts/{BRN,ULS,NBP,TTF,CL,HO,NG}.csv (nightly settlements), data/london/fx.csv and data/metals/raw/lme_*.csv.
Writes data/london/summary.json: front-month price, moves and curve of Brent, gasoil, UK gas and Dutch gas; the gap to the
US contract for the same delivery month in the same unit; cash against three months for the six LME metals.
Run: python models/london.py      (contracts.yml every weekday evening)
"""
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

D = Path(__file__).resolve().parent.parent / "data"
MON, CODE = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), "FGHJKMNQUVXZ"
BBL_T, GAL_T = 7.45, 7.45 * 42                                  # barrels and gallons in a tonne of gasoil
NAMES = {"BRN": ("Brent crude", "$/bbl"), "ULS": ("Low sulphur gasoil", "$/t"), "NBP": ("UK gas (NBP)", "p/therm"), "TTF": ("Dutch gas (TTF)", "€/MWh")}
LME = {"cu": "Copper", "al": "Aluminium", "zn": "Zinc", "pb": "Lead", "ni": "Nickel", "sn": "Tin"}
_h = USFederalHolidayCalendar().holidays("2010-01-01", f"{datetime.now().year + 1}-12-31", return_name=True)
US_OFF = {d.strftime("%Y-%m-%d") for d, n in _h.items() if "Columbus" not in n and "Veterans" not in n}   # New York only part-trades, so its price is stale beside London's
num = lambda v, d=4: None if v is None or not np.isfinite(v) else round(float(v), d)
label = lambda t: f"{MON[(t - 1) % 12]} {(t - 1) // 12}"


def table(sym):
    """date x contract closes; contract id = year * 12 + month"""
    d = pd.read_csv(D / "contracts" / f"{sym}.csv", usecols=["contract", "date", "close"]); d["t"] = d.contract.str[-4:].astype(int) * 12 + d.contract.str[-5].map(CODE.index) + 1
    return d.pivot_table(index="date", columns="t", values="close", aggfunc="last").sort_index()


def front(P, skip=0):
    """For each day, the nearest contract that still trades the next day (skip=1: the one after it)"""
    last = P.apply(lambda c: c.last_valid_index()); end = P.index[-1]; out = {}
    for d, r in P.iterrows():
        c = [t for t in P.columns if pd.notna(r[t]) and (last[t] > d or d == end)]
        if len(c) > skip: out[d] = (c[skip], r[c[skip]])
    return pd.DataFrame(out, index=["t", "v"]).T


def pct(s, v):
    s = s.dropna(); return num(100 * (s < v).mean(), 0) if len(s) > 200 else None


def dollars(sym, P, fx):
    """Prices in the unit of the US contract: $/bbl, ¢/gal, $/MMBtu"""
    f = fx.reindex(fx.index.union(P.index)).ffill().reindex(P.index)
    return P if sym == "BRN" else P / GAL_T * 100 if sym == "ULS" else P.mul(f.GBPUSD, axis=0) / 10 if sym == "NBP" else P.mul(f.EURUSD, axis=0) / 3.41214


def energy():
    fx = pd.read_csv(D / "london" / "fx.csv").set_index("date"); US = {"BRN": ("CL", 1, "WTI less Brent", "$/bbl", -1), "ULS": ("HO", 100, "Gasoil less US diesel", "¢/gal", 1), "NBP": ("NG", 1, "UK gas less Henry Hub", "$/MMBtu", 1), "TTF": ("NG", 1, "Dutch gas less Henry Hub", "$/MMBtu", 1)}
    cut = lambda P: P[P.index >= (pd.Timestamp(P.index[-1]) - pd.DateOffset(years=10)).strftime("%Y-%m-%d")]
    T = {s: cut(table(s)) for s in ("BRN", "ULS", "NBP", "TTF", "CL", "HO", "NG")}; out = {}
    for s, (nm, u) in NAMES.items():
        P = T[s]; asof = P.index[-1]; F = front(P); t0 = int(F.t.iloc[-1]); x = P[t0].dropna(); cur = P.loc[asof].dropna(); cur = cur[cur.index >= t0].iloc[:19]
        back = lambda n: P.iloc[max(0, len(P) - 1 - n)]
        ch = lambda n: num(100 * (x.iloc[-1] / x.iloc[-1 - n] - 1), 1) if len(x) > n else None
        S = (F.v - front(P, 1).v).dropna(); y = F.v.iloc[-252:]
        us, k, gname, gunit, sign = US[s]; Q = dollars(s, P, fx); U = T[us] * k; both = [t for t in cur.index if t in U.columns]; day = [d for d in Q.index if d in U.index and d not in US_OFF][-1]
        gap = [(t, num(sign * (Q.at[day, t] - U.at[day, t]), 3)) for t in both if pd.notna(Q.at[day, t]) and pd.notna(U.at[day, t])]
        # history of the gap for one delivery month: the London front month against the same month in the US (next month when the US one has expired)
        h = []
        for d, r in F.iloc[-780:].iterrows():
            t = int(r.t)
            if d in U.index and d not in US_OFF:
                v = next((sign * (Q.at[d, m] - U.at[d, m]) for m in (t, t + 1) if m in U.columns and m in Q.columns and pd.notna(U.at[d, m]) and pd.notna(Q.at[d, m])), None)
                if v is not None: h.append((d, num(v, 3)))
        h3 = F.iloc[-780:]; q3 = [num(Q.at[d, int(t)], 3) for d, t in h3.t.items()]
        out[s] = {"name": nm, "unit": u, "asof": asof, "front": label(t0), "last": num(x.iloc[-1], 3), "chg_1d": ch(1), "chg_1w": ch(5), "chg_1m": ch(21), "range52": [num(y.min(), 2), num(y.max(), 2)], "pct52": pct(y, x.iloc[-1]),
                  "m1m2": num(S.iloc[-1], 3), "m1m2_pct": pct(S, S.iloc[-1]), "m1m12": num(cur.iloc[0] - cur.iloc[12], 2) if len(cur) > 12 else None,
                  "curve": {"m": [label(t) for t in cur.index], "now": [num(v, 3) for v in cur], "week": [num(back(5).get(t), 3) for t in cur.index], "month": [num(back(21).get(t), 3) for t in cur.index], "dates": [asof, P.index[max(0, len(P) - 6)], P.index[max(0, len(P) - 22)]]},
                  "hist": {"d": list(h3.index), "v": [num(v, 3) for v in h3.v], "usd": q3}, "gap": {"name": gname, "unit": gunit, "asof": day, "by_month": [[label(t), v] for t, v in gap], "last": h[-1][1], "d": [a for a, _ in h], "v": [b for _, b in h]}}
        if s == "ULS":      # gasoil settles at 16:30 London, three hours before New York: single days are noisy, so the chart shows five-day averages
            out[s]["gap"]["v"] = [num(v, 2) for v in pd.Series([b for _, b in h]).rolling(5, min_periods=3).mean()]
        if s == "ULS":      # refinery margin: gasoil for month M against Brent for M+1, the pair that trades together
            B = T["BRN"]; c = []
            for d, r in h3.iterrows():
                t = int(r.t)
                v = next((P.at[d, m] / BBL_T - B.at[d, m + 1] for m in (t, t + 1) if d in B.index and m in P.columns and m + 1 in B.columns and pd.notna(P.at[d, m]) and pd.notna(B.at[d, m + 1])), None)
                if v is not None: c.append((d, num(v, 2)))
            out[s]["crack"] = {"d": [a for a, _ in c], "v": [b for _, b in c]}
        if s in ("NBP", "TTF"): out[s]["hh"] = [num(v, 3) for v in front(T["NG"]).v.reindex(h3.index).ffill()]
    return out


def metals():
    out = {}
    for m, nm in LME.items():
        d = pd.read_csv(D / "metals" / "raw" / f"lme_{m}.csv").set_index("date").sort_index(); x = d.dropna(subset=["cash", "m3"]); g = x.cash - x.m3; p = 100 * g / x.m3; st = d.stock.dropna(); y = p.iloc[-252:]
        h = p.iloc[-780:]
        out[m] = {"name": nm, "asof": x.index[-1], "cash": num(x.cash.iloc[-1], 1), "m3": num(x.m3.iloc[-1], 1), "gap": num(g.iloc[-1], 1), "gap_pct": num(p.iloc[-1], 2), "pctile": pct(p, p.iloc[-1]), "since": x.index[0][:4],
                  "year_hi": num(y.max(), 1), "year_hi_d": y.idxmax(), "all_hi": num(p.max(), 1), "all_hi_d": p.idxmax(), "m3_1m": num(100 * (x.m3.iloc[-1] / x.m3.iloc[-22] - 1), 1), "stock": num(st.iloc[-1], 0), "stock_1m": num(st.iloc[-1] - st.iloc[-22], 0), "stock_pct": pct(st, st.iloc[-1]),
                  "hist": {"d": list(h.index), "v": [num(v, 2) for v in h]}}
    return out


if __name__ == "__main__":
    o = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "energy": energy(), "lme": metals()}
    (D / "london").mkdir(exist_ok=True); (D / "london" / "summary.json").write_text(json.dumps(o, separators=(",", ":"), ensure_ascii=False))
    for s, e in o["energy"].items(): print(s, e["asof"], e["front"], e["last"], e["unit"], "1m", e["chg_1m"], "M1-M2", e["m1m2"], f"({e['m1m2_pct']}th)", e["gap"]["name"], e["gap"]["last"], e["gap"]["unit"], e["gap"]["by_month"][:3])
    for m, e in o["lme"].items(): print(m, e["asof"], e["cash"], e["m3"], e["gap_pct"], "% year high", e["year_hi"], e["year_hi_d"])
