"""Per-contract daily futures history (including expired contracts) from TradingView.

LONDON holds the European benchmarks (ICE Futures Europe and ICE Endex). Yahoo does not carry them, so TradingView is the
only free feed. They live in the same folder and format but stay out of SPEC, which other scripts loop over.

Needed for convergence backtests: where did each contract trade before expiry vs the cash
number it settled to. Writes data/contracts/<SYM>.csv (contract, date, close, volume), merging
with what is already stored; expired contracts already stored are not re-fetched.
"""
import sys, time
from pathlib import Path
import pandas as pd
from tvDatafeed import TvDatafeed, Interval
sys.path.insert(0, str(Path(__file__).resolve().parent))
from tvdates import trade_dates, fix_stored  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data" / "contracts"
CODES = "FGHJKMNQUVXZ"
SPEC = {  # sym: (exchange, TV root, months, first year)
    "HE": ("CME", "HE", "GJKMNQVZ", 2006),
    "LE": ("CME", "LE", "GJMQVZ", 2006),
    "GF": ("CME", "GF", "FHJKQUVX", 2006),
    "DC": ("CME", "DC", CODES, 2006),
    "GDK": ("CME", "GDK", CODES, 2012),
    "CSC": ("CME", "CSC", CODES, 2012),
    "CB": ("CME", "CB", CODES, 2012),
    "GNF": ("CME", "GNF", CODES, 2012),
    "DY": ("CME", "DY", CODES, 2012),
    "ZC": ("CBOT", "ZC", "HKNUZ", 2006),
    "ZS": ("CBOT", "ZS", "FHKNQUX", 2006),
    "ZM": ("CBOT", "ZM", "FHKNQUVZ", 2008),
    "ZL": ("CBOT", "ZL", "FHKNQUVZ", 2008),
    "ZW": ("CBOT", "ZW", "HKNUZ", 2006),
    "KE": ("CBOT", "KE", "HKNUZ", 2008),
    "ZR": ("CBOT", "ZR", "FHKNUX", 2006),   # rough rice
    "CT": ("ICEUS", "CT", "HKNZ", 2006),   # ICE cotton No. 2: Mar, May, Jul, Dec (October ignored)
    # energy desk (NYMEX, every month)
    "NG": ("NYMEX", "NG", CODES, 2015), "CL": ("NYMEX", "CL", CODES, 2015),
    "HO": ("NYMEX", "HO", CODES, 2015), "RB": ("NYMEX", "RB", CODES, 2015),
    # Bursa Malaysia crude palm oil (ringgit), every month
    "FCPO": ("MYX", "FCPO", CODES, 2014),
    # metals desk (COMEX): gold, silver, copper in their active delivery months; aluminum and the aluminum Midwest
    # premium (AUP, cash-settled; the aluminum contract with continuous CFTC COT) every month
    "GC": ("COMEX", "GC", "GJMQVZ", 2010), "SI": ("COMEX", "SI", "HKNUZ", 2010), "HG": ("COMEX", "HG", "HKNUZ", 2010),
    "ALI": ("COMEX", "ALI", CODES, 2020), "AUP": ("COMEX", "AUP", CODES, 2018),
    # NYMEX platinum (Jan, Apr, Jul, Oct) and palladium (Mar, Jun, Sep, Dec) in their active delivery months
    "PL": ("NYMEX", "PL", "FJNV", 2010), "PA": ("NYMEX", "PA", "HMUZ", 2010),
}
LONDON = {  # every month: Brent $/bbl, low sulphur gasoil $/t, UK gas pence/therm (NBP), Dutch gas euro/MWh (TTF, ICE Endex)
    "BRN": ("ICEEUR", "BRN", CODES, 2000), "ULS": ("ICEEUR", "ULS", CODES, 2000),
    "NBP": ("ICEEUR", "GWM", CODES, 2000), "TTF": ("ICEENDEX", "TFM", CODES, 2014),
}
BARS = dict.fromkeys(LONDON, 500)   # trading days kept per contract (800 for everything else)


