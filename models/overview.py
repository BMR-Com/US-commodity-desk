"""Overview tab: one tile per commodity with an overall colour (bearish red → neutral yellow → bullish green) and short
reads of fundamentals, fair value, recent events, technicals and key levels, implied/realized vol, seasonality and COT.

Built only from what the desk's other models already wrote (summary, technicals, COT desk, options/vol, seasonal,
WASDE fits, cotton price outlook, energy S&D, palm, sugar/coffee data, news), the intraday quotes in data/markets/markets.json (key-level alerts), and data/overview/notes.json, which the intraday
overview task writes (own-words desk read and recent events from the whole news feed).
Any part that is missing is shown as missing; a failure in one market does not stop the others.

Usage: python models/overview.py            (desk detected from the repo: softs desk if data/sugar exists)
Writes data/overview/overview.json.
"""
import csv, json, math, re, sys, traceback
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from summary import technical, flows  # same rule-based reads the Summary tab uses
except Exception:  # keep the overview alive even if summary.py cannot be imported
    technical = flows = None
try:
    import insight as INS                       # models/insight.py: this desk's market factors, scored and written out
except Exception:
    INS = None

SOFTS = (D / "sugar").exists() and (ROOT / "sugar.html").exists()
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

if SOFTS:
    GROUPS = [("Softs", [("cotton", "CT", "Cotton"), ("sugar", "SB", "Sugar No. 11"), ("coffee", "KC", "Coffee C"), ("cocoa", "CC", "Cocoa")])]
else:
    GROUPS = [("Grains & oilseeds", [("corn", "ZC", "Corn"), ("soybeans", "ZS", "Soybeans"), ("meal", "ZM", "Soybean meal"), ("oil", "ZL", "Soybean oil"),
                                     ("wheat", "ZW", "Chicago wheat"), ("kc", "KE", "Kansas wheat"), ("rice", "ZR", "Rough rice")]),
              ("Cotton", [("cotton", "CT", "Cotton")]),
              ("Livestock", [("hogs", "HE", "Lean hogs"), ("cattle", "LE", "Live cattle"), ("feeders", "GF", "Feeder cattle")]),
              ("Dairy", [("class3", "DC", "Class III milk"), ("class4", "GDK", "Class IV milk")]),
              ("Vegetable oils", [("palm", "FCPO", "Palm oil")]),
              ("Energy", [("natgas", "NG", "Natural gas"), ("crude", "CL", "WTI crude"), ("ulsd", "HO", "ULSD"), ("rbob", "RB", "Gasoline")]),
              ("Metals", [("gold", "GC", "Gold"), ("silver", "SI", "Silver"), ("copper", "HG", "Copper"), ("aluminum", "ALI", "Aluminum"),
                          ("platinum", "PL", "Platinum"), ("palladium", "PA", "Palladium")])]
NEWS_TAG = {"corn": "corn", "soybeans": "soybeans", "meal": "meal", "oil": "oil", "wheat": "wheat", "kc": "wheat", "rice": "rice", "cotton": "cotton", "hogs": "hogs",
            "cattle": "cattle", "feeders": "cattle", "class3": "dairy", "class4": "dairy", "palm": "oil", "natgas": "natgas", "crude": "crude",
            "ulsd": "products", "rbob": "products", "sugar": "sugar", "coffee": "coffee", "cocoa": "cocoa",
            "gold": "gold", "silver": "silver", "copper": "copper", "aluminum": "aluminum", "platinum": "platinum", "palladium": "palladium"}
COT_SYM = {"ALI": "AUP"}   # aluminum positioning: COMEX aluminum Midwest premium (the aluminum contract with continuous COT)
NEWS_RX = {"palm": r"palm", "cocoa": r"cocoa|cacao", "ulsd": r"diesel|heating oil|distillate", "rbob": r"gasoline|RBOB", "kc": r"wheat"}
W = {"fundamental": 0.4, "technical": 0.3, "cot": 0.2, "seasonal": 0.1}


def J(p):
    try:
        return json.loads((D / p).read_text())
    except Exception:
        return None


def num(v, d=2):
    return "–" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:,.{d}f}"


def sgn(v, d=1, suf=""):
    return "–" if v is None else f"{'+' if v > 0 else ''}{v:,.{d}f}{suf}"


def ordn(v):
    n = int(round(v))
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))


def sentences(t, n=2):
    s = re.split(r"(?<=[.!?])\s+(?=[A-Z])", (t or "").strip())
    return " ".join(s[:n])


def word(s):
    if s is None:
        return "no read"
    return ("strongly bullish" if s >= 0.45 else "bullish" if s >= 0.2 else "mildly bullish" if s >= 0.07 else
            "strongly bearish" if s <= -0.45 else "bearish" if s <= -0.2 else "mildly bearish" if s <= -0.07 else "neutral")


