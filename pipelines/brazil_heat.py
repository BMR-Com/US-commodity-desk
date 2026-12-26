"""Daily rain and maximum temperature for Brazil's soybean and corn belt, October to March, 1991 to today plus a 16-day forecast.

ERA5 through Open-Meteo. History is fetched once per town (at most NEW towns a run: free-tier limits) and kept in
data/south_america/heat/<id>.csv.gz; each run refreshes the last 75 days and the forecast (forecast.json).
Feeds models/brazil_heat.py. Runs October to April only.
"""
import json, sys, time
from datetime import date, timedelta
from pathlib import Path
import pandas as pd, requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "south_america" / "heat"
NEW = 7
# id: (town, state, lat, lon)
TOWNS = {
    "sorriso": ("Sorriso", "MT", -12.55, -55.71), "sapezal": ("Sapezal", "MT", -13.54, -58.82), "primavera": ("Primavera do Leste", "MT", -15.56, -54.30),
    "querencia": ("Querência", "MT", -12.60, -52.20), "rioverde": ("Rio Verde", "GO", -17.79, -50.93), "chapadao": ("Chapadão do Céu", "GO", -18.40, -52.55),
    "cristalina": ("Cristalina", "GO", -16.77, -47.61), "dourados": ("Dourados", "MS", -22.22, -54.81), "maringa": ("Maringá", "PR", -23.42, -51.94),
    "cascavel": ("Cascavel", "PR", -24.96, -53.46), "pontagrossa": ("Ponta Grossa", "PR", -25.09, -50.16), "passofundo": ("Passo Fundo", "RS", -28.26, -52.41),
    "cruzalta": ("Cruz Alta", "RS", -28.64, -53.61), "lem": ("Luís Eduardo Magalhães", "BA", -12.09, -45.79), "balsas": ("Balsas", "MA", -7.53, -46.04),
    "urucui": ("Uruçuí", "PI", -7.23, -44.56), "pedroafonso": ("Pedro Afonso", "TO", -8.97, -48.17), "unai": ("Unaí", "MG", -16.36, -46.90),
}
V = "daily=precipitation_sum,temperature_2m_max&timezone=America%2FSao_Paulo"


def get(u):
    for k in range(5):
        try:
            r = requests.get(u, timeout=120)
            if r.ok: return r.json()["daily"]
            print("  http", r.status_code, r.text[:120], flush=True)
            if r.status_code == 429: time.sleep(65); continue
        except Exception as e: print("  err", str(e)[:120], flush=True)
        time.sleep(5 + 8 * k)
    return None


def frame(d): return pd.DataFrame({"p": d["precipitation_sum"], "tmax": d["temperature_2m_max"]}, index=pd.to_datetime(d["time"])).rename_axis("date")


def main():
    t = date.today()
    if t.month in (5, 6, 7, 8, 9) and "--force" not in sys.argv: print("off season"); return
    OUT.mkdir(parents=True, exist_ok=True); left = NEW; fc = {}; fail = []
    for k, (town, uf, la, lo) in TOWNS.items():
        fn = OUT / f"{k}.csv.gz"; at = f"latitude={la}&longitude={lo}&{V}"
        if fn.exists():
            old = pd.read_csv(fn, index_col=0, parse_dates=True)
            a = min(t - timedelta(days=75), old.index.max().date() - timedelta(days=5))
        else:
            if not left: print("later run:", town); continue
            left -= 1; old = None; a = date(1991, 1, 1)
        d = get(f"https://archive-api.open-meteo.com/v1/archive?{at}&start_date={a}&end_date={t - timedelta(days=1)}")
        if d:
            x = frame(d).dropna(); x = x if old is None else x.combine_first(old)
            x[x.index.month.isin([10, 11, 12, 1, 2, 3])].round(1).to_csv(fn, compression={"method": "gzip", "mtime": 0})
        else: fail.append(town)
        if old is None: time.sleep(25)
        d = get(f"https://api.open-meteo.com/v1/forecast?{at}&past_days=10&forecast_days=16")
        if d: x = frame(d).dropna().round(1); fc[k] = {"date": [str(i.date()) for i in x.index], "p": x.p.tolist(), "tmax": x.tmax.tolist()}
        else: fail.append(town + " forecast")
        time.sleep(1)
    if fc: (OUT / "forecast.json").write_text(json.dumps({"fetched": str(t), "towns": fc}, separators=(",", ":")))
    print("towns", len(fc), "failed", fail)
    if len(fc) < 8: sys.exit(1)


if __name__ == "__main__": main()
