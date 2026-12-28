"""Daily OHLCV for charts and technicals: the continuous front month (~10 years) and the next listed contracts
that have not expired. Writes data/ohlc/<SYM>.csv (series, date, open, high, low, close, volume);
series = 'cont' or the contract code (e.g. ZCZ2026).

Source: Yahoo Finance first (free; CBOT/CME ~10 min delayed, ICE US ~30 min), e.g. ZC=F for the front month and
ZCZ26.CBT for a contract; TradingView (tvdatafeed, no login, also free and ~10 min delayed) only as a fallback
for a series Yahoo does not return. During the day session Yahoo's last bar is the latest trade, not a settlement; evening and overnight bars are left out (settled()).
"""
import sys, time
from pathlib import Path
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contracts import SPEC, CODES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "ohlc"
N_ACTIVE = {"DC": 6, "GDK": 6, "CSC": 6, "CB": 6, "GNF": 6, "DY": 6, "HE": 5, "LE": 5, "GF": 5,
            "ZC": 5, "ZS": 6, "ZM": 6, "ZL": 6, "ZW": 5, "KE": 5, "ZR": 5, "CT": 5, "NG": 8, "CL": 8, "HO": 6, "RB": 6, "FCPO": 6,
            "GC": 6, "SI": 5, "HG": 5, "ALI": 8, "AUP": 8, "PL": 4, "PA": 4}


def last_trade_guess(sym, y, m):
    """Rough last trading day, only used to decide which contracts are still live."""
    if sym in ("ZC", "ZS", "ZM", "ZL", "ZW", "KE", "ZR"):
        return pd.Timestamp(y, m, 14)
    if sym == "CT":
        return pd.Timestamp(y, m, 8)        # ~17 business days before month end
    if sym == "FCPO":
        return pd.Timestamp(y, m, 15)       # Bursa: noon on the 15th of the delivery month
    if sym == "HE":
        return pd.Timestamp(y, m, 14)
    if sym in ("GC", "SI", "HG", "ALI", "PL", "PA"):   # COMEX/NYMEX metals: last trade 3rd-last business day of the delivery month
        return pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0) - pd.Timedelta(days=4)
    if sym in ("NG", "CL", "HO", "RB"):      # NYMEX energy stops trading in the month before delivery
        return pd.Timestamp(y, m, 1) - pd.Timedelta(days={"NG": 4, "CL": 10}.get(sym, 1))
    if sym in ("DC", "GDK", "CSC", "CB", "GNF", "DY"):
        return pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=3)
    return pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0)


def active(sym, today):
    ex, root, months, _ = SPEC[sym]
    out = []
    for y in range(today.year, today.year + 3):
        for m in months:
            mi = CODES.index(m) + 1
            if last_trade_guess(sym, y, mi) >= today.normalize():
                out.append(f"{root}{m}{y}")
    return out[:N_ACTIVE.get(sym, 5)]


YH = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
Y_SUFFIX = {"CME": ".CME", "CBOT": ".CBT", "ICEUS": ".NYB", "NYMEX": ".NYM", "COMEX": ".CMX"}


def yahoo_symbol(series, root, ex):
    """'cont' -> ZC=F; 'ZCZ2026' -> ZCZ26.CBT."""
    if series == "cont":
        return f"{root}=F"
    return f"{series[:-4]}{series[-2:]}{Y_SUFFIX[ex]}"


def yahoo(ysym, rng):
    for host in ("query1", "query2"):
        try:
            r = requests.get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{ysym}?range={rng}&interval=1d", headers=YH, timeout=40)
            if r.status_code != 200:
                continue
            j = r.json()["chart"]["result"][0]
            if not j.get("timestamp"):
                return None
            q = j["indicators"]["quote"][0]
            tz = j["meta"].get("exchangeTimezoneName", "America/New_York")
            # a session that opens the evening before is dated by its trade date (as exchanges and TradingView do)
            dates = (pd.to_datetime(j["timestamp"], unit="s", utc=True).tz_convert(tz) + pd.Timedelta(hours=8)).date
            d = pd.DataFrame({"open": q["open"], "high": q["high"], "low": q["low"], "close": q["close"], "volume": q["volume"]}, index=dates)
            d = d.dropna(subset=["close"])
            return d[~d.index.duplicated(keep="last")]
        except Exception as e:
            print(ysym, "yahoo err", str(e)[:80])
        time.sleep(2)
    return None


