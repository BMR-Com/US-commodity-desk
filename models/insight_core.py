#!/usr/bin/env python3
"""Shared part of the desk's insight engine (softs desk and US commodity desk; keep the two copies identical).

Every factor says which way it points for price (d, -1 to +1), how much it counts (w), a short clause for the headline (s),
the sentence behind it (t) and the tab that holds the detail. models/insight.py holds each desk's own market factors; this file
adds funds, trend, season and the January index rebalance, picks the headline and what would change the view, and writes
data/insight/insight.json. Standard library only."""
import json
import re
from datetime import datetime, timezone, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MO = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
clip = lambda x, a=-1.0, b=1.0: max(a, min(b, x))


def J(p):
    try: return json.loads((ROOT / p).read_text())
    except Exception: return None


def ordn(n):
    n = int(round(n)); return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def day(d):
    try: x = date.fromisoformat(str(d)[:10]); return f"{x.day} {MO[x.month - 1]}"
    except Exception: return str(d)


def side(x, up, dn): return up if x >= 0 else dn
cap = lambda s: s[0].upper() + s[1:] if s else s
mon = lambda ym: MO[int(str(ym)[5:7]) - 1]
sg = lambda v, n=0: f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v):,.{n}f}"          # signed, with a real minus sign
P_ = lambda v, n=0: sg(v, n) + "%"


def f(k, name, d, w, s, t, tab, fam=None):
    return {"k": k, "name": name, "d": round(clip(d), 2), "w": w, "s": s, "t": t, "tab": tab, "fam": fam or k}


def safe(F, fn):
    """one broken input drops one factor, never the page"""
    try:
        x = fn()
        if x: F.append(x)
    except Exception as e:
        print("  factor skipped:", getattr(fn, "__name__", "?"), type(e).__name__, e)


def fund_score(F):
    F = [x for x in F if not x.get("risk")]; w = sum(x["w"] for x in F); return round(sum(x["d"] * x["w"] for x in F) / w, 2) if w else None
def fund_text(F, n=4): return " ".join(x["t"] for x in sorted(F, key=lambda x: -abs(x["d"]) * x["w"])[:n]) or None


