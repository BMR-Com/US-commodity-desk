# Copy of the softs desk ENSO model (BMR-Com/Brazil--trade); keep the two in step.
"""ENSO tracker model: event catalogue, crop-yield and price behaviour by ENSO phase, current state and analogs.
Inputs data/enso/{oni,roni,nino_weekly}.csv, psd_enso.csv.gz, wb_prices.csv, cpc_probs.json, notes.json (manual: forecast/plume, impacts text)
Output data/enso/enso.json (public outputs); data/enso/enso_eval.json (repo-only details).
Method notes (kept off the public page):
- ENSO year = July..June. Peak = max |ONI| over the seasons JAS..FMA of that year. Event = ONI beyond +/-0.5 for at least 5
  consecutive overlapping seasons touching that window (NOAA's rule). Strength by peak: weak <1.0, moderate <1.5, strong <2.0, very strong >=2.0.
- Yield anomaly = log(yield) minus the centred 11-year rolling median of log(yield), in %, for USDA market years E and E+1
  (E = calendar year in which the event develops). Production is used where yield is not reported.
- Price change = log change of the World Bank monthly price over Jun(E)->Jun(E+1) ("event year") and Jun(E+1)->Jun(E+2) ("year after"),
  shown against the median of all years since 1960, with the share of events in which the price rose.
"""
import json, math
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd

D = Path(__file__).resolve().parent.parent / "data" / "enso"
SEAS = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]


def load_oni():
    o = pd.read_csv(D / "oni.csv"); o["m"] = o.season.map(SEAS.index)
    o["date"] = pd.to_datetime(dict(year=o.year, month=o.m + 1, day=1))   # centre month of the 3-month season
    return o.sort_values("date").reset_index(drop=True)


def events(o):
    """Classify each ENSO year (Jul..Jun) by NOAA's 5-season rule."""
    o = o.copy(); o["pos"] = o.anom >= 0.5; o["neg"] = o.anom <= -0.5
    for k in ("pos", "neg"):
        run = (o[k] != o[k].shift()).cumsum(); ln = o.groupby(run)[k].transform("size")
        o[k + "_ev"] = o[k] & (ln >= 5)
    out = []
    for y in range(1950, int(o.year.max()) + 1):
        w = o[(o.date >= f"{y}-08-01") & (o.date <= f"{y + 1}-04-01")]
        if not len(w):
            continue
        ph, pk = "Neutral", float(w.anom.iloc[w.anom.abs().argmax()])
        if w.pos_ev.any():
            ph, pk = "El Niño", float(w.anom.max())
        elif w.neg_ev.any():
            ph, pk = "La Niña", float(w.anom.min())
        a = abs(pk)
        st = "" if ph == "Neutral" else ("very strong" if a >= 2 else "strong" if a >= 1.5 else "moderate" if a >= 1 else "weak")
        out.append({"year": y, "label": f"{y}-{str(y + 1)[2:]}", "phase": ph, "strength": st, "peak": round(pk, 2),
                    "complete": bool(w.date.max() >= pd.Timestamp(f"{y + 1}-02-01"))})
    # multi-year runs
    for i, e in enumerate(out):
        e["second_year"] = i > 0 and e["phase"] != "Neutral" and out[i - 1]["phase"] == e["phase"]
        e["followed_by"] = out[i + 1]["phase"] if i + 1 < len(out) else None
    return out