def get(tv, symbol, ex, n):
    for attempt in range(3):
        try:
            d = tv.get_hist(symbol=symbol, exchange=ex, interval=Interval.in_daily, n_bars=n)
            if d is not None and len(d):
                import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parent))
                from tvdates import trade_dates
                d.index = trade_dates(d.index, ex)    # evening-session bars belong to the next trade date
                return d[~d.index.duplicated(keep="last")]
        except Exception as e:
            print(symbol, "err", str(e)[:80])
        time.sleep(4)
    return None

ARCHIVE = Path(__file__).resolve().parent.parent / "data" / "price_archive" / "ohlc"


def archive(sym, out):
    """Keep every bar ever fetched, in case Yahoo/TradingView stop working. data/ohlc/<SYM>.csv holds only the
    rolling window (front ~10 years + live contracts) that the models read; data/price_archive/ohlc/<SYM>.csv adds
    each run's bars to what is stored and never drops rows (a re-fetched bar replaces the stored one)."""
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    p = ARCHIVE / f"{sym}.csv"
    a = pd.concat([pd.read_csv(p, dtype={"date": str}), out]) if p.exists() else out
    a = a.drop_duplicates(["series", "date"], keep="last").sort_values(["series", "date"])
    a.to_csv(p, index=False)


def settled(d, old):
    """From 6 pm New York Yahoo serves the evening session (cotton trades from 9 pm) under today's or tomorrow's date and drops the day
    that has just settled, or keeps that day with a volume of zero. Keep the settled bar stored earlier in the day, and leave overnight
    bars out until 8 am. A day's bar counts as whole when its range is at least half the usual one."""
    now = pd.Timestamp.now(tz="America/New_York"); today = now.date()
    d = d[[x.weekday() < 5 for x in pd.to_datetime(d.index)]].copy()
    if old is not None and len(old):         # a zero volume from Yahoo never replaces a volume already stored
        v = old.volume.reindex(d.index); m = (d.volume.fillna(0) == 0) & (v.fillna(0) > 0)
        d.loc[m, "volume"] = v[m]
    if now.hour < 8:
        return d[[x < today for x in d.index]]
    if now.hour >= 18:
        d = d[[x <= today for x in d.index]]
        past = d[[x != today for x in d.index]]; usual = float((past.high - past.low).tail(10).median() or 0)
        n = d.loc[today] if today in d.index else None
        o = old.loc[today] if old is not None and today in old.index else None
        size = lambda b: float(b.high - b.low)
        if o is not None and (n is None or size(o) >= size(n) or float(o.volume or 0) >= float(n.volume or 0)):
            d = pd.concat([past, old[old.index == today].tail(1)[past.columns]])
        elif n is not None and o is None and size(n) < 0.5 * usual:
            d = past
    return d


def stored(sym):
    """bars already in the archive, by series"""
    p = ARCHIVE / f"{sym}.csv"
    if not p.exists():
        return {}
    a = pd.read_csv(p); a = a[a.date >= str((pd.Timestamp.now() - pd.Timedelta(days=12)).date())]
    return {s: g.assign(date=pd.to_datetime(g.date).dt.date).set_index("date")[["open", "high", "low", "close", "volume"]] for s, g in a.groupby("series")}


