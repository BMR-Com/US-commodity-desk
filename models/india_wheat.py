#!/usr/bin/env python3
"""Page data for Grains > Wheat > India. Inputs: data/india/raw/wheat_weather.json (pipelines/india_wheat.py), data/india/wheat_notes.json
(sowing, reservoirs, government stocks, prices: dated, kept by hand), data/enso/psd_enso.csv.gz (USDA). Output: data/india/wheat.json"""
import json
from datetime import date
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent.parent
I = ROOT / "data" / "india"
W = json.loads((I / "raw" / "wheat_weather.json").read_text())
N = json.loads((I / "wheat_notes.json").read_text())
wt = W["weights"]
r1 = lambda v, d=1: None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), d)

F = pd.DataFrame({int(y): {k: np.average([r[s][k] for s in wt if k in r[s]], weights=[wt[s] for s in wt if k in r[s]])
                           for k in set().union(*[set(x) for x in r.values()]) if sum(k in r[s] for s in wt) >= 6} for y, r in W["seasons"].items()}).T.sort_index()
p = pd.read_csv(ROOT / "data" / "enso" / "psd_enso.csv.gz")
p = p[(p.Commodity_Description == "Wheat") & (p.Country_Name == "India")].pivot_table(index="Market_Year", columns="Attribute_Description", values="Value") / 1000
p["Yield"] = p["Production"] / p["Area Harvested"]
Y = int(p.index.max()) + 1                                   # the crop now in the ground
if Y > int(F.index.max()):
    Y = int(F.index.max())
L = Y - 1

# yield: change on last season from the change in monsoon rain over the wheat districts
D = pd.DataFrame({"mon": F["mon"].diff(), "y": 100 * np.log(p["Yield"] / p["Yield"].shift())}).dropna()
def fit(tr, x):
    m, s = tr.mon.mean(), tr.mon.std(); z = (tr.mon - m) / s
    return tr.y.mean() + (x - m) / s * float((z * (tr.y - tr.y.mean())).sum() / ((z ** 2).sum() + 3))
miss = pd.Series({y: D.y[y] - fit(D.loc[:y - 1], D.mon[y]) for y in range(2005, L + 1)})
dy = fit(D.loc[:L], F["mon"][Y] - F["mon"][L]); band = float(miss.abs().quantile(.8))
A = N["area"]; area_l = p["Area Harvested"][L]; area = area_l * (1 + A["view_pct"] / 100)
yl = p["Yield"][L]
crop = lambda e: area * yl * np.exp(e / 100)
P = {"harvest": Y, "area": r1(area, 1), "area_ly": r1(area_l, 1), "yield": r1(yl * np.exp(dy / 100), 2), "yield_ly": r1(yl, 2), "yield_chg": r1(dy, 1), "crop": r1(crop(dy), 0), "lo": r1(crop(dy - band), 0), "hi": r1(crop(dy + band), 0),
     "last": r1(p["Production"][L], 1)}
P["chg"] = r1(100 * (crop(dy) / p["Production"][L] - 1), 0)

# balance: USDA for the years done, the desk crop for the next one with use and trade held at USDA's latest
bal = [{"year": f"{y}-{str(y + 1)[2:]}", "area": r1(p["Area Harvested"][y], 1), "crop": r1(p["Production"][y], 1), "imp": r1(p["Imports"][y], 1), "use": r1(p["Domestic Consumption"][y], 1), "exp": r1(p["Exports"][y], 1), "end": r1(p["Ending Stocks"][y], 1)} for y in range(L - 4, L + 1)]
b0 = bal[-1]
for k, v in (("low", P["lo"]), ("desk", P["crop"]), ("high", P["hi"])):
    bal.append({"year": f"{Y}-{str(Y + 1)[2:]} {k}", "area": P["area"], "crop": v, "imp": b0["imp"], "use": b0["use"], "exp": b0["exp"], "end": r1(b0["end"] + v + b0["imp"] - b0["use"] - b0["exp"], 1), "fc": True})
need = b0["use"] + b0["exp"] - b0["imp"] - b0["end"] + 15     # crop at which stocks would fall to about 15 Mt

OF = N["monsoon"]["states"]
rain = [{"state": s, "vs_ly": r1(100 * (W["seasons"][str(Y)][s]["mon"] / W["seasons"][str(L)][s]["mon"] - 1), 0), "vs_norm": OF.get(s)} for s in wt]
hist = [{"y": int(y), "mon": r1(100 * (F["mon"][y] / F["mon"][y - 1] - 1), 0) if y - 1 in F.index else None, "ychg": r1(D.y[y], 1) if y in D.index else None} for y in F.index if y >= 1992]

