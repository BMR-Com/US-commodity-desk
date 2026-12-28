"""EIA Open Data v2 series for the Biofuels Desk (BMR-Com/biofuels copies the result): feedstock use and plant capacity
(monthly), Monthly Energy Review biofuel tables, daily spot diesel and jet. EIA's file downloads refuse GitHub's servers
since December 2026; the official API with the EIA_API_KEY secret does not. Output data/energy/biofuels.json; each block
is replaced only by a complete new one. The key is never printed."""
import json, os, sys, time
from pathlib import Path
import requests

KEY = os.environ.get("EIA_API_KEY", "")
OUT = Path(__file__).resolve().parent.parent / "data" / "energy" / "biofuels.json"
FEEDS = {"EPOOBDSO_": "Soybean oil", "EPOOBDCNO_": "Corn oil (DCO)", "EPOOBDCO_": "Canola oil", "EPOOBDFSTL_": "Tallow",
         "EPOOBDFSYG_": "Yellow grease (incl. UCO)", "EPOOBDFSWG_": "White grease", "EPOOBDFSPT_": "Poultry fat", "EPOOBDVOO_": "Other vegetable oils",
         "EPOOBDAFO_": "Other waste oils/fats", "EPOOBDSOD_": "Soybean oil - biodiesel plants", "EPOOBDSOR_": "Soybean oil - renewable diesel plants"}
SPOT = {"EER_EPD2DXL0_PF4_Y35NY_DPG": "nyh_ulsd", "EER_EPD2DXL0_PF4_RGC_DPG": "usgc_ulsd", "EER_EPD2DC_PF4_Y05LA_DPG": "la_carb_ulsd", "EER_EPJK_PF4_RGC_DPG": "usgc_jet"}


def rows(route, **q):
    out, off = [], 0
    while True:
        p = {"api_key": KEY, "data[0]": "value", "length": 5000, "offset": off, "sort[0][column]": "period", "sort[0][direction]": "asc", **q}
        for i in range(4):
            try:
                r = requests.get(f"https://api.eia.gov/v2/{route}/data/", params=p, timeout=90)
                if r.status_code == 200:
                    break
                print(route, r.status_code)
            except requests.RequestException as e:
                print(route, type(e).__name__)
            time.sleep(4 * (i + 1))
        else:
            raise RuntimeError(f"{route}: no answer")
        d = r.json()["response"]["data"]; out += d; off += 5000
        if len(d) < 5000:
            return out


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def feedstocks():
    s = {}
    for r in rows("petroleum/pnp/feedbiofuel", frequency="monthly", start="2021-01"):
        k = next((l for f, l in FEEDS.items() if f in r["series"]), None); v = num(r["value"])
        if k and v is not None:
            s.setdefault(k, {})[r["period"]] = v
    assert "Soybean oil" in s, "soybean oil missing"
    return {"asof": max(s["Soybean oil"]), "unit": "million lb", "series": {k: [[m, round(x, 1)] for m, x in sorted(v.items())] for k, v in s.items()}}


def capacity():
    s = {}
    for r in rows("petroleum/pnp/capbio", frequency="monthly", start="2021-01"):
        v = num(r["value"])
        if v is not None:
            s.setdefault(r["series-description"], {})[r["period"]] = v
    return {"asof": max(max(v) for v in s.values()), "unit": "million gal/yr", "series": {k: [[m, x] for m, x in sorted(v.items())] for k, v in s.items()}}


def mer():
    s = {}
    old = json.loads(MSN.read_text()) if MSN.exists() else []
    for i in range(0, len(old), 15):
        q = {f"facets[msn][{j}]": m for j, m in enumerate(old[i:i + 15])}
        for r in rows("total-energy", frequency="monthly", start="2010-01", **q):
            v = num(r["value"])
            if v is not None:
                x = s.setdefault(r["msn"], {"desc": r["seriesDescription"], "unit": r["unit"], "data": {}}); x["data"][r["period"]] = v
    return {"asof": max(max(x["data"]) for x in s.values()), "series": {k: {**x, "data": [[m, round(v, 3)] for m, v in sorted(x["data"].items())]} for k, x in s.items()}}


MSN = Path(__file__).resolve().parent.parent / "data" / "energy" / "biofuels_msn.json"


def spot():
    s = {}
    q = {f"facets[series][{j}]": m for j, m in enumerate(SPOT)}
    for r in rows("petroleum/pri/spt", frequency="daily", start="2018-01-01", **q):
        v = num(r["value"])
        if v is not None:
            s.setdefault(SPOT[r["series"]], {})[r["period"]] = round(v, 4)
    return {"asof": max(max(v) for v in s.values()), "unit": "$/gal", "series": {k: [[d, x] for d, x in sorted(v.items())] for k, v in s.items()}}


if __name__ == "__main__":
    if not KEY:
        sys.exit("no EIA_API_KEY")
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    bad = 0
    for n, f in (("feedstocks", feedstocks), ("capacity", capacity), ("mer", mer), ("spot", spot)):
        try:
            out[n] = f(); print(n, out[n]["asof"], list(out[n]["series"])[:12])
        except Exception as e:
            bad += 1; print(n, "failed:", type(e).__name__, str(e).replace(KEY, "***")[:150])
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    sys.exit(1 if bad == 4 else 0)