def confirm(total, parts, T, C):
    """A strong view needs fundamentals, technicals and fund flows all on its side. Each one missing lowers the ceiling by one step."""
    if total is None or abs(total) < 0.07:
        return total, None
    s = 1 if total > 0 else -1; side = "bull" if s > 0 else "bear"; opp = "bear" if s > 0 else "bull"; g = []
    f = parts.get("fundamental")
    g.append(("Fundamentals", f is not None and s * f >= 0.15, "no fundamental read" if f is None else None if s * f >= 0.15 else "do not support it"))
    t = parts.get("technical"); fl = (T or {}).get("flag") or {}; w = (((T or {}).get("swing") or {}).get("W") or {}).get("highs" if s > 0 else "lows") or {}
    why = ("no chart read" if t is None else "the trend does not support it" if s * t < 0.15 else
           f"the last {'rally' if s > 0 else 'sell-off'} had weaker RSI and MACD" if fl.get("side") == opp else
           f"weekly RSI and MACD are fading at the {'highs' if s > 0 else 'lows'}" if w.get("state") in ("divergence", "retest") else None)
    g.append(("Technicals", why is None, why))
    c = parts.get("cot"); p3 = (C or {}).get("pct3")
    why = ("no fund data" if c is None else "funds are not on that side" if s * c < 0.15 else
           f"funds are already near their largest {'long' if s > 0 else 'short'} in three years" if p3 is not None and (p3 >= 90 if s > 0 else p3 <= 10) else None)
    g.append(("Fund flows", why is None, why))
    ok = sum(x[1] for x in g); cap = {3: 1.0, 2: 0.44, 1: 0.19, 0: 0.06}[ok]
    return s * min(abs(total), cap), {"side": side, "ok": ok, "raw": round(total, 2), "gates": [{"name": a, "ok": bool(b), "why": y} for a, b, y in g]}


def shade(s):
    if s is None:
        return "na"
    return ("bull3" if s >= 0.45 else "bull2" if s >= 0.2 else "bull1" if s >= 0.07 else
            "bear3" if s <= -0.45 else "bear2" if s <= -0.2 else "bear1" if s <= -0.07 else "neutral")


SUMMARY = {m["key"]: m for m in (J("summary/summary.json") or {}).get("markets", [])}
NOTES = (J("overview/notes.json") or {}).get("markets", {})
NEWS = (J("news/news.json") or {}).get("items", [])
OPTSIG = (J("optsig/optsig.json") or {}).get("markets", {})


# ───────── technicals + key levels ─────────
def tech(sym):
    if not technical:
        return None
    try:
        sc, _txt, ctx = technical(sym)
    except Exception:
        return None
    if not ctx:
        return None
    a, t, s = ctx["a"], ctx["t"], ctx["s"]
    dp, u = t.get("dp", 2), t.get("unit", "")
    r = a.get("returns") or {}
    sup, res = (a.get("support") or [])[:2], (a.get("resistance") or [])[:2]
    txt = (f"{a['trend'].capitalize()} trend; daily rating {ctx['rd'].lower()}, weekly {ctx['rw'].lower()}. RSI {a['rsi']:.0f}"
           f"{' (oversold)' if a['rsi'] < 30 else ' (overbought)' if a['rsi'] > 70 else ''}, ADX {a['adx']:.0f}"
           f"{' (trending)' if a['adx'] > 25 else ' (range-bound)' if a['adx'] < 20 else ''}.")
    fl = a.get("flag")
    if fl:
        txt += (f" Red flag for {'bulls' if fl['side'] == 'bear' else 'bears'}: the {'rally' if fl['side'] == 'bear' else 'sell-off'} to {fl['b']['px']:.{dp}f} came with RSI {fl['b']['rsi']:.0f}, against {fl['a']['rsi']:.0f} at {fl['a']['px']:.{dp}f}; "
                f"{fl['mid']:.{dp}f}, the {'low' if fl['side'] == 'bear' else 'high'} between them, {'has just given way' if fl['broke'] else 'is the level to hold'}, and a close {'above' if fl['side'] == 'bear' else 'below'} {fl['off']:.{dp}f} cancels it.")
    return {"score": round(sc, 2), "text": txt, "contract": s["label"], "last": a["last"], "unit": u, "dp": dp, "flag": fl, "swing": a.get("swing"),
            "chg_1w": r.get("1w"), "chg_1m": r.get("1m"),
            "levels": {"support": [round(x, dp) for x in sup], "resistance": [round(x, dp) for x in res],
                       "lo52": round(a["lo52"], dp) if a.get("lo52") else None, "hi52": round(a["hi52"], dp) if a.get("hi52") else None}}