CROPS = {
    "Cotton": ["United States", "India", "China", "Brazil", "Australia", "Pakistan", "Uzbekistan", "Turkey", "Mali", "Burkina Faso", "Benin"],
    "Coffee, Green": ["Brazil", "Vietnam", "Colombia", "Indonesia", "Ethiopia", "Honduras", "Uganda", "India", "Mexico", "Guatemala", "Peru"],
    "Sugar, Centrifugal": ["Brazil", "India", "Thailand", "China", "Australia", "European Union", "Pakistan", "Mexico", "United States"],
    "Corn": ["United States", "Brazil", "Argentina", "China", "South Africa", "Ukraine", "European Union", "India", "Mexico"],
    "Oilseed, Soybean": ["United States", "Brazil", "Argentina", "China", "Paraguay", "India"],
    "Wheat": ["United States", "Australia", "Argentina", "Canada", "India", "Russia", "European Union", "China", "Ukraine", "Kazakhstan"],
    "Rice, Milled": ["India", "Thailand", "Vietnam", "Indonesia", "Philippines", "China", "Bangladesh", "Pakistan", "Burma"],
    "Oil, Palm": ["Indonesia", "Malaysia", "Thailand"],
    "Oilseed, Rapeseed": ["Canada", "Australia", "European Union", "China"],
    "Oilseed, Peanut": ["India", "China", "United States", "Argentina"],
    "Sorghum": ["United States", "Australia", "Argentina", "Nigeria"],
    "Meal, Fish": ["Peru", "Chile"],
    "Orange Juice": ["Brazil", "United States"],
}
NAMES = {"Coffee, Green": "Coffee", "Sugar, Centrifugal": "Sugar", "Oilseed, Soybean": "Soybeans", "Rice, Milled": "Rice", "Oil, Palm": "Palm oil",
         "Oilseed, Rapeseed": "Rapeseed/canola", "Oilseed, Peanut": "Peanuts", "Meal, Fish": "Fishmeal", "Orange Juice": "Orange juice"}


def yields(ev):
    f = D / "psd_enso.csv.gz"
    if not f.exists():
        return [], {}
    p = pd.read_csv(f)
    rows, detail = [], {}
    ph = {e["year"]: e for e in ev}
    for crop, ctys in CROPS.items():
        for c in ctys:
            q = p[(p.Commodity_Description == crop) & (p.Country_Name == c)]
            s = q[q.Attribute_Description == "Yield"].set_index("Market_Year").Value
            basis = "yield"
            if crop in ("Coffee, Green", "Sugar, Centrifugal", "Oil, Palm", "Meal, Fish", "Orange Juice") or s.dropna().le(0).all() or len(s.dropna()) < 15:
                s = q[q.Attribute_Description == "Production"].set_index("Market_Year").Value; basis = "production"
            s = s[s > 0].sort_index()
            if len(s) < 20:
                continue
            ls = np.log(s); tr = ls.rolling(11, center=True, min_periods=7).median()
            an = ((ls - tr) * 100).dropna()
            res = {"crop": NAMES.get(crop, crop), "country": c, "basis": basis, "years": f"{int(an.index.min())}-{int(an.index.max())}"}
            for lag, tag in ((0, "E"), (1, "E1")):
                for phase, flt in (("nino", lambda e: e["phase"] == "El Niño"), ("nino_strong", lambda e: e["phase"] == "El Niño" and e["strength"] in ("strong", "very strong")),
                                   ("nina", lambda e: e["phase"] == "La Niña"), ("neutral", lambda e: e["phase"] == "Neutral")):
                    v = [an.get(y + lag) for y, e in ph.items() if flt(e) and e["complete"] and an.get(y + lag) is not None and not math.isnan(an.get(y + lag))]
                    res[f"{phase}_{tag}"] = round(float(np.mean(v)), 1) if v else None
                    res[f"{phase}_{tag}_neg"] = round(100 * float(np.mean([x < 0 for x in v])), 0) if v else None
                    res[f"{phase}_{tag}_n"] = len(v)
            # strong-event detail
            detail[f"{res['crop']}|{c}"] = {str(y): {"E": None if an.get(y) is None else round(float(an.get(y)), 1), "E1": None if an.get(y + 1) is None else round(float(an.get(y + 1)), 1)}
                                            for y, e in ph.items() if e["phase"] != "Neutral" and e["strength"] in ("strong", "very strong")}
            rows.append(res)
    return rows, detail


PRICES = {"Cotton, A Index": "Cotton", "Coffee, Arabica": "Coffee arabica", "Coffee, Robusta": "Coffee robusta", "Sugar, world": "Sugar", "Cocoa": "Cocoa",
          "Palm oil": "Palm oil", "Soybeans": "Soybeans", "Soybean oil": "Soybean oil", "Soybean meal": "Soybean meal", "Maize": "Corn", "Wheat, US HRW": "Wheat (HRW)",
          "Wheat, US SRW": "Wheat (SRW)", "Rice, Thai 5%": "Rice (Thai)", "Rapeseed oil": "Rapeseed oil", "Fish meal": "Fishmeal", "Orange": "Orange", "Rubber, RSS3": "Rubber",
          "Tea, avg 3 auctions": "Tea", "Beef **": "Beef", "Natural gas, US": "Natural gas (US)", "Natural gas, Europe": "Natural gas (Europe)",
          "Liquefied natural gas, Japan": "LNG (Japan)", "Crude oil, Brent": "Crude oil (Brent)", "Coal, Australian": "Coal (Australia)",
          "Copper": "Copper", "Aluminum": "Aluminium", "Nickel": "Nickel", "Zinc": "Zinc", "Tin": "Tin", "Lead": "Lead", "Iron ore, cfr spot": "Iron ore",
          "Gold": "Gold", "Silver": "Silver", "Urea": "Urea", "DAP": "DAP"}
