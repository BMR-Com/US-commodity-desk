"""Archive of the operational GEFS ensemble mean for the natural gas desk: gas-weighted heating degree days by day, every
00Z and 12Z run since 1 October (NOAA open data, s3://noaa-gefs-pds). Same 21 metros and weights as the other gas weather files.
Fetches only runs that are missing from the last few days. Writes data/energy/wx/gefs_runs.json (repo only, not on the site)."""
import json, threading, datetime as dt
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, requests, eccodes as ec

OUT = Path(__file__).resolve().parent.parent / "data" / "energy" / "wx" / "gefs_runs.json"
CITIES = [("Chicago",41.88,-87.63,.105),("New York",40.71,-74.01,.100),("Detroit",42.33,-83.05,.058),("Philadelphia",39.95,-75.17,.048),
 ("Boston",42.36,-71.06,.045),("Minneapolis",44.98,-93.27,.045),("Cleveland",41.50,-81.69,.038),("Pittsburgh",40.44,-79.996,.033),
 ("St. Louis",38.63,-90.20,.035),("Kansas City",39.10,-94.58,.032),("Indianapolis",39.77,-86.16,.030),("Cincinnati",39.10,-84.51,.030),
 ("Denver",39.74,-104.99,.038),("Salt Lake City",40.76,-111.89,.022),("Washington DC",38.91,-77.04,.038),("Atlanta",33.75,-84.39,.048),
 ("Charlotte",35.23,-80.84,.028),("Nashville",36.16,-86.78,.026),("Dallas",32.78,-96.80,.060),("Houston",29.76,-95.37,.053),("Seattle",47.61,-122.33,.028)]
WT = np.array([c[3] for c in CITIES]); WT = WT / WT.sum()
B, LEADS, BACK = "https://noaa-gefs-pds.s3.amazonaws.com/", list(range(6, 385, 6)), 4
loc = threading.local()


def S():
    if not hasattr(loc, "s"):
        loc.s = requests.Session(); loc.s.mount("https://", requests.adapters.HTTPAdapter(max_retries=3))
        loc.s.headers["User-Agent"] = "BMR-Com energy desk (github.com/BMR-Com)"
    return loc.s


def field(d, cc, h):
    k = f"gefs.{d:%Y%m%d}/{cc}/atmos/pgrb2ap5/geavg.t{cc}z.pgrb2a.0p50.f{h:03d}"
    for _ in range(3):
        try:
            r = S().get(B + k + ".idx", timeout=30)
            if r.status_code in (403, 404): return None
            r.raise_for_status(); L = r.text.splitlines(); i = next(i for i, x in enumerate(L) if ":TMP:2 m above ground:" in x)
            a = int(L[i].split(":")[1]); b = int(L[i + 1].split(":")[1]) - 1 if i + 1 < len(L) else ""
            g = S().get(B + k, headers={"Range": f"bytes={a}-{b}"}, timeout=60); g.raise_for_status()
            m = ec.codes_new_from_message(g.content); ni, nj = ec.codes_get(m, "Ni"), ec.codes_get(m, "Nj"); v = ec.codes_get_values(m).reshape(nj, ni)
            la0, dla, dlo = (ec.codes_get(m, x) for x in ("latitudeOfFirstGridPointInDegrees", "jDirectionIncrementInDegrees", "iDirectionIncrementInDegrees")); up = ec.codes_get(m, "jScansPositively"); ec.codes_release(m)
            o = []
            for _, la, lo, _ in CITIES:                                    # bilinear
                y = (la - la0) / dla if up else (la0 - la) / dla; x = (lo % 360) / dlo; j, c = int(y), int(x); fy, fx = y - j, x - c; e = (c + 1) % ni
                o.append(v[j, c] * (1 - fy) * (1 - fx) + v[j, e] * (1 - fy) * fx + v[j + 1, c] * fy * (1 - fx) + v[j + 1, e] * fy * fx)
            return (np.array(o) - 273.15) * 9 / 5 + 32
        except Exception as x:
            err = x
    print("failed", k, err); return None


def run(d, cc):
    """{day: HDD} for days with all four 6-hour steps (06, 12, 18 and 24Z, about a US calendar day)."""
    with ThreadPoolExecutor(24) as ex: T = dict(zip(LEADS, ex.map(lambda h: field(d, cc, h), LEADS)))
    init, by = dt.datetime(d.year, d.month, d.day, int(cc)), {}
    for h, v in T.items():
        if v is not None: by.setdefault((init + dt.timedelta(hours=h - 1)).date().isoformat(), []).append(v)
    return {k: round(float((np.maximum(0, 65 - np.mean(v, axis=0)) * WT).sum()), 2) for k, v in by.items() if len(v) == 4}


def main():
    R = json.loads(OUT.read_text()) if OUT.exists() else {}
    now = dt.datetime.now(dt.timezone.utc); y = now.year if now.month >= 10 else now.year - 1
    R = {k: v for k, v in R.items() if k >= f"{y}-10-01"}; new = []
    for b in range(BACK, -1, -1):
        d = (now - dt.timedelta(days=b)).date()
        for cc in ("00", "12"):
            k = f"{d}T{cc}"; age = (now - dt.datetime(d.year, d.month, d.day, int(cc), tzinfo=dt.timezone.utc)).total_seconds() / 3600
            if age < 4 or len(R.get(k, {})) >= 15 or d < dt.date(y, 10, 1): continue
            v = run(d, cc)
            if len(v) > len(R.get(k, {})): R[k] = v; new.append((k, len(v)))
    OUT.write_text(json.dumps(dict(sorted(R.items())), separators=(",", ":"))); print("runs", len(R), "new", new)


if __name__ == "__main__":
    main()
