"""Rice trade detail: US imports and exports by type and country (US Census data from USDA's trade service, HS 1006, monthly) and the export price quotes USDA prints
each month in "Grain: World Markets and Trade" (US, Thai, Vietnamese, Pakistani, Indian, Uruguayan). Keeps what is stored when a source fails."""
import csv, io, os, re, sys, time
from datetime import date
from pathlib import Path
import requests

D = Path(__file__).resolve().parent.parent / "data/rice/raw"; D.mkdir(parents=True, exist_ok=True); H = {"User-Agent": "Mozilla/5.0 (BMR-Com research; github actions)"}
T = date.today()


PART = {"imports": ["Thailand", "India", "Pakistan", "Vietnam", "Italy", "Spain", "Brazil", "Uruguay", "Paraguay", "Argentina", "China", "Guyana", "Cambodia", "Canada"], "exports": ["Mexico", "Haiti", "Honduras", "Guatemala", "Colombia", "Canada"]}
KEY = os.environ.get("USDA_API_KEY", "")


def api(p):
    for i in range(3):
        try:
            r = requests.get("https://api.fas.usda.gov/api/gats/" + p, headers={"X-Api-Key": KEY, "Accept": "application/json"}, timeout=60)
            if r.status_code == 200: return r.json()
            if r.status_code == 404: return []
            print(p, r.status_code)
        except requests.RequestException as e: print(p, type(e).__name__)
        time.sleep(3 * (i + 1))
    return None


def census(kind, start):
    """USDA's trade service (US Census data), partner by partner and month by month; stored months stay, the last four are read again (a refused month is retried next run)"""
    p = D / f"census_{kind}.csv"; old = {(r["time"], r["hs"], r["name"]): r for r in csv.DictReader(open(p))} if p.exists() else {}; done = {(r["time"], r["name"]) for r in old.values()}
    L = {(c.get("countryName") or c.get("countryDescription") or "").strip(): c["countryCode"].strip() for c in api("countries") or []}; desc = {}
    for c in api("commodities") or []:
        h = str(c.get("hS10Code") or c.get("hs10Code") or "")
        if h.startswith("1006"): desc[h] = (c.get("commodityDescription") or c.get("commodityName") or "").strip()
    print(kind, "rice codes", len(desc)); M, y, m = [], T.year, T.month
    while (y, m) >= start:
        M.append((y, m)); m -= 1
        if m == 0: y, m = y - 1, 12
    J = [(n, L.get(n), y, m) for n in PART[kind] for i, (y, m) in enumerate(M) if L.get(n) and (1 <= i < 5 or (f"{y}-{m:02d}", n) not in done)]; shown = 0
    print("partners missing", [n for n in PART[kind] if n not in L], "calls", len(J)); from concurrent.futures import ThreadPoolExecutor
    for (n, c, y, m), j in zip(J, ThreadPoolExecutor(3).map(lambda q: api(f"census{kind.title()}/partnerCode/{q[1]}/year/{q[2]}/month/{q[3]:02d}"), J)):
        for x in j or []:
            h = str(x.get("hS10Code") or x.get("hs10Code") or "")
            if not h.startswith("1006"): continue
            if shown < 2: print(x); shown += 1
            k = f"{y}-{m:02d}"; old[(k, h, n)] = {"time": k, "hs": h, "desc": desc.get(h, ""), "name": n, "qty": x.get("quantity1"), "val": x.get("value"), "unit": x.get("unitId1") or ""}
        if j and not any(k[0] == f"{y}-{m:02d}" and k[2] == n for k in old): old[(f"{y}-{m:02d}", "", n)] = {"time": f"{y}-{m:02d}", "hs": "", "desc": "none", "name": n, "qty": 0, "val": 0, "unit": ""}
    if old:
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, ["time", "hs", "desc", "name", "qty", "unit", "val"]); w.writeheader(); [w.writerow(old[k]) for k in sorted(old)]
    print(kind, "rows", len(old), max((k[0] for k in old), default=""))


ORG = {"U.S.": "us", "Thai": "th", "Vietnamese": "vn", "Vietnam": "vn", "Pakistani": "pk", "Pakistan": "pk", "Indian": "in", "Uruguayan": "uy", "Uruguay": "uy"}
def quotes(back):
    from pypdf import PdfReader
    p = D / "fob_quotes.csv"; Q = {r["month"]: r for r in csv.DictReader(open(p))} if p.exists() else {}
    y, m = T.year, T.month
    for _ in range(back):
        k = f"{y}-{m:02d}"
        if k not in Q or sum(bool(Q[k].get(c)) for c in ("us", "th", "in")) < 3:
            try:
                r = requests.get(f"https://apps.fas.usda.gov/psdonline/circulars/{y}/{m:02d}/grain.pdf", headers=H, timeout=90)
                if r.status_code != 200 or r.content[:4] != b"%PDF": r = requests.get(f"https://apps.fas.usda.gov/PSDOnline/Circulars/{y}/{m:02d}/Grain.pdf", headers=H, timeout=90)
                if r.content[:4] == b"%PDF":
                    t = re.sub(r"\s+", " ", " ".join((g.extract_text() or "") for g in PdfReader(io.BytesIO(r.content)).pages[:20])); i = [a.start() for a in re.finditer(r"RICE PRICES", t)]; row = {"month": k}
                    for a in i:
                        z = t[a:a + 2600]
                        for s in re.split(r"(?<=/ton)|(?<=/mt)", z):
                            mm = list(re.finditer(r"(U\.S\.|Thai|Vietnamese|Vietnam|Pakistani|Pakistan|Indian|Uruguayan|Uruguay) (?:rice )?(?:price )?quotes", s)); v = re.findall(r"\$\s?(\d{3,4})", s)
                            if mm and v: row.setdefault(ORG[mm[-1][1]], v[-1])
                    print(k, row, "" if len(row) > 3 else (t[i[0]:i[0] + 700] if i else "no price section"))
                    if len(row) > 1: Q[k] = {**Q.get(k, {}), **row}
                else: print(k, "no pdf", r.status_code)
            except Exception as e: print(k, type(e).__name__, str(e)[:100])
            time.sleep(1)
        m -= 1
        if m == 0: y, m = y - 1, 12
    if Q:
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, ["month", "us", "th", "vn", "pk", "in", "uy"], restval=""); w.writeheader(); [w.writerow(Q[k]) for k in sorted(Q)]


if __name__ == "__main__":
    for k in ("imports",):
        try: census(k, (2019, 8))
        except Exception as e: print(k, "failed", type(e).__name__, str(e)[:200])
    quotes(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