GROUP = {"Cotton": "Softs", "Coffee arabica": "Softs", "Coffee robusta": "Softs", "Sugar": "Softs", "Cocoa": "Softs", "Orange": "Softs", "Rubber": "Softs", "Tea": "Softs",
         "Palm oil": "Oilseeds", "Soybeans": "Oilseeds", "Soybean oil": "Oilseeds", "Soybean meal": "Oilseeds", "Rapeseed oil": "Oilseeds", "Fishmeal": "Oilseeds",
         "Corn": "Grains", "Wheat (HRW)": "Grains", "Wheat (SRW)": "Grains", "Rice (Thai)": "Grains", "Beef": "Livestock",
         "Natural gas (US)": "Energy", "Natural gas (Europe)": "Energy", "LNG (Japan)": "Energy", "Crude oil (Brent)": "Energy", "Coal (Australia)": "Energy",
         "Copper": "Metals", "Aluminium": "Metals", "Nickel": "Metals", "Zinc": "Metals", "Tin": "Metals", "Lead": "Metals", "Iron ore": "Metals", "Gold": "Metals",
         "Silver": "Metals", "Urea": "Fertiliser", "DAP": "Fertiliser"}


def prices(ev):
    f = D / "wb_prices.csv"
    if not f.exists():
        return [], {}
    w = pd.read_csv(f); w["month"] = pd.to_datetime(w.month + "-01"); w = w.set_index("month")
    out, paths = [], {}
    ph = {e["year"]: e for e in ev}
    for col, name in PRICES.items():
        if col not in w:
            continue
        s = pd.to_numeric(w[col], errors="coerce").dropna(); s = s[s > 0]
        if len(s) < 240:
            continue
        ls = np.log(s)
        def chg(a, b):
            try:
                return float(ls.loc[a] - ls.loc[b]) * 100
            except KeyError:
                return None
        allyr = {y: (chg(f"{y + 1}-06-01", f"{y}-06-01"), chg(f"{y + 2}-06-01", f"{y + 1}-06-01")) for y in ph}
        base0 = np.nanmedian([v[0] for v in allyr.values() if v[0] is not None]); base1 = np.nanmedian([v[1] for v in allyr.values() if v[1] is not None])
        r = {"commodity": name, "group": GROUP.get(name, "Other"), "from": str(s.index.min().year), "base_E": round(base0, 1), "base_E1": round(base1, 1)}
        for phase, flt in (("nino", lambda e: e["phase"] == "El Niño"), ("nino_strong", lambda e: e["phase"] == "El Niño" and e["strength"] in ("strong", "very strong")),
                           ("nina", lambda e: e["phase"] == "La Niña"), ("nina_strong", lambda e: e["phase"] == "La Niña" and e["strength"] in ("strong", "very strong"))):
            for k, tag in ((0, "E"), (1, "E1")):
                v = [allyr[y][k] for y, e in ph.items() if flt(e) and allyr[y][k] is not None]
                r[f"{phase}_{tag}"] = round(float(np.median(v)), 1) if v else None
                r[f"{phase}_{tag}_up"] = round(100 * float(np.mean([x > 0 for x in v])), 0) if v else None
                r[f"{phase}_{tag}_n"] = len(v)
        r["strong_events"] = {str(y): {"E": None if allyr[y][0] is None else round(allyr[y][0], 1), "E1": None if allyr[y][1] is None else round(allyr[y][1], 1)}
                              for y, e in ph.items() if e["phase"] == "El Niño" and e["strength"] in ("strong", "very strong")}
        out.append(r)
        # monthly path around strong El Niños: index = 100 at June of year E, months -6..+30
        pth = {}
        for y, e in ph.items():
            if e["phase"] == "El Niño" and e["strength"] in ("strong", "very strong"):
                b = s.get(pd.Timestamp(f"{y}-06-01"))
                if b:
                    pth[str(y)] = [None if s.get(pd.Timestamp(f"{y}-06-01") + pd.DateOffset(months=m)) is None else round(100 * float(s.get(pd.Timestamp(f"{y}-06-01") + pd.DateOffset(months=m))) / b, 1) for m in range(-6, 31)]
        paths[name] = pth
    return out, paths


