"""Data for the Index flows tab: CFTC index-trader positions, and closes and volumes of the futures the two indices hold.

data/index_flows/positions.csv  every CFTC index-trader report since 2006 (date, sym, oi, long, short); 13 farm markets
data/index_flows/closes.csv     daily closes of the contracts BCOM and the S&P GSCI hold or are about to hold (TradingView);
                                LME metals: the 3-month price (westmetall.com), stored as contract 3M
data/index_flows/volume.csv     daily volume per market, all actively traded months (refreshed once a week)
data/index_flows/oi.csv         open interest in futures at each CFTC report (futures-only report); US markets
Only new rows are fetched; everything stored stays. Contracts and codes come from data/index_flows/index_defs.json.

python pipelines/index_flows_data.py [positions] [interest] [prices] [volume]     (default: all, volume only when due)
Started by the desk clock (SCHED is set), it does nothing until the CFTC has a report the page does not show yet. One
exception: the evening of January business day 4, whose closes set the new BCOM quantities, so the final January lots
are on the page before trading starts the next day.
"""
import json, os, re, sys, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
D = Path(__file__).resolve().parent.parent / "data" / "index_flows"
MK = json.loads((D / "index_defs.json").read_text())["markets"]
CODES = "FGHJKMNQUVXZ"
NOW = datetime.now(ZoneInfo("America/New_York"))
API = "https://publicreporting.cftc.gov/resource/4zgm-a668.json"          # index traders (supplemental report)
API_FUT = "https://publicreporting.cftc.gov/resource/72hh-3qpy.json"      # disaggregated report, futures only: open interest


def load(name, cols):
    p = D / name
    return pd.read_csv(p, dtype={"date": str}) if p.exists() else pd.DataFrame(columns=cols)


def save(df, name, keys):
    df = df.drop_duplicates(keys, keep="last").sort_values(keys).reset_index(drop=True)
    df.to_csv(D / name, index=False)
    return df


# ---------------------------------------------------------------- CFTC positions
def positions():
    old = load("positions.csv", ["date", "sym", "oi", "long", "short"]); new = []; bad = 0
    for sym, m in MK.items():
        if "cftc" not in m:
            continue
        have = old[old.sym == sym].date.max() if (old.sym == sym).any() else "2006-01-01"
        since = (pd.Timestamp(have) - timedelta(days=14)).strftime("%Y-%m-%d")
        url = (f"{API}?$select=report_date_as_yyyy_mm_dd,open_interest_all,cit_positions_long_all,cit_positions_short_all"
               f"&$where=cftc_contract_market_code='{m['cftc']}' AND report_date_as_yyyy_mm_dd >= '{since}'&$order=report_date_as_yyyy_mm_dd ASC&$limit=10000")
        for k in range(3):
            try:
                r = requests.get(url, timeout=60); r.raise_for_status(); rows = r.json(); break
            except Exception as e:
                print(f"  {sym} CFTC retry {k + 1}: {str(e)[:90]}"); rows = None; time.sleep(4 * (k + 1))
        if rows is None:
            bad += 1; continue
        n = lambda x, f: int(float(x.get(f) or 0))
        new += [dict(date=x["report_date_as_yyyy_mm_dd"][:10], sym=sym, oi=n(x, "open_interest_all"), long=n(x, "cit_positions_long_all"), short=n(x, "cit_positions_short_all")) for x in rows]
        time.sleep(0.6)
    df = save(pd.concat([old, pd.DataFrame(new)], ignore_index=True), "positions.csv", ["date", "sym"])
    print(f"positions: {len(df)} rows to {df.date.max()}, {len(df) - len(old)} new, {bad} markets failed")
    return bad


