"""Index flows tab: January index rebalance estimate, estimate against actual, and index positions by market.

Season decides what the tab opens on:
  1 November to the third week of January   estimate of the lots BCOM and S&P GSCI trackers trade in the January rebalance
  first CFTC report after the trade days    estimate against the actual change in index positions (farm markets)
  1 February to 31 October                  index positions and total index money
Every view also has the two indices one by one: weights, and the lots each index's money needs, against what index traders hold.
Inputs: data/index_flows/{index_defs.json, positions.csv, closes.csv, volume.csv, oi.csv}. Output: data/index_flows/index_flows.json.
--asof YYYY-MM-DD rebuilds the tab as it stood on a date (testing); --out writes elsewhere; --partial marks a build whose data run failed.
"""
import argparse, json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

D = Path(__file__).resolve().parent.parent / "data" / "index_flows"
DEF = json.loads((D / "index_defs.json").read_text())
MK, CODES = DEF["markets"], "FGHJKMNQUVXZ"
AG = [k for k, m in MK.items() if "cftc" in m]
BC, GS = [k for k in MK if "bcom" in MK[k]], [k for k in MK if "gsci" in MK[k]]
SHARE = 0.68                       # BCOM part of all index money, the rest S&P GSCI; a new split needs a new TRADED fit and a rebuilt money.csv
COVER = 0.914                      # part of farm index money the weekly CFTC report shows
TRADED, LOW, HIGH = 0.55, 0.43, 0.72        # part of index money that trades in January: likely, and the range of eight in ten Januaries since 2010 (fitted at this split)
DAYS = 5


# ---------------------------------------------------------------- calendar
def holidays(y):
    first = lambda m, wd, n: date(y, m, 1) + timedelta(days=(wd - date(y, m, 1).weekday()) % 7 + 7 * (n - 1))
    a = y % 19; b, c = divmod(y, 100); d, e = divmod(b, 4); g = (8 * b + 13) // 25; h = (19 * a + b - d - g + 15) % 30; i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7; m = (a + 11 * h + 22 * l) // 451; mo, dy = divmod(h + l - 7 * m + 114, 31); easter = date(y, mo, dy + 1)
    ny = date(y, 1, 1); fx = [date(y, 7, 4), date(y, 12, 25)]
    out = {ny + timedelta(days=1) if ny.weekday() == 6 else ny, first(1, 0, 3), first(2, 0, 3), easter - timedelta(days=2), first(9, 0, 1), first(11, 3, 4)}
    out.add(max(date(y, 5, 31 - k) for k in range(7) if date(y, 5, 31 - k).weekday() == 0))
    return out | {x + timedelta(days=1) if x.weekday() == 6 else x - timedelta(days=1) if x.weekday() == 5 else x for x in fx}


def bdays(y, m):
    H, d, out = holidays(y), date(y, m, 1), []
    while d.month == m:
        if d.weekday() < 5 and d not in H:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def trading_days(a, b):
    """Trading days after date a up to date b."""
    y0, y1 = int(a[:4]), int(b[:4]); return sum(a < d <= b for y in range(y0, y1 + 1) for m in range(1, 13) for d in bdays(y, m))


def contract(letter, y, m):
    return f"{letter}{y if CODES.index(letter) + 1 >= m else y + 1}"


def held(sym, ix, t):
    """[(contract, share)] the index holds in a market after the close of day t; it rolls over business days 5 to 9."""
    y, m = int(t[:4]), int(t[5:7]); L = MK[sym][ix]; r = min(max(sum(d <= t for d in bdays(y, m)) - 4, 0), DAYS) / DAYS
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    a, b = contract(L[m - 1], y, m), contract(L[nm - 1], ny, nm)
    return [(a, 1.0)] if a == b else [(c, w) for c, w in ((a, 1 - r), (b, r)) if w > 0]