def winter(ev):
    """US natural gas Dec->Mar change (World Bank monthly) by ENSO winter, plus Nov->Feb."""
    f = D / "wb_prices.csv"
    w = pd.read_csv(f); w["month"] = pd.to_datetime(w.month + "-01"); w = w.set_index("month")
    s = pd.to_numeric(w["Natural gas, US"], errors="coerce").dropna()
    rows = []
    for e in ev:
        y = e["year"]
        a, b, c = s.get(pd.Timestamp(f"{y}-11-01")), s.get(pd.Timestamp(f"{y}-12-01")), s.get(pd.Timestamp(f"{y + 1}-03-01"))
        if a and c:
            rows.append({"winter": e["label"], "phase": e["phase"], "strength": e["strength"], "peak": e["peak"], "nov": round(float(a), 2), "mar": round(float(c), 2),
                         "nov_mar_pct": round(100 * (float(c) / float(a) - 1), 1), "dec_mar_pct": round(100 * (float(c) / float(b) - 1), 1) if b else None})
    df = pd.DataFrame(rows)
    summ = {}
    for k, flt in (("all", df.phase.notna()), ("nino", df.phase == "El Niño"), ("nino_strong", (df.phase == "El Niño") & df.strength.isin(["strong", "very strong"])),
                   ("nina", df.phase == "La Niña"), ("neutral", df.phase == "Neutral")):
        x = df[flt].nov_mar_pct
        summ[k] = {"median": round(float(x.median()), 1) if len(x) else None, "up": round(100 * float((x > 0).mean()), 0) if len(x) else None, "n": int(len(x))}
    return {"rows": rows, "summary": summ}


def outlook(cpc, notes):
    """NOAA's official probabilities as read from its pages, replacing the hand-kept copy in notes.json when present."""
    f = dict(notes.get("forecast") or {})
    T = cpc.get("table") or []
    if not T:
        return f
    iss = datetime.strptime(cpc.get("table_issued") or cpc["issued"], "%d %B %Y")
    y, rows, prev = iss.year, [], None
    order = "DJF JFM FMA MAM AMJ MJJ JJA JAS ASO SON OND NDJ".split()
    # label each season by the year of its middle month
    mid = {k: i + 1 for i, k in enumerate(order)}                       # DJF -> January ... NDJ -> December
    for r in T:
        m = mid[r[0]]
        if prev is None:
            yy = y + (1 if m < iss.month - 6 else 0)
        elif m < prev:
            yy += 1
        prev = m
        rows.append([f"{r[0]} {yy}" if r[0] not in ("NDJ", "DJF") else (f"NDJ {yy}-{str(yy + 1)[2:]}" if r[0] == "NDJ" else f"DJF {yy - 1}-{str(yy)[2:]}"), r[3], r[2], r[1]])
    S = {r[0]: r[1:] for r in cpc.get("strength") or []}
    prob = {a[0]: b for a, b in zip(T, rows)}
    f.update(cpc_probs=rows, cpc_issued=iss.strftime("%d %b %Y"), next_cpc=cpc.get("next"), auto=True,
             strength=[[prob[k][0], v] for k, v in S.items() if k in prob])
    full = {"NDJ": "November–January", "DJF": "December–February", "JFM": "January–March", "FMA": "February–April", "MAM": "March–May", "AMJ": "April–June",
            "MJJ": "May–July", "JJA": "June–August", "JAS": "July–September", "ASO": "August–October", "SON": "September–November", "OND": "October–December"}
    say = []
    vs = [(k, v[-1]) for k, v in S.items()]
    if vs and max(x for _, x in vs) >= 20:
        say.append("Chance of a very strong El Niño (2°C or more on NOAA's relative index): " + ", ".join(f"{full[k]} {x}%" for k, x in vs[:4]) + ".")
    top = lambda r: max(((r[3], "El Niño"), (r[2], "neutral"), (r[1], "La Niña")))
    cur = top(T[0])[1]
    for r in T[1:]:
        p, n = top(r)
        if n != cur:
            say.append(f"{'Neutral' if n == 'neutral' else n} becomes the most likely state in {full[r[0]]} ({p}%).")
            cur = n
    if cur == "neutral":
        k = max(T, key=lambda r: r[1])
        say.append(f"La Niña odds reach {k[1]}% by {full[k[0]]}.")
    f["read"] = " ".join(say)
    f["as_of"] = iss.strftime("%Y-%m-%d")
    return f


