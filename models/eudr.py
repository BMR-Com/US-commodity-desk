# EU deforestation rule (EUDR): share of each origin's exports that goes to the EU, by commodity.
# Reads the UN Comtrade file kept by pipelines/geo.py and writes data/eudr.json. Runs each time the site is built.
# Only each exporter's 15 largest buyers are in the file, so an EU share is a floor ("at least").
# The same file is used in the softs and US commodity desks.
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
EU = set("AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE".split())
KEEP = ("coffee", "soybeans", "meal", "oil", "palm", "beef")


def main():
    src = ROOT / "data/geo/raw/comtrade.json"
    if not src.exists():
        return
    raw = json.loads(src.read_text())
    out = {}
    for k in KEEP:
        rows = []
        for name, e in (raw["data"].get(k, {}).get("exporters") or {}).items():
            tot = e.get("total_t") or 0
            if name == "European Union" or tot < 50000 or not e.get("partners"):
                continue
            eu = sum(p[3] or 0 for p in e["partners"] if p[2] in EU)
            rows.append({"country": name, "year": e["year"], "total_t": round(tot), "eu_t": round(eu), "share": round(100 * eu / tot, 1)})
        big = max([r["total_t"] for r in rows], default=0)
        rows = [r for r in rows if r["total_t"] >= 0.02 * big]   # leave out very small exporters
        if rows:
            out[k] = sorted(rows, key=lambda r: -r["total_t"])
    if out:   # never replace good data with nothing
        (ROOT / "data/eudr.json").write_text(json.dumps({"fetched": raw.get("generated"), "source": raw.get("source"), "exports": out}, separators=(",", ":")))


if __name__ == "__main__":
    main()
