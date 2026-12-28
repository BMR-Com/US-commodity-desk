#!/usr/bin/env python3
"""Rough rice page: the US long-grain balance (the grade the CBOT contract delivers), the world balance, export sales, US price
against Thai and Vietnamese rice, crop progress and acreage. Reads the desk's own stores; writes data/rice/rice.json."""
import gzip, io, json
from datetime import date, datetime, timezone
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent.parent; D = ROOT / "data"; OUT = D / "rice"
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
R = lambda v, d=1: None if v is None or not np.isfinite(v) else round(float(v), d)
MILL = 0.70            # USDA's average milling yield: milled rice from rough, by weight
CWT_T = 22.0462        # hundredweight per tonne
ATTR = {"Avg. Farm Price": "price", "Beginning Stocks": "beg", "Domestic & Residual": "dom", "Ending Stocks": "end", "Exports": "exp", "Exports, Total": "exp", "Harvested Acres": "harv", "Area Harvested": "harv", "Area Planted": "plant",
        "Imports": "imp", "Production": "prod", "Supply, Total": "supply", "Use, Total": "use", "Yield": "yield", "Yield per Harvested Acre": "yield", "Total  Domestic": "dom"}


def usda():
    """every WASDE since 2010: US long grain and all rice (rough, million cwt) and the world tables (milled, million tonnes)"""
    L = []
    for f in sorted((D / "wasde/raw").glob("*.csv.gz")):
        e = pd.read_csv(f, low_memory=False); L.append(e[e.Commodity.isin(["Rice, Long", "Rice, Rough"]) | (e.Commodity.eq("Rice") & e.ReportTitle.str.contains("World Rice", na=False))])
    d = pd.concat(L); d["v"] = pd.to_numeric(d.Value, errors="coerce"); d["a"] = d.Attribute.map(ATTR); d = d.dropna(subset=["v", "a"])
    d["k"] = d.Commodity.map({"Rice, Long": "lg", "Rice, Rough": "all", "Rice": "world"}); d["Region"] = d.Region.replace({"EU-27": "European Union", "EU-27+UK": "European Union"})
    return d.sort_values("WasdeNumber").drop_duplicates(["k", "Region", "a", "MarketYear", "WasdeNumber"], keep="last")


def us_table(d, k, n=4):
    x = d[(d.k == k)]; w = x.WasdeNumber.max(); P = x[x.WasdeNumber == w].pivot_table(index="a", columns="MarketYear", values="v"); prev = x[x.WasdeNumber == x[x.WasdeNumber < w].WasdeNumber.max()].pivot_table(index="a", columns="MarketYear", values="v")
    ys = sorted(x.MarketYear.unique())[-n:]; hist = x.groupby(["a", "MarketYear"]).v.last().unstack()
    rows = {a: [R(hist.at[a, y], 2) if a in hist.index and y in hist else None for y in ys] for a in hist.index}; cur = ys[-1]
    chg = {a: R(P.at[a, cur] - prev.at[a, cur], 2) if a in P.index and a in prev.index and cur in P and cur in prev else None for a in rows}
    return {"years": ys, "rows": rows, "chg": chg, "wasde": int(w), "label": str(x[x.WasdeNumber == w].ReportDate.iloc[-1])}, hist


