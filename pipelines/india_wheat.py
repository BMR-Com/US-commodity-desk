#!/usr/bin/env python3
"""Weather over India's wheat districts for Grains > Wheat > India (runs in GitHub Actions).
NASA POWER daily maximum, minimum temperature and rainfall at wheat districts, 1990 on. History is stored as one row of season
features per harvest year; the current and previous season are kept daily. Writes data/india/raw/wheat_weather.json.
A harvest year Y runs June Y-1 (monsoon) to April Y (harvest)."""
import json, sys, time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
import requests

OUT = Path(__file__).resolve().parent.parent / "data" / "india" / "raw" / "wheat_weather.json"
TODAY = date.today()
CUR = TODAY.year + (1 if TODAY.month >= 6 else 0)
# state: (wheat area, million ha, used as weight; districts)
ST = {"Uttar Pradesh": (9.6, [("Shahjahanpur", 27.88, 79.9), ("Aligarh", 27.9, 78.1), ("Gorakhpur", 26.75, 83.4), ("Hardoi", 27.4, 80.1)]),
      "Madhya Pradesh": (7.8, [("Vidisha", 23.5, 77.8), ("Hoshangabad", 22.75, 77.7), ("Ujjain", 23.2, 75.8), ("Satna", 24.6, 80.8)]),
      "Punjab": (3.5, [("Ludhiana", 30.9, 75.85), ("Sangrur", 30.25, 75.85), ("Amritsar", 31.6, 74.9)]),
      "Rajasthan": (3.2, [("Sri Ganganagar", 29.9, 73.9), ("Alwar", 27.55, 76.6), ("Kota", 25.2, 75.85)]),
      "Haryana": (2.4, [("Karnal", 29.7, 77.0), ("Hisar", 29.15, 75.7)]),
      "Bihar": (2.3, [("Rohtas", 25.0, 84.0), ("Samastipur", 25.85, 85.8)]),
      "Gujarat": (1.2, [("Junagadh", 21.5, 70.5), ("Ahmedabad", 23.0, 72.5)]),
      "Maharashtra": (1.1, [("Nashik", 20.0, 73.8), ("Ahilyanagar", 19.1, 74.75)])}
P = ("T2M_MAX", "T2M_MIN", "PRECTOTCORR")


def power(lat, lon, a, b):
    u = "https://power.larc.nasa.gov/api/temporal/daily/point"
    q = dict(parameters=",".join(P), community="AG", latitude=lat, longitude=lon, start=a.strftime("%Y%m%d"), end=b.strftime("%Y%m%d"), format="JSON")
    for i in range(4):
        try:
            r = requests.get(u, params=q, timeout=180)
            if r.status_code == 200:
                x = r.json()["properties"]["parameter"]
                return {d: tuple(None if x[p][d] in (-999, -999.0, None) else x[p][d] for p in P) for d in x[P[0]]}
            print("  HTTP", r.status_code, r.text[:120])
        except Exception as e:
            print("  err", type(e).__name__)
        time.sleep(10 * (i + 1))
    return None


def mean(v):
    v = [x for x in v if x is not None]
    return round(sum(v) / len(v), 3) if v else None


def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    full = "full" in sys.argv or not old.get("seasons") or "harv" not in old["seasons"].get("2020", {}).get("Punjab", {})
    a = date(1990, 6, 1) if full else date(CUR - 2, 6, 1)
    W = defaultdict(dict)
    for s, (_, D) in ST.items():
        got = [g for g in (power(la, lo, a, TODAY - timedelta(days=1)) for _, la, lo in D) if g]
        if len(got) < len(D):
            print(s, "incomplete", len(got), "of", len(D))
            if not got:
                raise SystemExit("no weather for " + s)
        for d in got[0]:
            v = [mean([g[d][i] for g in got if d in g]) for i in range(3)]
            if v[0] is not None:
                W[s][d] = v
        print(s, len(W[s]), max(W[s]))
    S = dict(old.get("seasons") or {})
    ys = range(1991 if full else CUR - 1, CUR + 1)
    for y in ys:
        row = {}
        for s in ST:
            w = W[s]; f = {}
            sel = lambda m0, d0, m1, d1: [w[k] for k in w if (date(y - (m0 >= 6), m0, d0).strftime("%Y%m%d") <= k <= date(y - (m1 >= 6), m1, d1).strftime("%Y%m%d"))]
            for m in (11, 12, 1, 2, 3):
                last = 28 if m == 2 else 30 if m == 11 else 31
                v = sel(m, 1, m, last)
                if len(v) >= 15:
                    f[f"tx{m}"], f[f"tn{m}"] = mean([x[0] for x in v]), mean([x[1] for x in v])
            v = sel(2, 15, 3, 31)
            if len(v) >= 40:
                f["hot"] = round(sum(max(0, x[0] - 32) for x in v), 1)          # degree-days above 32C while grain fills
            for n, r, need in (("mon", (6, 1, 9, 30), 110), ("win", (11, 1, 2, 28), 110), ("harv", (3, 1, 4, 15), 40)):
                v = sel(*r)
                if len(v) >= need:
                    f[n] = round(sum(x[2] or 0 for x in v), 1)
            row[s] = f
        S[str(y)] = row
    daily = {}
    for y in (CUR - 1, CUR):
        a0, b0 = f"{y - 1}1101", f"{y}0415"
        daily[str(y)] = {s: {k: W[s][k] for k in sorted(W[s]) if a0 <= k <= b0} for s in ST}
    clim = old.get("clim")
    if full:                                                 # normal by calendar day, 1996-2025 harvests, weighted over states
        c = defaultdict(list); tot = sum(v[0] for v in ST.values())
        for s in ST:
            g = defaultdict(list)
            for k, v in W[s].items():
                if 1995 <= int(k[:4]) <= 2025 and (k[4:6] in ("11", "12", "01", "02", "03", "04")):
                    g[k[4:]].append(v)
            for md, v in g.items():
                c[md].append([ST[s][0] / tot * mean([x[i] for x in v]) for i in range(2)])
        clim = {md: [round(sum(x[i] for x in v), 2) for i in range(2)] for md, v in sorted(c.items())}
    OUT.write_text(json.dumps({"updated": str(TODAY), "through": max(max(W[s]) for s in ST), "weights": {s: v[0] for s, v in ST.items()}, "seasons": S, "daily": daily, "clim": clim}, separators=(",", ":")))
    print("wrote", OUT.stat().st_size, "seasons", len(S))


if __name__ == "__main__":
    main()