# daily temperature this season against normal, seven-day mean, weighted by wheat area
d = W["daily"][str(Y)]; ks = sorted(set.intersection(*[set(x) for x in d.values()])); tot = sum(wt.values())
T = pd.DataFrame({k: [sum(wt[s] * d[s][k][i] for s in wt) / tot for i in (0, 1)] for k in ks}, index=["x", "n"]).T.rolling(7, min_periods=4).mean()
C = pd.DataFrame(W["clim"], index=["x", "n"]).T; C["o"] = [k if k >= "11" else "9" + k for k in C.index]; C = C.sort_values("o").drop(columns="o").rolling(15, min_periods=5, center=True).mean()
lab = [m for m in C.index if not (m > "0415" and m < "1101")]
now = {k[4:]: T.loc[k] for k in ks}
temp = {"lab": lab, "nx": [r1(C.x[m]) for m in lab], "nn": [r1(C.n[m]) for m in lab], "x": [r1(now[m].x) if m in now else None for m in lab], "n": [r1(now[m].n) if m in now else None for m in lab]}
last30 = ks[-30:]
anom = [np.mean([sum(wt[s] * d[s][k][i] for s in wt) / tot - W["clim"][k[4:]][i] for k in last30]) for i in (0, 1)]
wet = {s: r1(sum(d[s][k][2] or 0 for k in ks), 0) for s in wt}
hot = [{"y": int(y), "v": r1(F["hot"][y], 0)} for y in F.index if y >= 2006 and not np.isnan(F["hot"][y])]

gap = 100 * (A["sown"] / A["sown_ly"] - 1)
st = sorted(A["states"], key=lambda s: s[1] - s[2]); loss = sum(s[2] - s[1] for s in A["states"]); top = [s for s in st if s[2] - s[1] > .25]
share = 100 * sum(s[2] - s[1] for s in top) / loss
mr = 100 * (F["mon"][Y] / F["mon"][L] - 1)
dt = lambda s: f"{int(s[8:])} {'January February March April May June July August September October November December'.split()[int(s[5:7]) - 1]}"
sg = lambda v, n=0: f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v):.{n}f}"
K, X, Q = N["stocks"], N["price"], N["water"]
brief = [
    ["Crop", f"The desk sees the {Y} harvest at {P['crop']:.0f} Mt, {sg(P['chg'])}% on last season's record {P['last']:.1f} Mt (range {P['lo']:.0f}–{P['hi']:.0f} Mt). Area does the damage: about {P['area']:.1f} m ha against {P['area_ly']:.1f}."],
    ["Area", f"Sowing reached {A['sown']:.1f} m ha on {dt(A['asof'])}, {sg(gap, 1)}% on the year. {', '.join(s[0] for s in top[:-1])} and {top[-1][0]} account for {share:.0f}% of the shortfall in the main states; Uttar Pradesh, Punjab and Haryana, which are irrigated, are close to last year."],
    ["Monsoon", f"Rain over the wheat districts was {sg(mr)}% on last year. It was the west and Punjab that went short; Uttar Pradesh, the largest grower, had a good monsoon. That is why the yield estimate slips only {abs(P['yield_chg']):.0f}%." if P["yield_chg"] < 0 else f"Rain over the wheat districts was {sg(mr)}% on last year."],
    ["El Niño", "It counts mainly through the monsoon. Of the six El Niño years when rain over the wheat belt dropped sharply, yields fell in five (1998, 2003, 2005, 2010, 2015; not 1992); when the rain held up (1995, 2007, 2016, 2019) they rose. February–March heat gets the headlines, but for the national crop the monsoon has mattered more."],
    ["Supply", f"Government stocks were about {K['fci']:.0f} Mt on {dt(K['asof'])} against a {K['norm_date']} norm of {K['norm']:.1f} Mt. At the desk crop, stocks in {Y}-{str(Y + 1)[2:]} end near {bal[-2]['end']:.0f} Mt, so India does not need to import; that would take a crop near {need:.0f} Mt."],
    ["Price", f"Average market price ₹{X['mandi']:,} a quintal on {dt(X['asof'])}, {100 * (X['mandi'] / X['msp'] - 1):.0f}% above the {X['msp_season']} support price of ₹{X['msp']:,}. Firm at home, small for world wheat: the likely responses are more stock sales and fewer exports."],
]
out = {"built": str(date.today()), "weather_through": f"{W['through'][:4]}-{W['through'][4:6]}-{W['through'][6:]}", "proj": P, "brief": brief, "notes": N, "gap": r1(gap, 1), "bal": bal, "rain": rain, "mon_ly": r1(mr, 0), "hist": hist, "temp": temp,
       "anom": [r1(a) for a in anom], "wet": wet, "hot": hot, "variables": ["sown area", "monsoon rain over the wheat districts", "last season's yield (USDA)"]}
(I / "wheat.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
print("india wheat", P, "band", round(band, 1), "anom", out["anom"], "miss med", round(miss.abs().median(), 1)); [print("-", b[0], b[1]) for b in brief]; [print(b) for b in bal]; print(rain, wet)