# ---------------------------------------------------------------- data
class Data:
    def __init__(self, asof=None):
        rd = lambda f: pd.read_csv(D / f, dtype={"date": str})
        self.pos, self.cl, self.vol, self.fut = rd("positions.csv"), rd("closes.csv"), rd("volume.csv"), rd("oi.csv")
        if asof:
            t = date.fromisoformat(asof)
            self.pos, self.fut = (f[[published(d) <= asof for d in f.date]] for f in (self.pos, self.fut))
            self.cl, self.vol = self.cl[self.cl.date <= asof], self.vol[self.vol.date <= asof]
        self.pos["net"] = self.pos.long - self.pos.short
        self.net = self.pos.pivot_table(index="date", columns="sym", values="net")[AG].dropna()
        self.oi = self.pos.pivot_table(index="date", columns="sym", values="oi")[AG]
        self.px = {k: (g.date.values, g.close.values) for k, g in self.cl.sort_values("date").groupby(["sym", "contract"])}
        self.last = self.cl[self.cl.sym.isin(AG)].groupby("sym").date.max().min()
        self.futures_oi = self.fut.sort_values("date").groupby("sym").oi.last().to_dict()      # latest open interest in futures
        self.stale = set()

    def close(self, sym, c, t, back=7):
        """Close on t, or the last one before it. If a contract has no recent close, its last one moved by a related market."""
        g = self.px.get((sym, "3M" if "lme" in MK[sym] else c))
        if g is None:
            return None
        i = np.searchsorted(g[0], t, side="right") - 1
        if i < 0:
            return None
        if (date.fromisoformat(t) - date.fromisoformat(g[0][i])).days <= back:
            return float(g[1][i])
        p = MK[sym].get("proxy")
        if p:
            c2 = held(p, "bcom", t)[-1][0]; a, b = self.close(p, c2, t), self.close(p, c2, g[0][i])
            if a and b:
                self.stale.add(sym); return float(g[1][i]) * a / b
        self.stale.add(sym)
        return float(g[1][i])

    def usd(self, sym, c, t):
        """US dollars per native unit."""
        x = self.close(sym, c, t); return None if x is None else x * MK[sym]["unit"]

    def value(self, sym, ix, t):
        """Price in dollars per native unit of what an index holds in a market after the close of t."""
        x = [(self.usd(sym, c, t), w) for c, w in held(sym, ix, t)]
        x = [(p, w) for p, w in x if p]
        return sum(p * w for p, w in x) / sum(w for _, w in x) if x else None


def published(d):
    """Release day of a CFTC report by position date: Tuesday -> Friday until Dec 2026; Monday -> Wednesday and Wednesday -> Friday since."""
    t = date.fromisoformat(d); return (t + timedelta(days=3 if t.weekday() == 1 else 2)).isoformat()


def lot(sym):
    return MK[sym]["size"]


# ---------------------------------------------------------------- the two indices
def multiplier(X, y):
    """BCOM quantities per index unit for index year y: Bloomberg's own where stored, else target / January price on business day 4."""
    q = DEF["bcom_multiplier"].get(str(y))
    if q:
        return q
    t = bdays(y, 1)[3]; w = DEF["bcom_target"][str(y)]
    if X.last < t:
        return None
    return {k: w[k] / X.usd(k, contract(MK[k]["bcom"][0], y, 1), t) for k in w}


def weights(X, ix, t):
    """Weight of each market in an index at the close of t (before the January change until business day 9)."""
    y = int(t[:4]); y0 = y - 1 if t[5:7] == "01" and t < bdays(y, 1)[8] else y
    q = multiplier(X, y0) if ix == "bcom" else DEF["gsci_quantity"][str(y0)]
    v = {k: q[k] * X.value(k, ix, t) for k in q}; s = sum(v.values())
    return {k: x / s for k, x in v.items()}


def money(X, t):
    """Index money at the close of t from the latest CFTC farm positions."""
    d = X.net.index[X.net.index <= t][-1]; b, g = weights(X, "bcom", t), weights(X, "gsci", t)
    usd = {k: X.net.at[d, k] * X.value(k, "bcom" if k in b else "gsci", t) * lot(k) for k in AG}
    fb, fg = sum(b.get(k, 0) for k in AG), sum(g.get(k, 0) for k in AG)
    total = sum(usd.values()) / COVER / (SHARE * fb + (1 - SHARE) * fg)
    return dict(total=total, bcom=SHARE * total, gsci=(1 - SHARE) * total, usd=usd, report=d, b=b, g=g, ags=SHARE * fb + (1 - SHARE) * fg)


