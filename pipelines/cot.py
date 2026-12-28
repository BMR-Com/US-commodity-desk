"""CFTC Commitments of Traders for the desk's contracts (no key), full history.

Writes data/cot/<sym>_<set>.csv from the Disaggregated futures-and-options combined report (Socrata dataset
kh3c-gbw2, set "fo") and the futures-only version (72hh-3qpy, set "fut").

The CFTC publishes twice a week from 16 Dec 2026 (Wednesday release = Monday positions, Friday release = Wednesday
positions; weekly with Tuesday positions before). The desk's models count weeks, so <sym>_<set>.csv keeps one row per
Monday-Sunday week: the newest report of that week (the latest row is always the newest report). Every report since
1 Dec 2026 is in <sym>_<set>_reports.csv (gives the change since the previous report). Calendar: pipelines/cot_schedule.py.
"""
import csv, io, os, sys, time
from datetime import datetime
from pathlib import Path
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cot_schedule  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data" / "cot"
H = {"User-Agent": "Mozilla/5.0 (BMR-Com research; github actions)"}
CODES = {  # CFTC contract market codes
    "DC": "052641", "GDK": "052644", "GNF": "052642", "DY": "052645", "CB": "050642", "CSC": "063642",
    "HE": "054642", "LE": "057642", "GF": "061641",
    "ZC": "002602", "ZS": "005602", "ZM": "026603", "ZL": "007601", "ZW": "001602", "KE": "001612", "ZR": "039601",
    "CT": "033661",
    "NG": "023651", "CL": "067651", "HO": "022651", "RB": "111659",
    # metals desk: COMEX gold, silver, copper, aluminum Midwest premium (AUP; COMEX aluminum ALI 191691 is reported
    # only in weeks with enough traders, so the desk uses AUP for aluminum positioning)
    "GC": "088691", "SI": "084691", "HG": "085692", "AUP": "191693",
    # NYMEX platinum and palladium (weekly, continuous)
    "PL": "076651", "PA": "075651",
}
SETS = {"fo": "kh3c-gbw2", "fut": "72hh-3qpy"}
DCOL = "report_date_as_yyyy_mm_dd"


def fetch(ds, code):
    rows, off = [], 0
    while True:
        u = (f"https://publicreporting.cftc.gov/resource/{ds}.csv?cftc_contract_market_code={code}"
             f"&$order=report_date_as_yyyy_mm_dd&$limit=50000&$offset={off}")
        for i in range(3):
            try:
                r = requests.get(u, headers=H, timeout=120)
                if r.status_code == 200:
                    break
            except Exception as e:
                print("err", e)
            time.sleep(5)
        else:
            return rows
        part = list(csv.DictReader(io.StringIO(r.text)))
        rows += part
        if len(part) < 50000:
            return rows
        off += 50000


def weekly(rows):
    """Newest report of each Monday-Sunday week, in date order."""
    import pandas as pd
    if not rows:
        return rows
    df = pd.DataFrame(rows)
    df = df.drop_duplicates(DCOL, keep="last")
    return cot_schedule.last_per_week(df, DCOL).to_dict("records")


def latest_ok():
    """True when the CFTC has published the latest scheduled report (positions date per pipelines/cot_schedule.py)."""
    exp = cot_schedule.expected_asof(grace_min=0)
    code = next(iter(CODES.values()))
    u = (f"https://publicreporting.cftc.gov/resource/{SETS['fo']}.json?cftc_contract_market_code={code}"
         "&$select=max(report_date_as_yyyy_mm_dd) as d")
    try:
        d = requests.get(u, headers=H, timeout=60).json()[0]["d"][:10]
        print("CFTC latest", d, "expected", exp)
        return exp is None or d >= exp
    except Exception as e:
        print("check failed", e); return False


def write(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    # Release days (Wed and Fri from 16 Dec 2026, 3:30 pm ET; holiday-moved days per the CFTC calendar):
    # after the release time, wait up to COT_WAIT minutes for the new report before fetching
    now = datetime.now(cot_schedule.ET)
    if cot_schedule.is_release_day(now) and cot_schedule.last_release(now) == now.date():
        end = time.time() + 60 * float(os.environ.get("COT_WAIT", "40"))
        while not latest_ok() and time.time() < end:
            time.sleep(120)
    for sym, code in CODES.items():
        if sys.argv[1:] and sym not in sys.argv[1:]:
            continue
        for tag, ds in SETS.items():
            rows = fetch(ds, code)
            if not rows:
                print(sym, tag, "no rows")
                continue
            recent = [x for x in rows if x.get(DCOL, "")[:10] >= "2026-12-01"]
            if recent:
                write(OUT / f"{sym}_{tag}_reports.csv", recent)
            wk = weekly(rows)
            write(OUT / f"{sym}_{tag}.csv", wk)
            print(sym, tag, len(rows), "reports,", len(wk), "weeks, latest", rows[-1].get(DCOL, "")[:10])