def vietnam(o):
    """Central Highlands rain against its long-run median in each El Niño since 1982: the May-October growing season of
    the event year and the February-April flowering window after it, split by whether the event had begun by June."""
    rr = pd.read_csv(D / "rain_regions.csv")
    x = rr[rr.region == "Vietnam Central Highlands"].set_index(["year", "month"]).mm_day
    win = lambda ms, k: pd.Series({y: np.mean([x.get((y + k, m), np.nan) for m in ms]) for y in range(1950, int(rr.year.max()) + 1)}).dropna()
    W = {"grow": win(range(5, 11), 0), "flower": win((2, 3, 4), 1)}
    P = {k: 100 * (s / s[s.index < 2026].median() - 1) for k, s in W.items()}
    a = o.assign(m=o.season.map(SEAS.index) + 1).sort_values(["year", "m"]).reset_index(drop=True)
    rows, i = [], 0
    while i < len(a):
        j = i
        while j < len(a) and round(a.anom[j], 1) >= 0.5:
            j += 1
        if j - i >= 5:
            q = a.iloc[i:j]; pk = q.loc[q.anom.idxmax()]
            y = int(pk.year) if pk.m >= 6 else int(pk.year) - 1
            if y >= 1982:
                rows.append({"label": f"{y}-{str(y + 1)[2:]}", "start": [int(q.year.iloc[0]), int(q.m.iloc[0])], "early": bool(q.year.iloc[0] < y or q.m.iloc[0] <= 6),
                             **{k: None if y not in P[k].index else round(float(P[k][y])) for k in P}})
        i = max(j, i + 1)
    done = [r for r in rows if r["flower"] is not None]
    g = lambda e, k: (lambda v: {"dry": sum(t < 0 for t in v), "n": len(v), "median": round(float(np.median(v)))})([r[k] for r in done if r["early"] == e])
    return {"events": rows, "split": {n: {k: g(e, k) for k in P} for n, e in (("early", True), ("late", False))}}


STATES = [("Rio Grande do Sul", ["RS"]), ("Paraná", ["PR"]), ("Mato Grosso", ["MT"]), ("Goiás", ["GO"]), ("Bahia and the north-east frontier", ["MA", "TO", "PI", "BA"]), ("Brazil", None)]


def brazil_states(ev):
    """Brazil soybean yield by state against its own 11-year centred median, by ENSO outcome, 1986 on (Conab)."""
    f = D.parent / "south_america" / "conab_state_history.csv"
    if not f.exists():
        return None
    c = pd.read_csv(f); c["y"] = c.ano_agricola.str[:4].astype(int)
    c = c[(c["product"] == "soybeans") & (c.y < ev[-1]["year"])]
    ph = {e["year"]: ("nino" if e["phase"] == "El Niño" and e["strength"] != "weak" else "nina" if e["phase"] == "La Niña" else "other") for e in ev}
    rows = []
    for name, ufs in STATES:
        d = (c if ufs is None else c[c.uf.isin(ufs)]).groupby("y")[["area_plantada_mil_ha", "producao_mil_t"]].sum()
        y = d.producao_mil_t / d.area_plantada_mil_ha
        a = (100 * (y / y.rolling(11, center=True, min_periods=6).median() - 1)).dropna(); a = a[a.index >= 1986]
        k = a.index.map(ph.get)
        rows.append({"state": name, "share": None if ufs is None else round(100 * d.producao_mil_t.iloc[-1] / c[c.y == d.index[-1]].producao_mil_t.sum()),
                     **{g: {"median": round(float(a[k == g].median()), 1), "worst": round(float(a[k == g].min())), "below": int((a[k == g] < -2).sum()), "n": int((k == g).sum())} for g in ("nino", "other", "nina")},
                     "strong": [[e["label"], round(float(a[e["year"]]), 1)] for e in ev if e["year"] in a.index and e["phase"] == "El Niño" and e["strength"] in ("strong", "very strong")]})
    return rows


