#!/usr/bin/env python3
"""EIA outlook and infrastructure files for the energy desk. All are open downloads (no API key):
- Short-Term Energy Outlook workbook, current and archived issues (production by basin, rigs, wells, LNG exports, balances)
- US liquefaction capacity (quarterly), natural gas pipeline projects, liquids pipeline projects, state-to-state capacity
Writes data/energy/outlook/raw/*.json; models/energy_outlook.py builds the page file.

A file is only rewritten when a complete new copy was read, so a failed download keeps the previous one.
"""
import io, json, re, sys, time, warnings
from datetime import date, datetime
from pathlib import Path
import requests, openpyxl

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "energy" / "outlook" / "raw"
H = {"User-Agent": "Mozilla/5.0 (BMR-Com research; github actions)"}
W = "https://www.eia.gov"
MON = "jan feb mar apr may jun jul aug sep oct nov dec".split()
BAS = ["AP", "BK", "EF", "HA", "PM", "R48"]
SERIES = (["COPRPUS", "PAPR48NGOM", "PAPRPGLF", "PAPRPAK", "NGPRPUS", "NGMPPUS", "NGMP48NGOM", "NGMPPGLF", "NGMPPAK", "NGEXPUS_LNG", "NGEXPUS_PIPE",
           "NGIMPUS_PIPE", "NGTCPUS", "NGRCPUS", "NGCCPUS", "NGINX", "NGEPCON", "NGWGPUS", "COSXPUS", "DFPSPUS", "MGTSPUS", "CORIPUS",
           "PAPR_WORLD", "PATC_WORLD", "PAPR_OPECPLUS", "COPR_OPECPLUS", "COPR_OPEC", "COPC_OPEC", "COPS_OPEC", "PADI_OPEC", "COPR_SA", "COPR_RS",
           "COPR_IR", "COPR_IZ", "COPR_KU", "COPR_KZ", "COPR_VE", "COPR_LY", "COPR_NI", "PAPR_BR", "PAPR_GY", "PAPR_CA", "PAPR_AR", "PAPR_TC", "PAPR_NO",
           "T3_STCHANGE_WORLD", "PASC_OECD_T3", "WTIPUUS", "BREPUUS", "NGHHUUS", "ZWHDPUS", "ZWCDPUS"]
          + [p + b for p in ("COPR", "NGMP", "RIGS", "NWD", "NWC", "DUCS", "CONWR", "NGNWR", "COEOP", "NGEOP", "CONW", "NGNW") for b in BAS])
HEAD = ["COPRPUS", "PAPR48NGOM", "PAPRPGLF", "COPRPM", "COPRBK", "COPREF", "NGPRPUS", "NGMPPUS", "NGMPAP", "NGMPPM", "NGMPHA", "NGEXPUS_LNG", "NGWGPUS",
        "NGTCPUS", "COSXPUS", "PAPR_WORLD", "PATC_WORLD", "WTIPUUS", "BREPUUS", "NGHHUUS"]
FIRST = (2019, 1)


def get(url, tries=3):
    for i in range(tries):
        try:
            r = requests.get(url, headers=H, timeout=120)
            if r.status_code == 200:
                return r
            print("  HTTP", r.status_code, url)
            if r.status_code in (403, 404):
                return None
        except Exception as e:
            print("  err", type(e).__name__, url)
        time.sleep(4 * (i + 1))
    return None


def book(url):
    r = get(url)
    if r is None or r.content[:2] != b"PK":
        return None
    return openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)


def clean(v):
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, float):
        return round(v, 5)
    return re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v


def rows(ws):
    return [[clean(c) for c in r] for r in ws.iter_rows(values_only=True)]


def released(wb):
    for r in rows(wb[wb.sheetnames[0]]):
        for i, c in enumerate(r):
            if isinstance(c, str) and re.match(r"release date", c, re.I):
                return next((x for x in r[i + 1:] if x), None)
    return None