def interest():
    code = {m.get("cftc") or m.get("cot"): s for s, m in MK.items() if m.get("cftc") or m.get("cot")}
    old = load("oi.csv", ["date", "sym", "oi"]); since = (pd.Timestamp(old.date.max() if len(old) else "2020-01-01") - timedelta(days=14)).strftime("%Y-%m-%d")
    url = (f"{API_FUT}?$select=report_date_as_yyyy_mm_dd,cftc_contract_market_code,open_interest_all&$where=report_date_as_yyyy_mm_dd >= '{since}'"
           f" AND cftc_contract_market_code in({','.join(repr(c) for c in code)})&$limit=50000")
    for k in range(3):
        try:
            r = requests.get(url, timeout=90); r.raise_for_status(); rows = r.json(); break
        except Exception as e:
            print(f"  open interest retry {k + 1}: {str(e)[:90]}"); rows = []; time.sleep(4 * (k + 1))
    new = pd.DataFrame([dict(date=x["report_date_as_yyyy_mm_dd"][:10], sym=code[x["cftc_contract_market_code"].strip()], oi=int(float(x["open_interest_all"]))) for x in rows], columns=["date", "sym", "oi"])
    df = save(pd.concat([old, new], ignore_index=True), "oi.csv", ["date", "sym"])
    print(f"open interest: {len(df)} rows to {df.date.max()}, {len(df) - len(old)} new, {new.sym.nunique()} of {len(code)} markets read")
    return new.sym.nunique() < len(code)


# ---------------------------------------------------------------- TradingView closes and volumes
def code(sym, letter, y, m):
    """Contract held at the start of month m of year y -> 'H2027'."""
    k = CODES.index(letter) + 1
    return f"{letter}{y if k >= m else y + 1}"


