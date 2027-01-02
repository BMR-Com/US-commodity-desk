"""One-off probe (side branch only): which feeds carry London-listed contracts, and how far back do US energy contracts go."""
import json, re, sys, time, requests
import pandas as pd
sys.path.insert(0, "pipelines")
from tvDatafeed import TvDatafeed, Interval
OUT = {}
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}

# 1. Yahoo
def y_chart(s):
    for h in ("query1", "query2"):
        try:
            r = requests.get(f"https://{h}.finance.yahoo.com/v8/finance/chart/{s}?range=10y&interval=1d", headers=H, timeout=30)
            j = r.json()["chart"]
            if j.get("result"):
                m = j["result"][0]["meta"]; t = j["result"][0].get("timestamp") or []
                return dict(name=m.get("longName") or m.get("shortName"), ex=m.get("fullExchangeName"), cur=m.get("currency"), px=m.get("regularMarketPrice"), n=len(t), first=str(pd.to_datetime(t[0], unit="s").date()) if t else None, last=str(pd.to_datetime(t[-1], unit="s").date()) if t else None)
            return dict(err=str((j.get("error") or {}).get("description"))[:80], code=r.status_code)
        except Exception as e: err = str(e)[:80]
    return dict(err=err)
ys = "BZ=F BZH27.NYM BZM27.NYM BRN=F BRNH27.ICE QS=F G=F GO=F LGO=F ULS=F 7F=F C=F LCC=F LCCH27.L CH27.L RC=F LRC=F RMH27.L RCH27.L RM=F W=F LSU=F SWH27.L SF=F TTF=F TTFH27.NYM NBP=F M=F UKNG=F T=F LWB=F MTF=F MTFH27.NYM ECF=F EUA=F CO2.L CFI2Z4.ICE HG=F ALI=F ZNC=F CA=F NI=F CC=F KC=F SB=F JKM=F".split()
OUT["yahoo_chart"] = {s: y_chart(s) for s in ys}
def y_search(q):
    try:
        r = requests.get("https://query2.finance.yahoo.com/v1/finance/search", params=dict(q=q, quotesCount=12, newsCount=0), headers=H, timeout=30); return [(x.get("symbol"), x.get("shortname"), x.get("exchDisp"), x.get("quoteType")) for x in r.json().get("quotes", [])]
    except Exception as e: return str(e)[:100]
OUT["yahoo_search"] = {q: y_search(q) for q in ("robusta coffee futures", "london cocoa futures", "white sugar futures", "gasoil futures", "low sulphur gasoil", "uk natural gas futures", "nbp natural gas", "dutch ttf", "brent crude futures", "uk feed wheat futures", "carbon emission futures", "lme copper", "ICE futures europe")}
print(json.dumps(OUT, indent=1)[:200])

# 2. TradingView symbol search
def tv_search(q, ex=""):
    try:
        r = requests.get("https://symbol-search.tradingview.com/symbol_search/v3/", params=dict(text=q, hl=0, exchange=ex, lang="en", search_type="futures", domain="production"), headers={**H, "Origin": "https://www.tradingview.com", "Referer": "https://www.tradingview.com/"}, timeout=30)
        j = r.json(); return [(x.get("symbol"), x.get("description"), x.get("exchange"), x.get("source_id") or x.get("prefix"), [c.get("symbol") for c in (x.get("contracts") or [])][:6]) for x in j.get("symbols", [])[:25]]
    except Exception as e: return str(e)[:120]
OUT["tv_search"] = {f"{q}|{ex}": tv_search(q, ex) for q, ex in (("brent", "ICEEUR"), ("gasoil", "ICEEUR"), ("gas oil", ""), ("natural gas", "ICEEUR"), ("natural gas", "ICEENDEX"), ("TTF", ""), ("NBP", ""), ("feed wheat", ""), ("cocoa", "ICEEUR"), ("robusta", "ICEEUR"), ("sugar", "ICEEUR"), ("EUA", ""), ("UKA", ""), ("coal", "ICEEUR"), ("copper", "LME"), ("aluminium", "LME"), ("zinc", "LME"), ("nickel", "LME"), ("lead", "LME"), ("tin", "LME"), ("", "ICEEUR"), ("", "LME"), ("", "ICEENDEX"), ("WTI", "ICEEUR"), ("heating oil", "ICEEUR"), ("power", "ICEEUR"))}

