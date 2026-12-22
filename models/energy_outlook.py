#!/usr/bin/env python3
"""Page data for the energy desk tabs "Production estimates", "LNG terminals" and "Pipelines".
Inputs: data/energy/outlook/raw/*.json (pipelines/energy_outlook.py) and data/energy/geo/raw/eia.json (LNG exports by terminal).
Outputs: data/energy/outlook/{production,lng,pipelines}.json"""
import json, re
from calendar import monthrange
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "energy" / "outlook"
R = D / "raw"
GEN = datetime.now(timezone.utc).strftime("%Y-%m-%d")
J = lambda p: json.loads(Path(p).read_text()) if Path(p).exists() else None


def add(m, n):
    y, k = map(int, m.split("-")); i = y * 12 + k - 1 + n
    return f"{i // 12}-{i % 12 + 1:02d}"


def rd(x, d=2):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), d)


MN = "January February March April May June July August September October November December".split()
span = lambda a, b: f"{MN[int(a[5:]) - 1]}–{MN[int(b[5:]) - 1]} {b[:4]}" if a[:4] == b[:4] else f"{MN[int(a[5:]) - 1]} {a[:4]}–{MN[int(b[5:]) - 1]} {b[:4]}"


def write(name, obj):
    obj["generated"] = GEN
    (D / name).write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False))
    print(name, (D / name).stat().st_size)


# ---------- production ----------
class Issues:
    def __init__(s, V):
        s.V, s.c = V, {}

    def get(s, v, k):
        if (v, k) not in s.c:
            a = s.V[v]["s"].get(k) if v in s.V else None
            s.c[v, k] = {add(s.V[v]["start"], i): x for i, x in enumerate(a)} if a else {}
        return s.c[v, k]

    def actual(s, k, m):
        for n in (4, 3):
            x = s.get(add(m, n), k).get(m)
            if x is not None:
                return x
        return None


def misses(I, k, h, upto=None):
    """Past misses (actual / forecast - 1) of the monthly outlook for series k, h months after issue, known by `upto`."""
    out = []
    for v in I.V:
        m = add(v, h)
        if upto and add(m, 4) > upto:
            continue
        x, a = I.get(v, k).get(m), I.actual(k, m)
        if x and a is not None:
            out.append((v, a / x - 1))
    return out


def desk_path(I, k, cur, months, issue, adjust):
    """Desk estimate and likely range from the issue month on. `adjust`: shift by the outlook's recent habit."""
    est, lo, hi = {}, {}, {}
    hs = {}
    for h in range(0, 13):
        e = misses(I, k, h, issue)
        v = [x for _, x in e]
        if len(v) < 24:
            continue
        shift = 0.5 * float(np.mean(v[-24:])) if adjust else 0.0
        res = np.array(v) - shift
        hs[h] = (shift, float(np.quantile(np.abs(res[-48:]), .8)))
    if not hs:
        return {}, {}, {}
    H = sorted(hs)
    sm = {h: tuple(np.mean([hs[j][i] for j in H if abs(j - h) <= 1]) for i in (0, 1)) for h in H}
    for m, x in zip(months, cur):
        if m < issue or x is None:
            continue
        h = (int(m[:4]) - int(issue[:4])) * 12 + int(m[5:]) - int(issue[5:])
        s, w = sm[min(h, H[-1])]
        e = x * (1 + s)
        est[m], lo[m], hi[m] = rd(e, 3), rd(e * (1 - w), 3), rd(e * (1 + w), 3)
    return est, lo, hi


BASIN = {"AP": "Appalachia", "PM": "Permian", "HA": "Haynesville", "EF": "Eagle Ford", "BK": "Bakken", "R48": "Rest of Lower 48"}


