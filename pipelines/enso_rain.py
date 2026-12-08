"""Monthly rainfall for crop regions (runs in GitHub Actions with the ENSO job).
Source: NOAA PSL PREC/L land precipitation reconstruction, 1948-present, monthly, 1 degree (mm/day; PSL updates it about yearly).
Area-mean (cos-latitude weighted) over each box in data/enso/rain_regions.json -> data/enso/rain_regions.csv (region, year, month, mm_day).
Downloads only when the source file changes (Last-Modified kept in data/enso/rain_status.json)."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, requests

D = Path(__file__).resolve().parent.parent / "data" / "enso"
URL = "https://downloads.psl.noaa.gov/Datasets/precl/1.0deg/precip.mon.mean.1x1.nc"
H = {"User-Agent": "Mozilla/5.0 (BMR-Com research; github actions)"}
st_f = D / "rain_status.json"; st = json.loads(st_f.read_text()) if st_f.exists() else {}
try:
    lm = requests.head(URL, headers=H, timeout=60, allow_redirects=True).headers.get("Last-Modified")
except Exception as e:
    print("head failed", e); lm = None
if lm and lm == st.get("last_modified") and (D / "rain_regions.csv").exists() and "--force" not in sys.argv:
    print("PREC/L unchanged", lm); sys.exit(0)
r = requests.get(URL, headers=H, timeout=600); r.raise_for_status()
tmp = Path("/tmp/precl.nc"); tmp.write_bytes(r.content)
from netCDF4 import Dataset, num2date
ds = Dataset(tmp); lat = ds["lat"][:]; lon = ds["lon"][:]; t = ds["time"]
dates = num2date(t[:], t.units, only_use_cftime_datetimes=False)
pr = ds["precip"]
boxes = json.loads((D / "rain_regions.json").read_text())
rows = []
for name, (la0, la1, lo0, lo1) in boxes.items():
    lo0m, lo1m = lo0 % 360, lo1 % 360
    li = np.where((lat >= la0 - 0.5) & (lat <= la1 + 0.5))[0]
    lj = np.where((lon >= lo0m - 0.5) & (lon <= lo1m + 0.5))[0] if lo0m <= lo1m else np.where((lon >= lo0m - 0.5) | (lon <= lo1m + 0.5))[0]
    sub = np.ma.filled(pr[:, li, :][:, :, lj].astype(float), np.nan)
    w = np.cos(np.deg2rad(lat[li]))[None, :, None] * np.ones_like(sub)
    w[np.isnan(sub)] = 0; v = np.nansum(np.nan_to_num(sub) * w, axis=(1, 2)) / np.maximum(w.sum(axis=(1, 2)), 1e-9)
    ok = w.sum(axis=(1, 2)) > 0
    for d_, x, o in zip(dates, v, ok):
        if o: rows.append([name, d_.year, d_.month, round(float(x), 3)])
pd.DataFrame(rows, columns=["region", "year", "month", "mm_day"]).to_csv(D / "rain_regions.csv", index=False)
st.update(last_modified=lm, rows=len(rows), last=f"{dates[-1].year}-{dates[-1].month:02d}"); st_f.write_text(json.dumps(st, indent=1)); print(st)
