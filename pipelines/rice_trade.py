"""Rice trade detail: US imports and exports by type and country (US Census, HS 1006, monthly) and the export price quotes USDA prints
each month in "Grain: World Markets and Trade" (US, Thai, Vietnamese, Pakistani, Indian, Uruguayan). Keeps what is stored when a source fails."""
import csv, io, re, sys, time
from datetime import date
from pathlib import Path
import requests

D = Path(__file__).resolve().parent.parent / "data/rice/raw"; D.mkdir(parents=True, exist_ok=True); H = {"User-Agent": "Mozilla/5.0 (BMR-Com research; github actions)"}
B = "https://api.census.gov/data/timeseries/intltrade/"; T = date.today()


def census(kind, com, lab, qty, val, unit):
    p = D / f"census_{kind}.csv"; old = {}
    if p.exists():
        for r in csv.DictReader(open(p)): old[(r["time"], r["hs"], r["cty"])] = r
    y0 = 2015 if not old else T.year - 1; n = 0
    for y in range(y0, T.year + 1):
        u = f"{B}{kind}/hs?get={com},{lab},CTY_CODE,CTY_NAME,{qty},{unit},{val}&COMM_LVL=HS10&{com}=1006*&time=from+{y}-01+to+{y}-12"
        try: r = requests.get(u, headers=H, timeout=180)
        except Exception as e: print(kind, y, type(e).__name__); continue
        if r.status_code != 200: print(kind, y, "HTTP", r.status_code, r.text[:160].replace("\n", " ")); continue
        try: J = r.json()
        except Exception: print(kind, y, "not json", r.text[:200]); continue
        h = J[0]; ix = {k: h.index(k) for k in h}
        for x in J[1:]:
            g = lambda k: x[ix[k]]; c = g("CTY_CODE")
            if not re.fullmatch(r"[1-9]\d{3}", c or ""): continue          # single countries only, no groups or the total
            old[(g("time"), g(com), c)] = {"time": g("time"), "hs": g(com), "desc": g(lab), "cty": c, "name": g("CTY_NAME"), "qty": g(qty), "unit": g(unit), "val": g(val)}; n += 1
        print(kind, y, len(J) - 1); time.sleep(1)
    if n:
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, ["time", "hs", "desc", "cty", "name", "qty", "unit", "val"]); w.writeheader(); [w.writerow(old[k]) for k in sorted(old)]
    print(kind, "rows", len(old))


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
    census("imports", "I_COMMODITY", "I_COMMODITY_LDESC", "GEN_QY1_MO", "GEN_VAL_MO", "UNIT_QY1")
    census("exports", "E_COMMODITY", "E_COMMODITY_LDESC", "QTY_1_MO", "ALL_VAL_MO", "UNIT_QY1")
    quotes(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