def production():
    S, V = J(R / "steo.json"), J(R / "vintages.json")
    M, X, iss, hist = S["months"], S["data"], S["issue"], S["hist"]
    I = Issues(V)
    at = lambda k, m: X[k][M.index(m)] if k in X and m in M else None
    yr = lambda k, y, src=None: (lambda a: rd(np.mean(a), 3) if len(a) == 12 else None)([v for m, v in (src or dict(zip(M, X.get(k, [])))).items() if m[:4] == str(y) and v is not None])
    # annual revisions use the months the earlier issue shares with this one, so the history months do not blur the change
    def rev(k, y, back):
        o = I.get(add(iss, -back), k)
        a = [(at(k, m), o[m]) for m in (f"{y}-{i:02d}" for i in range(1, 13)) if m in o and at(k, m) is not None and o[m] is not None]
        return rd(np.mean([p - q for p, q in a]), 3) if len(a) >= 3 else None
    y0 = int(iss[:4]); Y = [y0 - 1, y0, y0 + 1]
    if int(iss[5:]) == 1:
        Y = [y0 - 1, y0, y0 + 1]
    rows = [("CL", "COPRPUS", "US crude oil", "mb/d"), ("CL", "COPRPM", "  Permian", "mb/d"), ("CL", "PAPRPGLF", "  Federal Gulf", "mb/d"), ("NG", "NGPRPUS", "US dry gas", "Bcf/d"),
            ("NG", "NGMPAP", "  Appalachia (marketed)", "Bcf/d"), ("NG", "NGMPPM", "  Permian (marketed)", "Bcf/d"), ("NG", "NGMPHA", "  Haynesville (marketed)", "Bcf/d"),
            ("NG", "NGEXPUS_LNG", "LNG exports", "Bcf/d"), ("NG", "NGTCPUS", "US gas consumption", "Bcf/d"),
            ("CL", "PAPR_WORLD", "World liquids supply", "mb/d"), ("CL", "PATC_WORLD", "World liquids demand", "mb/d"),
            ("CL", "WTIPUUS", "WTI", "$/bbl"), ("CL", "BREPUUS", "Brent", "$/bbl"), ("NG", "NGHHUUS", "Henry Hub", "$/MMBtu")]
    table = [{"g": g, "name": n, "unit": u, "y": [yr(k, y) for y in Y], "rev1": rev(k, Y[2], 1), "rev3": rev(k, Y[2], 3), "rev1_now": rev(k, Y[1], 1)} for g, k, n, u in rows if k in X]
    lines = {}
    for key, k, adj in (("crude", "COPRPUS", False), ("gas", "NGPRPUS", True), ("lng", "NGEXPUS_LNG", False)):
        est, lo, hi = desk_path(I, k, X[k], M, iss, adj)
        old = {n: I.get(add(iss, -n), k) for n in (1, 12)}
        lines[key] = {"now": [rd(v, 3) for v in X[k]], "prev": [rd(old[1].get(m), 3) if m >= add(iss, -1) else None for m in M],
                      "yago": [rd(old[12].get(m), 3) if m >= add(iss, -12) else None for m in M],
                      "est": [est.get(m) for m in M], "lo": [lo.get(m) for m in M], "hi": [hi.get(m) for m in M],
                      "est_y": yr(None, Y[2], est) if adj else None, "eia_y": yr(k, Y[2]), "adjusted": adj}
    basins = {}
    for f, pre in (("oil", "COPR"), ("gas", "NGMP")):
        tot = {m: sum(x for x in (at(pre + b, m) for b in BASIN) if x) for m in M}
        extra = [("PAPRPGLF", "Federal Gulf"), ("PAPRPAK", "Alaska")] if f == "oil" else [("NGMPPGLF", "Federal Gulf"), ("NGMPPAK", "Alaska")]
        L = [(pre + b, n) for b, n in BASIN.items()] + extra
        us = "COPRPUS" if f == "oil" else "NGMPPUS"
        end = M[-1]
        out = []
        for k, n in L:
            if k not in X:
                continue
            q = lambda e: (lambda a: float(np.mean(a)) if a else None)([at(k, add(e, -i)) for i in range(3) if at(k, add(e, -i)) is not None])
            a, b, c = q(hist), q(add(hist, -12)), q(end)
            if a is None:
                continue
            out.append({"name": n, "now": rd(a, 2), "yoy": rd(a - b, 2) if b is not None else None, "end": rd(c, 2), "chg": rd(c - a, 2) if c is not None else None,
                        "share": rd(100 * at(k, hist) / at(us, hist), 1), "series": [rd(v, 3) for v in X[k]]})
        out.sort(key=lambda r: -r["now"])
        basins[f] = out
    drill = []
    for b, n in BASIN.items():
        g = lambda p, m=hist: (lambda v: v if v else None)(at(p + b, m))
        ya = add(hist, -12)
        nc = [g("NWC", add(hist, -i)) for i in range(3)]
        nc = [x for x in nc if x]
        drill.append({"name": n, "rigs": rd(g("RIGS"), 0), "rigs_ya": rd(g("RIGS", ya), 0), "drilled": rd(g("NWD"), 0), "done": rd(g("NWC"), 0), "done_ya": rd(g("NWC", ya), 0),
                      "ducs": rd(g("DUCS"), 0), "ducs_ya": rd(g("DUCS", ya), 0), "duc_months": rd(g("DUCS") / np.mean(nc), 1) if g("DUCS") and nc else None,
                      "oil_rig": rd(g("CONWR") and g("CONWR") * 1000, 0), "oil_rig_ya": rd(g("CONWR", ya) and g("CONWR", ya) * 1000, 0), "gas_rig": rd(g("NGNWR"), 1), "gas_rig_ya": rd(g("NGNWR", ya), 1)})
    hx = [m for m in M if m <= hist]
    tot = lambda p: [rd(sum(X[p + b][i] or 0 for b in BASIN), 0) for i in range(len(hx))]
    act = {"months": hx, "rigs": tot("RIGS"), "ducs": tot("DUCS"), "done": tot("NWC"), "drilled": tot("NWD")}
    W = None
    if "COPR_OPEC" in X:
        q3 = lambda k, e: (lambda a: float(np.mean(a)) if a else None)([at(k, add(e, -i)) for i in range(3) if at(k, add(e, -i)) is not None])
        names = {"COPR_SA": "Saudi Arabia (crude)", "COPR_RS": "Russia (crude)", "COPR_IZ": "Iraq (crude)", "COPR_IR": "Iran (crude)", "PAPR_TC": "UAE (liquids)", "COPR_KU": "Kuwait (crude)", "COPR_KZ": "Kazakhstan (crude)",
                 "COPR_VE": "Venezuela (crude)", "COPR_LY": "Libya (crude)", "COPR_NI": "Nigeria (crude)", "PAPR_CA": "Canada (liquids)", "PAPR_BR": "Brazil (liquids)", "PAPR_GY": "Guyana (liquids)", "PAPR_AR": "Argentina (liquids)", "PAPR_NO": "Norway (liquids)"}
        prod = [{"name": n, "now": rd(q3(k, hist), 2), "yoy": rd(q3(k, hist) - q3(k, add(hist, -12)), 2)} for k, n in names.items() if k in X and q3(k, hist) and q3(k, add(hist, -12)) is not None]
        W = {"supply": [rd(v) for v in X["PAPR_WORLD"]], "demand": [rd(v) for v in X["PATC_WORLD"]], "spare": [rd(v) for v in X.get("COPS_OPEC", [])], "outage": [rd(v) for v in X.get("PADI_OPEC", [])],
             "producers": sorted(prod, key=lambda r: -r["now"]), "opecplus": rd(q3("COPR_OPECPLUS", hist)) if "COPR_OPECPLUS" in X else None,
             "spare_now": rd(at("COPS_OPEC", hist)), "spare_ya": rd(at("COPS_OPEC", add(hist, -12)))}
        q = lambda k, y, a: np.mean([at(k, f"{y}-{i:02d}") for i in a])
        W["build"] = [[f"{y} {'H1' if a[0] == 1 else 'H2'}", rd(q("PAPR_WORLD", y, a) - q("PATC_WORLD", y, a), 1)] for y in Y for a in (range(1, 7), range(7, 13))]
    st = X.get("NGWGPUS")
    storage = None
    if st:
        A = [{"y": y, "mar": rd(at("NGWGPUS", f"{y}-03"), 0), "oct": rd(at("NGWGPUS", f"{y}-10"), 0)} for y in range(int(M[0][:4]), int(M[-1][:4]) + 1)]
        o = I.get(add(iss, -1), "NGWGPUS")
        storage = {"path": [rd(v, 0) for v in st], "ends": A, "rev_mar": rd(at("NGWGPUS", f"{Y[2]}-03") - o[f"{Y[2]}-03"], 0) if f"{Y[2]}-03" in o else None}
    g, c = lines["gas"], lines["crude"]
    T = {r["name"].strip(): r for r in table}
    sg = lambda v, d=1: f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v):.{d}f}"
    def say(kind):
        r = T["US crude oil" if kind == "oil" else "US dry gas"]; u = r["unit"]; B = basins[kind]
        top = max(B, key=lambda b: b["chg"] or -9); low = min(B, key=lambda b: b["chg"] if b["chg"] is not None else 9)
        s = [f"EIA sees {r['name'].strip()} at {r['y'][1]:.1f} {u} in {Y[1]} and {r['y'][2]:.1f} in {Y[2]} ({sg(r['y'][2] - r['y'][1])} {u}); the {Y[2]} figure {'is unchanged from' if abs(r['rev1'] or 0) < .01 else 'changed ' + sg(r['rev1'], 2) + ' from'} last month's outlook."]
        s.append(f"Growth to the end of {M[-1][:4]} comes mainly from {top['name']} ({sg(top['chg'])} {u}); {low['name']} {'falls' if low['chg'] < 0 else 'adds least'} ({sg(low['chg'])}).")
        if kind == "gas" and g["est_y"]:
            s.append(f"The desk's estimate for {Y[2]} is {g['est_y']:.1f} Bcf/d, {sg(g['est_y'] - g['eia_y'])} against EIA.")
        us = [d for d in drill if d["rigs"]]
        rg, ry = sum(d["rigs"] for d in us), sum(d["rigs_ya"] or 0 for d in us)
        du, dy = sum(d["ducs"] or 0 for d in us), sum(d["ducs_ya"] or 0 for d in us)
        s.append(f"Lower 48 rigs {rg:.0f} against {ry:.0f} a year ago; drilled-but-uncompleted wells {du:,.0f} against {dy:,.0f}.")
        return s
    write("production.json", {"issue": iss, "hist": hist, "months": M, "years": Y, "table": table, "lines": lines, "basins": basins, "drill": drill, "activity": act, "world": W, "storage": storage,
                              "read": {"NG": say("gas"), "CL": say("oil")}})
    return S