def save(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(obj, separators=(",", ":")))
    print("  wrote", name, (OUT / name).stat().st_size)


# ---------- STEO ----------
def steo(url, want):
    """{issue 'YYYY-MM', last_hist, months, units, data{id:[values]}} from one STEO workbook."""
    wb = book(url)
    if wb is None:
        return None
    issue = hist = months = None
    for r in rows(wb["Dates"]):
        t = " ".join(str(x) for x in r[:3] if x)
        if t.startswith("Forecast Month"):
            m = next((re.match(r"(\w+) (\d{4})", x) for x in r if isinstance(x, str) and re.match(r"\w+ \d{4}$", x)), None)
            issue = f"{m[2]}-{MON.index(m[1][:3].lower()) + 1:02d}" if m else None
        if t.startswith("Last Historical Month"):
            hist = next((int(x) for x in r[1:] if isinstance(x, (int, float))), None)
        if any(isinstance(x, str) and "DATEX" in x for x in r[:3]):
            months = [int(x) for x in r[2:] if isinstance(x, (int, float)) and x > 190001]
    if not (issue and months):
        print("  no dates in", url)
        return None
    n = len(months)
    w, data, unit = set(want), {}, {}
    for s in wb.sheetnames:
        if s in ("Dates", "Contents"):
            continue
        for r in rows(wb[s]):
            k = r[0].strip().upper() if r and isinstance(r[0], str) else None   # world tables use lower-case ids
            if k in w and (k not in data):
                v = [x if isinstance(x, (int, float)) else None for x in (r[2:2 + n] + [None] * n)[:n]]
                if sum(x is not None for x in v) > n // 3:
                    data[k] = v
                    unit[k] = r[1]
    return {"issue": issue, "hist": f"{str(hist)[:4]}-{str(hist)[4:]}" if hist else None, "months": [f"{str(m)[:4]}-{str(m)[4:]}" for m in months], "units": unit, "data": data}


def do_steo():
    cur = steo(f"{W}/outlooks/steo/xls/STEO_m.xlsx", SERIES)
    if cur and len(cur["data"]) > 60:
        print("  current", cur["issue"], len(cur["data"]), "series; missing", [s for s in SERIES if s not in cur["data"]])
        save("steo.json", cur)
    p = OUT / "vintages.json"
    V = json.loads(p.read_text()) if p.exists() else {}
    V = {k: v for k, v in V.items() if v.get("v") == 2}        # layout version
    y, m = FIRST
    t = date.today()
    new = 0
    while (y, m) <= (t.year, t.month):
        k = f"{y}-{m:02d}"
        if k not in V:
            d = steo(f"{W}/outlooks/steo/archives/{MON[m - 1]}{y % 100:02d}_base.xlsx", HEAD)
            if d is None and cur and cur["issue"] == k:
                d = cur
            if d and d["issue"] == k:
                i0 = max(0, d["months"].index(k) - 4) if k in d["months"] else 0   # four months back: the latest estimates of history
                V[k] = {"v": 2, "start": d["months"][i0], "hist": d["hist"], "s": {s: d["data"][s][i0:] for s in HEAD if s in d["data"]}}
                new += 1
            else:
                print("  no vintage", k, d and d["issue"])
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    if new:
        for v in V.values():
            v["s"] = {s: [None if x is None else float(f"{x:.5g}") for x in a] for s, a in v["s"].items()}
        save("vintages.json", dict(sorted(V.items())))
    print("  vintages", len(V), "new", new)


# ---------- capacity and projects ----------
def table(ws, key, nhead=1):
    """Rows as dicts under the header row whose first cells contain `key`."""
    R = rows(ws)
    h = next((i for i, r in enumerate(R) if any(isinstance(c, str) and c.lower() == key.lower() for c in r)), None)
    if h is None:
        return [], []
    head = [str(c) if c is not None else "" for c in R[h]]
    return head, [r for r in R[h + nhead:] if any(c not in (None, "") for c in r)]