# ---------------------------------------------------------------- funds, trend, season (from the overview file)
def market_factors(m, tabs):
    F, c, p, parts = [], m.get("cot") or {}, m.get("price") or {}, m.get("parts") or {}
    dp = p.get("dp", 2); n = lambda v: f"{v:,.{dp}f}"

    def funds():
        """Positioning is a risk, not a direction: in the desk's own tests fading crowded funds has not paid (backtest lab), so it is shown and not scored."""
        if c.get("net") is None or c.get("pct3") is None: return None
        x, net = c["pct3"], c["net"]; tr = c.get("triggers") or {}; ls = side(net, "long", "short"); up, dn = tr.get("up"), tr.get("dn")
        if x >= 85 and net > 0: s, st = "funds are already heavily long" + (f", so a break below {n(dn['lvl'])} could bring fast selling" if dn else ", so bad news would hit harder than good news helps"), "crowded long"
        elif x <= 15 and net < 0: s, st = "funds are heavily short" + (f", so a break above {n(up['lvl'])} could bring fast buying" if up else ", so good news would hit harder than bad"), "crowded short"
        elif x <= 15: s, st = "funds hold almost no length" + (f" and their buying starts above {n(up['lvl'])}" if up else ", so they have room to buy"), "little length"
        elif x >= 85: s, st = "funds have covered most of their shorts, so that buying is done", "shorts covered"
        else: s, st = f"funds are net {ls} {abs(net):,.0f} lots, {'near the middle of' if 35 <= x <= 65 else 'in the lower part of' if x < 35 else 'in the upper part of'} their three-year range", "middle of the range"
        lv = " and ".join(v for v in (f"buying starts above {n(up['lvl'])}" if up else "", f"selling starts below {n(dn['lvl'])}" if dn else "") if v)
        F.append(dict(f("funds", "Funds", 0, 0, s, f"Managed money is net {ls} {abs(net):,.0f} lots, the {ordn(x)} percentile of three years." + (f" On the desk's trend model {lv}." if lv else ""), tabs["funds"]), risk=st, pct=round(x, 1)))
        return None

    def trend():
        t = m.get("technical") or {}; d = parts.get("technical")
        if d is None or not t.get("text"): return None
        a = re.search(r"(\w+) trend; daily rating ([\w ]+), weekly ([\w ]+)\. RSI (\d+)", t["text"])
        tx = f"The trend is {a[1].lower()}: the daily rating is {a[2]} and the weekly {a[3]}, with RSI at {a[4]}." if a else t["text"]
        h = re.search(r"set aside: confirmed support test at the 200-day average \(([\d.,]+)\)", t["text"])
        if h: tx += f" The sell rating is set aside while the 200-day average at {h[1]} holds."
        return f("trend", "Trend", d, .8, "the trend is up" if d > .3 else "the trend is down" if d < -.3 else "the chart has no clear trend", tx, tabs["trend"])

    def season():
        q = m.get("seasonal") or {}; d = parts.get("seasonal")
        if d is None or not q.get("text"): return None
        r = re.findall(r"([+\-−][\d.]+)% in (\w{3}) \(up (\d+)%", q["text"]); full = lambda a: next((x for x in MO if x.startswith(a)), a)
        tx = "The front month has averaged " + " and ".join(f"{P_(float(v.replace('−', '-')), 1)} in {full(k)} (up in {u}% of years)" for v, k, u in r[:2]) + "." if r else q["text"]
        return f("season", "Season", d, .2, "the season helps" if d > .2 else "the season is against it" if d < -.2 else "the season is neutral", tx, tabs["season"])

    def index():
        """the January rebalance of BCOM and S&P GSCI, only until its last trading day"""
        R = J("data/index_flows/index_flows.json") or {}; E = R.get("estimate") or {}; r = next((r for r in E.get("rows", []) if r["sym"] == m["sym"]), None)
        D_ = (R.get("estimate") or {}).get("trade_days"); last = D_[-1] if isinstance(D_, list) and D_ else None
        if R.get("view") != "estimate" or not r or r.get("pct_oi") is None or abs(r["pct_oi"]) < .5 or (last and last < date.today().isoformat()): return None
        g = r["lots"]; when = f"from {day(D_[0])} to {day(last)}" if last else "in January"
        return f("index", "Index rebalance", r["pct_oi"] / 6, .5, f"index funds have to {side(g, 'buy', 'sell')} {abs(g):,} lots in January", f"Index funds have to {side(g, 'buy', 'sell')} about {abs(g):,} lots {when}, {abs(r['pct_oi']):.1f}% of open interest.", tabs["funds"])
    for g in (funds, trend, season, index): safe(F, g)
    return F


def split(F):
    G = sorted((x for x in F if abs(x["d"]) >= .15), key=lambda x: -abs(x["d"]) * x["w"])
    return [x for x in G if x["d"] > 0], [x for x in G if x["d"] < 0]


def headline(F):
    """two clauses for the side the evidence leans to, then the best argument against it"""
    up, dn = split(F); net = sum(x["d"] * x["w"] for x in F); A, B = (up, dn) if net >= 0 else (dn, up); use, fam = [], set()
    for x in A:
        if x["fam"] in fam or x["k"] in ("trend", "season", "index"): continue
        use.append(x); fam.add(x["fam"])
        if len(use) == 2: break
    if not use: return None
    b = next((x for x in B if x["k"] not in ("season", "index") and abs(x["d"]) * x["w"] >= .25), None)
    return cap(use[0]["s"]) + (", and " + use[1]["s"] if len(use) > 1 else "") + "." + (" Against that, " + b["s"] + "." if b else "")


