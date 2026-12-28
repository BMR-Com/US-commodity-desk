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


def main():
    if not KEY:
        sys.exit("no USDA_API_KEY")
    d = json.loads(OUT.read_text()) if OUT.exists() else {"unit": "1000 t", "series": {}}
    C = {c["countryCode"]: (c.get("countryName") or c.get("countryDescription") or c["countryCode"]).strip().title() for c in get("countries") or []}
    print("countries", len(C)); t = dt.date.today(); shown = 0
    months = [(y, m) for y in range(2023, t.year + 1) for m in range(1, 13) if (y, m) < (t.year, t.month)]
    for k, codes in HS.items():
        S = d["series"].setdefault(k, {})
        for y, m in months:
            key = f"{y}-{m:02d}"
            if key in S and (y, m) not in months[-5:]:
                continue
            by, ok = {}, True
            for h in codes:
                j = get(f"censusImports/commodityCode/{h}/year/{y}/month/{m:02d}")
                if j is None:
                    ok = False; break
                if j and shown < 2:
                    print(json.dumps(j[0])[:400]); shown += 1
                for r in j:
                    c = C.get(r.get("countryCode"), r.get("countryCode")); by[c] = by.get(c, 0) + float(r.get("quantity1") or 0)
            tot = sum(by.values())
            if ok and tot > 0:
                top = sorted(by.items(), key=lambda x: -x[1])[:8]
                S[key] = {"total": round(tot / 1e6, 2), "by": {c: round(v / 1e6, 2) for c, v in top}}
        d["series"][k] = dict(sorted(S.items())); print(k, len(S), list(d["series"][k].items())[-1:] )
    a = [max(v) for v in d["series"].values() if v]
    if not a:
        sys.exit("no rows")
    d["asof"] = max(a); OUT.write_text(json.dumps(d, separators=(",", ":")))


if __name__ == "__main__":
    main()