# ---------- LNG ----------
T = {  # project name start: (terminal, export point code, lat, lon)
    "Sabine Pass": ("Sabine Pass", "YSPL", 29.746, -93.873), "Cove Point": ("Cove Point", "YCPT", 38.39, -76.41), "Elba": ("Elba Island", "YELBA", 32.08, -81.0),
    "Corpus Christi": ("Corpus Christi", "YCRP", 27.89, -97.26), "Cameron": ("Cameron", "YCAM", 30.05, -93.33), "Freeport": ("Freeport", "YFPT", 28.94, -95.31),
    "Calcasieu Pass": ("Calcasieu Pass", "YCCPL", 29.77, -93.34), "Plaquemines": ("Plaquemines", "YPLAQ", 29.5, -89.7), "Golden Pass": ("Golden Pass", "YGPT", 29.76, -93.93),
    "Port Arthur": ("Port Arthur", None, 29.80, -93.95), "Rio Grande": ("Rio Grande", None, 26.0, -97.27), "Woodside": ("Woodside Louisiana", None, 30.11, -93.28),
    "Venture Global CP2": ("CP2", None, 29.76, -93.35), "Commonwealth": ("Commonwealth", None, 29.77, -93.35), "Delfin": ("Delfin (offshore)", None, 29.1, -93.5),
    "Lake Charles": ("Lake Charles", None, 30.12, -93.29), "Texas LNG": ("Texas LNG", None, 26.03, -97.23), "Gulf LNG": ("Gulf LNG", None, 30.32, -88.5), "Alaska": ("Alaska LNG", None, 60.68, -151.4)}