# ---------------------------------------------------------------- January rebalance
def rebalance(X, y, t):
    """Lots both indices' trackers trade in January y, priced at t. None until the new BCOM weights are loaded."""
    tg = DEF["bcom_target"].get(str(y))
    if not tg:
        return None
    t = min(t, bdays(y, 1)[3]); A = money(X, t); q0 = multiplier(X, y - 1); g0 = DEF["gsci_quantity"][str(y - 1)]; g1 = DEF["gsci_quantity"].get(str(y), g0)
    jan = lambda k, ix, i: contract(MK[k][ix][i], y, i + 1)
    p1 = {k: X.usd(k, jan(k, "bcom", 0), t) for k in BC}; p2 = {k: X.usd(k, jan(k, "bcom", 1), t) for k in BC}
    s0 = sum(q0.get(k, 0) * p1[k] for k in BC); w0 = {k: q0.get(k, 0) * p1[k] / s0 for k in BC}          # 0: not in the index that year
    s1 = sum(tg.get(k, 0) / p1[k] * p2[k] for k in BC); w1 = {k: tg.get(k, 0) / p1[k] * p2[k] / s1 for k in BC}
    r1 = {k: X.usd(k, jan(k, "gsci", 0), t) for k in GS}; r2 = {k: X.usd(k, jan(k, "gsci", 1), t) for k in GS}
    a, b = sum(g0.get(k, 0) * r1[k] for k in GS), sum(g1.get(k, 0) * r2[k] for k in GS)
    out = {}
    for k in MK:
        b_lots = g_lots = usd = 0.0
        if k in BC:
            b_lots = A["bcom"] * (w1[k] / (p2[k] * lot(k)) - w0[k] / (p1[k] * lot(k))); usd += A["bcom"] * (w1[k] - w0[k])
        if k in GS:
            x0, x1 = g0.get(k, 0) * r1[k] / a, g1.get(k, 0) * r2[k] / b
            g_lots = A["gsci"] * (x1 / (r2[k] * lot(k)) - x0 / (r1[k] * lot(k))); usd += A["gsci"] * (x1 - x0)
        out[k] = dict(full=b_lots + g_lots, lots=(b_lots + g_lots) * TRADED, bcom=b_lots * TRADED if k in BC else None, gsci=g_lots * TRADED if k in GS else None, price=(p2[k] if k in BC else r2[k]) * lot(k), weight_usd=usd * TRADED)
    return dict(asof=t, markets=out, money=A)


def average_volume(X, sym):
    v = X.vol[X.vol.sym == sym].sort_values("date").set_index("date").volume
    if len(v) < 20:
        return MK[sym].get("adv"), None
    v = v[v > 0.25 * v.rolling(20, min_periods=5).median()].tail(60)
    return float(v.mean()), v.index[-1]


r0 = lambda v, n=0: None if v is None or v != v else (int(round(v, n)) if n <= 0 else round(v, n))
share = lambda v, of: round(100 * v / of, 1) if of else None


def estimate(X, y, t):
    E = rebalance(X, y, t)
    if not E:
        return None
    J = bdays(y, 1); rows = []; usd = {k: m["lots"] * m["price"] for k, m in E["markets"].items()}          # dollars of length: lots x price of the contract held after the roll
    for k, m in E["markets"].items():
        adv, _ = average_volume(X, k); day = m["lots"] / DAYS
        rows.append(dict(sym=k, name=MK[k]["name"], group=MK[k]["group"], lots=r0(m["lots"], -1), per_day=r0(day, -1), adv=r0(adv, -2), pct_day=round(100 * day / adv, 1) if adv else None,
                         low=r0(m["full"] * LOW, -1), high=r0(m["full"] * HIGH, -1), usd_m=r0(usd[k] / 1e6), pct_oi=share(m["lots"], X.futures_oi.get(k)), bcom=r0(m["bcom"], -1), gsci=r0(m["gsci"], -1), proxy_price=k in X.stale))
    A = E["money"]
    return dict(year=y, asof=E["asof"], report=A["report"], trade_days=J[4:4 + DAYS], fix_day=J[3], fixed=E["asof"] >= J[3], total=r0(A["total"] / 1e9, 1), bcom=r0(A["bcom"] / 1e9, 1), gsci=r0(A["gsci"] / 1e9, 1),
                added=r0(sum(v for v in usd.values() if v > 0) / 1e6), cut=r0(-sum(v for v in usd.values() if v < 0) / 1e6), gsci_new=str(y) in DEF["gsci_quantity"], rows=rows)


def path(X, y, t):
    """The estimate day by day from 1 November."""
    end = min(t, bdays(y, 1)[3]); days = sorted(d for d in X.cl[X.cl.sym == "CT"].date.unique() if f"{y - 1}-11-01" <= d <= end); out = []
    for d in days:
        try:
            E = rebalance(X, y, d)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        out.append((d, {k: r0(m["lots"], -1) for k, m in E["markets"].items()}, r0(E["money"]["total"] / 1e9, 1)))
    return dict(dates=[a for a, _, _ in out], total=[c for *_, c in out], lots={k: [b[k] for _, b, _ in out] for k in MK}) if out else None


