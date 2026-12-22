"""US crop estimates for corn, soybeans, hard red winter, soft red winter and hard red spring wheat.

One number per crop, refined through the season as reports arrive: trend yield, then NASS weekly crop ratings and
progress by state, then USDA's own forecasts. Each step is weighted by its past out-of-sample error.
Writes data/grains/derived/crop_estimate.json. Variables: NASS crop condition and progress, acreage, yield and
production by state; NASS Crop Production first prints (data/esmis); WASDE area.
Research options (tests only): python models/crop_estimate.py --eval
"""
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "models"))
RAW = ROOT / "data" / "grains" / "raw"
OUT = ROOT / "data" / "grains" / "derived" / "crop_estimate.json"
W = {"VERY POOR": 1, "POOR": 2, "FAIR": 3, "GOOD": 4, "EXCELLENT": 5}
START = 1995            # first season used in the regressions; trends use earlier seasons too
HRW = ["KS", "OK", "TX", "NE", "CO", "SD", "MT"]
SRW = ["OH", "IL", "IN", "MO", "MI", "KY", "TN", "AR", "NC"]
MWE = ["ND", "MN", "MT", "SD", "ID", "WA"]
SPEC = {
    "corn": dict(name="Corn", dir="corn", cond="CORN", y="CORN, GRAIN", prod="CORN, GRAIN - PRODUCTION, MEASURED IN BU",
                 states=None, planted="CORN - ACRES PLANTED", mode="yield", hv="CORN, GRAIN - PROGRESS, MEASURED IN PCT HARVESTED",
                 pl="CORN - PROGRESS, MEASURED IN PCT PLANTED", steps=[(6, 12), (7, 12), (8, 12), (9, 12), (10, 12), (11, 12), (12, 12)], stages=["PLANTED", "SILKING", "DENTED", "MATURE", "HARVESTED"]),
    "soybeans": dict(name="Soybeans", dir="soybeans", cond="SOYBEANS", y="SOYBEANS", prod="SOYBEANS - PRODUCTION, MEASURED IN BU",
                     states=None, planted="SOYBEANS - ACRES PLANTED", mode="yield", hv="SOYBEANS - PROGRESS, MEASURED IN PCT HARVESTED",
                     pl="SOYBEANS - PROGRESS, MEASURED IN PCT PLANTED", steps=[(6, 12), (7, 12), (8, 12), (9, 12), (10, 12), (11, 12), (12, 12)], stages=["PLANTED", "BLOOMING", "SETTING PODS", "DROPPING LEAVES", "HARVESTED"]),
    "hrw": dict(name="Hard red winter wheat", dir="wheat", cond="WHEAT, WINTER", y="WHEAT, WINTER", prod="WHEAT, WINTER, RED, HARD - PRODUCTION, MEASURED IN BU",
                states=HRW, planted="WHEAT, WINTER - ACRES PLANTED", mode="class", pl="WHEAT, WINTER - PROGRESS, MEASURED IN PCT PLANTED",
                hv="WHEAT, WINTER - PROGRESS, MEASURED IN PCT HARVESTED", esmis=("Winter", "Hard red"),
                steps=[(12, 5), (4, 12), (5, 12), (6, 12), (7, 12), (8, 12)], stages=["PLANTED", "EMERGED", "HEADED", "HARVESTED"]),
    "srw": dict(name="Soft red winter wheat", dir="wheat", cond="WHEAT, WINTER", y="WHEAT, WINTER", prod="WHEAT, WINTER, RED, SOFT - PRODUCTION, MEASURED IN BU",
                states=SRW, planted="WHEAT, WINTER - ACRES PLANTED", mode="class", pl="WHEAT, WINTER - PROGRESS, MEASURED IN PCT PLANTED",
                hv="WHEAT, WINTER - PROGRESS, MEASURED IN PCT HARVESTED", esmis=("Winter", "Soft red"),
                steps=[(12, 5), (4, 12), (5, 12), (6, 12), (7, 12), (8, 12)], stages=["PLANTED", "EMERGED", "HEADED", "HARVESTED"]),
    "hrs": dict(name="Hard red spring wheat", dir="wheat", cond="WHEAT, SPRING, (EXCL DURUM)", y="WHEAT, SPRING, (EXCL DURUM)", prod="WHEAT, SPRING, RED, HARD - PRODUCTION, MEASURED IN BU",
                states=MWE, planted="WHEAT, SPRING, (EXCL DURUM) - ACRES PLANTED", mode="class", pl="WHEAT, SPRING, (EXCL DURUM) - PROGRESS, MEASURED IN PCT PLANTED",
                hv="WHEAT, SPRING, (EXCL DURUM) - PROGRESS, MEASURED IN PCT HARVESTED", esmis=("Spring", "Hard red"),
                steps=[(6, 12), (7, 12), (8, 12), (9, 12)], stages=["PLANTED", "HEADED", "HARVESTED"]),
}
MLAB = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"], 1)}