# 3. TradingView bars through the same client the desks use
tv = TvDatafeed()
def bars(s, ex, n=5000):
    for k in range(2):
        try:
            d = tv.get_hist(symbol=s, exchange=ex, interval=Interval.in_daily, n_bars=n)
            if d is not None and len(d): return dict(n=len(d), first=str(d.index[0]), last=str(d.index[-1]), close=float(d.close.iloc[-1]), vol=float(d.volume.iloc[-20:].mean()), hours=sorted(set(d.index[-30:].hour.tolist())), dow=sorted(set(d.index[-60:].dayofweek.tolist())))
        except Exception as e: err = str(e)[:60]
        else: err = "no bars"
        time.sleep(1)
    return dict(err=err)
T = {}
for s, ex in [("BRN1!", "ICEEUR"), ("BRNH2027", "ICEEUR"), ("BRNH2016", "ICEEUR"), ("BRNH2012", "ICEEUR"), ("BRNH2008", "ICEEUR"), ("BRNH2003", "ICEEUR"),
              ("ULS1!", "ICEEUR"), ("ULSH2027", "ICEEUR"), ("ULSH2016", "ICEEUR"), ("ULSH2010", "ICEEUR"), ("ULSG2027", "ICEEUR"), ("G1!", "ICEEUR"), ("GH2027", "ICEEUR"), ("GO1!", "ICEEUR"), ("GAS1!", "ICEEUR"),
              ("M1!", "ICEEUR"), ("MH2027", "ICEEUR"), ("NBP1!", "ICEEUR"), ("NGM1!", "ICEEUR"), ("NBPH2027", "ICEEUR"), ("UKG1!", "ICEEUR"),
              ("TFM1!", "ICEENDEX"), ("TFMH2027", "ICEENDEX"), ("TFMH2019", "ICEENDEX"), ("TTF1!", "ICEENDEX"), ("TTF1!", "NYMEX"), ("TTFH2027", "NYMEX"), ("TTFH2020", "NYMEX"),
              ("T1!", "ICEEUR"), ("TH2027", "ICEEUR"), ("TK2027", "ICEEUR"), ("TX2015", "ICEEUR"), ("TN2012", "ICEEUR"),
              ("C1!", "ICEEUR"), ("CH2007", "ICEEUR"), ("CH2004", "ICEEUR"), ("CH2000", "ICEEUR"), ("RCH2007", "ICEEUR"), ("RCH2003", "ICEEUR"), ("RCF2007", "ICEEUR"), ("WH2007", "ICEEUR"), ("WH2003", "ICEEUR"), ("WQ2000", "ICEEUR"),
              ("ECF1!", "ICEENDEX"), ("ECF1!", "ICEEUR"), ("ECFZ2026", "ICEENDEX"), ("UKA1!", "ICEEUR"), ("ATW1!", "ICEEUR"), ("NCF1!", "ICEEUR"), ("MTF1!", "NYMEX"),
              ("CA1!", "LME"), ("CA3", "LME"), ("AH1!", "LME"), ("ZS1!", "LME"), ("NI1!", "LME"), ("PB1!", "LME"), ("SN1!", "LME"), ("CA3M", "LME"), ("MCU3", "LME"),
              ("BZ1!", "NYMEX"), ("BZH2027", "NYMEX"), ("JKM1!", "NYMEX"),
              ("EBM1!", "EURONEXT"), ("ECO1!", "EURONEXT"), ("MWE1!", "MGEX"), ("MWEH2027", "MGEX"), ("MWEH2010", "MGEX"), ("LBR1!", "CME"), ("OJ1!", "ICEUS"), ("OJH2010", "ICEUS"), ("ZO1!", "CBOT"), ("SF1!", "ICEUS"),
              ("NGH2014", "NYMEX"), ("NGJ2014", "NYMEX"), ("NGH2012", "NYMEX"), ("NGH2010", "NYMEX"), ("NGH2007", "NYMEX"), ("NGJ2007", "NYMEX"), ("NGH2003", "NYMEX"), ("NGJ2003", "NYMEX"), ("NGH2001", "NYMEX"), ("NGH1996", "NYMEX"),
              ("CLH2012", "NYMEX"), ("CLN2008", "NYMEX"), ("CLG2009", "NYMEX"), ("CLH2003", "NYMEX"), ("HOH2008", "NYMEX"), ("HOG2000", "NYMEX"), ("RBU2008", "NYMEX"), ("RBV2005", "NYMEX"), ("HUV2005", "NYMEX"), ("HUU2001", "NYMEX"),
              ("GCJ2008", "COMEX"), ("SIH2004", "COMEX"), ("HGH2006", "COMEX"), ("PLJ2006", "NYMEX"), ("PAH2003", "NYMEX"), ("ZCN1996", "CBOT"), ("ZSN2004", "CBOT"), ("ZWN2002", "CBOT"), ("KEN2004", "CBOT"), ("KWN2004", "KCBT"), ("HEM2002", "CME"), ("LEQ2001", "CME"), ("CTN1995", "ICEUS"), ("CTN2003", "ICEUS"), ("SBH1999", "ICEUS"), ("SBV2002", "ICEUS"), ("KCN1994", "ICEUS"), ("CCN1995", "ICEUS"), ("ZMN2004", "CBOT"), ("ZLN2004", "CBOT"), ("ZRN2004", "CBOT"), ("GFQ2003", "CME")]:
    T[f"{ex}:{s}"] = bars(s, ex); print(ex, s, T[f"{ex}:{s}"]); time.sleep(.4)