def newest(page, pat):
    r = get(page)
    if r is None:
        return None
    L = re.findall(r'href="([^"]*' + pat + r'[^"]*\.xlsx)"', r.text, re.I)
    return (W + L[0] if L[0].startswith("/") else L[0]) if L else None


def sheet(wb, pat):
    return next((wb[s] for s in wb.sheetnames if re.search(pat, s, re.I)), None)


def do_lng():
    u = newest(f"{W}/naturalgas/data.php", "liquefactioncapacity")
    wb = u and book(u)
    if not wb:
        return print("  LNG capacity not read")
    num = lambda x: x if isinstance(x, (int, float)) else None
    hd, R = table(sheet(wb, "existing"), "Project name", 2)
    col = lambda k: next((i for i, c in enumerate(hd) if re.search(k, c, re.I)), None)      # columns move between quarters
    cs = {n: col(k) for n, k in dict(base="baseload", peak="peak name", status="project status", in_service="in-service", commercial="commercial service", state="location", operator="operator").items()}
    print("  columns", cs)
    ex = [{"project": r[0], "train": r[1], **{n: (num(r[i]) if n in ("base", "peak") else r[i]) if i is not None else None for n, i in cs.items()}} for r in R if r[0] and num(r[2])]
    hd2, R2 = table(sheet(wb, "approved"), "Project name", 2)
    ap = [{"project": r[0], "operator": r[1], "trains": num(r[4]), "bcfd": num(r[5]), "status": r[7], "state": r[8]} for r in R2 if r[0] and num(r[5])]
    notes = [r[0] for r in rows(sheet(wb, "existing")) if r and isinstance(r[0], str) and not num(r[2] if len(r) > 2 else None)][:20]
    print("  LNG", u.rsplit("/", 1)[1], len(ex), "trains", len(ap), "approved")
    if len(ex) > 15:
        save("lng_capacity.json", {"file": u, "released": released(wb), "trains": ex, "approved": ap, "notes": notes})


def do_gas():
    u = newest(f"{W}/naturalgas/data.php", "NaturalGasPipelineProjects") or f"{W}/naturalgas/pipelines/EIA-NaturalGasPipelineProjects.xlsx"
    wb = book(u)
    if not wb:
        return print("  gas projects not read")
    def pull(ws):
        hd, R = table(ws, "Project Name")
        ix = {re.sub(r"[^a-z]", "", c.lower()): i for i, c in enumerate(hd)}
        g = lambda r, k: next((r[i] for c, i in ix.items() if c.startswith(k) and i < len(r)), None)
        return [{"name": g(r, "projectname"), "op": g(r, "pipelineoperator"), "type": g(r, "projecttype"), "status": g(r, "status"), "done": g(r, "completeddate"),
                 "year": g(r, "yearinservice"), "from": g(r, "begstate"), "to": g(r, "endstate"), "rfrom": g(r, "begregion"), "rto": g(r, "endregion"), "cost": g(r, "cost"),
                 "miles": g(r, "miles"), "cap": g(r, "additionalcapacity"), "notes": g(r, "notes"), "served": g(r, "demandserved"), "upd": g(r, "lastupdated")} for r in R if g(r, "projectname")]
    P = pull(sheet(wb, r"pipeline projects"))
    Hs = pull(sheet(wb, r"historical"))
    hist = {}
    for p in Hs:                               # 1996-2024: completed additions by year and end region only
        y = str(p["done"] or p["year"] or "")[:4]
        if p["status"] == "Completed" and y.isdigit() and isinstance(p["cap"], (int, float)):
            k = p["rto"] or "?"
            hist.setdefault(y, {}); hist[y][k] = round(hist[y].get(k, 0) + p["cap"])
    print("  gas projects", len(P), "history years", len(hist))
    if len(P) > 40:
        save("gas_projects.json", {"file": u, "released": released(wb), "projects": P, "history": hist})


