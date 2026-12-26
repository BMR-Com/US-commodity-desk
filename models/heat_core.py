"""Shared by both desks (keep the copies identical): hot, dry spells in Brazil's crop belt against past seasons.

A season y runs October (y-1) to March (y). Town frames have columns p (mm) and tmax (C), daily, observed then forecast.
"""
import numpy as np
import pandas as pd

T = pd.Timestamp
MO = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def season(day): return day.year + (day.month >= 9)


def span(y, a, b):
    f = lambda m, d: T(y - 1 if m >= 9 else y, m, d)
    return f(*a), f(*b)


def win(x, y, a, b): s, e = span(y, a, b); return x.loc[s:e]


def soak(x, cap, n=10):
    """mean rain per 10 days with each n-day total cut off at `cap` mm: water beyond that runs off or drains"""
    v = x.p.values; k = len(v) // n
    return float(np.minimum(v[:k * n].reshape(k, n).sum(1), cap).mean() * 10 / n) if k else np.nan


def spell(x, y, s, e):
    """This season's spell (dates s to e) against the same dates of every past season for one town."""
    a, b = (s.month, s.day), (e.month, 28 if (e.month, e.day) == (2, 29) else e.day)
    W = {k: win(x, k, a, b) for k in range(1992, y + 1)}; W = {k: w for k, w in W.items() if len(w) >= .9 * len(W[y])}
    t = pd.Series({k: w.tmax.mean() for k, w in W.items()}); r = pd.Series({k: w.p.sum() for k, w in W.items()}); o, q = t.drop(y), r.drop(y)
    return {"t": round(t[y], 1), "t_n": round(o.mean(), 1), "t_max": round(o.max(), 1), "t_max_y": int(o.idxmax()), "t_rank": int((o > t[y]).sum() + 1),
            "r": round(r[y], 0), "r_n": round(q.mean(), 0), "r_rank": int((q < r[y]).sum() + 1), "n": len(t)}


def belt(H, w, y, s, e):
    """the same, weighted over towns: series of mean maximum temperature by season, for the chart"""
    a, b = (s.month, s.day), (e.month, 28 if (e.month, e.day) == (2, 29) else e.day); ks = [k for k in w if k in H]; tot = sum(w[k] for k in ks)
    return {k: round(sum(w[c] * win(H[c], k, a, b).tmax.mean() for c in ks) / tot, 1) for k in range(1992, y + 1)}


def loo(x, y):
    """leave-one-out predictions of a straight-line fit; x (n, k), y (n,)"""
    x = np.asarray(x, float).reshape(len(y), -1); y = np.asarray(y, float); p = []
    for i in range(len(y)):
        m = np.arange(len(y)) != i; b = np.linalg.lstsq(np.column_stack([np.ones(m.sum()), x[m]]), y[m], rcond=None)[0]; p.append(b[0] + x[i] @ b[1:])
    return np.array(p)


def fit(x, y): x = np.asarray(x, float).reshape(len(y), -1); return np.linalg.lstsq(np.column_stack([np.ones(len(y)), x]), np.asarray(y, float), rcond=None)[0]


def finish(x, y, last, end):
    """This season to `last` (observed and forecast) joined to each past season's weather from there to `end` (month, day)."""
    a = win(x, y, (12, 1), (last.month, last.day)); n = last + pd.Timedelta(days=1)
    if (n.month, n.day) > end and n.month < 9: return {0: win(x, y, (12, 1), end)}
    return {k: pd.concat([a, win(x, k, (n.month, n.day), end)]) for k in range(1992, y)}


def q(v): v = np.asarray(list(v), float); return {"lo": round(float(np.quantile(v, .1)), 1), "mid": round(float(np.quantile(v, .5)), 1), "hi": round(float(np.quantile(v, .9)), 1)}


def terciles(eff, wet):
    """mean outcome when the rest of the season is in the driest and wettest quarter of past years"""
    e, w = pd.Series(eff), pd.Series(wet); return {"dry": round(float(e[w <= w.quantile(.25)].mean()), 1), "wet": round(float(e[w >= w.quantile(.75)].mean()), 1)}
