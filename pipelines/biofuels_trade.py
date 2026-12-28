"""US imports of biofuel feedstocks by country and month, from USDA FAS GATS (US Census import data), USDA_API_KEY secret.
Used cooking oil, tallow, canola oil, soybean oil, palm oil. Copied by the Biofuels Desk. Output data/energy/biofuels_trade.json.
Stored months stay; each run re-reads the last five months for revisions."""
import datetime as dt, json, os, sys, time
from pathlib import Path
import requests

KEY = os.environ.get("USDA_API_KEY", "")
OUT = Path(__file__).resolve().parent.parent / "data" / "energy" / "biofuels_trade.json"
B = "https://api.fas.usda.gov/api/gats/"
HS = {"uco": ["1518004000"], "tallow": ["1502100020", "1502100040", "1502900000"], "canola": ["1514110000", "1514190000", "1514199000"],
      "soyoil": ["1507100000", "1507904020", "1507904050"], "palm": ["1511100000", "1511900000"]}


def get(p):
    for i in range(3):
        try:
            r = requests.get(B + p, headers={"X-Api-Key": KEY, "Accept": "application/json"}, timeout=60)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return []
            print(p, r.status_code, r.text[:100])
        except requests.RequestException as e:
            print(p, type(e).__name__)
        time.sleep(3 * (i + 1))
    return None


PARTNERS = ["Canada", "Mexico", "Argentina", "Brazil", "Uruguay", "Australia", "New Zealand", "China", "Korea, South", "Malaysia", "Indonesia", "Singapore", "Thailand", "Vietnam", "Taiwan", "Japan",
            "India", "Netherlands", "Germany", "Spain", "Belgium", "France", "Poland", "Italy", "United Kingdom", "Ireland", "Denmark", "Turkey", "Saudi Arabia", "Colombia", "Guatemala", "Honduras", "Costa Rica", "Ecuador"]


def main():
    """The service answers by partner and month, so the main suppliers are read one by one; the total is theirs, not the world's."""
    if not KEY:
        sys.exit("no USDA_API_KEY")
    d = json.loads(OUT.read_text()) if OUT.exists() else {"unit": "1000 t", "scope": "main suppliers", "series": {}, "done": {}}
    name = lambda c: (c.get("countryName") or c.get("countryDescription") or "").strip()
    L = [(name(c), c["countryCode"].strip()) for c in get("countries") or []]; code = {}
    for w in PARTNERS:
        m = [c for n, c in L if n.lower().replace("(*)", "").strip() == w.lower()] or [c for n, c in L if n.lower().startswith(w.lower())]
        if m:
            code[w] = m[0]
        else:
            print("no code for", w)
    print(len(code), code); t = dt.date.today(); t0 = time.time()
    months = [(y, m) for y in range(2024, t.year + 1) for m in range(1, 13) if (y, m) < (t.year, t.month)][::-1]
    want = {h: k for k, v in HS.items() for h in v}; shown = 0
    for y, m in months:
        key = f"{y}-{m:02d}"
        if d["done"].get(key) and (y, m) not in months[:3]:
            continue
        if time.time() - t0 > 600:
            print("time is up; the next run carries on"); break
        by, n = {k: {} for k in HS}, 0
        for w, c in code.items():
            j = get(f"censusImports/partnerCode/{c}/year/{y}/month/{m:02d}") or []
            n += len(j)
            for r in j:
                h = str(r.get("hS10Code") or r.get("commodityCode") or "").strip()
                if h in want:
                    if shown < 1:
                        print(json.dumps(r)[:400]); shown += 1
                    by[want[h]][w] = by[want[h]].get(w, 0) + float(r.get("quantity1") or 0)
        print(key, n, {k: round(sum(v.values()) / 1e6, 1) for k, v in by.items()}, flush=True)
        if n < 30000:          # a supplier did not answer: leave the month for the next run
            continue
        d["done"][key] = 1
        for k, v in by.items():
            if v:
                d["series"].setdefault(k, {})[key] = {"total": round(sum(v.values()) / 1e6, 2), "by": {c: round(x / 1e6, 2) for c, x in sorted(v.items(), key=lambda q: -q[1])[:8]}}
        save(d)
    if not any(d["series"].values()):
        sys.exit("no rows")


def save(d):
    d["series"] = {k: dict(sorted(v.items())) for k, v in d["series"].items()}
    d["asof"] = max(max(v) for v in d["series"].values() if v); OUT.write_text(json.dumps(d, separators=(",", ":")))


if __name__ == "__main__":
    main()