def val(s):
    return pd.to_numeric(s.astype(str).str.replace(",", ""), errors="coerce")


_mem = {}


def read(sub):
    if sub not in _mem:
        d = pd.concat([pd.read_csv(f, low_memory=False) for f in sorted((RAW / sub).glob("*.csv*"))])
        d["v"] = val(d.Value)
        if "crop_progress" in sub:
            d["we"] = pd.to_datetime(d.week_ending)
        _mem[sub] = d.dropna(subset=["v"])
    return _mem[sub]


def annual(S, desc, level="STATE"):
    d = read(f"annual/{S['dir']}")
    d = d[(d.agg_level_desc == level) & (d.short_desc == desc) & (d.reference_period_desc == "YEAR")]
    return d.pivot_table(index="year", columns="state_alpha", values="v", aggfunc="last").sort_index()


def ratings(S):
    """Rating index (0-100) by state and week, keyed by crop year."""
    d = read(f"crop_progress/{S['dir']}")
    d = d[d.short_desc.str.startswith(S["cond"] + " - CONDITION")].copy()
    d["w"] = d.short_desc.str.extract(r"PCT (.+)$")[0].map(W)
    d = d.dropna(subset=["w"])
    g = d.assign(x=d.v * d.w).groupby(["year", "we", "state_alpha"]).agg(x=("x", "sum"), t=("v", "sum"))
    g = g[g.t.between(95, 105)]
    return ((g.x / g.t - 1) * 25).rename("idx").reset_index()


def progress(S, desc):
    d = read(f"crop_progress/{S['dir']}")
    d = d[d.short_desc == desc]
    return d[["year", "we", "state_alpha", "v"]]


def step_date(S, y, md):
    """As-of date of a step for crop year y (December of the year before for winter wheat)."""
    m, d = md
    return pd.Timestamp(y - 1 if (S["cond"] == "WHEAT, WINTER" and m >= 9) else y, m, d)


def trend_at(s, y, back=30):
    """Linear trend through the seasons before y (at least 9), extended to y."""
    h = s[(s.index < y) & (s.index >= y - back)].dropna()
    if len(h) < 9:
        return np.nan
    b, a = np.polyfit(h.index, h.values, 1)
    return a + b * y


def usda_history(key, S):
    """USDA forecasts as first printed: rows (year, date, value). Yield for corn and soybeans, production for wheat classes."""
    rows = []
    if key in ("corn", "soybeans"):
        t = json.loads((ROOT / "data/grains/derived/pack.json").read_text())["yields"][key]["table"]
        for r in t:
            for m, k in ((8, "aug"), (9, "sep"), (10, "oct"), (11, "nov")):
                if r.get(k):
                    rows.append((r["year"], pd.Timestamp(r["year"], m, 12), r[k]))
        d = wasde(key)
        x = d[(d.attr == "yield")]
        for r in x.itertuples():
            if 8 <= r.release.month <= 12 and r.release.year == r.year and r.release.year >= 2024:
                rows.append((r.year, r.release, r.value))
    else:
        import esmis_parse as E
        sec, cls = S["esmis"]
        for p in sorted((E.ESMIS / "crop-production").glob("*.txt*")):
            t = E.read(p)
            rel = E.released(t)
            if rel is None or rel.month not in (5, 6, 7, 8):
                continue
            for m in re.finditer(r"Wheat[:]? Production by Class|Wheat: *Production,? by Class|Wheat Production by Class", t):
                k = t[m.start():m.start() + 3500]
                if ".........." in k[:220].split("\n")[0]:
                    continue
                i = k.find(sec)
                i = k.find(sec + " ", 200) if k.find(sec + " ", 200) > 0 else i
                mm = re.search(cls + r"[ .]*:([^\n]*)", k[i:i + 700], re.I)
                head = re.search(r"\n *Crop *:([^\n]*)", k)
                if mm and head:   # the forecast is the last column; it is blank until USDA's first forecast
                    v, yrs = re.findall(r"[\d,]{4,}", mm.group(1)), re.findall(r"\b20\d\d\b", head.group(1))
                    if yrs and len(v) == len(yrs) and int(yrs[-1]) == rel.year:
                        rows.append((rel.year, rel, float(v[-1].replace(",", "")) / 1000))
                        break
    u = pd.DataFrame(rows, columns=["year", "date", "value"])
    return u.drop_duplicates(["year", "date"], keep="last").sort_values("date")


