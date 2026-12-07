"""ENSO tracker data (runs in GitHub Actions, weekly + manual).
- NOAA CPC ONI (monthly, 1950-) and relative ONI if published; weekly Nino 1+2/3/3.4/4 (1990-)
- CPC ENSO probabilities table (official CPC/IRI forecast) and IRI model plume, when parsable
- USDA PSD (all commodities) filtered to ENSO-relevant crops and countries: production, yield, area
- World Bank Pink Sheet monthly prices (1960-): softs, grains, oilseeds, energy, metals
Outputs in data/enso/: oni.csv, roni.csv, nino_weekly.csv, cpc_probs.json, psd_enso.csv, wb_prices.csv, status.json"""
import io, json, os, re, sys, time, zipfile
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import requests

OUT = Path(__file__).resolve().parent.parent / "data" / "enso"; OUT.mkdir(parents=True, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (BMR-Com research; github actions)"}
ST = {}


def get(u, **k):
    for i in range(3):
        try:
            r = requests.get(u, headers=H, timeout=k.pop("timeout", 120), **k)
            if r.status_code == 200:
                return r
            print(u, r.status_code)
        except Exception as e:
            print(u, repr(e)[:100])
        time.sleep(5)
    return None


def oni():
    r = get("https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt")
    if r:
        rows = [ln.split() for ln in r.text.splitlines()[1:] if ln.strip()]
        pd.DataFrame(rows, columns=["season", "year", "total", "anom"]).to_csv(OUT / "oni.csv", index=False); ST["oni"] = rows[-1]
    r = get("https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt")
    if r:
        rows = [ln.split() for ln in r.text.splitlines()[1:] if ln.strip() and len(ln.split()) >= 3]
        pd.DataFrame([x[:3] for x in rows], columns=["season", "year", "anom"]).to_csv(OUT / "roni.csv", index=False); ST["roni"] = rows[-1][:3]


def weekly():
    r = get("https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for")
    if not r:
        return
    rows = []
    for ln in r.text.splitlines():
        m = re.match(r"\s*(\d{2}[A-Z]{3}\d{4})\s+(.*)", ln)
        if m:
            v = re.findall(r"-?\d+\.\d", m.group(2))
            if len(v) >= 8:
                rows.append([datetime.strptime(m.group(1), "%d%b%Y").date().isoformat(), v[1], v[3], v[5], v[7]])
    pd.DataFrame(rows, columns=["week", "nino12", "nino3", "nino34", "nino4"]).to_csv(OUT / "nino_weekly.csv", index=False); ST["weekly"] = rows[-1]


def cpc_probs():
    r = get("https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml")
    out = {}
    if r:
        t = re.sub(r"<[^>]+>", " ", r.text); t = re.sub(r"\s+", " ", t)
        m = re.search(r"ENSO Alert System Status:\s*([^.]+)\.", t); out["status"] = m.group(1).strip() if m else None
        m = re.search(r"Synopsis:\s*(.{0,400}?\.)", t); out["synopsis"] = m.group(1).strip() if m else None
        out["issued"] = (re.search(r"issued by\s*CLIMATE PREDICTION CENTER[^0-9]*(\d{1,2} [A-Z][a-z]+ \d{4})", t) or [None, None])[1]
        out["text"] = t[t.find("Synopsis"):t.find("Synopsis") + 4000] if "Synopsis" in t else t[:3000]
    r = get("https://iri.columbia.edu/our-expertise/climate/forecasts/enso/current/")
    if r:
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text))
        out["iri_text"] = t[t.find("Quick Look"):t.find("Quick Look") + 3000] if "Quick Look" in t else t[:2000]
        tabs = re.findall(r"<table.*?</table>", r.text, re.S)
        out["iri_tables"] = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", x))[:3000] for x in tabs[:4]]
    (OUT / "cpc_probs.json").write_text(json.dumps(out, indent=1)); ST["cpc"] = out.get("status")


CROPS = {"Cotton": None, "Coffee, Green": None, "Sugar, Centrifugal": None, "Corn": None, "Soybeans": None, "Wheat": None, "Rice, Milled": None,
         "Oil, Palm": None, "Oilseed, Rapeseed": None, "Oilseed, Soybean": None, "Oilseed, Peanut": None, "Sorghum": None, "Barley": None, "Meal, Fish": None, "Orange, Fresh": None, "Orange Juice": None}


def psd():
    r = get("https://apps.fas.usda.gov/psdonline/downloads/psd_alldata_csv.zip", timeout=600)
    if not r:
        return
    z = zipfile.ZipFile(io.BytesIO(r.content))
    d = pd.read_csv(z.open(z.namelist()[0]), usecols=["Commodity_Description", "Country_Name", "Market_Year", "Attribute_Description", "Unit_Description", "Value"])
    d = d[d.Commodity_Description.isin(CROPS) & d.Attribute_Description.isin(["Production", "Yield", "Area Harvested", "Imports", "Exports", "Ending Stocks", "Domestic Consumption", "Arabica Production", "Robusta Production", "Total Distribution"])]
    d.to_csv(OUT / "psd_enso.csv.gz", index=False, compression="gzip"); ST["psd"] = [int(d.Market_Year.max()), len(d)]


def worldbank():
    pg = get("https://www.worldbank.org/en/research/commodity-markets")
    url = None
    if pg:
        m = re.search(r'href="([^"]+CMO-Historical-Data-Monthly\.xlsx)"', pg.text)
        url = m.group(1) if m else None
    for u in ([url] if url else []) + ["https://thedocs.worldbank.org/en/doc/18675f1d1639c7a34d463f59263ba0a2-0050012025/related/CMO-Historical-Data-Monthly.xlsx"]:
        r = get(u, timeout=300)
        if r and r.content[:2] == b"PK":
            x = pd.read_excel(io.BytesIO(r.content), sheet_name="Monthly Prices", header=None)
            hdr = next(i for i in range(10) if str(x.iloc[i, 1]).strip().lower().startswith("crude oil"))
            cols = [str(c).strip() for c in x.iloc[hdr]]; units = [str(c).strip() for c in x.iloc[hdr + 1]]
            df = x.iloc[hdr + 2:].copy(); df.columns = ["month"] + cols[1:]
            df = df[df.month.astype(str).str.match(r"^\d{4}M\d{2}$")]
            df["month"] = df.month.str.replace("M", "-")
            df.to_csv(OUT / "wb_prices.csv", index=False)
            (OUT / "wb_units.json").write_text(json.dumps(dict(zip(cols[1:], units[1:])), indent=0))
            ST["wb"] = [df.month.iloc[-1], len(df.columns) - 1, u]; return
    ST["wb"] = "not found"


for f in (oni, weekly, cpc_probs, psd, worldbank):
    try:
        f()
    except Exception as e:
        print(f.__name__, "failed", repr(e)[:200]); ST[f.__name__ + "_error"] = repr(e)[:200]
ST["updated"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
(OUT / "status.json").write_text(json.dumps(ST, indent=1)); print(json.dumps(ST, indent=1)[:1500])