def why(o, H, d):
    """why US long grain is dear while Asia is well supplied: where the short crop was absorbed, price gaps with duty, next season's balance"""
    L, SU = o["lg"], o["su"]; r = lambda k, i=-1: L["rows"][k][i]; w = {}
    w["absorb"] = {"crop": R(r("prod") - r("prod", -2)), "beg": R(r("beg") - r("beg", -2)), "imp": R(r("imp") - r("imp", -2)), "dom": R(r("dom", -2) - r("dom")), "exp": R(r("exp", -2) - r("exp")), "end": R(r("end", -2) - r("end"))}
    need = SU["avg10"] / 100 * r("use") - r("end"); W = {z["r"]: z for z in o["world"]}; kt = need / CWT_T * MILL * 1e3; ix = W["India"]["exp"][1] * 1e3
    w["need"] = {"cwt": R(need), "kt": R(kt, 0), "india_pct": R(100 * kt / ix, 1), "us_world": R(100 * W["United States"]["prod"][1] / W["World"]["prod"][1], 1), "us_exp": R(100 * W["United States"]["exp"][1] / W["World"]["exp"][1], 0), "india_exp": R(100 * W["India"]["exp"][1] / W["World"]["exp"][1], 0), "imp_share": R(100 * r("imp") / r("dom"), 0), "imp_share0": R(100 * r("imp", -4) / r("dom", -4), 0)}
    # USDA's monthly export quotes, $ a tonne milled; a figure far from its neighbours is a misread and is dropped
    p = OUT / "raw/fob_quotes.csv"
    if p.exists():
        q = pd.read_csv(p).set_index("month").apply(pd.to_numeric, errors="coerce"); m = q.rolling(5, center=True, min_periods=2).median(); q = q.where((q / m - 1).abs() < .17)
        wb = pd.read_csv(D / "enso/wb_prices.csv").set_index("month"); wt = pd.to_numeric(wb["Rice, Thai 5%"], errors="coerce").reindex(q.index); q["th"] = q["th"].where(~((q["th"] / wt - 1).abs() > .15))
        for c in ("vn", "pk", "in"): q[c] = q[c].where(~(q[c] > q["th"] * 1.18))
        z = q.dropna(subset=["us", "in"]); v = z.iloc[-1]; g = (q.us - q.th).dropna(); gi = (q.us - q["in"]).dropna(); ya = q.index[-1]; b = f"{int(ya[:4]) - 1}{ya[4:]}"
        BASE = 14.0; DUTY = {"th": .125, "vn": .125, "in": .10, "pk": .10}          # 1.4 cents a kilo on milled rice, plus the duty by country in force since 24 July 2026
        w["fob"] = {"m": list(q.index), "s": {c: [R(x, 0) for x in q[c]] for c in ("us", "th", "in", "uy")}, "asof": z.index[-1], "now": {c: R(v[c], 0) for c in q}, "yr": {c: R(q[c].get(b), 0) for c in q} if b in q.index else None, "duty": {c: R(v[c] * (1 + DUTY[c]) + BASE, 0) for c in DUTY if v[c] == v[c]}, "room": {c: R(v.us - v[c] * (1 + DUTY[c]) - BASE, 0) for c in DUTY if v[c] == v[c]}, "gap": R(v.us - v.th, 0), "gap_med": R(g.iloc[:-1].median(), 0), "gap_hi": R(g.iloc[:-1].max(), 0), "gap_in": R(v.us - v["in"], 0), "gap_in_med": R(gi.iloc[:-1].median(), 0)}
    # imports by kind
    p = OUT / "raw/census_imports.csv"
    if p.exists():
        c = pd.read_csv(p, dtype={"hs": str}); c = c[c.hs.notna() & (c.hs != "")]; c["desc"] = c.desc.fillna("").str.upper(); c["q"] = pd.to_numeric(c.qty, errors="coerce") / 1e6
        X = c.desc.str.contains; c["k"] = np.select([X("^JASMINE"), X("BASMATI"), X("BROKEN"), c.hs.str.startswith("100630") & c.hs.str[6:8].eq("10"), X("^RICE, LONG"), X("MEDIUM|SHORT")], ["Jasmine", "Basmati", "Broken", "Parboiled", "Ordinary long grain", "Medium and short grain"], "Organic and mixtures")
        t = pd.to_datetime(c.time); c["my"] = t.dt.year + (t.dt.month >= 8); c["n"] = (t.dt.month - 8) % 12; my = int(c.my.max()); n = int(c[c.my == my].n.max()); P = c[c.n <= n].pivot_table(index="k", columns="my", values="q", aggfunc="sum").fillna(0); N = c[c.n <= n].pivot_table(index="name", columns="my", values="q", aggfunc="sum").fillna(0); ys = [y for y in P if y > my - 4]
        sw = ["Ordinary long grain", "Parboiled", "Broken"]; sub = [float(P.reindex(sw)[y].sum()) for y in ys]; g = P[my].sum() / P[my - 1].sum() - 1; w["imp"] = {"sub": [R(v) for v in sub], "arom": R(100 * P.reindex(["Jasmine", "Basmati"])[my].sum() / P[my].sum(), 0), "chg": R(100 * g, 0), "usda": R(100 * (o["all"]["rows"]["imp"][-1] / o["all"]["rows"]["imp"][-2] - 1), 0), "months": n + 1, "y": [f"{y - 1}/{y % 100:02d}" for y in ys], "to": MON[(7 + n) % 12], "kind": [[k] + [R(P.at[k, y]) for y in ys] for k in P[my].sort_values(ascending=False).index], "tot": [R(P[y].sum()) for y in ys], "from": [[k] + [R(N.at[k, y]) for y in ys] for k in N[my].sort_values(ascending=False).index[:6]]}
    # next season: use follows supply (all seasons since 2008), so acreage decides stocks
    q = H.T[["use", "end"]].dropna().astype(float); q["s"] = q.use + q.end; k, i = np.polyfit(q.s, q.use, 1); yl = float(H.loc["yield"].dropna().iloc[-5:].mean()) / 100; hv = r("prod") / (r("yield") or 0) * 100 if r("yield") else r("prod") / yl; imp = float(H.loc["imp"].dropna().iloc[-4:].mean()); C = []
    for n, g in (("Small rise", .15), ("Middle case", .30), ("Large rise", .45)):
        a = hv * (1 + g); S = r("end") + a * yl + imp; u = i + k * S; C.append({"n": n, "g": R(100 * g, 0), "ac": R(a, 2), "prod": R(a * yl, 0), "end": R(S - u, 0), "su": R(100 * (S - u) / u, 1)})
    G = np.linspace(0, 1, 101); E = [(lambda S: 100 * (S - i - k * S) / (i + k * S))(r("end") + hv * (1 + g) * yl + imp) for g in G]; w["next"] = {"need": R(100 * float(np.interp(SU["avg10"], E, G)), 0), "cases": C, "avg": SU["avg10"], "now": SU["v"][-1], "yl": R(yl * 100, 0)}
    c = pd.read_csv(D / "contracts/ZR.csv", parse_dates=["date"]); last = c.date.max(); M = "FGHJKMNQUVXZ"; x = c[c.date > last - pd.Timedelta(days=6)].sort_values("date").groupby("contract").close.last(); lab = sorted(x.index, key=lambda n: (int(n[3:]), n[2])); yy = max(last.year + (last.month >= 8), last.year)
    X = lambda y, L_: c[(c.contract == f"ZR{L_}{y}") & (c.date <= last.replace(year=last.year - (yy - y)))].sort_values("date").close
    inv = {y: float(X(y, "N").iloc[-1] - X(y, "U").iloc[-1]) for y in range(2007, yy + 1) if len(X(y, "N")) and len(X(y, "U"))}
    w["curve"] = {"date": str(last.date()), "l": [f"{MON[M.index(n[2])]} {n[5:]}" for n in lab], "v": [R(x[n], 2) for n in lab], "jul": R(x.get(f"ZRN{yy}"), 2), "sep": R(x.get(f"ZRU{yy}"), 2), "nov": R(x.get(f"ZRX{yy}"), 2), "inv": R(inv.get(yy), 2), "rank": 1 + sum(v > inv[yy] for v in inv.values()) if yy in inv else None, "n": len(inv), "prev": R(max(v for y, v in inv.items() if y != yy), 2)}
    # planted acreage in the southern states against the new-crop price of rice relative to soybeans
    A = []
    for f in sorted((D / "grains/raw/annual/rice").glob("*.csv.gz")): A.append(pd.read_csv(f, usecols=["short_desc", "agg_level_desc", "year", "state_alpha", "Value"]))
    a = pd.concat(A); a["v"] = pd.to_numeric(a.Value.astype(str).str.replace(",", ""), errors="coerce"); a = a[(a.short_desc == "RICE - ACRES PLANTED") & (a.agg_level_desc == "STATE") & a.state_alpha.isin(["AR", "LA", "MO", "MS", "TX"])].groupby(["year", "state_alpha"]).v.last().unstack().sum(axis=1) / 1e6
    b = pd.read_csv(D / "contracts/ZS.csv", parse_dates=["date"]); sx = b[(b.contract == f"ZSX{yy}")].sort_values("date").close.iloc[-1]; F = lambda z, n, y: z[(z.contract == n) & (z.date.dt.year == y) & z.date.dt.month.isin([1, 2])].close.mean()
    rt = {y: F(c, f"ZRX{y}", y) / F(b, f"ZSX{y}", y) * 100 for y in range(2008, yy) if F(c, f"ZRX{y}", y) == F(c, f"ZRX{y}", y)}
    w["acres"] = {"y": list(rt), "ratio": [R(v, 2) for v in rt.values()], "ac": [R(a.get(y), 2) for y in rt], "now": R(w["curve"]["nov"] / sx * 100, 2), "med": R(np.median(list(rt.values())), 2), "last": R(rt.get(yy - 1), 2), "best": R(100 * max(a[y] / a[y - 1] - 1 for y in rt if y in a.index and y - 1 in a.index), 0), "soy": R(sx / 100, 2)}
    return w