def main():
    o = load_oni(); ev = events(o)
    wk = pd.read_csv(D / "nino_weekly.csv") if (D / "nino_weekly.csv").exists() else None
    roni = pd.read_csv(D / "roni.csv") if (D / "roni.csv").exists() else None
    cpc = json.loads((D / "cpc_probs.json").read_text()) if (D / "cpc_probs.json").exists() else {}
    notes = json.loads((D / "notes.json").read_text()) if (D / "notes.json").exists() else {}
    try:
        notes["forecast"] = outlook(cpc, notes)
    except Exception as e:
        print("CPC table not used:", type(e).__name__, e)
    # dated readings fetched from agency pages replace the hand-kept "now" text once they are as new
    au = json.loads((D / "agencies.json").read_text()) if (D / "agencies.json").exists() else {}
    for g in notes.get("agencies", []):
        x = au.get(g["k"])
        if x and x["date"] >= g["date"]:
            g["date"] = x["date"]
            if g["k"] != "c3s":
                g["now"] = x["now"]
    y, yd = yields(ev); p, paths = prices(ev); ng = winter(ev)
    cur = ev[-1]
    analog = [e for e in ev if e["phase"] == "El Niño" and e["strength"] == "very strong" and e["year"] != cur["year"]]
    strong_nino = [e for e in ev if e["phase"] == "El Niño" and e["strength"] in ("strong", "very strong")]
    import re as _re
    clean = lambda t: None if t is None else _re.sub(r"\s+", " ", _re.sub(r"&[a-z]+;|&#\d+;", lambda m: {"&ntilde;": "ñ", "&nbsp;": " ", "&#37;": "%"}.get(m.group(0), " "), t)).strip()
    page = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "current": {"oni": {"season": o.season.iloc[-1], "year": int(o.year.iloc[-1]), "anom": float(o.anom.iloc[-1]),
                            "rank": int((o.anom >= o.anom.iloc[-1]).sum())},
                    "roni": None if roni is None else {"season": roni.season.iloc[-1], "year": int(roni.year.iloc[-1]), "anom": float(roni.anom.iloc[-1]),
                                                      "rank": int((pd.to_numeric(roni.anom, errors="coerce") >= float(roni.anom.iloc[-1])).sum())},
                    "weekly": None if wk is None else wk.tail(26).to_dict("records"),
                    "weekly_record": None if wk is None else {"max": float(wk.nino34.max()), "week": wk.loc[wk.nino34.idxmax(), "week"]},
                    "cpc_status": clean(cpc.get("status")), "cpc_synopsis": clean(cpc.get("synopsis")), "event": cur},
        "oni": o[o.date >= "1950-01-01"][["season", "year", "anom"]].assign(anom=lambda x: x.anom.round(2)).values.tolist(),
        "events": ev,
        "peaks": sorted([{"label": e["label"], "peak": e["peak"]} for e in strong_nino], key=lambda e: -e["peak"]),
        "analogs": [e["label"] for e in analog],
        "brazil_states": brazil_states(ev), "vietnam": vietnam(o), "yields": y, "prices": p, "paths": paths, "natgas_winter": ng, "notes": notes,
        "method": ["ENSO year July–June; events by NOAA's rule (ONI beyond ±0.5°C for five overlapping seasons); strength by peak ONI",
                   "Yield: USDA PSD yield (production where yield is not reported) against its own 11-year centred median, market year of the event and the year after",
                   "Price: World Bank monthly price, June of the event year to the next June, and the year after; median across events against the median of all years"],
    }
    (D / "enso.json").write_text(json.dumps(page, separators=(",", ":"), allow_nan=False, default=lambda x: None))
    (D / "enso_eval.json").write_text(json.dumps({"yield_strong_detail": yd}, indent=0))
    page["yield_strong_detail"] = yd
    (D / "enso.json").write_text(json.dumps(page, separators=(",", ":"), allow_nan=False, default=lambda x: None))
    print("enso:", cur, "| yields", len(y), "| prices", len(p), "| analogs", page["analogs"])


if __name__ == "__main__":
    main()