STEP = {"commercial": 3, "commissioning": 2, "under": 1}


def term(name):
    return next((v for k, v in T.items() if name.startswith(k)), (name, None, None, None))


def start(x):
    """'2016-02-01', 2027, '2H2026' -> (sort key yyyy.x, label)"""
    s = str(x or "")
    if re.match(r"\d{4}-\d{2}", s):
        return s[:7], int(s[:4])
    m = re.match(r"([12])H\s*(\d{4})", s)
    if m:
        return f"{m[2]}-{'06' if m[1] == '1' else '12'}", int(m[2])
    m = re.match(r"(\d{4})", s)
    return (f"{m[1]}-12", int(m[1])) if m else (None, None)


def lng(S):
    L, E = J(R / "lng_capacity.json"), J(ROOT / "data" / "energy" / "geo" / "raw" / "eia.json") or {}
    act = defaultdict(lambda: defaultdict(float))
    for p, da, an, desc, u, v in E.get("us_lng_poe", []):
        if not da.startswith("NUS") and not da.endswith("Z00"):      # Z00 rows are totals
            act[da.split("-", 1)[0]][p] += (v or 0) / 1000
    per = sorted({m for a in act.values() for m in a})
    days = lambda m: monthrange(int(m[:4]), int(m[5:]))[1]
    by, tr = {}, []
    note = lambda s: re.sub(r"(?<=[a-z0-9])[A-Z]$|(?<=LNG)[A-Z]$|(?<=TBA)[A-Z]$", "", s or "").strip()         # footnote letters glued to the text
    for t in L["trains"]:
        nm, code, lat, lon = term(t["project"])
        stg = next((v for k, v in STEP.items() if (t["status"] or "").lower().startswith(k)), 1)
        k, y = start(t["in_service"])
        pk = t["peak"] or t["base"]
        tr.append({"project": t["project"], "train": note(str(t["train"])), "base": t["base"], "peak": pk, "stage": stg, "start": k, "when": str(t["in_service"] or "")[:7], "year": y, "op": t["operator"]})
        b = by.setdefault(nm, {"name": nm, "code": code, "lat": lat, "lon": lon, "state": t["state"], "op": t["operator"], "base": 0, "peak": 0, "ramp": 0, "uc": 0, "next": None})
        if stg == 3 or stg == 2:
            b["base"] += t["base"]; b["peak"] += pk
            if stg == 2: b["ramp"] += pk
        else:
            b["uc"] += pk
            b["next"] = min(b["next"] or "9", k or "9")
    last3 = per[-3:]; ya3 = [add(m, -12) for m in last3]
    for b in by.values():
        a = act.get(b["code"], {})
        r = lambda ms: sum(a.get(m, 0) for m in ms) / sum(days(m) for m in ms)
        if b["code"] and a:
            b["flow"], b["flow_ya"], b["use"] = rd(r(last3)), rd(r(ya3)), rd(100 * r(last3) / b["peak"], 0) if b["peak"] else None
            b["series"] = [rd(a.get(m, 0) / days(m), 2) for m in per[-36:]]
        for k in ("base", "peak", "ramp", "uc"):
            b[k] = rd(b[k])
    terms = sorted(by.values(), key=lambda b: (-(b["peak"] or 0), b["next"] or "9"))
    # capacity by month (trains that have started, at peak) against EIA's export path
    M = [m for m in S["months"] if m >= "2022-01"]
    X = S["data"].get("NGEXPUS_LNG") or []
    cap = [rd(sum(t["peak"] for t in tr if t["start"] and t["start"] <= m)) for m in M]
    base = [rd(sum(t["base"] for t in tr if t["start"] and t["start"] <= m)) for m in M]
    exp = [rd(X[S["months"].index(m)]) for m in M]
    adds = defaultdict(lambda: [0, 0, []])
    for t in tr:
        if t["year"]:
            a = adds[t["year"]]; a[0] += t["base"]; a[1] += t["peak"]
            if term(t["project"])[0] not in a[2]: a[2].append(term(t["project"])[0])
    yrs = [{"year": y, "base": rd(a[0]), "peak": rd(a[1]), "what": a[2]} for y, a in sorted(adds.items())]
    on = rd(sum(t["peak"] for t in tr if t["stage"] >= 2)); onb = rd(sum(t["base"] for t in tr if t["stage"] >= 2)); uc = rd(sum(t["peak"] for t in tr if t["stage"] == 1))
    fl = rd(sum(sum(a.get(m, 0) for m in last3) for a in act.values()) / sum(days(m) for m in last3))
    ap = [{"project": note(a["project"]), "op": a["operator"], "trains": a["trains"], "bcfd": rd(a["bcfd"]), "state": a["state"], "status": note(a["status"]),
           "lat": term(a["project"])[2], "lon": term(a["project"])[3]} for a in L["approved"]]
    nxt = [t for t in tr if t["stage"] == 1 and t["year"] and t["year"] <= int(S["issue"][:4]) + 1]
    hist, iss = S["hist"], S["issue"]
    lastm = M[-1]
    q4 = [exp[M.index(add(lastm, -i))] for i in range(3)]
    read = [f"Operating terminals can load {on:.1f} Bcf/d at peak ({onb:.1f} at nameplate) and exported {fl:.1f} Bcf/d in {span(last3[0], last3[-1])}, {100 * fl / on:.0f}% of peak.",
            f"Another {uc:.1f} Bcf/d is under construction, {sum(t['peak'] for t in nxt):.1f} of it due by the end of {int(iss[:4]) + 1} ({', '.join(dict.fromkeys(term(t['project'])[0] for t in nxt))}).",
            f"EIA has exports reaching {np.mean(q4):.1f} Bcf/d in the last quarter of {lastm[:4]}, {np.mean(q4) - np.mean(exp[M.index(hist) - 2:M.index(hist) + 1]):+.1f} on the latest three months."]
    idle = [b for b in terms if b.get("use") is not None and b["peak"] >= 0.5 and b["use"] < 75]
    if idle:
        read.append("Running below three-quarters of peak: " + ", ".join(f"{b['name']} {b['use']:.0f}%" + (" (new trains still ramping up)" if b["ramp"] else "") for b in idle) + ".")
    write("lng.json", {"released": L["released"], "through": per[-1], "months": M, "capacity": cap, "base": base, "exports": exp, "hist": hist, "years": yrs, "terminals": terms, "trains": tr, "approved": ap,
                       "use_months": per[-36:], "read": read, "totals": {"peak": on, "base": onb, "uc": uc, "flow": fl, "approved": rd(sum(a["bcfd"] for a in ap))}, "file": L["file"]})