def held_contracts(today):
    """Contracts either index holds from now to two months ahead, plus the January set from October on."""
    months = [(today.year + (today.month - 1 + i) // 12, (today.month - 1 + i) % 12 + 1) for i in range(3)]
    if today.month >= 10 or today.month == 1:
        y = today.year + (today.month >= 10); months += [(y, 1), (y, 2)]
    return {(s, code(s, m[ix][mm - 1], yy, mm)) for s, m in MK.items() if "tv" in m for ix in ("bcom", "gsci") if ix in m for yy, mm in months}


def listed(today):
    """Every month trading over the next year (two years in crude and gas) and those that expired in the last three months."""
    out = set()
    for s, m in MK.items():
        if "tv" not in m:
            continue
        for i in range(-3, 25 if s in ("CL", "BRN", "NG") else 13):
            y, mm = today.year + (today.month - 1 + i) // 12, (today.month - 1 + i) % 12 + 1
            if CODES[mm - 1] in m["tv"][2]:
                out.add((s, f"{CODES[mm - 1]}{y}"))
    return out


def bars(want, n):
    from tvDatafeed import TvDatafeed, Interval
    from tvdates import trade_dates
    tv = TvDatafeed(); out = []; miss = []
    last_ok = str((NOW if NOW.hour >= 18 else NOW - timedelta(days=1)).date())          # today's bar only after settlement
    for s, c in sorted(want):
        ex, root, _ = MK[s]["tv"]; d = None
        for k in range(2):
            try:
                d = tv.get_hist(symbol=f"{root}{c}", exchange=ex, interval=Interval.in_daily, n_bars=n)
            except Exception as e:
                print(f"  {ex}:{root}{c} {str(e)[:80]}")
            if d is not None and len(d):
                break
            time.sleep(4)
        time.sleep(0.6)
        if d is None or not len(d):
            miss.append(f"{ex}:{root}{c}"); continue
        f = pd.DataFrame({"date": trade_dates(d.index).date.astype(str), "sym": s, "contract": c, "close": d.close.round(5).values, "volume": d.volume.fillna(0).values})
        out.append(f[f.date <= last_ok])
    return (pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["date", "sym", "contract", "close", "volume"])), miss


def lme():
    """3-month LME prices of the current year from westmetall.com's public tables (the page its robots.txt allows)."""
    H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}; out = []; miss = []
    for s, m in MK.items():
        if "lme" not in m:
            continue
        try:
            r = requests.get(f"https://www.westmetall.com/en/markdaten.php?action=table&field={m['lme']}", headers=H, timeout=45); r.raise_for_status(); n = 0
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", r.text, re.S):
                c = [re.sub("<[^>]+>", "", x).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
                if len(c) >= 3 and re.match(r"\d{1,2}\. \w+ \d{4}", c[0]) and re.match(r"^[\d,.]+$", c[2]):
                    out.append({"date": pd.to_datetime(c[0].replace(".", ""), format="%d %B %Y").strftime("%Y-%m-%d"), "sym": s, "contract": "3M", "close": float(c[2].replace(",", ""))}); n += 1
            if not n:
                miss.append(s)
        except Exception as e:
            print(f"  LME {s}: {str(e)[:90]}"); miss.append(s)
        time.sleep(1.5)
    return pd.DataFrame(out, columns=["date", "sym", "contract", "close"]), miss


def prices():
    want = held_contracts(NOW.date()); b, miss = bars(want, 60); L, lm = lme()
    b = pd.concat([b, L[L.date >= "2026-10-01"]], ignore_index=True); miss += lm
    b = b[b.close > 0]
    df = save(pd.concat([load("closes.csv", ["date", "sym", "contract", "close"]), b[["date", "sym", "contract", "close"]]], ignore_index=True), "closes.csv", ["sym", "contract", "date"])
    print(f"closes: {len(want) - len(miss)} of {len(want)} contracts, latest {b.date.max() if len(b) else 'none'}, {len(df)} rows stored; missing {miss}")
    return len(miss) > 0.3 * len(want)


def volume(force=False):
    old = load("volume.csv", ["date", "sym", "volume"])
    if not force and len(old) and (NOW.date() - pd.Timestamp(old.date.max()).date()).days < 6:
        print("volume: up to date"); return 0
    want = listed(NOW.date()); b, miss = bars(want, 90)
    v = b.groupby(["date", "sym"], as_index=False).volume.sum()
    v = v[v.volume > 0]; v["volume"] = v.volume.round().astype(int)
    # a day with only part of the months in is replaced later; never let it lower a figure already stored
    m = pd.concat([old, v], ignore_index=True).sort_values("volume")
    df = save(m, "volume.csv", ["date", "sym"])
    print(f"volume: {len(want) - len(miss)} of {len(want)} contracts, {len(df)} rows stored; missing {miss}")
    return len(miss) > 0.3 * len(want)


# ---------------------------------------------------------------- clock runs: only with a new CFTC report
def up_to_date():
    """The page already shows the latest stored report, and its last build had every price."""
    try:
        j = json.loads((D / "index_flows.json").read_text())
    except (OSError, ValueError):
        return False
    return j["positions"]["report"] == load("positions.csv", ["date"]).date.max() and not j.get("partial")


def fix_due():
    """January: the day whose closes set the new BCOM quantities (business day 4), if those closes are in but the page's
    estimate still uses earlier ones. Looks until the last trade day, so a missed or failed run is made good."""
    if NOW.month != 1:
        return None
    sys.path.insert(0, str(D.parent.parent / "models"))
    from index_flows import bdays
    J = bdays(NOW.year, 1); closed = str((NOW if NOW.hour >= 18 else NOW - timedelta(days=1)).date())
    try:
        e = json.loads((D / "index_flows.json").read_text()).get("estimate")
    except (OSError, ValueError):
        return None                       # no page yet: the run goes through anyway
    return J[3] if J[3] <= closed <= J[8] and e and not e["fixed"] else None


def report_late():
    """The CFTC's latest scheduled report (positions date) is out by its calendar, but not in the data yet."""
    import cot_schedule
    exp = cot_schedule.expected_asof(NOW)
    return exp if exp and exp > load("positions.csv", ["date"]).date.max() else None


if __name__ == "__main__":
    jobs = sys.argv[1:] or ["positions", "interest", "prices", "volume"]
    bad = []; fix = fix_due() if os.environ.get("SCHED") else None
    for j in jobs:
        if {"positions": positions, "interest": interest, "prices": prices, "volume": volume, "volume!": lambda: volume(True)}[j]():
            bad.append(j)
        if j == "positions" and os.environ.get("SCHED") and up_to_date() and not fix:
            late = report_late()
            print("no new CFTC report" + (f"; positions of {late} are due, so the clock tries again" if late else ", none due"))
            if os.environ.get("GITHUB_OUTPUT"):
                Path(os.environ["GITHUB_OUTPUT"]).open("a").write("skip=yes\n")
            sys.exit(1 if late else 0)
    if fix:
        c = load("closes.csv", ["date", "sym"]); last = c[c.sym.isin([k for k, m in MK.items() if "cftc" in m])].groupby("sym").date.max().min()
        print(f"closes of {fix} set the new BCOM quantities; farm closes are in to {last}")
        if last < fix:
            bad.append(f"closes of {fix}")
    if bad:
        print("::warning::index flows data incomplete: " + ", ".join(bad)); sys.exit(1)