def settle(sym, out):
    """Yahoo's newest bar closes on the last trade; it is corrected to the exchange settlement overnight. For CME, CBOT, NYMEX and COMEX the
    contract history (data/contracts, TradingView, fetched after the close) already has the settlement that evening, so use it for the last
    two weeks. Checked against CME's own files for 18 to 22 December 2026: no difference. TradingView shows no volume on the settled
    bar that evening; a row with some volume but under 90% of the day's was fetched during the session and is left out, as is anything
    more than 3% away. ICE markets get their settlement only overnight from
    both sources, so nothing is changed for them here; the 06:40 UTC run on the softs desk picks it up."""
    p = ROOT / "data" / "contracts" / f"{sym}.csv"
    if SPEC.get(sym, ("",))[0] not in ("CME", "CBOT", "NYMEX", "COMEX") or not p.exists():
        return out
    c = pd.read_csv(p, dtype={"date": str}); c = c[c.date >= str((pd.Timestamp.now() - pd.Timedelta(days=14)).date())]
    px = {(k, d): (float(x), float(v or 0)) for k, d, x, v in zip(c.contract, c.date, c.close, c.volume.fillna(0))}
    out = out.reset_index(drop=True); was = {}
    def put(i, x, v):
        out.loc[i, "close"] = x; out.loc[i, "high"] = max(out.at[i, "high"], x); out.loc[i, "low"] = min(out.at[i, "low"], x)
        if v > 0:
            out.loc[i, "volume"] = v
    for i in out.index[(out.series != "cont") & out.date.isin(set(c.date))]:
        s, d, old, vol = out.at[i, "series"], out.at[i, "date"], float(out.at[i, "close"]), float(out.at[i, "volume"] or 0)
        if (s, d) in px and abs(px[s, d][0] / old - 1) < 0.03 and (px[s, d][1] == 0 or px[s, d][1] >= 0.9 * vol):
            was[d, round(old, 4)] = px[s, d]; put(i, *px[s, d])
    for i in out.index[(out.series == "cont") & out.date.isin(set(c.date))]:   # the front series carries one contract's close
        k = (out.at[i, "date"], round(float(out.at[i, "close"]), 4))
        if k in was:
            put(i, *was[k])
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if "--settle" in sys.argv:               # no download: write new settlements into the stored bars
        for f in sorted(OUT.glob("*.csv")):
            a = pd.read_csv(f, dtype={"date": str}); b = settle(f.stem, a.copy())
            n = int((a.close.values != b.close.values).sum())
            if n:
                b.to_csv(f, index=False); archive(f.stem, b); print(f.stem, n, "closes set to the settlement")
        return
    tv = None
    today = pd.Timestamp.now()
    src = {"yahoo": 0, "tradingview": 0}
    for sym in (sys.argv[1:] or SPEC):
        ex, root, months, _ = SPEC[sym]
        frames, old = [], stored(sym)
        for series, symbol, n in [("cont", f"{root}1!", 2700)] + [(c, c, 800) for c in active(sym, today)]:
            # range=max makes Yahoo return weekly bars for some contracts; 2y (contracts) / 10y (front) stay daily
            d = yahoo(yahoo_symbol(series, root, ex), "10y" if series == "cont" else "2y") if ex in Y_SUFFIX else None
            time.sleep(0.4)
            daily = d is not None and len(d) >= 20 and pd.Series(pd.to_datetime(d.index)).diff().dt.days.tail(60).median() <= 3
            if daily:
                src["yahoo"] += 1
                d = settled(d, old.get(series))
            else:
                if tv is None:
                    from tvDatafeed import TvDatafeed, Interval  # noqa: F401  (fallback only)
                    globals()["Interval"] = Interval
                    tv = TvDatafeed()
                d = get(tv, symbol, ex, 5000 if (series == "cont" and ex not in Y_SUFFIX) else n)
                time.sleep(1.2)
                if d is None:
                    continue
                src["tradingview"] += 1
                print("  fallback to TradingView:", symbol)
            f = pd.DataFrame({"series": series, "date": pd.to_datetime(d.index).date.astype(str),
                              "open": d.open.values, "high": d.high.values, "low": d.low.values, "close": d.close.values, "volume": d.volume.values})
            frames.append(f)
        if not frames:
            print(sym, "no data")
            continue
        out = pd.concat(frames)
        for c in ("open", "high", "low", "close"):
            out[c] = out[c].round(4)
        out = settle(sym, out)
        out.to_csv(OUT / f"{sym}.csv", index=False)
        archive(sym, out)
        print(sym, out.series.nunique(), "series", len(out), "rows")
    print("sources", src)


if __name__ == "__main__":
    main()