RECUR = re.compile(r"weekly export sales|on-call|Commitments|\bCOT\b|Index rebalance|BCOM|rig count|first notice|last trading day|NDPSR", re.I)
SHORT = {"SB": "sugar", "KC": "coffee", "ZC": "corn", "ZS": "soybeans", "ZM": "soybean meal", "ZL": "soybean oil", "ZW": "Chicago wheat", "KE": "Kansas wheat", "ZR": "rice", "HE": "hogs", "LE": "live cattle", "GF": "feeder cattle", "DC": "Class III milk", "GDK": "Class IV milk",
         "FCPO": "palm oil", "NG": "natural gas", "CL": "crude oil", "HO": "ULSD", "RB": "gasoline", "GC": "gold", "SI": "silver", "HG": "copper", "ALI": "aluminum", "PL": "platinum", "PA": "palladium"}


def flips(m, sym):
    """what would change the view: the fund trigger levels, then the next two dated events that matter"""
    W, p = [], m.get("price") or {}; dp = p.get("dp", 2); T = (m.get("cot") or {}).get("triggers") or {}
    for k, w in (("up", "buy"), ("dn", "sell")):
        if k in T: W.append({"k": k, "t": f"Trend funds {w} {'above' if k == 'up' else 'below'} {T[k]['lvl']:,.{dp}f}", "sub": f"{abs(T[k]['pct']):.1f}% away"})
    E, today, seen, days = sorted((J("data/calendar/calendar.json") or {}).get("events") or [], key=lambda e: e["date"]), date.today().isoformat(), set(), {}
    for imp in (3, 2):                                                                       # the biggest events first; lesser ones only when there are fewer than two dates
        for e in E:
            n = re.sub(r"\s*\(.*$", "", e["event"])
            if sym not in e.get("markets", []) or e["date"] < today or e.get("importance", 0) != imp or RECUR.search(e["event"]) or n in seen: continue
            seen.add(n); days.setdefault(e["date"], []).append((n, e))
        if len(days) >= 2: break
    for d in sorted(days)[:2]:
        N = [n for n, _ in days[d]][:3]; t = N[0] if len(N) == 1 else ", ".join(N[:-1]) + " and " + N[-1]
        W.append({"k": "date", "t": t, "sub": ("about " if all(e.get("estimated") for _, e in days[d]) else "") + day(d), "date": d, "full": "; ".join(e["event"] for _, e in days[d])})
    return W


def path(sym, p, n=130):
    """last n daily closes of the contract on the front page, for the small price chart"""
    m = re.match(r"(\w{3}) (\d\d)$", p.get("contract") or ""); L = dict(zip([x[:3] for x in MO], "FGHJKMNQUVXZ")); fp = ROOT / "data/ohlc" / f"{sym}.csv"
    if not m or not fp.exists(): return None
    key = f"{L.get(m[1])}20{m[2]},"; R = []
    with open(fp) as fh:
        for ln in fh:
            i = ln.find(key)
            if 0 < i < 6:
                c = ln.rstrip().split(",")
                if len(c) > 5 and c[5]: R.append((c[1], float(c[5])))
    R = sorted(dict(R).items())[-n - 1:]
    if len(R) > 1 and p.get("last") is not None and abs(R[-1][1] - p["last"]) > 1e-6 and abs(R[-2][1] - p["last"]) < 1e-6: R = R[:-1]      # today's bar is still trading
    R = R[-n:]; dp = p.get("dp", 2)
    return {"d": [a for a, _ in R], "c": [round(b, dp) if dp else int(round(b)) for _, b in R]} if len(R) > 20 else None


