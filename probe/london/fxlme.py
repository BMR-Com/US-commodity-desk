"""Side-branch fetch: FX from FRED, and the six LME metals (cash, 3-month, stocks) from westmetall.com back to 2008."""
import sys, time, io, requests
import pandas as pd
sys.path.insert(0, "pipelines")
from pathlib import Path
O = Path("probe/london/deep")
for k, s in (("GBPUSD", "DEXUSUK"), ("EURUSD", "DEXUSEU")):
    for i in range(3):
        try:
            r = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}", timeout=60); r.raise_for_status()
            d = pd.read_csv(io.StringIO(r.text)); d.columns = ["date", "v"]; d["v"] = pd.to_numeric(d.v, errors="coerce"); d = d.dropna(); d.to_csv(O / f"{k}.csv", index=False); print(k, len(d), d.date.iloc[0], d.date.iloc[-1], d.v.iloc[-1]); break
        except Exception as e: print(k, "err", str(e)[:120]); time.sleep(5)
import metals
if not metals.robots_ok("https://www.westmetall.com", "/en/markdaten.php"): raise SystemExit("robots")
for m, f in {"cu": "LME_Cu_cash", "al": "LME_Al_cash", "zn": "LME_Zn_cash", "pb": "LME_Pb_cash", "ni": "LME_Ni_cash", "sn": "LME_Sn_cash"}.items():
    fr = []
    for y in list(range(2008, 2027)) + [None]:
        d = metals.wm_table(f, y); time.sleep(2)
        if d is None or not len(d): print(m, y, "no rows"); continue
        fr.append(d)
    a = pd.concat(fr).drop_duplicates("date", keep="last").sort_values("date"); a.to_csv(O / f"lme_{m}.csv", index=False); print("LME", m, len(a), a.date.iloc[0], a.date.iloc[-1], a.iloc[-1].to_dict(), "nulls", a.isna().sum().to_dict())