# ───────── COT ─────────
def _k(v):
    return f"{v / 1000:+,.0f}k" if abs(v) >= 1000 else f"{v:+,.0f}"


def _mdate(d):
    return f"{MON[int(d[5:7]) - 1]} {d[:4]}"


def cot(sym, group):
    if not flows:
        return None
    try:
        sc, _txt, ctx = flows(sym, "grains" if group.startswith("Grains") else group.lower())
    except Exception:
        return None
    if not ctx:
        return None
    c, mm, cta, p3 = ctx["c"], ctx["mm"], ctx.get("cta") or {}, ctx.get("p3")
    N = mm["N"]
    S = c.get("series") or {}
    ds, nn = S.get("date") or [], S.get("mm_n") or []
    bits = [f"Managed money net {'long' if N >= 0 else 'short'} {abs(N):,.0f} lots ({mm['np_oi']:+.1f}% of OI; {ordn(p3)} pct of 3 yrs, {ordn(mm['pct']['all'])} of all history)."]
    peaks = {}
    if len(nn) >= 60:
        w3 = list(zip(ds[-156:], nn[-156:]))
        hi, lo = max(w3, key=lambda x: x[1]), min(w3, key=lambda x: x[1])
        ahi, alo = max(zip(ds, nn), key=lambda x: x[1]), min(zip(ds, nn), key=lambda x: x[1])
        peaks = {"long_3y": hi[1], "long_3y_date": hi[0], "short_3y": lo[1], "short_3y_date": lo[0], "long_max": ahi[1], "short_max": alo[1]}
        if N >= 0 and hi[1] > 0:
            bits.append(f"That is {100 * N / hi[1]:.0f}% of the 3-yr peak long ({_k(hi[1])}, {_mdate(hi[0])}); peak short {_k(lo[1])} ({_mdate(lo[0])}); {len(ds) // 52}-yr record long {_k(ahi[1])} ({_mdate(ahi[0])}).")
        elif N < 0 and lo[1] < 0:
            bits.append(f"That is {100 * N / lo[1]:.0f}% of the 3-yr peak short ({_k(lo[1])}, {_mdate(lo[0])}); peak long {_k(hi[1])} ({_mdate(hi[0])}); {len(ds) // 52}-yr record short {_k(alo[1])} ({_mdate(alo[0])}).")
        w26 = list(zip(ds[-26:], nn[-26:]))
        h6, l6 = max(w26, key=lambda x: x[1]), min(w26, key=lambda x: x[1])
        if h6[0] > l6[0] and h6[1] - N > 0.15 * (h6[1] - l6[1] + 1):
            bits.append(f"Funds have sold {abs(h6[1] - N):,.0f} lots since the 6-month high of {_k(h6[1])} ({h6[0]}).")
        elif l6[0] >= h6[0] and N - l6[1] > 0.15 * (h6[1] - l6[1] + 1):
            bits.append(f"Funds have bought {abs(N - l6[1]):,.0f} lots since the 6-month low of {_k(l6[1])} ({l6[0]}).")
    d13 = N - nn[-14] if len(nn) >= 14 else None
    stk = mm.get("streak") or 0
    bits.append(f"Moves: 1 wk {_k(mm['dN'])} (z {mm['z']:+.1f}{', ' + c['driver'] if c.get('driver') else ''}), 4 wks {_k(mm['dN4'])}"
                + (f", 13 wks {_k(d13)}" if d13 is not None else "")
                + (f"; {abs(stk)} straight weeks of {'buying' if stk > 0 else 'selling'}" if abs(stk) >= 3 else "") + ".")
    if mm.get("pct_L") is not None and mm.get("pct_S") is not None:
        bits.append(f"Gross longs at the {ordn(mm['pct_L'])} pct and gross shorts at the {ordn(mm['pct_S'])} pct of 3 yrs"
                    + (" — short-covering fuel" if mm["pct_S"] >= 85 else " — long-liquidation risk" if mm["pct_L"] >= 85 else "") + ".")
    if p3 is not None and (p3 >= 90 or p3 <= 10):
        bits.append(f"Crowded {'long' if p3 >= 90 else 'short'}: positioning is near the 3-yr extreme.")
    if cta:
        nx = cta.get("next") or {}
        t = f"Trend-follower score {cta['score']:+.2f}"
        trig = [f"buying above {v['lvl']:.2f}" if k == "up" else f"selling below {v['lvl']:.2f}" for k, v in (("up", nx.get("up")), ("down", nx.get("dn"))) if v]
        if trig and cta.get("r2", 0) >= 0.3:
            t += "; flips to " + " / ".join(trig)
        bits.append(t + ".")
    return {"score": round(sc, 2), "text": " ".join(bits), "date": c.get("date"), "triggers": cta.get("next") if cta.get("r2", 0) >= 0.3 else None,
            "net": N, "pct3": p3, "peaks": peaks}