def wasde(key):
    from grains_wasde import tidy, load, FILES
    k = "w_" + key
    if k not in _mem:
        d = tidy(load(FILES["wheat" if key in ("hrw", "srw", "hrs") else key]))
        d = d[d.region == "United States"].copy()
        d["release"] = [pd.Timestamp(int(r.split()[1]), MONTHS[r.split()[0]], 12) for r in d.report]
        d["year"] = d.my.str[:4].astype(int)
        _mem[k] = d
    return _mem[k]


def features(key, S, cy):
    """Per crop year and step: target, trend, planted-weighted ratings, planting lag and harvest lag."""
    R = ratings(S)
    PLt, HVt = progress(S, S["pl"]), progress(S, S["hv"])
    Pl, Pr = annual(S, S["planted"]), annual(S, S["y"] + " - PRODUCTION, MEASURED IN BU")
    Yl = annual(S, S["y"] + " - YIELD, MEASURED IN BU / ACRE")
    nat = annual(S, S["prod"], "NATIONAL").iloc[:, 0] / 1e6
    natY = annual(S, S["y"] + " - YIELD, MEASURED IN BU / ACRE", "NATIONAL").iloc[:, 0]
    st = S["states"] or [s for s in Pr.mean().sort_values(ascending=False).index[:18]]
    st = [s for s in st if s in Pl.columns]
    # ratings minus the state's own past average for the same weeks, so states that always rate low do not drag
    rows = []
    for y in range(START, cy + 1):
        wt = Pl.reindex(columns=st)
        py = y if (y in wt.index and wt.loc[y].notna().sum() >= len(st) * 0.6) else y - 1
        w = wt.loc[py].fillna(0) if py in wt.index else wt.iloc[-1].fillna(0)
        base = Pl.loc[[i for i in Pl.index if i < y]].reindex(columns=st)
        if S["mode"] == "yield":
            tgt, tr = natY.get(y, np.nan), trend_at(natY, y)
        else:   # class production per acre planted to that wheat in the class's states
            gp = Pl.reindex(columns=st).sum(axis=1) / 1e6
            r = nat / gp
            tgt, tr = r.get(y, np.nan), trend_at(r, y)
        for md in S["steps"]:
            asof = step_date(S, y, md)
            r1 = R[(R.year == y) & (R.we <= asof) & R.state_alpha.isin(st)]
            rec = dict(year=y, step=md[0], asof=asof, target=tgt, trend=tr, planted=float(w.sum()) / 1e6, planted_year=py,
                       planted_last=pre_seedings(wt, y, S))
            if len(r1):
                last = r1[r1.we >= r1.groupby("state_alpha").we.transform("max") - pd.Timedelta(days=13)].groupby("state_alpha").idx.mean()
                avg = r1[r1.we >= asof - pd.Timedelta(days=70)].groupby("state_alpha").idx.mean() if asof - r1.we.max() < pd.Timedelta(days=60) else last
                rec["idx"] = float(np.average(last, weights=w.reindex(last.index).clip(lower=1)))
                rec["avg"] = float(np.average(avg, weights=w.reindex(avg.index).clip(lower=1))) if len(avg) else rec["idx"]
                rec["last_we"] = r1.we.max()
                rec["share"] = float(w.reindex(last.index).sum() / w.sum())
                rec["by_state"] = last.to_dict()
            for nm, T, cut in (("plant", PLt, None), ("harv", HVt, None)):
                t1 = T[(T.year == y) & (T.we <= asof) & T.state_alpha.isin(st)]
                if nm == "plant" and len(t1):   # share planted in the middle of the window, on the same calendar date each year
                    mid = step_date(S, y, (10, 1)) if S["cond"] == "WHEAT, WINTER" else pd.Timestamp(y, 5, 10 if key == "corn" else 22 if key == "soybeans" else 8)
                    q = t1[(t1.we - mid).abs() <= pd.Timedelta(days=4)].groupby("state_alpha").v.last()
                    if len(q):
                        rec["plant"] = float(np.average(q, weights=w.reindex(q.index).clip(lower=1)))
                if nm == "harv" and len(t1):
                    q = t1[t1.we >= t1.we.max() - pd.Timedelta(days=6)].groupby("state_alpha").v.last()
                    rec["harv"] = float(np.average(q, weights=w.reindex(q.index).clip(lower=1)))
            rows.append(rec)
    return pd.DataFrame(rows), st, nat, natY