def do_liquids():
    wb = book(f"{W}/petroleum/xls/EIA_LiqPipProject.xlsx")
    if not wb:
        return print("  liquids projects not read")
    hd, R = table(sheet(wb, "pipeline_projects"), "Project Name")
    ix = {c.strip().lower(): i for i, c in enumerate(hd)}
    g = lambda r, k: r[ix[k]] if k in ix and ix[k] < len(r) else None
    P = [{"name": g(r, "project name"), "op": g(r, "project developer(s)"), "type": g(r, "project type"), "status": g(r, "status"), "year": g(r, "start year"), "q": g(r, "start quarter"),
          "from": g(r, "beg_state"), "to": g(r, "end_state"), "rfrom": g(r, "beg_region"), "rto": g(r, "end_region"), "miles": g(r, "miles"), "prod": g(r, "product type"),
          "detail": g(r, "product detail"), "cap": g(r, "added capacity"), "notes": g(r, "notes")} for r in R if g(r, "project name")]
    print("  liquids projects", len(P))
    if len(P) > 100:
        save("liquids_projects.json", {"file": f"{W}/petroleum/xls/EIA_LiqPipProject.xlsx", "released": released(wb), "projects": P})


def do_states():
    u = newest(f"{W}/naturalgas/data.php", "StatetoStateCapacity") or f"{W}/naturalgas/pipelines/EIA-StatetoStateCapacity.xlsx"
    p = OUT / "state_capacity.json"
    if p.exists() and json.loads(p.read_text()).get("file") == u:
        return print("  state capacity unchanged")          # yearly file
    wb = book(u)
    if not wb:
        return print("  state capacity not read")
    hd, R = table(sheet(wb, r"state2state|pipeline state"), "Pipeline")
    ix = {re.sub(r"[^a-z]", "", c.lower()): i for i, c in enumerate(hd)}
    c = {k: next(i for n, i in ix.items() if n.startswith(v)) for k, v in
         dict(y="year", p="pipeline", rf="regionfrom", rt="regionto", sf="statefrom", st="stateto", cap="capacity").items()}
    reg, st, line = {}, {}, {}
    ys = sorted({int(r[c["y"]]) for r in R if isinstance(r[c["y"]], (int, float))})
    keep = {ys[-1], ys[-2], ys[-6], ys[-11]}
    for r in R:
        y, v = r[c["y"]], r[c["cap"]]
        if not isinstance(y, (int, float)) or not isinstance(v, (int, float)):
            continue
        y = int(y)
        if y >= ys[-1] - 15 and r[c["rf"]] != r[c["rt"]]:
            k = f'{r[c["rf"]]}|{r[c["rt"]]}'
            reg.setdefault(k, {}); reg[k][y] = round(reg[k].get(y, 0) + v)
        if y in keep:
            k = f'{r[c["sf"]]}|{r[c["st"]]}'
            st.setdefault(k, {}); st[k][y] = round(st[k].get(y, 0) + v)
        if y == ys[-1]:
            k = f'{r[c["sf"]]}|{r[c["st"]]}'
            line.setdefault(k, {}); line[k][r[c["p"]]] = round(line[k].get(r[c["p"]], 0) + v)
    print("  state capacity", ys[-1], len(st), "pairs")
    if len(st) > 80:
        save("state_capacity.json", {"file": u, "year": ys[-1], "regions": reg, "states": st, "lines": line})


if __name__ == "__main__":
    steps = {"steo": do_steo, "lng": do_lng, "gas": do_gas, "liquids": do_liquids, "states": do_states}
    bad = []
    for k in (sys.argv[1:] or steps):
        print("==", k, flush=True)
        try:
            steps[k]()
        except Exception as e:
            bad.append(k); print("  FAILED", type(e).__name__, str(e)[:300], flush=True)
    st = OUT / "status.json"
    OUT.mkdir(parents=True, exist_ok=True)
    st.write_text(json.dumps({"run": datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ"), "failed": bad}))
