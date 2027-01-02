"""Side-branch fetch: London contracts and the older US contracts, same cleaning as pipelines/contracts.py."""
import sys, time
from pathlib import Path
import pandas as pd
sys.path.insert(0, "pipelines")
from tvDatafeed import TvDatafeed, Interval
from tvdates import trade_dates
CODES = "FGHJKMNQUVXZ"; OUT = Path("probe/london/deep"); OUT.mkdir(parents=True, exist_ok=True)
NOW = pd.Timestamp.now()
JOBS = {  # name: (exchange, root, months, first year, last year)
    "BRN": ("ICEEUR", "BRN", CODES, 1999, 2029), "ULS": ("ICEEUR", "ULS", CODES, 1999, 2029), "NBP": ("ICEEUR", "GWM", CODES, 1999, 2029),
    "TTF": ("ICEENDEX", "TFM", CODES, 2011, 2029), "API2": ("ICEEUR", "ATW", CODES, 2007, 2029), "EUA": ("ICEENDEX", "ECF", "Z", 2006, 2030), "UKA": ("ICEEUR", "UKA", "Z", 2021, 2030),
    "UKW": ("ICEEUR", "T", "FHKNX", 2000, 2029), "WHT": ("ICEEUR", "WHT", "FHKNX", 2024, 2029),
    "LCC_pre2008": ("ICEEUR", "C", "HKNUZ", 1994, 2007), "RC_pre2008": ("ICEEUR", "RC", "FHKNUX", 1994, 2007), "W_pre2008": ("ICEEUR", "W", "HKQVZ", 1994, 2007),
    "NG_pre2015": ("NYMEX", "NG", CODES, 1990, 2014), "CL_pre2015": ("NYMEX", "CL", CODES, 1990, 2014), "HO_pre2015": ("NYMEX", "HO", CODES, 1990, 2014), "RB_pre2015": ("NYMEX", "RB", CODES, 2005, 2014),
    "ZC_pre2006": ("CBOT", "ZC", "HKNUZ", 1990, 2005), "ZS_pre2006": ("CBOT", "ZS", "FHKNQUX", 1990, 2005), "ZW_pre2006": ("CBOT", "ZW", "HKNUZ", 1990, 2005), "KE_pre2008": ("CBOT", "KE", "HKNUZ", 1995, 2007),
    "ZM_pre2008": ("CBOT", "ZM", "FHKNQUVZ", 1990, 2007), "ZL_pre2008": ("CBOT", "ZL", "FHKNQUVZ", 1990, 2007),
    "HE_pre2006": ("CME", "HE", "GJKMNQVZ", 1996, 2005), "LE_pre2006": ("CME", "LE", "GJMQVZ", 1990, 2005), "GF_pre2006": ("CME", "GF", "FHJKQUVX", 1990, 2005),
    "CT_pre2006": ("ICEUS", "CT", "HKNZ", 1990, 2005), "SB_pre2006": ("ICEUS", "SB", "HKNV", 1990, 2005),
    "GC_pre2010": ("COMEX", "GC", "GJMQVZ", 1990, 2009), "SI_pre2010": ("COMEX", "SI", "HKNUZ", 1990, 2009), "HG_pre2010": ("COMEX", "HG", "HKNUZ", 1990, 2009), "PL_pre2010": ("NYMEX", "PL", "FJNV", 1990, 2009), "PA_pre2010": ("NYMEX", "PA", "HMUZ", 1990, 2009),
}
tv = TvDatafeed()
for name in sys.argv[1:]:
    ex, root, months, y0, y1 = JOBS[name]; fr = []; miss = []; hours = {}
    for y in range(y0, y1 + 1):
        for m in months:
            if pd.Timestamp(y, CODES.index(m) + 1, 1) > NOW + pd.Timedelta(days=760 if len(months) > 1 else 1500): continue
            d = None
            for k in range(2):
                try: d = tv.get_hist(symbol=f"{root}{m}{y}", exchange=ex, interval=Interval.in_daily, n_bars=1000)
                except Exception as e: time.sleep(4)
                if d is not None and len(d): break
            time.sleep(.8)
            if d is None or not len(d): miss.append(f"{m}{y}"); continue
            for h in d.index.hour: hours[h] = hours.get(h, 0) + 1
            fr.append(pd.DataFrame({"contract": f"{root}{m}{y}", "date": trade_dates(d.index, ex).date.astype(str), "open": d.open.round(4).values, "high": d.high.round(4).values, "low": d.low.round(4).values, "close": d.close.round(4).values, "volume": d.volume.values}))
    if fr:
        f = pd.concat(fr).drop_duplicates(["contract", "date"], keep="last"); f.to_csv(OUT / f"{name}.csv.gz", index=False)
        print(name, f.contract.nunique(), "contracts", len(f), "rows", f.date.min(), f.date.max(), "| days of week", sorted(pd.to_datetime(f.date).dt.dayofweek.unique()), "| bar hours", hours, "| missing", len(miss), miss[:30], flush=True)
    else: print(name, "nothing", flush=True)