def fx():
    """Daily dollar price of the pound and the euro, for turning London and Dutch prices into dollars"""
    tv = TvDatafeed(); p = OUT.parent / "london" / "fx.csv"; old = pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["date", "GBPUSD", "EURUSD"]); cols = []
    for k in ("GBPUSD", "EURUSD"):
        d = tv.get_hist(symbol=k, exchange="FX_IDC", interval=Interval.in_daily, n_bars=60 if len(old) > 2000 else 5000)
        x = pd.Series(d.close.values, trade_dates(d.index, "FX_IDC").date.astype(str)); x = x[pd.to_datetime(x.index).dayofweek < 5]; cols.append(x[~x.index.duplicated(keep="last")].rename(k)); time.sleep(1.2)
    new = pd.concat(cols, axis=1).dropna().rename_axis("date").reset_index()
    out = pd.concat([old, new]).drop_duplicates("date", keep="last").sort_values("date"); p.parent.mkdir(parents=True, exist_ok=True); out.round(5).to_csv(p, index=False)
    print("FX", len(out), "days to", out.date.iloc[-1])


def no_slips(f):
    """Leave out a close more than twice, or less than half, both the day before and the day after (a slipped decimal point)"""
    a, b = f.close / f.close.shift(1), f.close / f.close.shift(-1)
    return f[~(((a > 2) & (b > 2)) | ((a < .5) & (b < .5) & (f.close > 0)))]


def run(sym):
    ex, root, months, y0 = {**SPEC, **LONDON}[sym]; bars = BARS.get(sym, 800)
    p = OUT / f"{sym}.csv"
    have = pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["contract", "date", "close", "volume"])
    if len(have):   # one-time repair of rows stored before the trade-date fix (idempotent on corrected data)
        have["date"] = have.groupby("contract", group_keys=False).date.apply(lambda s: fix_stored(s.values).dt.strftime("%Y-%m-%d").set_axis(s.index))
    done = set(have.contract.unique())
    today = pd.Timestamp.now()
    tv = TvDatafeed()
    frames = [have]
    for y in range(y0, today.year + 3):
        for m in months:
            c = f"{root}{m}{y}"
            mi = CODES.index(m) + 1
            expired_long_ago = pd.Timestamp(y, mi, 1) < today - pd.Timedelta(days=75)
            if c in done and expired_long_ago:
                continue
            if pd.Timestamp(y, mi, 1) > today + pd.Timedelta(days=760):
                continue
            d = None
            for attempt in range(2):
                try:
                    d = tv.get_hist(symbol=c, exchange=ex, interval=Interval.in_daily, n_bars=bars)
                    break
                except Exception as e:
                    print(c, "err", str(e)[:80])
                    time.sleep(5)
            time.sleep(1.2)
            if d is None or not len(d):
                continue
            f = pd.DataFrame({"contract": c, "date": trade_dates(d.index, ex).date.astype(str),
                              "close": d.close.round(4).values, "volume": d.volume.values})
            frames.append(no_slips(f) if sym in LONDON else f)
            done.add(c)
    out = pd.concat(frames).drop_duplicates(["contract", "date"], keep="last").sort_values(["contract", "date"])
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(p, index=False)
    print(sym, out.contract.nunique(), "contracts", len(out), "rows to", out.date.max())
    if sym in LONDON and out.date.max() < str((today - pd.Timedelta(days=6)).date()):   # four days is the longest holiday break
        raise RuntimeError(f"newest price is {out.date.max()}")


if __name__ == "__main__":
    late = []
    for s in (sys.argv[1:] or [*SPEC, *LONDON, "FX"]):
        try:
            fx() if s == "FX" else run(s)
        except Exception as e:
            print(s, "FAILED", e)
            late += [s] if s in LONDON or s == "FX" else []
    if late:
        print("::error::London prices late or missing: " + " ".join(late)); sys.exit(1)