def actual(X, y):
    """Estimate fixed at the close of business day 4 against the change in index positions, farm markets, report by report."""
    J = bdays(y, 1); R = list(X.net.index); base = [d for d in R if d < J[4]][-1]; end = (date.fromisoformat(base) + timedelta(days=21)).isoformat(); later = [d for d in R if J[4] <= d <= end]
    if not later or X.last < J[3]:
        return None
    E = rebalance(X, y, J[3]); rows = []
    for k in AG:
        est = E["markets"][k]["lots"]; got = [int(X.net.at[d, k] - X.net.at[base, k]) for d in later]; px = E["markets"][k]["price"]; adv, _ = average_volume(X, k)
        rows.append(dict(sym=k, name=MK[k]["name"], group=MK[k]["group"], estimate=r0(est, -1), actual=got[-1], path=got, usd_est=r0(est * px / 1e6), usd_act=r0(got[-1] * px / 1e6), pct_oi=share(got[-1], X.futures_oi.get(k)), per_day=r0(got[-1] / DAYS), pct_day=share(got[-1] / DAYS, adv)))
    big = [r for r in rows if abs(r["estimate"]) >= 1000]
    return dict(year=y, base=base, reports=later, due=[sum(j <= d for j in J[4:4 + DAYS]) * 20 for d in later], trade_days=J[4:4 + DAYS], right=sum(r["estimate"] * r["actual"] > 0 for r in big), of=len(big), rows=rows)


# ---------------------------------------------------------------- positions and weights
def positions(X, t):
    A = money(X, t); R = list(X.net.index); d = A["report"]; i = R.index(d)
    back = lambda n: next((x for x in reversed(R[:i]) if (date.fromisoformat(d) - date.fromisoformat(x)).days >= n), None)
    w1, w4 = back(6), back(27); n1 = trading_days(w1, d) if w1 else None; rows = []
    for k in AG:
        n = X.net.at[d, k]; c1 = n - X.net.at[w1, k] if w1 else None; px = A["usd"][k] / n; adv, _ = average_volume(X, k)
        rows.append(dict(sym=k, name=MK[k]["name"], group=MK[k]["group"], net=int(n), chg1=int(c1) if w1 else None, usd1=r0(c1 * px / 1e6) if w1 else None, oi1=share(c1, X.futures_oi.get(k)) if w1 else None,
                         per_day1=r0(c1 / n1) if w1 else None, pct_day1=share(c1 / n1, adv) if w1 else None, chg4=int(n - X.net.at[w4, k]) if w4 else None, pct_oi=r0(100 * n / X.oi.at[d, k], 1), usd_bn=r0(A["usd"][k] / 1e9, 2)))
    return dict(asof=t, report=d, week_ago=w1, days1=n1, month_ago=w4, total=r0(A["total"] / 1e9, 1), bcom=r0(A["bcom"] / 1e9, 1), gsci=r0(A["gsci"] / 1e9, 1), ags_usd=r0(sum(A["usd"].values()) / 1e9, 1), rows=rows)


def indices(X, t):
    """The two indices one by one: the last two years' weights, the weight now, and the lots each index's money needs: money x weight / value of a lot.
    Until the January change is done, also the lots at the new BCOM weights and S&P GSCI quantities. Farm markets carry what index traders hold."""
    A = money(X, t); y = int(t[:4]); y1 = max(int(k) for k in DEF["bcom_target"] if int(k) <= y + (int(t[5:7]) >= 11)); y0 = y1 - 1; ahead = t < bdays(y1, 1)[3 + DAYS]
    old = lambda table, yr, k: DEF[table].get(str(yr), {}).get(k); q0, q1 = (DEF["gsci_quantity"].get(str(v)) for v in (y0, y1)); g1 = {}
    if q1:
        v = {k: q1[k] * X.value(k, "gsci", t) for k in q1}; s = sum(v.values()); g1 = {k: x / s for k, x in v.items()}
    rows = []
    for k in MK:
        n = lambda ix, w: A[ix] * w / (X.value(k, ix, t) * lot(k)) if w else None; b, g = A["b"].get(k), A["g"].get(k)
        rows.append(dict(sym=k, name=MK[k]["name"], group=MK[k]["group"], b0=r0(old("bcom_target", y0, k), 2), b1=r0(old("bcom_target", y1, k), 2), b=r0(100 * b, 2) if b else None, g0=r0(old("gsci_reference", y0, k), 2), g1=r0(old("gsci_reference", y1, k), 2),
                         g=r0(100 * g, 2) if g else None, qty=r0(100 * (q1[k] / q0[k] - 1), 1) if q0 and q1 and k in q0 and k in q1 else None, b_lots=r0(n("bcom", b), -1), g_lots=r0(n("gsci", g), -1),
                         b_new=r0(n("bcom", (old("bcom_target", y1, k) or 0) / 100), -1) if ahead else None, g_new=r0(n("gsci", g1.get(k)), -1) if ahead else None, b_usd=r0(A["bcom"] * (b or 0) / 1e9, 2), g_usd=r0(A["gsci"] * (g or 0) / 1e9, 2),
                         held=int(X.net.at[A["report"], k]) if k in AG else None, held_usd=r0(A["usd"][k] / 1e9, 2) if k in AG else None))
    return dict(asof=t, report=A["report"], years=[y0, y1], ahead=ahead, bcom=r0(A["bcom"] / 1e9, 1), gsci=r0(A["gsci"] / 1e9, 1), rows=rows)