def lead(M):
    """one or two sentences across the markets for the top of the front page"""
    X = sorted(((s, x) for s, x in M.items() if x.get("net") is not None), key=lambda t: -abs(t[1]["net"]))
    if len(X) < 2: return None
    nm = lambda s: SHORT.get(s, M[s]["name"].lower()); join = lambda a: a[0] if len(a) == 1 else ", ".join(a[:-1]) + " and " + a[-1]
    s0, x0 = X[0]; t = f"The case is strongest in {nm(s0)}, where the evidence points {side(x0['net'], 'up', 'down')}."
    if len(X) > 8:
        U, W_ = [nm(s) for s, x in X if x["net"] >= .3][:3], [nm(s) for s, x in X if x["net"] <= -.3][:3]
        if U and W_: t = f"The evidence points up most clearly in {join(U)}, and down in {join(W_)}."
    R = {s: next((q for q in x["factors"] if q.get("risk")), None) for s, x in X}
    crowd = [nm(s) for s, x in X if R[s] and R[s]["risk"] == "crowded long"]; short = [nm(s) for s, x in X if R[s] and R[s]["risk"] == "crowded short"]; room = [nm(s) for s, x in X if R[s] and R[s]["risk"] == "little length" and x["net"] > .1]
    if crowd: t += f" Funds are already heavily long {join(crowd[:4])}, so those markets could fall fast if the trend breaks."
    if short: t += f" They are heavily short {join(short[:4])}."
    if room: t += f" They hold almost no {join(room[:3])}, so buying there has room to grow."
    big = [f"{nm(s)} ({'+' if (x.get('chg_1w') or 0) > 0 else '−'}{abs(x.get('chg_1w') or 0):.1f}%)" for s, x in X if (x.get("week_x") or 0) >= 1.5]
    if big: t += f" The week's {'moves' if len(big) > 1 else 'move'} in {join(big[:3])} {'were both' if len(big) == 2 else 'were' if len(big) > 1 else 'was'} far larger than normal."
    return t


def build(D):
    """D is the desk module: FUND {sym: factors()}, TABS {sym: {funds, trend, season}}, extra_tabs(sym)"""
    O = J("data/overview/overview.json"); out = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "markets": {}}
    for m in O["markets"]:
        s = m["sym"]
        if s not in D.FUND or m.get("error") or not m.get("price"): continue
        F = D.fund_factors(s) + market_factors(m, D.TABS[s]); F.sort(key=lambda x: -abs(x["d"]) * x["w"])
        if not F: continue
        p, v = m["price"], (m.get("vol") or {}).get("rv20"); wk = round(abs(p["chg_1w"]) / (v / 52 ** .5), 1) if p.get("chg_1w") is not None and v else None
        up, dn = split(F); own, _, last = D.TABS[s]["trend"].rpartition("/")                # first line of each tab: the last part of the link, for this market's own tabs only
        tabs = {k.rpartition("/")[2]: v for k, v in D.extra_tabs(s).items()}
        for x in F:
            pre, _, k = x["tab"].rpartition("/")
            if pre == own and k not in tabs: tabs[k] = " ".join([y["t"] for y in F if y["tab"] == x["tab"]][:2])
        tabs.pop(last, None)                                                                # the outlook tab shows the whole evidence board
        out["markets"][s] = {"name": m["name"], "headline": headline(F), "net": fund_score(F), "up": len(up), "dn": len(dn), "factors": F, "week_x": wk, "chg_1w": p.get("chg_1w"), "flips": flips(m, s), "tabs": tabs, "px": path(s, p)}
        for w in out["markets"][s]["flips"]:                                                # how much the report usually moves the market, where the desk has measured it
            mv = w["k"] == "date" and hasattr(D, "event_move") and D.event_move(s, w["full"].split("; "))
            if mv: w["move"] = mv
    days = [x["px"]["d"][-1] for x in out["markets"].values() if x.get("px")]; out["asof"] = max(set(days), key=lambda d: (days.count(d), d)) if days else None      # the settlement day most markets are on
    out["lead"] = lead(out["markets"])
    if hasattr(D, "extras"): out.update(D.extras(out["markets"]))
    (ROOT / "data/insight").mkdir(exist_ok=True); (ROOT / "data/insight/insight.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(out["lead"])
    for s, x in out["markets"].items():
        print(f"\n{s} net {x['net']:+.2f} (up {x['up']}, down {x['dn']}), week {x['week_x']} times normal\n  {x['headline']}")
        for q in x["factors"]: print(f"   {q['d']:+.2f} w{q['w']} {q['name']}: {q['t']} [{q['tab']}]")
        print("   would change it:", "; ".join(f"{w['t']} ({w['sub']})" for w in x["flips"]))
