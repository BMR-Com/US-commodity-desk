"""ENSO tracker data (runs in GitHub Actions, weekly + manual).
- NOAA CPC ONI (monthly, 1950-) and relative ONI if published; weekly Nino 1+2/3/3.4/4 (1990-)
- CPC ENSO probabilities table (official CPC/IRI forecast) and IRI model plume, when parsable
- USDA PSD (all commodities) filtered to ENSO-relevant crops and countries: production, yield, area
- World Bank Pink Sheet monthly prices (1960-): softs, grains, oilseeds, energy, metals
- NOAA PSL monthly climate indices (IOD/DMI, TNA, SOI, Nino-1+2, Nino-4, PDO, SAM/AAO, AMO) -> indices.csv
- FAOSTAT yields for coffee, sugar cane, cocoa, oil palm, seed cotton (crops PSD gives only as production) -> fao_yield.csv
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


SEAS = "NDJ|DJF|JFM|FMA|MAM|AMJ|MJJ|JJA|JAS|ASO|SON|OND"


def cpc_table(url, ncol):
    """Rows [season, n1..n_ncol] of a CPC probability page; empty unless every row adds to about 100."""
    r = get(url)
    if not r:
        return []
    t = re.sub(r"&[a-z]+;|&#\d+;", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>", " ", r.text, flags=re.S)))
    out = {}
    for m in re.finditer(r"\b(%s)\b\s*((?:\(?[A-Z][a-z]{2}\)?[\s\-–]*){0,4})((?:\s*~?\d{1,3}\s*%%?){%d})(?![\d.])" % (SEAS, ncol), t):
        v = [int(x) for x in re.findall(r"\d+", m[3])]
        if 96 <= sum(v) <= 104 and m[1] not in out:
            out[m[1]] = v
    rows = [[k] + v for k, v in out.items()]
    print("  CPC table", url.rsplit("/roni/", 1)[-1], len(rows), "rows", rows[:2])
    if len(rows) < 7:
        print("  sources on page:", re.findall(r"(?:src|href|data|fetch|url)\s*[=(:]\s*[\"']([^\"']+)", r.text)[-25:], len(r.text))
    return rows if len(rows) >= 7 else []


def cpc_probs():
    r = get("https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml")
    out = {}
    if r:
        t = re.sub(r"<[^>]+>", " ", r.text); t = re.sub(r"\s+", " ", t)
        m = re.search(r"ENSO Alert System Status:\s*([^.]+)\.", t); out["status"] = m.group(1).strip() if m else None
        m = re.search(r"Synopsis:\s*(.{0,400}?\.)", t); out["synopsis"] = m.group(1).strip() if m else None
        out["issued"] = (re.search(r"issued by\s*CLIMATE PREDICTION CENTER[^0-9]*(\d{1,2} [A-Z][a-z]+ \d{4})", t) or [None, None])[1]
        out["text"] = t[t.find("Synopsis"):t.find("Synopsis") + 4000] if "Synopsis" in t else t[:3000]
        m = re.search(r"next ENSO Diagnostics? Discussion is scheduled for (\d{1,2} [A-Z][a-z]+ \d{4})", t); out["next"] = m.group(1) if m else None
    base = "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/"
    old = json.loads((OUT / "cpc_probs.json").read_text()) if (OUT / "cpc_probs.json").exists() else {}
    # official probabilities (La Nina, neutral, El Nino) and strength bands (<=-2 ... >=2 degrees C); a failed read keeps the last good table with its date
    for k, u, n in (("table", "probabilities", 3), ("strength", "strengths", 9)):
        rows = next((x for x in (cpc_table(b + u + e, n) for b in (base, base.replace("www.", "")) for e in ("/", "", ".php")) if x), [])
        out[k] = rows or old.get(k)
        out[k + "_issued"] = out.get("issued") if rows else old.get(k + "_issued")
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
    d.to_csv(OUT / "psd_enso.csv.gz", index=False, compression={"method": "gzip", "mtime": 1}); ST["psd"] = [int(d.Market_Year.max()), len(d)]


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


PSL = {"dmi": "https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data", "tna": "https://psl.noaa.gov/data/correlation/tna.data",
       "soi": "https://psl.noaa.gov/data/correlation/soi.data", "nino12": "https://psl.noaa.gov/data/correlation/nina1.data",
       "nino4": "https://psl.noaa.gov/data/correlation/nina4.data", "pdo": "https://psl.noaa.gov/data/correlation/pdo.data",
       "aao": "https://psl.noaa.gov/data/correlation/aao.data", "amo": "https://psl.noaa.gov/data/correlation/amon.us.data"}


def indices():
    """Other climate drivers that condition ENSO impacts (Indian Ocean Dipole, tropical North Atlantic, SOI, Nino-1+2/4, PDO, SAM, AMO).
    NOAA PSL monthly text format: header 'start end', rows 'year m1..m12', a missing-value line after the data. Output data/enso/indices.csv (index, year, month, value)."""
    rows = []
    for k, u in PSL.items():
        r = get(u)
        if not r:
            ST["idx_" + k] = "failed"; continue
        lines = r.text.splitlines(); miss = None; n = 0
        for ln in lines[1:]:
            t = ln.split()
            if len(t) == 1:
                try: miss = float(t[0])
                except ValueError: pass
                break
            if len(t) == 13 and re.match(r"^\d{4}$", t[0]):
                for m, v in enumerate(t[1:], 1):
                    try: x = float(v)
                    except ValueError: continue
                    rows.append([k, int(t[0]), m, x]); n += 1
        rows = [r_ for r_ in rows if not (r_[0] == k and miss is not None and abs(r_[3] - miss) < 1e-6) and not (r_[0] == k and abs(r_[3]) > 90)]
        ST["idx_" + k] = n
    if rows:
        pd.DataFrame(rows, columns=["index", "year", "month", "value"]).to_csv(OUT / "indices.csv", index=False)


FAO_ITEMS = ["Coffee, green", "Sugar cane", "Cocoa beans", "Oil palm fruit", "Seed cotton, unginned"]
FAO_AREAS = ["Brazil", "Viet Nam", "Colombia", "Honduras", "Guatemala", "Indonesia", "Ethiopia", "Uganda", "India", "Thailand", "Australia", "China",
             "China, mainland", "Pakistan", "Côte d'Ivoire", "Ghana", "Cameroon", "Nigeria", "Ecuador", "Malaysia", "Mexico", "Peru", "United States of America"]


def fao_yields():
    """FAOSTAT crop yields (kg/ha) for crops USDA PSD reports only as production (coffee, sugar cane, cocoa, oil palm) -> fao_yield.csv."""
    u = "https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip"
    r = get(u, timeout=600)
    if not r or r.content[:2] != b"PK":
        ST["fao"] = "failed"; return
    z = zipfile.ZipFile(io.BytesIO(r.content))
    name = next(n for n in z.namelist() if n.endswith(".csv") and "All_Data" in n)
    keep = []
    for ch in pd.read_csv(z.open(name), encoding="latin-1", chunksize=500000, usecols=["Area", "Item", "Element", "Year", "Value"]):
        ch = ch[ch.Item.isin(FAO_ITEMS) & (ch.Area.isin(FAO_AREAS) | ch.Area.str.contains("Ivoire")) & ch.Element.isin(["Yield", "Area harvested", "Production"])]
        ch.loc[ch.Area.str.contains("Ivoire"), "Area"] = "Cote d'Ivoire"
        if len(ch): keep.append(ch)
    df = pd.concat(keep); df.to_csv(OUT / "fao_yield.csv", index=False); ST["fao"] = [int(df.Year.max()), len(df)]


MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}


def agencies():
    """Latest dated readings from other weather agencies' public pages -> agencies.json. One polite read each; a page that
    refuses or changes keeps the last good reading with its date."""
    p = OUT / "agencies.json"; out = json.loads(p.read_text()) if p.exists() else {}
    def page(u):
        try:
            r = requests.get(u, headers=H, timeout=60)
            print("  ", u, r.status_code, len(r.content)); return r if r.status_code == 200 else None
        except Exception as e:
            print("  ", u, type(e).__name__); return None
    def text(r):
        r.encoding = r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else "utf-8"
        import html
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>", " ", r.text, flags=re.S)))).replace("\u2212", "-").replace("\u2013", "-")
    def day(s):
        m = re.search(r"(\d{1,2}) ([A-Z][a-z]+) (20\d\d)", s or "")
        return f"{m[3]}-{MONTHS[m[2].lower()]:02d}-{int(m[1]):02d}" if m and m[2].lower() in MONTHS else None
    def put(k, d, now):
        old = out.get(k) or {}
        if d and now and d >= old.get("date", ""):
            out[k] = {"date": d, "now": now}; print("   ", k, d, now)
        else:
            print("   ", k, "kept", old.get("date"), "| read", d, now)
    r = page("https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/lanina/enso_evolution-status-fcsts-web.pdf")
    if r:
        try:
            from pypdf import PdfReader
            t = re.sub(r"\s+", " ", " ".join((x.extract_text() or "") for x in PdfReader(io.BytesIO(r.content)).pages[:6]))
            v = {k: m[1] for k in ("4", "3.4", "3", "1+2") if (m := re.search(r"Ni.{1,3}o %s\s+(-?\d\.\d)\s*.?C" % re.escape(k), t))}
            put("noaa_weekly", day(t), f"Weekly relative index: Niño-3.4 +{v['3.4']}°C, Niño-3 +{v['3']}°C" + (f", Niño-1+2 +{v['1+2']}°C" if "1+2" in v else "") if "3.4" in v and "3" in v else None)
        except Exception as e:
            print("    pdf", type(e).__name__, e)
    r = page("https://asmc.asean.org/asmc-el-nino/")
    if r:
        t = text(r); m = re.search(r"Relative Nino3\.4 index was (-?\d\.\d)\s*.C for (\w+ 20\d\d)", t)
        put("asmc", day((re.search(r"Updated on (.{8,20}20\d\d)", t) or [None, ""])[1]), f"Relative Niño-3.4 {float(m[1]):+.1f}°C in {m[2]}" if m else None)
    r = page("https://www.bom.gov.au/climate/enso/")
    if r:
        t = text(r); m = re.search(r"relative Ni.o3\.4 index was ([+-]?\d\.\d+)\s*.C for the week ending (\d{1,2} \w+ 20\d\d)", t); q = re.search(r"IOD index is ([+-]?\d\.\d+)", t)
        put("bom", day(m[2]) if m else None, f"Relative Niño-3.4 {m[1]}°C, week to {m[2]}" + (f"; Indian Ocean Dipole {q[1]}°C" if q else "") if m else None)
    r = page("https://ds.data.jma.go.jp/tcc/tcc/products/elnino/outlook.html")
    if r:
        t = text(r); m = re.search(r"In (\w+ 20\d\d),.{0,160}?NINO\.3.{0,120}?deviation of ([+-]\d\.\d)", t)
        put("jma", day((re.search(r"Last Updated:? (.{8,20}20\d\d)", t) or [None, ""])[1]), f"NINO.3 {m[2]}°C in {m[1]}" if m else None)
    r = page("https://climate.copernicus.eu/seasonal-forecasts")
    if r:
        put("c3s", day(text(r)), "Monthly multi-system outlook")
    p.write_text(json.dumps(out, ensure_ascii=False, indent=0)); ST["agencies"] = {k: v["date"] for k, v in out.items()}


for f in (oni, weekly, cpc_probs, agencies, psd, worldbank, indices, fao_yields):
    try:
        f()
    except Exception as e:
        print(f.__name__, "failed", repr(e)[:200]); ST[f.__name__ + "_error"] = repr(e)[:200]
ST["updated"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
(OUT / "status.json").write_text(json.dumps(ST, indent=1)); print(json.dumps(ST, indent=1)[:1500])