OUT["tv_bars"] = T

# 4. westmetall fields for the other LME metals, EIA futures files, robots
def head(u):
    try:
        r = requests.get(u, headers=H, timeout=60); return r
    except Exception as e: return None
W = {}
for f in ("LME_Cu_cash", "LME_Al_cash", "LME_Zn_cash", "LME_Pb_cash", "LME_Ni_cash", "LME_Sn_cash"):
    r = head(f"https://www.westmetall.com/en/markdaten.php?action=table&field={f}"); tx = re.sub(r"<[^>]+>", " ", r.text) if r is not None else ""; i = tx.find("3-month"); W[f] = dict(code=r.status_code if r is not None else None, sample=re.sub(r"\s+", " ", tx[i - 200:i + 300]) if i > 0 else "")
OUT["westmetall"] = W
r = head("https://www.eia.gov/robots.txt"); OUT["eia_robots"] = r.text[:1500] if r is not None else None
import pathlib; X = pathlib.Path("probe/london/eia"); X.mkdir(exist_ok=True); E = {}
for nm, u in {**{f"RNGC{i}d": f"https://www.eia.gov/dnav/ng/hist_xls/RNGC{i}d.xls" for i in (1, 2, 3, 4)}, **{f"RCLC{i}d": f"https://www.eia.gov/dnav/pet/hist_xls/RCLC{i}d.xls" for i in (1, 2, 3, 4)},
              **{f"HO{i}": f"https://www.eia.gov/dnav/pet/hist_xls/EER_EPD2F_PE{i}_Y35NY_DPGd.xls" for i in (1, 2, 3, 4)}, **{f"RB{i}": f"https://www.eia.gov/dnav/pet/hist_xls/EER_EPMRR_PE{i}_Y35NY_DPGd.xls" for i in (1, 2, 3, 4)}, **{f"HU{i}": f"https://www.eia.gov/dnav/pet/hist_xls/EER_EPMRU_PE{i}_Y35NY_DPGd.xls" for i in (1, 2, 3, 4)},
              "RBRTEd": "https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls", "RWTCd": "https://www.eia.gov/dnav/pet/hist_xls/RWTCd.xls", "RNGWHHDd": "https://www.eia.gov/dnav/ng/hist_xls/RNGWHHDd.xls"}.items():
    r = head(u); ok = r is not None and r.ok and len(r.content) > 5000; E[nm] = dict(code=r.status_code if r is not None else None, size=len(r.content) if r is not None else 0)
    if ok: (X / f"{nm}.xls").write_bytes(r.content)
    time.sleep(1)
OUT["eia"] = E
S = {}
for s in ("cb.f", "cl.f", "go.f", "qs.f", "lgo.f", "c.f", "rc.f", "lc.f", "lcc.f", "ls.f", "ng.f", "ca.f", "x.f", "tg.f", "ttf.f"):
    r = head(f"https://stooq.com/q/d/l/?s={s}&i=d"); S[s] = (r.status_code, r.text[:80].replace("\n", " ")) if r is not None else None; time.sleep(.5)
OUT["stooq"] = S
json.dump(OUT, open("probe/london/out.json", "w"), indent=1, default=str)
