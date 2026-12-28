"""USDA AgTransport downbound grain barge rates (Grain Transportation Report data), weekly, % of the 1976 tariff.

Written to data/grains/raw/agtransport/barge_rates.csv (date, location, week/month, rate). New rows are merged into
the stored file, so a short or empty answer never removes history. Prints the columns it found.
"""
from pathlib import Path
import io
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "grains" / "raw" / "agtransport" / "barge_rates.csv"
BASE = "https://agtransport.usda.gov"
UA = {"User-Agent": "Mozilla/5.0"}


def candidates():
    ids = ["deqi-uken"]
    try:
        r = requests.get(BASE + "/api/catalog/v1", params={"q": "downbound grain barge rates", "limit": 15, "domains": "agtransport.usda.gov"}, headers=UA, timeout=60)
        for x in r.json().get("results", []):
            s = x["resource"]
            print("catalog:", s["id"], s["type"], s["name"], s.get("columns_field_name"))
            if s["type"] == "dataset" and "barge rate" in s["name"].lower():
                ids.append(s["id"])
    except Exception as e:
        print("catalog failed", type(e).__name__)
    return list(dict.fromkeys(ids))


def main():
    for i in candidates():
        r = requests.get(f"{BASE}/resource/{i}.csv", params={"$limit": 2000000}, headers=UA, timeout=120)
        if r.status_code != 200:
            print(i, r.status_code); continue
        d = pd.read_csv(io.StringIO(r.text)); print(i, d.shape, d.columns.tolist()); print(d.tail(3).to_string())
        if not {"date", "location", "rate"} <= set(d.columns) or len(d) < 1000:
            continue
        d["date"] = pd.to_datetime(d.date).dt.strftime("%Y-%m-%d")
        d = d[["date", "location", "rate"]].dropna()
        if OUT.exists():
            d = pd.concat([pd.read_csv(OUT), d]).drop_duplicates(["date", "location"], keep="last")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        d.sort_values(["date", "location"]).to_csv(OUT, index=False)
        print("barge rates", len(d), d.date.min(), d.date.max(), sorted(d.location.unique())); return
    raise SystemExit("no usable barge-rate dataset, stored file kept")


if __name__ == "__main__":
    main()