def pre_seedings(wt, y, S):
    """Planted area assumed before USDA's January seedings report: last season's; soft red swings back toward its
    five-season average, so it takes the midpoint."""
    t = wt.fillna(0).sum(axis=1) / 1e6
    t = t[(t.index < y) & (t > 0)]
    if not len(t) or t.index[-1] != y - 1:
        return np.nan
    return float((t.iloc[-1] + t.iloc[-5:].mean()) / 2) if S["prod"].endswith("SOFT - PRODUCTION, MEASURED IN BU") else float(t.iloc[-1])


def ridge(X, y, lam):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    b = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (y - y.mean()))
    return lambda x: y.mean() + ((x - mu) / sd) @ b


def loyo(F, cols, lam=2.0, sel=None):
    """Leave-one-season-out prediction of log(target / trend); current season predicted from all others."""
    D = F.dropna(subset=cols + ["trend"]).set_index("year")
    tr = D.dropna(subset=["target"])
    dev = np.log(tr.target / tr.trend)
    p = {}
    for y in D.index:
        t = tr.index != y
        if t.sum() < 10:
            return pd.Series(dtype=float)
        p[y] = float(ridge(tr.loc[t, cols].values.astype(float), dev[t].values, lam)(D.loc[y, cols].values.astype(float)))
    return pd.Series(p)


def rob(e):
    """Error variance with single seasons capped at 2.5 typical errors."""
    e = np.asarray(e, float)
    s = 1.4826 * np.median(np.abs(e)) + 1e-9
    return np.clip(e, -2.5 * s, 2.5 * s)


FEATS = {"yield": ["idx"], "class": ["idx"]}   # the latest rating carries it; season average, planting lag and harvest lag did not help


def run(key, S, cy, feats=None, detail=False):
    F, st, nat, natY = features(key, S, cy)
    U = usda_history(key, S)
    feats = feats or FEATS[S["mode"]]
    steps, prev = [], None
    for md in S["steps"]:
        f = F[F.step == md[0]].set_index("year", drop=False)
        f.index.name = None
        m = loyo(f, feats)
        t = f.set_index(f.year)
        act = np.log(t.target)
        ltr = np.log(t.trend)
        L = pd.DataFrame({"act": act, "trend": ltr})
        L["model"] = ltr + m
        # production basis: acres known at the step (planted; last season's before the seedings report)
        if S["mode"] == "class":
            L["act"] = np.log(nat.reindex(L.index))
            acres = np.log(np.where(md[0] in (12,), t.planted_last, t.planted))
            L["trend"] += acres
            L["model"] += acres
        u = {}
        for y in L.index:
            asof = step_date(S, y, md)
            q = U[(U.year == y) & (U.date <= asof + pd.Timedelta(days=5))]
            if len(q) and not (S["mode"] == "class" and md[0] == 12):
                u[y] = float(np.log(q.value.iloc[-1]))
        L["usda"] = pd.Series(u)
        done = L[L.index < cy].dropna(subset=["act", "model"]) if L.act.get(cy) is None or np.isnan(L.act.get(cy, np.nan)) else L.dropna(subset=["act", "model"])
        done = done[done.index != cy]
        em = done.model - done.act
        b = done.dropna(subset=["usda"])
        L["w"] = 1.0
        L["est"] = L.model
        if len(b) >= 10:
            for y in L.index:
                if np.isnan(L.usda.get(y, np.nan)):
                    continue
                tr = b[b.index != y]
                a, c = rob(tr.model - tr.act), rob(tr.usda - tr.act)
                Va, Vc, C = np.mean(a * a), np.mean(c * c), np.mean(a * c)
                w = np.clip((Vc - C) / max(Va + Vc - 2 * C, 1e-9), 0, 1)
                L.loc[y, "w"] = w
                L.loc[y, "est"] = w * L.model[y] + (1 - w) * L.usda[y]
        s = L[L.index != cy].dropna(subset=["act", "est"])
        sb = s.dropna(subset=["usda"])
        base = sb if len(sb) >= 10 else s
        e = base.est - base.act
        r = lambda x: float(np.sqrt(np.mean(np.square(x)))) * 100
        steps.append(dict(step=md[0], asof=step_date(S, cy, md), L=L, e=e, n=len(base), rmse=r(e), mae=float(np.mean(np.abs(e))) * 100, med=float(np.median(np.abs(e))) * 100,
                          over=int((e > 0).sum()), rmse_trend=r(base.trend - base.act), rmse_model=r(base.model - base.act),
                          rmse_usda=r(sb.usda - sb.act) if len(sb) >= 10 else None, cur=F[(F.year == cy) & (F.step == md[0])].iloc[0].to_dict()))
    return dict(F=F, st=st, nat=nat, natY=natY, steps=steps, U=U)