# ───────── vol ─────────
def vol(sym):
    o = J(f"options/{sym}.json")
    if o and o.get("expiries"):
        e = o["expiries"][0]
        pct = None
        hist = [x[1] if isinstance(x, list) else x for x in (o.get("iv_hist") or []) if x is not None]
        hist = [h for h in hist if isinstance(h, (int, float))]
        if len(hist) >= 40 and e.get("atm") is not None:
            pct = 100 * sum(h <= e["atm"] for h in hist) / len(hist)
        skew = e.get("rr25")
        txt = (f"{e['label']} ATM implied {num(e.get('atm'), 1)}% vs 20-day realized {num(e.get('rv20'), 1)}%"
               + (f" ({ordn(pct)} pct of its history)" if pct is not None else "") + "; "
               + (f"25-delta risk reversal {sgn(skew, 2)} ({'calls' if skew > 0 else 'puts'} bid). " if skew is not None else "")
               + (f"Expected move to expiry ±{num(e.get('move_pct'), 1)}%. " if e.get("move_pct") else "")
               + f"Options data as of {o.get('date')}.")
        return {"kind": "implied", "atm": e.get("atm"), "rv20": e.get("rv20"), "pct": pct, "rr25": skew, "text": txt}
    en = (J("energy/summary.json") or {}).get("vol", {}).get(sym)
    if en:
        return {"kind": "implied", "atm": en.get("atm"), "rv20": en.get("rv20"), "rr25": en.get("rr25"),
                "text": f"{en.get('label')} ATM implied {num(en.get('atm'), 1)}% vs 20-day realized {num(en.get('rv20'), 1)}%; 25-delta risk reversal {sgn(en.get('rr25'), 2)}."}
    v = (J("vol/vol.json") or {}).get("markets", {}).get(sym)
    if v:
        cone = next((c for c in v.get("cone", []) if c["n"] == 20), None)
        return {"kind": "realized", "rv20": v.get("hv20_front"), "pct": v.get("hv20_pct1y"),
                "text": f"20-day realized vol {num(v.get('hv20_front'), 1)}% ({ordn(v['hv20_pct1y'])} pct of 1 yr, {ordn(v['hv20_pct5y'])} of 5 yrs)"
                        + (f"; 5-yr median {num(cone['p50'], 1)}%" if cone else "") + ". Free implied vol is not available for ICE softs."}
    return None


# ───────── seasonality ─────────
def seasonal(sym):
    s = J(f"seasonal/{sym}.json")
    if not s:
        return None
    today = date.today()
    m0, m1 = MON[today.month - 1], MON[today.month % 12]
    fa = s.get("front_avg") or {}
    cur, nxt = fa.get(m0), fa.get(m1)
    if not cur:
        return None
    # remaining part of this month weighs less than next month
    frac = 1 - today.day / 31
    avg = (cur["avg"] * frac + (nxt or cur)["avg"]) / (1 + frac)
    hit = (cur["hit"] * frac + (nxt or cur)["hit"]) / (1 + frac)
    sc = clip((hit - 50) / 25) * min(1, abs(avg) / 2) if (hit - 50) * avg > 0 else 0.0
    txt = (f"Front month has averaged {sgn(cur['avg'], 1, '%')} in {m0} (up {cur['hit']}% of {cur['n']} yrs)"
           + (f" and {sgn(nxt['avg'], 1, '%')} in {m1} (up {nxt['hit']}%)" if nxt else "") + ".")
    upcoming = sorted([t for t in s.get("trades", []) if t.get("next_entry") and t["next_entry"] <= f"{today.year + (today.month >= 11)}-{(today.month + 1) % 12 + 1:02d}-31"],
                      key=lambda t: t["next_entry"])[:1]
    for t in upcoming:
        txt += f" Next seasonal rule: {t['what']} (hit {t['hit']}% of {t['n']} yrs, from {t['next_entry']})."
    return {"score": round(sc, 2), "text": txt}


