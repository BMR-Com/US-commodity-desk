"""Natural gas winter trade monitor (Energy > Natural gas > Weather and models).
Reads the operational GEFS archive (pipelines/ng_gefs.py), observed gas-weighted HDD and NG settlements, and writes today's
reading to data/energy/wx/winter.json. Rules were tested on 2000-2026 winters; the tests are kept in the private research lab.
Usage: python models/ng_winter.py"""
import json, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent.parent
WX = ROOT / "data" / "energy" / "wx"
OPEN, CLOSE, COLD, BACK_IN, SHIFT, HOLD = .03, .01, 40, 20, 20, 3      # premium in / out (share of April), HDD against normal, HDD shift, sessions
DAYS = 14


def main():
    obs = pd.Series({pd.Timestamp(k): v[0] for k, v in json.loads((WX / "hdd_hist.json").read_text())["daily"].items()}).sort_index()
    R = {pd.Timestamp(k + ":00"): {pd.Timestamp(d): v for d, v in x.items()} for k, x in json.loads((WX / "gefs_runs.json").read_text()).items()}
    last_run = max(R); y = last_run.year if last_run.month >= 7 else last_run.year - 1
    h = obs[(obs.index >= f"{y-10}-07-01") & (obs.index < f"{y}-07-01")]; g = h.groupby(h.index.strftime("%m-%d")).mean(); k, v = list(g.index), g.values
    nrm = {k[i]: float(np.mean([v[(i + j) % len(v)] for j in range(-7, 8)])) for i in range(len(v))}      # 10-year daily normal, 15-day smoothed
    N = lambda d: nrm[d.strftime("%m-%d")]
    err = {}
    for i, x in R.items():
        if i.hour == 0:
            for d, f in x.items():
                if d in obs.index: err.setdefault((d - i).days, {})[d] = f - obs[d]
    err = {l: pd.Series(e).sort_index() for l, e in err.items()}

    def bias(t, l):                                       # model error at this lead over the last 45 days
        s = err.get(l)
        if s is None: return 0.0
        a = s[(s.index < t) & (s.index >= t - pd.Timedelta(days=45))]; return float(a.mean()) if len(a) >= 10 else 0.0

    def dev(run):                                         # 14-day total against normal, model bias removed
        b = run.normalize(); return sum(f - N(d) - bias(b, (d - b).days) for d, f in R[run].items() if 1 <= (d - b).days <= DAYS)

    def shift(a, b):                                      # change on matching days between two runs
        t = a.normalize(); ds = [d for d in R[a] if d in R[b] and 1 <= (d - t).days <= DAYS + 1]; return sum(R[a][d] - R[b][d] for d in ds), len(ds)

    P = pd.read_csv(ROOT / "data/ohlc/NG.csv", parse_dates=["date"]); P = P[P.series != "cont"].pivot_table(index="date", columns="series", values="close", aggfunc="last").sort_index()
    P = P[(P.index >= f"{y}-10-01") & (P.index.dayofweek < 5)]; mar, apr = f"NGH{y+1}", f"NGJ{y+1}"
    gap = (P[mar] - P[apr]).dropna(); J = P[apr]; noon = pd.Timedelta(hours=12)
    D = pd.Series({t: dev(t + noon) if t + noon in R else (dev(t) if t in R else np.nan) for t in gap.index}).ffill(limit=3)
    C, prev = {}, None
    for t in gap.index:
        r = t + noon if t + noon in R else None
        if r is not None and prev is not None: C[t] = shift(r, prev)[0]
        prev = r or prev
    # premium sale: state since 1 October
    pos, trades, ent = 0, [], None
    for t in gap.index:
        pr, l = gap[t] / J[t], 0 if np.isnan(D[t]) else D[t]
        if t >= pd.Timestamp(y + 1, 2, 13): new = 0
        elif pos: new = 0 if pr < CLOSE or l >= COLD else 1
        else: new = 1 if pr >= OPEN and l <= BACK_IN and t <= pd.Timestamp(y + 1, 1, 31) else 0
        if new and not pos: ent = t
        if pos and not new: trades.append({"in": str(ent.date()), "out": str(t.date()), "sold": round(gap[ent], 3), "bought": round(gap[t], 3), "pct": round(float((gap[ent] - gap[t]) / J[ent] * 100), 1), "why": "forecast turned cold" if l >= COLD and pr >= CLOSE else "premium gone" if pr < CLOSE else "season end"})
        pos = new
    # follow-through after a large shift
    fol = None
    for i, t in enumerate(gap.index):
        c = C.get(t)
        if c is not None and abs(c) >= SHIFT and (t.month in (11, 12, 1, 2) or (t.month == 3 and t.day <= 15)): fol = {"side": "long" if c > 0 else "short", "since": str(t.date()), "shift": round(c, 1), "left": HOLD - (len(gap.index) - 1 - i)}
    if fol and fol["left"] <= 0: fol = None
    t = gap.index[-1]; d, c = float(D[t]), C.get(t); base = sum(N(t + pd.Timedelta(days=i)) for i in range(1, DAYS + 1)); pr = float(gap[t] / J[t] * 100)
    live = dev(last_run); front = next(x for x in P.columns if pd.Timestamp(int(x[3:]), "FGHJKMNQUVXZ".index(x[2]) + 1, 1) - pd.offsets.BDay(3) >= t + pd.offsets.BDay(5))
    w = lambda x: f"{abs(x):.0f} degree days {'colder' if x > 0 else 'warmer'} than normal"
    read = [f"The next 14 days look {w(d)} ({d / base * 100:+.0f}%)" + (f", and the forecast moved {abs(c):.0f} {'colder' if c > 0 else 'warmer'} between the last two settlements." if c is not None else ".")]
    if pos: read.append(f"The March premium over April is being sold: in at {gap[ent] * 100:.1f}¢ on {ent:%-d %B}, now {gap[t] * 100:.1f}¢.")
    elif trades and pr < CLOSE * 100 * 1.6: read.append(f"March is only {gap[t] * 100:.1f}¢ over April, so there is no winter premium left to sell; this winter's sale closed on {pd.Timestamp(trades[-1]['out']):%-d %B} at {trades[-1]['bought'] * 100:.1f}¢ after opening at {trades[-1]['sold'] * 100:.1f}¢.")
    elif d >= COLD: read.append(f"March is {gap[t] * 100:.1f}¢ over April, but the cold forecast says stand aside.")
    else: read.append(f"March is {gap[t] * 100:.1f}¢ over April ({pr:.1f}% of the April price), not rich enough to sell.")
    read.append(f"Forecast shift of {fol['since']}: {fol['side']} the front month, {fol['left']} session{'s' if fol['left'] != 1 else ''} left." if fol else "No forecast shift large enough to follow.")
    OUT = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "settle": str(t.date()), "run": last_run.strftime("%Y-%m-%d %HZ"), "read": read,
           "forecast": {"dev": round(d, 1), "pct": round(d / base * 100, 1), "chg": None if c is None else round(c, 1), "latest": round(float(live), 1), "hist": [[str(a.date()), None if np.isnan(b) else round(float(b), 1)] for a, b in D.items()]},
           "price": {"front": front, "last": round(float(P[front].dropna().iloc[-1]), 3), "march": mar, "april": apr, "gap": round(float(gap[t]), 3), "gap_pct": round(pr, 1), "hist": [[str(a.date()), round(float(b), 3)] for a, b in gap.items()]},
           "premium": {"state": "short March, long April" if pos else "flat", "since": str(ent.date()) if pos else None, "trades": trades}, "follow": fol,
           "vars": ["GEFS ensemble-mean 2 m temperature, 00Z and 12Z runs (NOAA)", "gas-weighted heating degree days, 21 metros, against the 10-year normal", "NYMEX March and April settlements", "front-month settlement"]}
    (WX / "winter.json").write_text(json.dumps(OUT, separators=(",", ":"))); print(json.dumps({k: OUT[k] for k in ("settle", "run", "read", "premium", "follow")}, indent=1)); print(OUT["forecast"]["dev"], OUT["forecast"]["chg"], OUT["price"]["gap"], front)


if __name__ == "__main__":
    main()