if __name__ == "__main__" and "--eval" in sys.argv:
    for key, S in SPEC.items():
        for feats in (["idx"], ["avg"], ["idx", "avg"], ["idx", "avg", "plant"], ["idx", "plant"], ["idx", "avg", "harv"]):
            try:
                R = run(key, S, 2027 if S["cond"] == "WHEAT, WINTER" else 2026, feats)
            except Exception as ex:
                print(key, feats, "ERR", repr(ex)[:100]); continue
            print(key, feats, " ".join(f"{MLAB[s['step']]}:n{s['n']} t{s['rmse_trend']:.1f} m{s['rmse_model']:.1f} u{s['rmse_usda'] or 0:.1f} e{s['rmse']:.1f}" for s in R["steps"]))


TQ = {68: 1.02, 95: 2.09}       # Student t, about 20 past seasons


def area_error(key, month):
    """Typical miss of USDA's harvested area at this month (share of final)."""
    d = wasde(key)
    d = d[d.attr == "area_harvested"]
    fin = d.sort_values("release").groupby("year").value.last()
    x = d[(d.release.dt.month == month) & (d.release.dt.year == d.year)].set_index("year").value
    e = (np.log(x) - np.log(fin.reindex(x.index))).dropna()
    e = e[e.index < e.index.max()]
    return float(np.sqrt(np.mean(np.square(e)))) if len(e) > 5 else 0.01


def stage_table(S, cy, st, planted):
    """Progress by stage: this season, last season and five-season average on the same date."""
    out = []
    pre = S["cond"]
    for g in S["stages"]:
        desc = (S["hv"] if g == "HARVESTED" else f"{pre} - PROGRESS, MEASURED IN PCT {g}")
        P = progress(S, desc)
        N = P[P.state_alpha == "US"] if S["mode"] == "yield" else None
        if N is None or N.empty:   # class: planted-weighted average of its states
            Q = P[P.state_alpha.isin(st)].copy()
            Q["w"] = Q.state_alpha.map(planted)
            Q = Q.dropna(subset=["w"])
            Q["xw"] = Q.v * Q.w
            g2 = Q.groupby(["year", "we"])[["xw", "w"]].sum()
            N = (g2.xw / g2.w).rename("v").reset_index()
        c = N[N.year == cy].sort_values("we")
        if c.empty:
            continue
        # position within the season: days from 1 January of the crop year, so seasons line up
        doy = lambda d: (d.we - pd.to_datetime(d.year.astype(int).astype(str) + "-01-01")).dt.days
        curve = lambda y: [[int(a), round(float(b), 1)] for a, b in zip(doy(N[N.year == y].sort_values("we")), N[N.year == y].sort_values("we").v)]
        cur = [[int(a), round(float(b), 1)] for a, b in zip(doy(c), c.v)]
        grid = sorted({a for a, _ in cur} | {a for y in range(cy - 5, cy) for a, _ in curve(y)})
        ys = [(np.array(k)[:, 0], np.array(k)[:, 1]) for k in (curve(y) for y in range(cy - 5, cy)) if len(k) >= 3]
        avg = [[a, round(float(np.mean([np.interp(a, x, v, left=0, right=100) for x, v in ys])), 1)] for a in grid] if ys else []
        a0 = cur[-1][0]
        ly = curve(cy - 1)
        at = lambda k: round(float(np.interp(a0, [z[0] for z in k], [z[1] for z in k], left=0, right=100)), 0) if len(k) > 1 else None
        out.append(dict(stage=g.capitalize(), date=c.we.iloc[-1].strftime("%Y-%m-%d"), now=round(float(c.v.iloc[-1])), last=at(ly), avg5=at(avg), cur=cur, prev=ly, avg=avg))
    return out