# ───────── news / recent events ─────────
def events(key, n=5, days=7):
    tag, rx = NEWS_TAG.get(key), NEWS_RX.get(key)
    cut = (datetime.now(timezone.utc).timestamp() - days * 86400)
    its = [i for i in NEWS if ((rx and re.search(rx, i["title"] + " " + (i.get("teaser") or ""), re.I)) or (not rx and tag in (i.get("tags") or [])))]
    its = [i for i in its if i.get("time") and datetime.strptime(i["time"][:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).timestamp() >= cut]
    its.sort(key=lambda i: (i.get("tier") or 3, -datetime.strptime(i["time"][:16], "%Y-%m-%dT%H:%M").timestamp()))
    seen, out = set(), []
    for i in its:
        k = re.sub(r"[^a-z]", "", i["title"].lower())[:50]
        if k not in seen:
            seen.add(k); out.append(i)
    return [{"title": i["title"], "link": i["link"], "source": i["source"], "date": i["time"][:10]} for i in out[:n]]


# ───────── intraday price and key-level alerts ─────────
LIVE = {x["sym"].replace("=F", ""): x for x in (J("markets/markets.json") or {}).get("items", []) if x.get("sym", "").endswith("=F")}


def live_alerts(sym, T, C):
    x = LIVE.get(sym)
    if not x or not T or x.get("last") is None:
        return None, []
    # only compare like with like: the intraday quote must be the same contract the levels were computed on
    if not x.get("contract") or not T.get("contract") or x["contract"].lower() != T["contract"].replace(" futures", "").lower():
        return None, []
    px, prev, dp, L = x["last"], T["last"], T["dp"], T["levels"]
    al = []
    def chk(name, lvl, side):
        if lvl is None:
            return
        if side == "dn" and px < lvl:
            al.append({"kind": "break", "side": "dn", "text": f"{'Broke' if prev >= lvl else 'Holding'} below {name} {lvl:,.{dp}f}", "new": prev >= lvl})
        if side == "up" and px > lvl:
            al.append({"kind": "break", "side": "up", "text": f"{'Broke' if prev <= lvl else 'Holding'} above {name} {lvl:,.{dp}f}", "new": prev <= lvl})
    for i, v in enumerate(L.get("support") or []):
        chk("support at", v, "dn")
    for i, v in enumerate(L.get("resistance") or []):
        chk("resistance at", v, "up")
    chk("the 52-wk low", L.get("lo52"), "dn")
    chk("the 52-wk high", L.get("hi52"), "up")
    tr = (C or {}).get("triggers") or {}
    if tr.get("up"):
        chk(f"the fund buy trigger ({tr['up']['name']})", tr["up"]["lvl"], "up")
    if tr.get("dn"):
        chk(f"the fund sell trigger ({tr['dn']['name']})", tr["dn"]["lvl"], "dn")
    # keep the most relevant: new breaks first, at most three
    al.sort(key=lambda a: not a["new"])
    return {"last": px, "time": x.get("time"), "chg_1d": x.get("d1"), "vs_close_pct": round(100 * (px / prev - 1), 2) if prev else None}, al[:3]


# ───────── fundamentals and fair value ─────────
def grains_fair(key, wkey, T):
    w = (J("grains/derived/wasde.json") or {}).get("commodities", {}).get(wkey)
    if not w or not T:
        return None
    fit = (w.get("stocks_use_vs_price") or {}).get("fit") or {}
    us = w.get("us") or {}
    if not fit.get("r2") or fit["r2"] < 0.4 or not us:
        return None
    my = sorted(us)[-1]
    it = us[my]["items"]
    es, ex = it.get("end_stocks", {}).get("value"), it.get("exports", {}).get("value")
    tu = it.get("use", {}).get("value") or ((it.get("domestic", {}).get("value") or 0) + (ex or 0))
    safp = it.get("price", {}).get("value")
    if not es or not tu or not safp:
        return None
    su = 100 * es / tu
    model = math.exp(fit["intercept"] + fit["elasticity"] * math.log(su))
    fut = T["last"] / (100 if T["unit"].startswith("¢") else 1)
    fair_fut = fut * model / safp
    gap = 100 * (fair_fut / fut - 1)
    fv = fair_fut * (100 if T["unit"].startswith("¢") else 1)
    return {"value": round(fv, T["dp"]), "unit": T["unit"], "gap_pct": round(gap, 1),
            "text": f"USDA stocks/use {su:.1f}% maps to a season-average farm price of ${model:.2f} on the {len(w['stocks_use_vs_price']['my'])}-season fit "
                    f"(R² {fit['r2']:.2f}) vs USDA's ${safp:.2f}; scaled to futures ≈ {fv:,.{T['dp']}f} ({sgn(gap, 0, '%')} vs {T['last']:,.{T['dp']}f}). Rough guide: farm-price fit, not a futures model.",
            "score": clip(gap / 15)}


def cotton_fair(T):
    o = J("derived/ct_price_outlook.json")
    if not o:
        return None
    b = (o.get("scenarios") or {}).get("base")
    may = (o.get("prices") or {}).get("K")
    if not b or not may:
        return None
    gap = 100 * (b["may"] / may - 1)
    return {"value": b["may"], "unit": "¢/lb", "gap_pct": round(gap, 1),
            "text": f"Desk base-case fair May {b['may']:.1f} (range {b['may_lo']:.1f}–{b['may_hi']:.1f}) at stocks/use {b['su']:.0f}% vs USDA {o.get('usda_su')}%; May trades {may:.2f} ({sgn(gap, 0, '%')}).",
            "score": clip(gap / 15)}


def energy_fund(key):
    E = J("energy/summary.json") or {}
    inv = E.get("inventories") or {}
    if key == "natgas":
        f = ((J("energy/sd.json") or {}).get("markets") or {}).get("NG", {}).get("fair") or {}
        st = inv.get("storL48") or {}
        fair = None
        px = ((E.get("prices") or {}).get("NG") or {}).get("last") or f.get("actual")
        if f.get("fair") and px:
            g = f["fair"] / px - 1
            fair = {"value": f["fair"], "unit": "$/MMBtu", "gap_pct": round(100 * g, 1),
                    "text": f"Storage-vs-5-yr fit (R² {f.get('r2')}, storage week {f.get('date')}) puts Henry Hub front-month fair at ${f['fair']:.2f} vs ${px:.2f} now "
                            f"({sgn(100 * g, 0, '%')}); in walk-forward tests {f.get('walk_forward', {}).get('reads', 'the gap is a weak guide')} "
                            f"({f.get('walk_forward', {}).get('hit', '–')}% hit over {f.get('walk_forward', {}).get('horizon_weeks', 4)} weeks).",
                    "score": clip(g / 0.25)}
        txt = (f"Lower-48 storage {num(st.get('value'), 0)} Bcf ({sgn(st.get('vs_avg5_pct'), 1, '%')} vs 5-yr avg, {sgn(st.get('vs_yago'), 0)} vs a year ago), "
               f"last injection {sgn(st.get('chg'), 0)} vs 5-yr {sgn(st.get('chg_avg5'), 0)}.")
        sc = clip(-(st.get("vs_avg5_pct") or 0) / 8) if st else None
        return sc, txt, fair
    m = {"crude": ("crude", "Crude stocks ex-SPR"), "ulsd": ("dist", "Distillate stocks"), "rbob": ("gaso", "Gasoline stocks")}[key]
    x = inv.get(m[0]) or {}
    if not x:
        return None, None, None
    txt = (f"{m[1]} {num(x.get('value'), 1)} mb ({sgn(x.get('vs_avg5_pct'), 1, '%')} vs 5-yr avg, {sgn(x.get('chg'), 1)} on the week vs 5-yr {sgn(x.get('chg_avg5'), 1)}).")
    if key == "crude":
        cu = inv.get("cushing") or {}
        txt += f" Cushing {num(cu.get('value'), 1)} mb ({sgn(cu.get('vs_avg5_pct'), 0, '%')} vs 5-yr). Refinery runs {num((E.get('refinery_util') or {}).get('value'), 1)}%."
    if key in ("ulsd", "rbob"):
        cr = (E.get("cracks") or {}).get("ho" if key == "ulsd" else "rb")
        if cr is not None:
            txt += f" Crack vs WTI ${cr:.1f}/bbl."
    sym = {"crude": "CL", "ulsd": "HO", "rbob": "RB"}[key]
    f = ((J("energy/sd.json") or {}).get("markets") or {}).get(sym, {}).get("fair") or {}
    fair = None
    if f.get("fair") is not None:
        fair = {"value": None, "unit": None, "gap_pct": None, "score": None,
                "text": f"No outright fair-value model. The inventory fit for the {f.get('label', 'spread')} gives {f['fair']:.2f} vs {f['actual']:.2f} "
                        f"({f.get('date')}; R² {f.get('r2')}{', weak — context only' if (f.get('r2') or 0) < 0.3 else ''})."}
    return clip(-(x.get("vs_avg5_pct") or 0) / 10), txt, fair


def palm_fund():
    p = J("palm/palm.json")
    if not p:
        return None, None, None
    fs = p.get("factors") or []
    sc = clip(sum(f.get("s", 0) for f in fs) / max(1, len(fs)) * 1.5) if fs else None
    txt = " ".join(re.sub(r"\*\*", "", b["t"]).split(". ")[0] + "." for b in (p.get("brief") or [])[:2])
    fit = None
    t = json.dumps(p)
    m = re.search(r'"fair_usd": ([\d.]+), "fair_myr": ([\d.]+), "spot_usd": ([\d.]+), "gap_pct": (-?[\d.]+)', t)
    if m:
        fu, fm, su, gp = map(float, m.groups())
        fit = {"value": fm, "unit": "MYR/t", "gap_pct": round(-gp, 1),
               "text": f"Stocks + soybean-oil fit puts fair value at ${fu:,.0f}/t (≈ MYR {fm:,.0f}) vs spot ${su:,.0f} ({sgn(-gp, 1, '%')} to fair).", "score": clip(-gp / 15)}
    return sc, txt, fit


def rice_fund():
    r = J("rice/rice.json") or {}; q = r.get("fair")
    if not q: return None, None, None
    return None, None, {"value": q["v"], "unit": "$/cwt", "gap_pct": round(100 * (q["v"] / r["px"]["last"] - 1), 1), "score": None, "text": f"US long-grain stocks have gone with futures near ${q['v']:.2f}; the market is at ${r['px']['last']:.2f}. A loose guide: a typical miss is {q['se']:.0f}%."}


def metals_fund(key):
    m = ((J("metals/metals.json") or {}).get("metals") or {}).get(key)
    if not m or m.get("error"):
        return None, None, None
    fs = m.get("factors") or []
    txt = " ".join(f["txt"] for f in fs[:4]) or None
    fit = None
    g = m.get("fit")
    if g and g.get("fair"):
        fit = {"value": round(g["fair"], 1), "unit": "$/oz", "gap_pct": round(-g["gap_pct"], 1), "score": None,
               "text": f"Driver fit on the 10-yr real yield and the dollar index (weekly, 3 years) puts gold at ${g['fair']:,.0f} vs the market ({g['gap_pct']:+.0f}% from it). Context only."}
    return (clip(m["score"] * 1.5) if m.get("score") is not None else None), txt, fit


# ───────── price map: the levels that matter around today's price ─────────
FAIR_NAME = {"ZC": "Fair on USDA stocks", "ZS": "Fair on USDA stocks", "ZW": "Fair on USDA stocks", "KE": "Fair on USDA stocks", "ZR": "Fair on USDA stocks", "NG": "Fair on storage", "GC": "Fair on yields, dollar", "FCPO": "Fair on stocks"}


def softs_anchors():
    """cotton's levels come from the softs desk, which keeps the cotton models"""
    try:
        import urllib.request
        with urllib.request.urlopen(INS.SOFTS_RAW.replace("insight/insight.json", "overview/overview.json"), timeout=25) as r:
            return next(m for m in json.load(r)["markets"] if m["sym"] == "CT")["anchors"]
    except Exception as e:
        print("  cotton levels from the softs desk not read:", type(e).__name__)
        return None


def anchors(sym, T, fair):
    """[{name, px, kind}] kind: fund (fundamental), flow (fund triggers), tech"""
    if sym == "CT":
        A = softs_anchors()
        if A:
            return A
    A = []
    add = lambda name, px, kind: A.append({"name": name, "px": round(float(px), 4), "kind": kind}) if px is not None else None
    if sym in FAIR_NAME and fair and fair.get("value") is not None:
        add(FAIR_NAME[sym], fair["value"], "fund")
    if sym == "HE":
        add("CME hog index", ((J("livestock/derived/hogs.json") or {}).get("curve") or {}).get("index"), "fund")
    if sym in ("LE", "GF"):
        add("Cash cattle" if sym == "LE" else "CME feeder index", ((J("livestock/derived/cattle.json") or {}).get("curve_" + sym.lower()) or {}).get("cash"), "fund")
    try:                                         # where a tested settlement rule expects the front-page contract to end
        c = (T or {}).get("contract", "").replace(" futures", "").split()
        r = next((r for r in INS.rules(sym) if r.get("estimate") is not None and len(c) == 2 and r["contract"].endswith(f"{c[0]} 20{c[1]}")), None) if INS else None
        add("Rule's estimate", r and r["estimate"], "fund")
    except Exception:
        traceback.print_exc()
    c = ((J(f"cot_desk/{COT_SYM.get(sym, sym)}.json") or {}).get("cta") or {}) if sym not in COT_SYM else {}
    for t in c.get("triggers") or []:
        if t.get("k") == "s200":
            add("200-day average", t.get("lvl"), "tech")
        if t.get("k") == "d55":
            add("55-day high", t.get("up"), "tech"); add("55-day low", t.get("dn"), "tech")
    for k, nm in (("up", "Funds buy above"), ("dn", "Funds sell below")):
        x = (c.get("next") or {}).get(k)
        if x and x.get("name") != "200-day average" and c.get("r2", 0) >= 0.3:
            add(nm, x["lvl"], "flow")
    if T:
        add("Support", (T["levels"].get("support") or [None])[0], "tech"); add("Resistance", (T["levels"].get("resistance") or [None])[0], "tech")
    return A


def fundamental(key, sym, T):
    n = NOTES.get(key) or {}
    sm = SUMMARY.get(key)
    score, txt, fair = None, None, None
    if key in ("natgas", "crude", "ulsd", "rbob"):
        score, txt, fair = energy_fund(key)
    elif key == "palm":
        score, txt, fair = palm_fund()
    elif key == "rice":
        score, txt, fair = rice_fund()
    elif key in ("gold", "silver", "copper", "aluminum", "platinum", "palladium"):
        score, txt, fair = metals_fund(key)
    elif sm:
        score = (sm.get("scores") or {}).get("fundamental")
        txt = sentences(sm["paras"].get("fundamental"), 3)
    if key == "cotton":
        fair = cotton_fair(T)
        ob = ((J("derived/outlook_brief.json") or {}).get("markets") or {}).get("cotton")
        if ob:
            txt = " ".join(i["t"] for i in ob["items"] if i["h"] in ("Crop", "Exports", "Balance sheet"))
    elif key in ("corn", "soybeans", "meal", "oil", "wheat", "kc") and T:
        fair = grains_fair(key, {"kc": "wheat"}.get(key, key), T)
    # the desk's own factors (models/insight.py) give the score and the text; they already hold the fair-value gap where one is used
    X = []
    try:
        X = INS.fund_factors(sym) if INS else []
    except Exception:
        traceback.print_exc()
    if X:
        score, txt = INS.fund_score(X), INS.fund_text(X)
    elif fair and fair.get("score") is not None:
        score = fair["score"] if score is None else clip(0.7 * score + 0.3 * fair["score"])
    # an analyst's read is added when there is one; the automatic backup only counts headline words, so it says nothing about value
    if n.get("fundamental") and n.get("by") != "bot":
        txt = (txt + " " if txt else "") + n["fundamental"]
        if n.get("fund_score") is not None:
            score = clip(float(n["fund_score"])) if score is None else clip(0.7 * score + 0.3 * float(n["fund_score"]))
    return {"score": None if score is None else round(score, 2), "text": txt or "No fundamental model for this market yet."}, fair


def build(key, sym, name, group):
    T = tech(sym)
    F, fair = fundamental(key, sym, T)
    C = cot(COT_SYM.get(sym, sym), group)
    S = seasonal(sym)
    V = vol(sym)
    parts = {"fundamental": F.get("score"), "technical": (T or {}).get("score"), "cot": (C or {}).get("score"), "seasonal": (S or {}).get("score")}
    have = {k: v for k, v in parts.items() if v is not None}
    total = sum(W[k] * v for k, v in have.items()) / sum(W[k] for k in have) if have else None
    total, gate = confirm(total, parts, T, C)
    agree = None
    if have:
        sg = [math.copysign(1, v) for v in have.values() if abs(v) >= 0.1]
        agree = bool(sg) and (all(x > 0 for x in sg) or all(x < 0 for x in sg))
    n = NOTES.get(key) or {}
    ev = [{"text": e} for e in (n.get("events") or [])][:3]
    live, alerts = live_alerts(sym, T, C)
    return {"key": key, "sym": sym, "name": name, "group": group,
            "score": None if total is None else round(total, 2), "view": word(total), "shade": shade(total),
            "conviction": None if total is None else ("high" if abs(total) >= 0.4 and agree else "medium" if abs(total) >= 0.2 else "low"),
            "parts": parts, "price": T and {k: T[k] for k in ("contract", "last", "unit", "dp", "chg_1w", "chg_1m")},
            "fundamental": F, "fair": fair, "events": ev, "headlines": events(key), "notes_date": n.get("date"), "notes_by": n.get("by") or "claude",
            "technical": T and {"text": T["text"], "score": T["score"]}, "levels": T and T["levels"],
            "anchors": anchors(sym, T, fair), "vol": V, "seasonal": S, "cot": C, "live": live, "alerts": alerts, "flag": (T or {}).get("flag"), "gate": gate,
            "optsig": (lambda o: o and {"lean": o["idea"]["lean"], "structure": o["idea"]["structure"], "asof": o["asof"], "signals": [a["text"].split(":")[0] for a in o["active"]]})(OPTSIG.get(sym))}


def main():
    out = []
    for g, ms in GROUPS:
        for key, sym, name in ms:
            try:
                out.append(build(key, sym, name, g))
            except Exception:
                traceback.print_exc()
                out.append({"key": key, "sym": sym, "name": name, "group": g, "score": None, "view": "no read", "shade": "na", "error": True})
            o = out[-1]
            print(f"{sym:5} {o['view']:17} {o.get('score')} {o.get('parts')}")
    (D / "overview").mkdir(parents=True, exist_ok=True)
    (D / "overview" / "overview.json").write_text(json.dumps({
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "desk": "softs" if SOFTS else "us",
        "weights": W, "groups": [g for g, _ in GROUPS], "markets": out}, ensure_ascii=False, separators=(",", ":"), default=lambda x: None))


if __name__ == "__main__":
    main()