def main():
    d = usda(); lg, H = us_table(d, "lg"); al, _ = us_table(d, "all"); cur = lg["years"][-1]; last = lg["years"][-2]; o = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "cur": cur, "last": last, "label": lg["label"], "lg": lg, "all": al}
    su = (100 * H.loc["end"] / H.loc["use"]).dropna(); o["su"] = {"y": list(su.index), "v": [R(v) for v in su], "price": [R(H.at["price", y], 2) for y in su.index], "avg10": R(su.iloc[-11:-1].mean()), "rank": int((su < su.iloc[-1]).sum()) + 1, "n": len(su)}
    x = d[(d.k == "lg") & (d.MarketYear == cur) & d.a.isin(["end", "prod", "price", "exp", "imp"])]; o["path"] = {a: [[str(r.ReportDate), R(r.v, 2)] for r in g.itertuples()] for a, g in x.groupby("a")}
    # USDA's misses: December projection against the final, long-grain ending stocks
    m = d[(d.k == "lg") & (d.a == "end")]; mth = int(m.ForecastMonth.iloc[-1]); fin = m.groupby("MarketYear").v.last(); same = m[(m.ForecastMonth == mth) & (m.ForecastYear.astype(float) == m.MarketYear.str[:4].astype(float) + (0 if mth >= 5 else 1))].groupby("MarketYear").v.last()
    e = (fin / same - 1).drop(cur, errors="ignore").dropna() * 100; o["miss"] = {"month": MON[mth - 1], "med": R(e.abs().median(), 0), "lo": R(e.min(), 0), "hi": R(e.max(), 0), "n": len(e), "lower": int((e < 0).sum())} if len(e) > 5 else None

    # futures: season averages against stocks
    p = D / "prices/ZR.csv"; F = pd.read_csv(p, parse_dates=["date"]).set_index("date") if p.exists() else None
    if F is not None:
        c = F.c1_close.dropna(); px = float(c.iloc[-1]); mo = c.resample("MS").mean(); o["px"] = {"last": R(px, 3), "date": str(c.index[-1].date()), "ytd": R(100 * (px / c[c.index.year < c.index[-1].year].iloc[-1] - 1), 0), "hi_since": None}
        a = c[c.index < c.index[-1] - pd.Timedelta(days=60)]; b = a[a >= c.iloc[-60:].max()]; o["px"]["hi_since"] = str(b.index[-1].date())[:7] if len(b) else str(c.index[0].date())[:4] + " at least"; o["px"]["hi"] = R(c.iloc[-60:].max(), 3)
        s = {y: c[(c.index >= f"{y[:4]}-08-01") & (c.index < f"{int(y[:4]) + 1}-08-01")].mean() for y in su.index}; q = pd.DataFrame({"su": su, "f": pd.Series(s), "farm": H.loc["price"]}).dropna(); z = q.drop(cur, errors="ignore"); k, i = np.polyfit(np.log(z.su), np.log(z.f), 1); fair = float(np.exp(i + k * np.log(su[cur])))
        r2 = float(np.corrcoef(np.log(z.su), np.log(z.f))[0, 1] ** 2); se = float(np.std(np.log(z.f) - i - k * np.log(z.su)) * 100)
        o["fair"] = {"v": R(fair, 2), "r2": R(r2, 2), "se": R(se, 0), "gap": R(100 * (px / fair - 1), 0), "n": len(z), "pts": [[y, R(r.su), R(r.f, 2)] for y, r in q.iterrows()], "low_su": R(z.su.min()), "farm": R(H.at["price", cur], 2), "farm_gap": R(100 * float((z.f / z.farm - 1).median()), 0)}
        # US rough rice as milled rice in $/t, against Asian milled prices (World Bank, monthly)
        w = pd.read_csv(D / "enso/wb_prices.csv"); w.index = pd.to_datetime(w.month + "-01"); T = pd.to_numeric(w["Rice, Thai 5%"], errors="coerce"); V = pd.to_numeric(w["Rice, Viet Namese 5%"], errors="coerce"); us = mo / MILL * CWT_T; J = pd.DataFrame({"us": us, "th": T, "vn": V}).loc["2010":]; j = J.dropna(subset=["us", "th"]); pr = 100 * (j.us / j.th - 1)
        o["asia"] = {"m": [t.strftime("%Y-%m") for t in J.index], "us": [R(v, 0) for v in J.us], "th": [R(v, 0) for v in J.th], "vn": [R(v, 0) for v in J.vn], "last": j.index[-1].strftime("%Y-%m"), "us_l": R(j.us.iloc[-1], 0), "th_l": R(j.th.iloc[-1], 0), "vn_l": R(J.vn.dropna().iloc[-1], 0), "prem": R(pr.iloc[-1], 0), "avg": R(pr.iloc[:-1].median(), 0), "pct": R(100 * (pr.iloc[:-1] < pr.iloc[-1]).mean(), 0), "th_yoy": R(100 * (j.th.iloc[-1] / j.th.iloc[-13] - 1), 0)}

    # world
    x = d[d.k == "world"]; wn = x.WasdeNumber.max(); wp = x[x.WasdeNumber < wn].WasdeNumber.max(); G = lambda n: x[x.WasdeNumber == n].pivot_table(index=["Region", "a"], columns="MarketYear", values="v"); A, B = G(wn), G(wp); Z = []
    for rg in ("World", "World Less China", "India", "Thailand", "Vietnam", "Pakistan", "Burma", "China", "Philippines", "Indonesia", "Nigeria", "Brazil", "European Union", "United States"):
        row = {"r": rg}
        for at in ("prod", "imp", "exp", "dom", "end"):
            if (rg, at) in A.index: row[at] = [R(A.at[(rg, at), last], 2), R(A.at[(rg, at), cur], 2), R(A.at[(rg, at), cur] - B.at[(rg, at), cur], 2) if (rg, at) in B.index and cur in B else None]
        if len(row) > 1: Z.append(row)
    o["world"] = Z; h = x[(x.Region.isin(["World", "World Less China"])) & x.a.isin(["end", "dom"])].groupby(["Region", "a", "MarketYear"]).v.last().unstack(); o["world_su"] = {"y": [c for c in h.columns if ("World Less China", "end") in h.index and h.loc[("World Less China", "end"), c] == h.loc[("World Less China", "end"), c]]}
    o["world_su"]["end"] = [R(h.loc[("World Less China", "end"), c]) for c in o["world_su"]["y"]]; o["world_su"]["all"] = [R(h.loc[("World", "end"), c]) for c in o["world_su"]["y"]]

    # export sales: all rice, tonnes; marketing year from 1 August
    E = {}
    for f in sorted((D / "grains/raw/export_sales/rice_all").glob("MY*.csv")):
        t = pd.read_csv(f)
        if len(t): t["w"] = pd.to_datetime(t.weekEndingDate); E[int(f.stem[2:])] = t
    if len(E) > 5:
        cn = {c["countryCode"]: c["countryDescription"].strip().title() for c in json.loads((D / "grains/raw/export_sales/countries.json").read_text())}; today = pd.Timestamp(date.today()); my = max(k for k, t in E.items() if t.w.min() <= today and pd.Timestamp(k - 1, 8, 1) <= today); W = {}
        for k, t in E.items():
            g = t.groupby("w")[["accumulatedExports", "outstandingSales", "currentMYNetSales", "weeklyExports"]].sum(); g["c"] = g.accumulatedExports + g.outstandingSales; g.index = [(i - pd.Timestamp(k - 1, 8, 1)).days // 7 for i in g.index]; W[k] = g[~g.index.duplicated(keep="last")]
        g = W[my]; wk = int(g.index[-1]); at = lambda k: (lambda s: float(s.iloc[-1]) if len(s) else np.nan)(W[k].c[W[k].index <= wk]); tot = {k: float(W[k].accumulatedExports.iloc[-1]) for k in W if k < my}; sh = {k: at(k) / tot[k] for k in list(tot)[-5:]}; past = [at(k) for k in list(tot)[-5:]]; now = at(my); wd = E[my].w.max(); ly = E[my - 1]; lyw = ly[ly.w <= wd - pd.Timedelta(days=363)].w.max()
        cc = lambda t, w_: t[t.w == w_].assign(c=lambda q: q.accumulatedExports + q.outstandingSales).groupby("countryCode").c.sum(); a_, b_ = cc(E[my], wd), cc(ly, lyw); top = a_.sort_values(ascending=False).head(10)
        o["esr"] = {"week": str(wd.date()), "commit": R(now / 1e3, 0), "ly": R(at(my - 1) / 1e3, 0), "avg5": R(np.mean(past) / 1e3, 0), "vs5": R(100 * (now / np.mean(past) - 1), 0), "yoy": R(100 * (now / at(my - 1) - 1), 0), "shipped": R(float(g.accumulatedExports.iloc[-1]) / 1e3, 0), "net": R(float(g.currentMYNetSales.iloc[-1]) / 1e3, 1), "net4": R(float(g.currentMYNetSales.iloc[-4:].mean()) / 1e3, 1),
                    "implied": R(now / np.median(list(sh.values())) / 1e3, 0), "last_total": R(tot[my - 1] / 1e3, 0), "usda_chg": R(100 * (al["rows"]["exp"][-1] / al["rows"]["exp"][-2] - 1), 0), "dest": [[{"Korea, Republic Of": "South Korea"}.get(cn.get(i), cn.get(i, str(i))), R(v / 1e3, 1), R(float(b_.get(i, 0)) / 1e3, 1)] for i, v in top.items()],
                    "s": {f"{k - 1}/{k % 100:02d}": [[int(i), R(v / 1e3, 0)] for i, v in W[k].c.items() if 0 <= i <= 52] for k in sorted(W)[-7:] if k <= my}}
    # acreage and output by state; weekly planting, harvest and condition
    A_ = []
    for f in sorted((D / "grains/raw/annual/rice").glob("*.csv.gz"))[-4:]: A_.append(pd.read_csv(f))
    if A_:
        t = pd.concat(A_); t["v"] = pd.to_numeric(t.Value.astype(str).str.replace(",", ""), errors="coerce"); S = {}
        for nm, sd in (("plant", "RICE - ACRES PLANTED"), ("prod", "RICE - PRODUCTION, MEASURED IN CWT"), ("yield", "RICE - YIELD, MEASURED IN LB / ACRE")):
            z = t[(t.short_desc == sd) & (t.agg_level_desc == "STATE")]; S[nm] = z.groupby(["state_alpha", "year"]).v.last().unstack()
        if len(S["plant"]):
            ys = [int(v) for v in S["plant"].columns][-3:]; o["states"] = {"y": ys, "rows": [[st] + [[R(S[k].at[st, y] / dv, dg) if st in S[k].index and y in S[k] else None for y in ys] for k, dv, dg in (("plant", 1e3, 0), ("prod", 1e6, 1), ("yield", 1, 0))] for st in S["plant"].loc[:, ys[-1]].sort_values(ascending=False).index]}
    C = {}
    for f in sorted((D / "grains/raw/crop_progress/rice").glob("*.csv.gz"))[-7:]:
        t = pd.read_csv(f); t = t[t.agg_level_desc == "NATIONAL"]; t["v"] = pd.to_numeric(t.Value, errors="coerce"); yr = int(t.year.max())
        for nm, u in (("planted", "PCT PLANTED"), ("harvested", "PCT HARVESTED")):
            z = t[t.unit_desc == u].dropna(subset=["v"]); C.setdefault(nm, {})[yr] = [[int(pd.Timestamp(w_).dayofyear), R(v, 0)] for w_, v in z.groupby("week_ending").v.last().items()]
        z = t[t.unit_desc.isin(["PCT GOOD", "PCT EXCELLENT"])]; C.setdefault("ge", {})[yr] = [[int(pd.Timestamp(w_).dayofyear), R(v, 0)] for w_, v in z.groupby("week_ending").v.sum().items()]
    o["crop"] = C or None
    try: o["why"] = why(o, H, d)
    except Exception as e: print("why failed", type(e).__name__, e); o["why"] = (json.loads((OUT / "rice.json").read_text()) if (OUT / "rice.json").exists() else {}).get("why")
    OUT.mkdir(parents=True, exist_ok=True); (OUT / "rice.json").write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps({k: v for k, v in o.items() if k in ("su", "miss", "px", "fair", "esr", "states")} | {"asia": {k: v for k, v in o.get("asia", {}).items() if not isinstance(v, list)}}, indent=0, default=str)[:6000])


if __name__ == "__main__":
    main()