def crop(key, S, today):
    winter = S["cond"] == "WHEAT, WINTER"
    cy = today.year + 1 if winter and today.month >= 11 else today.year
    if not ((ratings(S).year == cy).any()):
        cy -= 1
    R = run(key, S, cy)
    due = [s for s in R["steps"] if s["asof"] <= pd.Timestamp(today) and np.isfinite(s["L"].est.get(cy, np.nan))]
    if not due:
        return None
    hv = annual(S, S["y"] + " - ACRES HARVESTED", "NATIONAL").iloc[:, 0] / 1e6 if S["mode"] == "yield" else None
    path = []
    for s in due:
        L, sd = s["L"].loc[cy], s["rmse"] / 100
        rob_sd = float(np.sqrt(np.mean(rob(s["e"]) ** 2)))
        sd = max(rob_sd, 0.6 * sd)
        ar = area_error(key, s["step"]) if S["mode"] == "yield" else 0
        x = lambda k: float(np.exp(L[k])) if np.isfinite(L[k]) else None
        path.append(dict(step=MLAB[s["step"]], asof=s["asof"].strftime("%Y-%m-%d"), trend=x("trend"), model=x("model"), usda=x("usda"), est=x("est"), w_model=round(float(L.w), 2),
                         sd=sd, sd_prod=float(np.hypot(sd, ar)), rmse=round(s["rmse"], 1), rmse_trend=round(s["rmse_trend"], 1), rmse_model=round(s["rmse_model"], 1),
                         rmse_usda=None if s["rmse_usda"] is None else round(s["rmse_usda"], 1), median_miss=round(s["med"], 1), n=s["n"], over=s["over"],
                         worst=round(float(np.max(np.abs(s["e"]))) * 100, 1)))
    s, P = due[-1], path[-1]
    rng = lambda c, sd: {f"{a}{q}": float(c * np.exp((-1 if a == "lo" else 1) * TQ[q] * sd)) for q in (68, 95) for a in ("lo", "hi")}
    A = annual(S, S["planted"])
    pl = A.reindex(columns=R["st"])
    pyr = cy if cy in pl.index and pl.loc[cy].notna().sum() >= 0.6 * len(R["st"]) else cy - 1
    planted = pl.loc[pyr].fillna(0)
    usyr = R["nat"]
    if S["mode"] == "yield":
        area = float(hv.get(cy, np.nan))
        y = dict(central=P["est"], **rng(P["est"], P["sd"]))
        prod = dict(central=P["est"] * area, **rng(P["est"] * area, P["sd_prod"]))
        usda = dict(yield_=P["usda"], harvested=area, production=P["usda"] * area if P["usda"] else None)
        last = dict(year=cy - 1, yield_=float(R["natY"].get(cy - 1, np.nan)), production=float(usyr.get(cy - 1, np.nan)))
    else:
        y, prod = None, dict(central=P["est"], **rng(P["est"], P["sd"]))
        usda = dict(production=P["usda"])
        last = dict(year=cy - 1, production=float(usyr.get(cy - 1, np.nan)))
    final = float(usyr.get(cy, np.nan)) if S["mode"] == "class" and today.month >= 10 and cy == today.year else None   # Small Grains Summary, 30 September
    pre = R["steps"][0]["cur"].get("planted_last") if P["step"] == "Dec" and S["mode"] == "class" else None
    # state ratings now, last season on the same date, five-season average
    Rt = ratings(S)
    Rs = Rt[Rt.state_alpha.isin(R["st"])]
    lw = Rs[Rs.year == cy].we.max()
    def near(yr, stt):
        d = lw - pd.DateOffset(years=cy - yr)
        q = Rs[(Rs.year == yr) & (Rs.state_alpha == stt) & ((Rs.we - d).abs() <= pd.Timedelta(days=45))]
        return float(q.loc[(q.we - d).abs().idxmin(), "idx"]) if len(q) else np.nan
    states = []
    for q in sorted(R["st"], key=lambda z: -planted.get(z, 0)):
        c = Rs[(Rs.year == cy) & (Rs.state_alpha == q)].sort_values("we")
        if c.empty:
            continue
        a5 = np.nanmean([near(v, q) for v in range(cy - 5, cy)]) if any(np.isfinite(near(v, q)) for v in range(cy - 5, cy)) else np.nan
        states.append(dict(state=q, planted=round(planted[q] / 1e6, 2), idx=round(float(c.idx.iloc[-1]), 0), last=near(cy - 1, q), avg5=a5, week=c.we.iloc[-1].strftime("%Y-%m-%d")))
    # rating curves, area-weighted
    def curve(yr):
        d = Rs[Rs.year == yr].copy()
        d["w"] = d.state_alpha.map(planted)
        if d.empty:
            return []
        d["xw"] = d.idx * d.w
        g = d.groupby("we")[["xw", "w"]].sum()
        g = g[g.w >= 0.6 * planted.sum()]
        z = pd.Timestamp(yr, 1, 1)
        return [[int((a - z).days), round(float(b), 1)] for a, b in (g.xw / g.w).items()]
    hist = []
    for yr in s["L"].index[-13:]:
        r = s["L"].loc[yr]
        if yr != cy and np.isfinite(r.act) and np.isfinite(r.est):
            f = lambda v: round(float(np.exp(v)), 1) if np.isfinite(v) else None
            hist.append(dict(year=int(yr), est=f(r.est), usda=f(r.usda), final=f(r.act), miss=round(float(np.exp(r.est - r.act) - 1) * 100, 1)))
    clean = lambda o: None if isinstance(o, float) and not np.isfinite(o) else round(o, 4) if isinstance(o, float) else {k: clean(v) for k, v in o.items()} if isinstance(o, dict) else [clean(v) for v in o] if isinstance(o, list) else o
    basis = "yield" if S["mode"] == "yield" else "production"
    keep = ('step', 'asof', 'trend', 'model', 'usda', 'est', 'sd')      # the published file carries outputs only; test results go to .cache
    DIAG[key] = dict(path=path, history=hist)
    path = [{k: v for k, v in q.items() if k in keep} for q in path]
    return clean(dict(name=S["name"], crop_year=cy, asof=today.isoformat(), ratings_to=lw.strftime("%Y-%m-%d"), step=P["step"], basis=basis, final=final,
                      planted=dict(total=float(planted.sum() / 1e6) if S["mode"] == "class" else float(annual(S, S["planted"], "NATIONAL").iloc[:, 0].get(cy, np.nan) / 1e6), year=pyr, assumed=pre, states=R["st"] if S["mode"] == "class" else None),
                      yield_=y, production=prod, usda=usda, last=last, avg5=float(usyr.loc[cy - 5:cy - 1].mean()), path=path, states=states,
                      rating=dict(cur=curve(cy), prev=curve(cy - 1), avg=[curve(v) for v in range(cy - 5, cy)]), progress=stage_table(S, cy, R["st"], planted)))


DIAG = {}


def main():
    today = date.today()
    out = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "crops": {}}
    for key, S in SPEC.items():
        try:
            c = crop(key, S, today)
        except Exception as e:
            print(key, "FAILED", repr(e))
            raise
        if c:
            out["crops"][key] = c
            P = DIAG[key]["path"][-1]
            print(f"{c['name']} {c['crop_year']} at {c['step']}: production {c['production']['central']:.0f} m bu (95% {c['production']['lo95']:.0f}-{c['production']['hi95']:.0f}); USDA {c['usda'].get('production')}; "
                  f"yield {(c['yield_'] or {}).get('central')}; weights model {P['w_model']}; miss rmse {P['rmse']} trend {P['rmse_trend']} USDA {P['rmse_usda']}")
    (ROOT / ".cache").mkdir(exist_ok=True)
    (ROOT / ".cache" / "crop_estimate_diag.json").write_text(json.dumps(DIAG, default=float))
    OUT.write_text(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__" and "--eval" not in sys.argv:
    main()