def history(X, P, write):
    """Total index money at each CFTC report since 2020 (stored; new reports are added) and net positions by market, one reading a week."""
    p = D / "money.csv"; h = pd.read_csv(p, dtype={"date": str}) if p.exists() else pd.DataFrame({"date": pd.Series(dtype=str), "total": pd.Series(dtype=float)})
    since = h.date.max() if len(h) else X.net.index[-2]
    new = [dict(date=d, total=r0(money(X, d)["total"] / 1e9, 1)) for d in X.net.index if since < d <= X.last]
    h = pd.concat([h, pd.DataFrame(new)], ignore_index=True).drop_duplicates("date", keep="last").sort_values("date") if new else h
    if write and new:
        h.to_csv(p, index=False)
    week = lambda ds: ~pd.Series(pd.to_datetime(pd.Series(list(ds))).dt.strftime("%G-%V")).duplicated(keep="last").values
    h = h[h.date <= P["report"]]; h = h[week(h.date)]; n = X.net[X.net.index >= "2020-01-01"]; n = n[week(n.index)]
    return dict(money=dict(dates=h.date.tolist(), total=h.total.tolist()), positions=dict(dates=n.index.tolist(), net={k: n[k].astype(int).tolist() for k in AG}))


# ---------------------------------------------------------------- season
def build(asof=None, write=True):
    now = datetime.now(ZoneInfo("America/New_York")); today = asof or now.date().isoformat(); X = Data(asof); t = min(today, X.last); y, m = int(today[:4]), int(today[5:7])
    nxt = y + 1 if m >= 11 else y; out = dict(generated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), today=today, prices=t, oi_date=X.fut.date.max())
    out["positions"] = positions(X, t); out["index"] = indices(X, t); out["history"] = history(X, out["positions"], write)
    if m >= 11 or m == 1:
        out["estimate"] = estimate(X, nxt, t)
        if out["estimate"]:
            P = out["path"] = path(X, nxt, t); w = out["estimate"]["asof"]; w = (date.fromisoformat(w) - timedelta(days=7)).isoformat()
            i = max((i for i, d in enumerate(P["dates"]) if d <= w), default=None) if P else None                 # the estimate a week earlier
            out["estimate"]["week_ago"] = P["dates"][i] if i is not None else None
            for r in out["estimate"]["rows"]:
                r["lots_week_ago"] = P["lots"][r["sym"]][i] if i is not None else None
    if m <= 10 and str(y) in DEF["bcom_target"] and str(y - 1) in DEF["bcom_target"]:
        out["actual"] = actual(X, y)
    done = out.get("actual") and out["actual"]["reports"][-1] >= out["actual"]["trade_days"][-1]
    out["view"] = "positions" if 2 <= m <= 10 or not out.get("estimate") else "actual" if done else "estimate"
    out["missing_weights"] = nxt if m >= 11 and not out.get("estimate") else None
    out["proxy"] = sorted(MK[k]["name"] for k in X.stale)
    out["sources"] = DEF["sources"]
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--asof"); a.add_argument("--out"); a.add_argument("--partial", action="store_true"); a = a.parse_args()
    J = build(a.asof, write=not a.asof and not a.out); J.update(partial=True) if a.partial else None; p = Path(a.out) if a.out else D / "index_flows.json"
    p.write_text(json.dumps(J, ensure_ascii=False, separators=(",", ":"), default=lambda v: v.item() if hasattr(v, "item") else str(v)))
    print("view", J["view"], "| prices to", J["prices"], "| CFTC", J["positions"]["report"], "| total $bn", J["positions"]["total"], "| proxies", J["proxy"])
    if J["missing_weights"]:
        print(f"::warning::{J['missing_weights']} index weights are not in data/index_flows/index_defs.json yet")