# ---------- pipelines ----------
OPENST = {"Construction": 4, "Requested In Service": 5, "Part Completed": 5, "Approved": 3, "Applied": 2, "Pre-applied": 1, "Announced": 1}
PERM = ["Blackcomb", "Hugh Brinson", "Gulf Coast Express Exp", "Eiger Express", "Desert Southwest", "Solitude", "West Texas Express", "Saguaro Connector"]


def pipelines(S):
    G, Q, C = J(R / "gas_projects.json"), J(R / "liquids_projects.json"), J(R / "state_capacity.json")
    n = lambda x: x if isinstance(x, (int, float)) else 0
    yy = lambda p: int(p["year"]) if str(p["year"] or "").isdigit() and int(p["year"]) > 2000 else None
    def use(p):
        t = f"{p['served'] or ''} {p['notes'] or ''} {p['name']}"
        if re.search(r"\bLNG\b|liquefaction", f"{p['served'] or ''} {p['name']}") or (not p["served"] and re.search(r"LNG (terminal|export|facilit)|feed ?gas", t)): return "LNG"
        if p["to"] == "MX" or p["rto"] == "Mexico" or re.search("Mexico industrial", t): return "Mexico"
        if re.search(r"power|electric|data cent", str(p["served"] or ""), re.I) or (not p["served"] and re.search(r"data cent|power plant|generating", t, re.I)): return "Power and data centres"
        if re.search(r"LDC|industrial", str(p["served"] or ""), re.I): return "Utilities and industry"
        return "Basin takeaway and other"
    seen, P = set(), []
    for p in G["projects"]:
        if p["name"].startswith("Saguaro - Border"):      # border crossing of the Saguaro Connector, same gas
            continue
        P.append({"name": p["name"], "op": p["op"], "status": p["status"], "stage": OPENST.get(p["status"], 0), "year": yy(p), "from": p["from"], "to": p["to"], "cap": n(p["cap"]) or None, "miles": n(p["miles"]) or None,
                  "use": use(p), "perm": any(p["name"].startswith(k) for k in PERM), "notes": (p["notes"] or "")[:260], "done": (p["done"] or "")[:7] or None})
    live = [p for p in P if p["stage"]]
    done = [p for p in P if p["status"] == "Completed"]
    k = lambda v: rd(v / 1000, 1)
    y0 = int(S["issue"][:4])
    years = []
    for y in range(y0, y0 + 6):
        a = [p for p in live if p["year"] == y and p["cap"] and p["cap"] > 0]
        d = [p for p in done if (p["done"] or str(p["year"]))[:4] == str(y) and p["cap"] and p["cap"] > 0]
        years.append({"year": y, "done": k(sum(p["cap"] for p in d)), "build": k(sum(p["cap"] for p in a if p["stage"] >= 4)), "approved": k(sum(p["cap"] for p in a if p["stage"] == 3)), "other": k(sum(p["cap"] for p in a if p["stage"] <= 2))})
    uses = defaultdict(lambda: [0, 0, 0])
    for p in live:
        if p["cap"] and p["cap"] > 0:
            u = uses[p["use"]]; u[2] += 1; u[0] += p["cap"]; u[1] += p["cap"] if p["stage"] >= 4 else 0
    uses = sorted(([a, k(v[0]), k(v[1]), v[2]] for a, v in uses.items()), key=lambda r: -r[1])
    X, M = S["data"], S["months"]
    # Permian gas: long-haul lines out of the basin against EIA's production path
    pm = [p for p in P if p["perm"] and (p["stage"] or p["status"] == "Completed")]
    pmp = X.get("NGMPPM")
    q3 = lambda m: float(np.mean([pmp[M.index(add(m, -i))] for i in range(3)]))
    per = {"projects": sorted(pm, key=lambda p: (p["year"] or 9999, -(p["cap"] or 0))), "now": rd(q3(S["hist"]), 1), "end": rd(q3(M[-1]), 1), "end_m": M[-1]} if pmp else None
    hist = [[int(y), k(sum(v.values()))] for y, v in sorted(G["history"].items()) if int(y) >= 2010 and int(y) < int(min((p["year"] or 9999) for p in P if p["status"] == "Completed") if done else 2025)]
    Y = str(C["year"]); Y5 = str(C["year"] - 5)
    reg = [{"from": a.split("|")[0], "to": a.split("|")[1], "cap": k(v.get(Y, 0)), "chg5": k(v.get(Y, 0) - v.get(Y5, 0))} for a, v in C["regions"].items() if "Intra" not in a and v.get(Y, 0) >= 500]
    st = [[*a.split("|"), v.get(Y, 0), v.get(Y, 0) - v.get(Y5, 0), sorted(C["lines"].get(a, {}).items(), key=lambda x: -x[1])[:5]] for a, v in C["states"].items() if v.get(Y, 0) >= 1000 and a.split("|")[0] != a.split("|")[1]]
    st.sort(key=lambda r: -r[2])
    LQ = []
    for p in Q["projects"]:
        y = yy(p)
        if p["status"] == "Canceled" or (p["status"] == "Completed" and (y or 0) < y0 - 1) or p["status"] == "No New Information":
            continue
        LQ.append({"name": p["name"], "op": p["op"], "status": p["status"], "year": y, "q": p["q"], "from": p["from"], "to": p["to"], "prod": p["prod"], "cap": n(p["cap"]) or None, "miles": n(p["miles"]) or None, "notes": (p["notes"] or "")[:260]})
    LQ.sort(key=lambda p: (p["status"] == "On Hold", p["year"] or 9999, p["q"] or "Q9"))
    cs = {}
    for prod in ("CRD", "HGL", "PRD"):
        h = defaultdict(float)
        for p in Q["projects"]:
            if p["prod"] == prod and p["status"] == "Completed" and yy(p):
                h[yy(p)] += n(p["cap"]) / 1000
        cs[prod] = [[y, rd(h.get(y, 0), 0)] for y in range(2010, y0 + 1)]
    bu = sum(p["cap"] or 0 for p in live if p["stage"] >= 4 and (p["cap"] or 0) > 0)
    lngb = sum(p["cap"] or 0 for p in live if p["stage"] >= 4 and p["use"] == "LNG")
    f = lambda v: f"{v / 1000:.1f}"
    E = J(ROOT / "data" / "energy" / "geo" / "raw" / "eia.json") or {}
    fl, cross = defaultdict(dict), defaultdict(float)
    pe = [r for r in E.get("us_pipe_poe", []) if r[5] is not None]
    pers = sorted({r[0] for r in pe})
    for m, da, an, desc, u, v in pe:
        if da in ("NUS-NMX", "NUS-NCA"):
            fl["Mexico" if an == "MEX" else "Canada"][m] = v / 1000 / monthrange(int(m[:4]), int(m[5:]))[1]
        elif not da.startswith("NUS") and m in pers[-3:]:
            cross[desc.split(" Natural Gas")[0].strip(), "Mexico" if an == "MEX" else "Canada"] += v / 1000
    border = [{"to": c, "through": pers[-1], "flow": rd(np.mean([fl[c][m] for m in pers[-3:]])), "flow_ya": rd(np.mean([fl[c].get(add(m, -12), np.nan) for m in pers[-3:]])),
               "cap": rd(sum(v.get(Y, 0) for a, v in C["regions"].items() if a.endswith("|" + c)) / 1000),
               "top": [[a[0], rd(v / sum(monthrange(int(m[:4]), int(m[5:]))[1] for m in pers[-3:]))] for a, v in sorted(cross.items(), key=lambda x: -x[1]) if a[1] == c][:6]} for c in ("Mexico", "Canada") if fl.get(c)]
    read = [f"{f(bu)} Bcf/d of gas pipeline capacity is being built, {f(lngb)} of it feeding LNG terminals (projects overlap where one line feeds another)."]
    if per:
        b = [p for p in per["projects"] if p["stage"] >= 4 and p["year"] and p["year"] <= int(M[-1][:4])]
        l8 = [p for p in per["projects"] if p["stage"] >= 4 and p["year"] and p["year"] > int(M[-1][:4])]
        read.append(f"Permian: {f(sum(p['cap'] or 0 for p in b))} Bcf/d of new long-haul lines is due by the end of {M[-1][:4]} ({', '.join(p['name'].split(' Pipeline')[0].split(' (')[0] for p in b)}) against {per['end'] - per['now']:.1f} Bcf/d of production growth in EIA's outlook: more pipe than new gas, which supports Waha prices"
                    + (f"; {', '.join(p['name'].split(' Pipeline')[0] for p in l8)} adds {f(sum(p['cap'] or 0 for p in l8))} Bcf/d after that." if l8 else "."))
    top = sorted((r for r in reg if r["chg5"]), key=lambda r: -r["chg5"])[:3]
    if top:
        read.append(f"Largest gains in capacity between regions since {Y5}: " + ", ".join(f"{r['from']} to {r['to']} +{r['chg5']:.1f}" for r in top) + " Bcf/d.")
    for b in border:
        if b["to"] == "Mexico":
            read.append(f"Exports to Mexico ran at {b['flow']:.1f} Bcf/d in {span(pers[-3], pers[-1])}, {100 * b['flow'] / b['cap']:.0f}% of the {b['cap']:.1f} Bcf/d of pipe at the border.")
    cr = [p for p in LQ if p["prod"] == "CRD" and p["status"] in ("Construction", "Announced") and p["cap"]]
    rc = [f"Crude lines announced or being built add {sum(p['cap'] for p in cr) / 1000:,.0f} kb/d; the largest are " + ", ".join(f"{p['name'].replace(' Project', '')} ({p['cap'] / 1000:,.0f} kb/d, {p['year'] or 'no date'})" for p in sorted(cr, key=lambda p: -p["cap"])[:3]) + "."]
    held = [p for p in LQ if p["prod"] == "CRD" and p["status"] == "On Hold" and p["cap"]]
    if held:
        rc.append("On hold: " + ", ".join(re.sub(r" \(.*", "", p["name"]) for p in held) + ", all deepwater export ports off Texas." if all(p["to"] == "GM" for p in held) else "On hold: " + ", ".join(p["name"] for p in held) + ".")
    write("pipelines.json", {"gas_released": G["released"], "liq_released": Q["released"], "cap_year": C["year"], "gas": sorted(live + [p for p in done if (p["cap"] or 0) > 0], key=lambda p: (-p["stage"], p["year"] or 9999, -(p["cap"] or 0))),
                             "years": years, "uses": uses, "permian": per, "history": hist, "regions": sorted(reg, key=lambda r: -r["cap"]), "states": st, "liquids": LQ, "liq_history": cs, "border": border, "read": {"NG": read, "CL": rc}})


if __name__ == "__main__":
    S = production()
    lng(S)
    pipelines(S)
