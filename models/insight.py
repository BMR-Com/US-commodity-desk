#!/usr/bin/env python3
"""The case for each market in plain language, from the desk's own data (US commodity desk). Factors and wording rules:
models/insight_core.py. Writes data/insight/insight.json, read by the front page, the Outlook tabs and the line at the top of
each tab. models/overview.py uses fund_factors() for the fundamental score. Cotton is taken from the softs desk's published
insight file, because that desk keeps the cotton models. Runs after overview.py."""
import json
import re
import sys
import urllib.request
from datetime import timedelta

from insight_core import J, P_, build, clip, date, day, f, fund_score, fund_text, mon, MO, ordn, safe, sg, side  # noqa: F401

SOFTS = "https://bmr-com.github.io/Brazil--trade/#"
SOFTS_RAW = "https://raw.githubusercontent.com/BMR-Com/Brazil--trade/main/data/insight/insight.json"
nd = lambda x: "" if x is None else x


def years_text(q, n):
    """'tighter than at this point in 14 of the last 15 years' from a percentile over n past years"""
    k = round((q if q > 50 else 100 - q) * n / 100)
    return f"{'tighter' if q > 50 else 'looser'} than at this point in {'each' if k >= n else k} of the last {n} years"


def bu(v, crop=""):
    c = f" of {crop}" if crop else ""
    return f"{v / 1000:.2f} billion bushels{c}" if abs(v) >= 1000 else f"{v:,.0f} million bushels{c}"


def enso_net(crop, country):
    r = (((J("data/enso/enso.json") or {}).get("notes") or {}).get("timing") or {}).get("rows", {}).get(f"{crop}|{country}") or {}
    t = r.get("net") or ""; return (re.match(r"^.*?[.](?=\s|$)", t) or [t])[0].rstrip(".") if t else None


# ---------------------------------------------------------------- grains and oilseeds
GR = {"ZC": ("corn", "corn"), "ZS": ("soybeans", "soybeans"), "ZM": ("meal", "soybean meal"), "ZL": ("oil", "soybean oil"), "ZW": ("wheat", "wheat"), "KE": ("kc", "hard red winter wheat")}
# share of Brazil's soybean crop by growing area (Conab), and the weather point that stands for it in data/geo/weather.json
BR_SOY = {"br_mt": ("Mato Grosso", .30), "br_go": ("Goiás", .12), "br_ba": ("Bahia", .05), "br_pr": ("Paraná", .125), "br_rs": ("Rio Grande do Sul", .12)}


def wx(): return {r["id"]: r for r in (J("data/geo/weather.json") or {}).get("regions", [])}
def dry(r):
    """0 to 1 for dry, negative for wet: half root-zone soil moisture (percentile of 2011-2025), half rain in the 16-day forecast against normal"""
    return clip((50 - r["sm100_p"]) / 50) * .5 + clip(1 - r["f16_rain"] / max(1, r["f16_rain_n"])) * .5


def grain(sym):
    key, nm = GR[sym]; tab = lambda t: f"g/{key}/{t}"; F = []
    ix = J("data/grains/derived/wasde_brief/index.json") or {}; rep = (ix.get("reports") or [{}])[0]
    W = ((J(f"data/grains/derived/wasde_brief/{rep.get('report')}.json") or {}).get("commodities") or {}).get(key) or {}; L = W.get("latest") or {}
    B = ((J("data/derived/balance_sheets.json") or {}).get("markets") or {}).get(key) or {}; ov = next((m for m in (J("data/overview/overview.json") or {}).get("markets", []) if m["sym"] == sym), {})
    ch = {x["region"]: x for x in W.get("changes") or []}; month = (rep.get("label") or "").split(" ")[0]
    q = bu if key not in ("meal", "oil") else (lambda v: f"{v / 1000:.1f} million tons") if key == "meal" else (lambda v: f"{v:,.0f} million pounds")

    def balance():
        b, u = B["summary"]["base"], B["usda_end"]
        if b.get("end") is None: return None
        g = (u - b["end"]) / u
        if abs(g) < .008: return f("balance", "US balance sheet", 0, .8, f"the desk agrees with USDA on US ending stocks", f"The desk ends {B['cur']} with {bu(b['end'])}, {b['su']:.0f}% of use, the same as USDA.", tab("g-sd"))
        return f("balance", "US balance sheet", g / .2, 1.2, f"the desk has US ending stocks {abs(g) * 100:.0f}% {side(-g, 'above', 'below')} USDA's", f"The desk ends {B['cur']} with {bu(b['end'], nm)}, {b['su']:.1f}% of use; USDA has {bu(u)} and {B['usda_su']:.1f}%.", tab("g-sd"))

    def usda():
        c = ch["United States"]["Ending Stocks"]; e = ch["United States"].get("Exports") or {}
        if not c.get("chg"): return None
        g = c["chg"] / c["now"]; why = f", {'cutting' if e['chg'] < 0 else 'raising'} exports by {q(abs(e['chg']))}" if e.get("chg") else ""
        return f("usda", "USDA's last report", -g / .1, .8, f"USDA {side(g, 'raised', 'cut')} US ending stocks by {q(abs(c['chg']))} in {month}", f"In {month} USDA {side(g, 'raised', 'cut')} US ending stocks by {q(abs(c['chg']))} to {q(c['now'])}{why}.", tab("g-wasde"))

    def exports():
        x = L["export_sales"]; g = x["pace"] - x["pace_5y"]; im = x.get("implied"); h = (((J("data/grains/derived/sales.json") or {}).get(key) or {}).get("test") or {}).get("revision_hit_gap3")
        return f("exports", "Export sales", g / .12, 1.0, f"export sales are {'ahead of' if g > .015 else 'behind' if g < -.015 else 'in line with'} their usual pace",
                 f"Sales have reached {x['pace'] * 100:.0f}% of USDA's target against a usual {x['pace_5y'] * 100:.0f}% by now." + (f" The desk projects {q(im)} against USDA's {q(x['usda'])}." if im else "") + (f" When sales have run this far from their usual pace, USDA's next change to exports went the same way {h * 100:.0f}% of the time." if h and abs(g) >= .03 else ""), tab("g-esr"))

    def conab():
        x = L["conab"]; g = x["gap"] / x["usda_mmt"]
        return f("conab", "Brazil's next crop", -g / .06, .8, f"Brazil's own estimate of its next crop is {abs(x['gap']):.1f} million tonnes {side(g, 'above', 'below')} USDA's", f"Conab has Brazil's {x['season']} crop at {x['conab_mmt']:.1f} million tonnes against USDA's {x['usda_mmt']:.0f} million, so USDA has room to {side(g, 'raise', 'cut')} it.", f"g/sa")

    def brazil():
        x = L["brazil_exports"]; g = x["yoy"]
        return f("brazil", "Brazil's exports", -g / .3, .5, f"Brazil has shipped {abs(g) * 100:.0f}% {side(g, 'more', 'less')} than last year", f"Brazil shipped {x['ytd_mmt']:.1f} million tonnes from January to {MO[[m[:3] for m in MO].index(x['through'][:3])]}, {abs(g) * 100:.0f}% {side(g, 'more', 'less')} than a year earlier.", "g/sa")

    def brazil_wx():
        """December to February: pod set and filling in the Centre-West"""
        if date.today().month not in (12, 1, 2): return None
        h = J("data/south_america/heat/heat.json") or {}
        if h.get("soy") and (date.today() - date.fromisoformat(h["built"])).days <= 6:
            s, z = h["soy"], h["verdicts"][0]; m = s["mt"]; base = s["usda"] or s["conab"]
            return f("brazil_wx", "Brazil's weather", (base - m["mid"]) / base / .055, 1.2, f"heat and dryness point to a Brazilian crop near {m['mid']:.0f} million tonnes, {base - m['mid']:.0f} below USDA's" if m["mid"] < base - 1 else f"Brazil's weather supports a crop near {m['mid']:.0f} million tonnes", z["t"], "g/sa")
        R = wx(); D_ = {k: dry(R[k]) for k in BR_SOY if k in R}; tot = sum(BR_SOY[k][1] for k in D_); d = sum(max(-.2, v) * BR_SOY[k][1] for k, v in D_.items()) / tot; r = R["br_mt"]; rain = f"{r['f16_rain']:.0f} mm of rain is forecast in the next 16 days against a usual {r['f16_rain_n']:.0f}"
        st = "the driest of 15 years" if r["sm100_p"] <= 1 else f"drier than in {100 - r['sm100_p']:.0f} of 100 past years" if r["sm100_p"] < 40 else "close to normal" if r["sm100_p"] <= 60 else f"wetter than in {r['sm100_p']:.0f} of 100 past years"
        return f("brazil_wx", "Brazil's weather", d * 1.4, 1.1, f"Mato Grosso's soils are {st} with {'little' if r['f16_rain'] < .5 * r['f16_rain_n'] else 'normal' if r['f16_rain'] < 1.3 * r['f16_rain_n'] else 'plenty of'} rain on the way",
                 f"Mato Grosso grows three tenths of Brazil's soybeans. Its root-zone soils are {st}, and {rain}. The south is {'wet' if (D_.get('br_pr', 0) + D_.get('br_rs', 0)) < -.4 else 'near normal'}.", tab("g-geo"))

    def argentina():
        R = wx(); A = [R[k] for k in ("ar_ba", "ar_cd") if k in R]; p = sum(r["sm100_p"] for r in A) / len(A); row = (((J("data/enso/enso.json") or {}).get("notes") or {}).get("timing") or {}).get("rows", {}).get("Corn|Argentina" if key == "corn" else "Soybeans|Argentina") or {}
        nino = row.get("k") == 1 and date.today().month in (10, 11, 12, 1, 2); d = sum(dry(r) for r in A) / len(A) - (.45 if nino else 0); w = "wet" if p > 65 else "normal" if p > 35 else "dry"
        return f("argentina", "Argentina's weather", d, .6, f"Argentina starts with {w} soils and El Niño usually brings it more rain" if nino else f"Argentina's soils are {w}", f"Soils in Argentina's main {'corn' if key == 'corn' else 'soybean'} areas are {w} for the date" + (", and El Niño usually brings more rain there through February." if nino else "."), tab("g-geo")) if key in ("corn", "soybeans") else None

    def fair():
        q_ = ov.get("fair") or {}; g = q_.get("gap_pct")
        if g is None: return None
        return f("fair", "Value against stocks", g / 15, .6, f"prices sit {abs(g):.0f}% {side(-g, 'above', 'below')} what USDA's stocks usually imply", f"USDA's stocks-to-use ratio has gone with futures near {q_['value']:,.0f}¢, {abs(g):.0f}% {side(g, 'above', 'below')} the market. It is a rough guide from past seasons.", tab("g-sd"))

    def world():
        c = ch["World Less China"]["Ending Stocks"]; g = c["chg"] / c["now"]
        return f("world", "World stocks", -g / .04, .5, f"world stocks outside China {side(g, 'rose', 'fell')} in USDA's last report", f"USDA has {c['now']:.0f} million tonnes in stock outside China, {abs(c['chg']):.1f} million {side(g, 'more', 'less')} than a month ago.", tab("g-wasde")) if abs(g) > .002 else None

    def winter():
        c = (J("data/grains/derived/crop_estimate.json") or {})["crops"]["srw" if key == "wheat" else "hrw"]; p, l = c["production"], c["last"]["production"]; g = p["central"] / l - 1
        return f("winter", "The next US crop", -g / .5, .8, f"the next US crop could be {abs(g) * 100:.0f}% {side(g, 'bigger', 'smaller')}", f"The first read on the {c['crop_year']} {c['name'].lower()} crop is {p['central']:,.0f} million bushels against {l:,.0f} million this year. The range is still wide: {p['lo95']:,.0f} to {p['hi95']:,.0f}.", tab("g-crop"))

    def india():
        p = J("data/india/wheat.json")["proj"]; g = p["crop"] / p["last"] - 1
        return f("india", "India's crop", -g / .15, .5, f"India's crop looks {abs(g) * 100:.0f}% {side(g, 'bigger', 'smaller')}", f"The desk has India's {p['harvest']} wheat crop at {p['crop']:.0f} million tonnes against {p['last']:.0f} million, because farmers sowed {p['area']:.1f} million hectares instead of {p['area_ly']:.1f}.", tab("g-india"))

    def palm():
        p = J("data/palm/palm.json"); s = p["kpi"]["stocks_vs5"]
        return f("palm", "Palm oil stocks", -s / 80, .6, f"Malaysia's palm oil stocks are {abs(s):.0f}% {side(s, 'above', 'below')} normal", f"Malaysia ended {next((x for x in MO if x.startswith(p['asof_label'][:3])), p['asof_label'])} with {p['kpi']['stocks'] / 1e6:.1f} million tonnes of palm oil, {abs(s):.0f}% {side(s, 'above', 'below')} the five-year average.", "po-outlook")

    def crude():
        m = next(x for x in J("data/overview/overview.json")["markets"] if x["sym"] == "CL"); g = m["price"].get("chg_1m")
        return f("crude", "Crude oil", g / 20, .4, f"crude oil is {side(g, 'up', 'down')} {abs(g):.0f}% in a month", f"Crude oil is {side(g, 'up', 'down')} {abs(g):.1f}% in a month, which {side(g, 'helps', 'hurts')} biofuel demand for soybean oil.", "energy/cl/outlook") if g is not None and abs(g) >= 1 else None

    def bean():
        S_ = grain_net("ZS")
        return f("bean", "Soybeans", S_ * .8, .5, f"the soybean evidence points {side(S_, 'up', 'down')}", f"{nm.capitalize()} follows the soybean crush, and the soybean evidence points {side(S_, 'up', 'down')}.", "g/soybeans/g-outlook") if S_ is not None else None
    use = {"corn": (balance, usda, exports, conab, brazil, argentina, fair, world), "soybeans": (balance, usda, exports, brazil_wx, conab, brazil, argentina, world), "meal": (exports, brazil, bean), "oil": (exports, brazil, palm, crude, bean),
           "wheat": (balance, usda, exports, fair, world, winter, india), "kc": (balance, usda, exports, fair, world, winter, india)}[key]
    for g in use: safe(F, g)
    return F


_net = {}
def grain_net(sym):
    if sym not in _net: _net[sym] = fund_score(grain(sym))
    return _net[sym]


# ---------------------------------------------------------------- tested rules (livestock and dairy playbooks): a live position of a rule that held up in every period
def rules(sym=None):
    out = []
    for p in ("data/livestock/derived/playbook_cattle.json", "data/livestock/derived/playbook_hogs.json", "data/dairy/derived/playbook.json"):
        for t in (J(p) or {}).get("trades", []):
            st = t.get("stats") or {}; per = [st[k] for k in ("sharpe_2012_19", "sharpe_2020_23", "sharpe_2024_26") if st.get(k) is not None]
            if "not traded" in t["type"] or not st.get("sharpe") or st["sharpe"] < .5 or min(per or [0]) <= 0: continue
            out += [{"rule": t["name"], "key": t["key"], "type": t["type"], "hit": st["hit"], "sharpe": st["sharpe"], "since": (J(p) or {}).get("stats_since", "")[:4], **q} for q in t["positions"] if sym is None or q["sym"] == sym]
    return out


def rule_factor(sym, tab):
    R = [r for r in rules(sym) if r.get("estimate") is not None]
    if not R: return None
    r = R[0]; g = 100 * (r["estimate"] / r["futures"] - 1); m = next((x for x in MO if x[:3] == r["contract"].split()[-2][:3]), r["contract"]); at = "at delivery" if "Delivery" in r["type"] else "at settlement"
    return f("rule", "Tested rule", g / 4, 1.2, f"the desk's tested cash rule is {r['side']} {m} futures", f"The desk's cash rule is {r['side']} {m} at {r['futures']:.2f} against an estimated {r['estimate']:.2f} {at}. It has been right {r['hit']:.0f}% of the time since {r['since']}, in every period tested.", tab)


# ---------------------------------------------------------------- livestock
def hogs():
    F, H, S = [], J("data/livestock/derived/hogs.json") or {}, J("data/livestock/derived/hogs_sd.json") or {}

    def premium():
        c = H["curve"]; g = 100 * c["vs_index"][0] / c["index"]; m = next(x for x in MO if x.startswith(c["month"][0].split()[0].capitalize())); k = MO.index(m) + 1
        S_ = dict(zip(H["index"]["date"], H["index"]["index"])); near = lambda y, mo, d: next((S_[x] for x in ((date(y, mo, d) - timedelta(days=i)).isoformat() for i in range(8)) if x in S_), None); t = date.fromisoformat(H["index"]["date"][-1]); R = []
        for y in range(t.year - 10, t.year):
            a, b = near(y, t.month, min(t.day, 28)), near(y + (k < t.month), k, 14)
            if a and b: R.append(100 * (b / a - 1))
        u = sorted(R)[len(R) // 2] if len(R) >= 4 else 0
        return f("premium", "Futures over cash", -(g - u) / 25, .6, f"{m} futures sit {abs(g):.0f}% {side(g, 'above', 'below')} cash", f"The CME hog index is ${c['index']:.2f} and {m} futures are ${c['settle'][0]:.2f}, so cash has to {side(g, 'rise', 'fall')} {abs(g):.0f}% to meet them." + (f" In the last {len(R)} years it moved {P_(u)} over the same weeks (median)." if len(R) >= 4 else ""), "h-outlook")

    def cash():
        i = H["index"]["index"]; g = 100 * (i[-1] / i[-21] - 1); y = 100 * (i[-1] / i[-252] - 1) if len(i) > 252 else None
        return f("cash", "Cash hogs", g / 12, 1.0, f"cash hogs are {side(g, 'up', 'down')} {abs(g):.0f}% in a month", f"The CME hog index is {side(g, 'up', 'down')} {abs(g):.0f}% in a month" + (f" and {side(y, 'up', 'down')} {abs(y):.0f}% on the year" if y is not None else "") + ".", "h-sd")

    def supply():
        c = S["current"]["yoy_pct"]; g = (c["50 TO 119 LBS"] + c["120 TO 179 LBS"]) / 2
        return f("supply", "Hogs on farms", -g / 4, 1.0, f"farms hold {abs(g):.1f}% {side(g, 'more', 'fewer')} hogs due for slaughter in the next two months", f"USDA's {mon(S['current']['report'])} count shows {P_(c['120 TO 179 LBS'], 1)} on the year in hogs of 120 to 179 pounds and {P_(c['50 TO 119 LBS'], 1)} in those of 50 to 119 pounds, the ones due over the next two months.", "h-sd")

    def stocks():
        P = H["pork_stocks"]; g = 100 * (P["mil_lb"][-1] / P["mil_lb"][-13] - 1)
        return f("stocks", "Pork in cold storage", -g / 15, .5, f"pork stocks are {abs(g):.0f}% {side(g, 'above', 'below')} a year ago", f"Cold stores held {P['mil_lb'][-1]:,.0f} million pounds of pork at the end of {mon(P['month'][-1])}, {abs(g):.0f}% {side(g, 'more', 'less')} than a year earlier.", "h-sd")

    def packer():
        m = H["cutout"]["margin"]; m = [x for x in m if x is not None]; a = m[-1]; s = sorted(m[-756:]); q = 100 * sum(x <= a for x in s) / len(s)
        return f("packer", "Packer margins", (q - 50) / 100, .5, f"packers are earning {'well' if q > 60 else 'little' if q < 40 else 'a normal margin'}", f"Pork sells for ${a:.2f} a hundredweight more than the hogs cost, the {ordn(q)} percentile of three years: packers have {'a reason to bid' if q > 50 else 'little reason to bid up'}.", "h-sd")
    for g in (premium, cash, supply, stocks, packer): safe(F, g)
    return F


def _cof():
    C = J("data/livestock/derived/cattle.json")["cof"]; v = lambda k: (lambda o: next(x for a, x in o.items() if a != "month" and isinstance(x, list)))(C[k])
    y = {k: 100 * (v(k)[-1] / v(k)[-13] - 1) for k in ("on_feed", "placements", "marketings")}; return y, C["on_feed"]["month"][-1]


def cattle():
    F, C = [], J("data/livestock/derived/cattle.json") or {}

    def feed():
        y, m = _cof(); return f("feed", "Cattle on feed", -(y["on_feed"] * .4 + y["placements"] * .6) / 5, 1.2, f"feedlots placed {abs(y['placements']):.0f}% {side(y['placements'], 'more', 'fewer')} cattle than a year ago", f"USDA's {mon(m)} report has {abs(y['on_feed']):.1f}% {side(y['on_feed'], 'more', 'fewer')} cattle on feed than a year ago, and {abs(y['placements']):.1f}% {side(y['placements'], 'more', 'fewer')} placed during the month before.", "c-sd")

    def kill():
        a = [x for x in J("data/livestock/derived/cattle_sd.json")["forward"] if x.get("yoy_pct") is not None][:4]; g = sum(x["yoy_pct"] for x in a) / len(a)
        return f("kill", "Slaughter ahead", -g / 10, 1.0, f"slaughter should run about {abs(g):.0f}% {side(g, 'above', 'below')} last year", f"Cattle already on feed point to slaughter about {abs(g):.0f}% {side(g, 'above', 'below')} last year from {mon(a[0]['month'])} to {mon(a[-1]['month'])}.", "c-sd")

    def premium():
        c = C["curve_le"]; i = 1 if len(c["month"]) > 1 else 0; g = 100 * c["vs_cash"][i] / c["cash"]; m = next(x for x in MO if x.startswith(c["month"][i].split()[0].capitalize()))
        return f("premium", "Futures over cash", -g / 12, .8, f"{m} futures sit {abs(g):.0f}% {side(g, 'above', 'below')} cash cattle", f"Cash cattle trade at ${c['cash']:.0f} and {m} futures at ${c['settle'][i]:.2f}, so cash has to {side(g, 'rise', 'fall')} {abs(g):.0f}% to meet them.", "c-outlook")

    def beef():
        b = C["boxed_beef"]["choice"]; g = 100 * (b[-1] / b[-21] - 1); y = 100 * (b[-1] / b[-252] - 1)
        return f("beef", "Beef prices", g / 8, .7, f"wholesale beef is {side(g, 'up', 'down')} {abs(g):.0f}% in a month", f"Choice beef is ${b[-1]:.0f} a hundredweight, {side(g, 'up', 'down')} {abs(g):.1f}% in a month and {side(y, 'up', 'down')} {abs(y):.0f}% on the year.", "c-sd")

    def packer():
        s = C["cutout_minus_dressed"]["spread"]; a = s[-1]; h = sorted(s[-156:]); q = 100 * sum(x <= a for x in h) / len(h)
        return f("packer", "Packer margins", (q - 50) / 100, .5, f"packers' margins are {'thin' if q < 35 else 'good' if q > 65 else 'normal'}", f"Beef sells for ${sg(a, 0).lstrip('+')} a hundredweight against the cattle's cost, the {ordn(q)} percentile of three years" + (", so packers cut hours rather than chase cattle." if q < 35 else "."), "c-sd")
    def rule(): return rule_factor("LE", "c-outlook")
    for g in (feed, kill, rule if rules("LE") else premium, beef, packer): safe(F, g)
    return F


def feeders():
    F, C = [], J("data/livestock/derived/cattle.json") or {}

    def supply():
        y, m = _cof(); return f("supply", "Feeder cattle supply", -y["placements"] / 6, 1.2, f"feedlots found {abs(y['placements']):.0f}% {side(y['placements'], 'more', 'fewer')} cattle to place than a year ago", f"USDA's {mon(m)} report has placements {abs(y['placements']):.1f}% {side(y['placements'], 'above', 'below')} a year ago: feeder cattle are {'scarce' if y['placements'] < 0 else 'easier to find'}.", "c-sd")

    def corn():
        m = next(x for x in J("data/overview/overview.json")["markets"] if x["sym"] == "ZC")["price"]; g = m.get("chg_1m")
        return f("corn", "Feed cost", -g / 12, .6, f"corn is {side(g, 'up', 'down')} {abs(g):.0f}% in a month", f"Corn is {side(g, 'up', 'down')} {abs(g):.1f}% in a month, which {side(g, 'raises', 'lowers')} the cost of feeding cattle and what feedlots can pay for them.", "g/corn/g-outlook") if g is not None else None

    def fat():
        c = C["curve_le"]; i = min(3, len(c["month"]) - 1); g = 100 * (c["settle"][i] / c["cash"] - 1); m = next(x for x in MO if x.startswith(c["month"][i].split()[0].capitalize()))
        return f("fat", "What finished cattle will pay", g / 12, .7, f"{m} live cattle futures are {abs(g):.0f}% {side(g, 'above', 'below')} today's cash", f"{m} live cattle futures pay ${c['settle'][i]:.2f}, {abs(g):.0f}% {side(g, 'above', 'below')} today's cash price, which {side(g, 'supports', 'limits')} what feedlots bid.", "c-outlook")

    def premium():
        c = C["curve_gf"]; g = 100 * c["vs_cash"][0] / c["cash"]
        return f("premium", "Futures against cash", -g / 6, .6, f"futures trade {abs(g):.1f}% {side(g, 'above', 'below')} the cash index", f"The CME feeder index is ${c['cash']:.2f}; the nearest futures trade {abs(g):.1f}% {side(g, 'above', 'below')} it.", "c-outlook")
    for g in (supply, corn, fat, premium): safe(F, g)
    return F


# ---------------------------------------------------------------- dairy: what class prices are worth at today's CME spot prices (federal order formulas since June 2025)
def _milk():
    C = J("data/dairy/derived/dairy_spot.json")["current"]; s, d = C["spot"], C["spread"]; p = {k: s[k] + d[k] for k in ("cheese", "butter", "ndm", "whey")}
    bf = (p["butter"] - .2272) * 1.211; pr = (p["cheese"] - .2519) * 1.383 + ((p["cheese"] - .2519) * 1.589 - bf * .91) * 1.17; os = (p["whey"] - .2668) * 1.03; nf = (p["ndm"] - .2393) * .99
    now = (J("data/dairy/derived/class_summary.json")["nowcast"] or [{}])[0]
    return {"III": (pr * 3.3 + os * 6) * .965 + bf * 3.5, "IV": nf * 9.3 * .965 + bf * 3.5}, s, now


def _milk_out():
    t = next(i["t"] for i in J("data/derived/outlook_brief.json")["markets"]["dairy"]["items"] if i["h"] == "Fundamentals"); m = re.search(r"US milk output ([+\-][\d.]+)% y/y in (\d{4}-\d\d) with the herd ([+\-][\d,]+)k cows", t)
    g = float(m[1]); return f("milk", "Milk output", -g / 3, .8, f"US milk output is {side(g, 'up', 'down')} {abs(g):.1f}% on the year", f"US farms made {abs(g):.1f}% {side(g, 'more', 'less')} milk in {mon(m[2])} than a year earlier, with {abs(int(m[3].replace(',', '')))} thousand {'more' if m[3][0] == '+' else 'fewer'} cows.", "d-sd")


def milk(cls):
    F = []; sym = "DC" if cls == "III" else "GDK"

    def spot():
        v, s, now = _milk(); m = next(x for x in J("data/overview/overview.json")["markets"] if x["sym"] == sym)["price"]; g = 100 * (v[cls] / m["last"] - 1); mo = next(x for x in MO if x.startswith(m["contract"][:3]))
        return f("spot", "Value at spot prices", g / 8, .3, f"at today's spot prices Class {cls} is worth ${v[cls]:.2f}, {abs(g):.0f}% {side(g, 'above', 'below')} {mo} futures", f"Put through USDA's formula, today's spot cheese, butter and powder prices make Class {cls} worth ${v[cls]:.2f}; {mo} futures are ${m['last']:.2f}. On its own the gap has not predicted futures more than a month out.", "d-outlook")
    def rule(): return rule_factor(sym, "d-outlook")

    def lead():
        v, s, now = _milk(); a, b, nm = (s["cheese"], now["cheese"], "cheese") if cls == "III" else (s["ndm"], now["ndm"], "milk powder"); g = 100 * (a / b - 1)
        return f("lead", f"Spot {nm}", g / 20, .5, f"spot {nm} is {abs(g):.0f}% {side(g, 'above', 'below')} the price USDA's survey has caught so far", f"Spot {nm} trades at ${a:.2f} a pound against ${b:.2f} in USDA's survey for {mon(now['month'])}. The survey follows spot by one to two weeks.", "d-flows")

    def butter():
        v, s, now = _milk(); g = 100 * (s["butter"] / now["butter"] - 1)
        return f("butter", "Butter", g / 15, .5, f"spot butter is {abs(g):.0f}% {side(g, 'above', 'below')} the survey price", f"Spot butter is ${s['butter']:.2f} a pound against ${now['butter']:.2f} in the survey.", "d-flows") if abs(g) >= 1 else None
    for g in ((rule, spot, lead, _milk_out) if cls == "III" else (rule, spot, lead, butter, _milk_out)): safe(F, g)
    return F


# ---------------------------------------------------------------- rice
def rice():
    F, P = [], J("data/rice/rice.json") or {}; L = P.get("lg") or {}; r = lambda k, i=-1: L["rows"][k][i]

    def stocks():
        v, a = P["su"]["v"][-1], P["su"]["avg10"]; g = v / a - 1
        return f("stocks", "US long-grain stocks", -g / .45, 1.4, f"US long-grain stocks are {side(g, 'ample', 'tight')}", f"USDA sees long-grain stocks at {r('end'):.0f} million cwt next summer, {v:.0f}% of use against a ten-year average of {a:.0f}%.", "ri-sd")

    def crop():
        g = r("prod") / r("prod", -2) - 1
        return f("crop", "US long-grain crop", -g / .3, 1.0, f"the US long-grain crop {side(g, 'grew', 'shrank')} {abs(g) * 100:.0f}%", f"The {P['cur']} long-grain crop is {r('prod'):.0f} million cwt, {abs(g) * 100:.0f}% {side(g, 'more', 'less')} than last year.", "ri-crop")

    def exports():
        x = P["esr"]; g = x["vs5"] / 100
        return f("exports", "Export sales", g / .3, .9, f"US export sales run {abs(g) * 100:.0f}% {side(g, 'ahead of', 'behind')} the five-year average", f"US rice sales have reached {x['commit']:,.0f} thousand tonnes this season, {abs(g) * 100:.0f}% {side(g, 'above', 'below')} the five-year average and {abs(x['yoy']):.0f}% {side(x['yoy'], 'above', 'below')} last year.", "ri-ex")

    def asia():
        x = P["asia"]; g = x["prem"] - x["avg"]
        return f("asia", "US price against Asia", -g / 40, 1.0, f"US rice is {'unusually dear' if g > 10 else 'unusually cheap' if g < -10 else 'normally priced'} against Asian rice", f"US futures stood {abs(x['prem']):.0f}% {side(x['prem'], 'above', 'below')} Thai rice on a milled basis. They are usually {abs(x['avg']):.0f}% {side(x['avg'], 'above', 'below')}." + (" That draws in imports and costs export buyers." if g > 10 else ""), "ri-px")

    def world():
        w = next(z for z in P["world"] if z["r"] == "World Less China")["end"]; g = w[1] / w[0] - 1
        return f("world", "World stocks", -g / .08, .7, f"stocks outside China are {side(g, 'rising', 'falling')}", f"USDA has stocks outside China at {w[1]:.0f} million tonnes, {abs(w[1] - w[0]):.1f} million {side(g, 'more', 'less')} than last season.", "ri-world")

    def fair():
        x = P["fair"]; g = -x["gap"]
        return f("fair", "Value against stocks", g / 40, .6, f"futures are {abs(g):.0f}% {side(-g, 'above', 'below')} what US stocks usually imply", f"In past seasons stocks this size went with futures near ${x['v']:.2f}. The market is {abs(g):.0f}% {side(-g, 'above', 'below')} that, though the link is loose.", "ri-px")

    def nino():
        e = (((J("data/enso/enso.json") or {}).get("notes") or {}).get("timing") or {}).get("rows", {}); a, b = e.get("Rice|India") or {}, e.get("Rice|Southeast Asia") or {}
        if a.get("k") != 1: return None
        c = (a.get("fc") or [{}])[0]; t = f"El Niño weakens the monsoon. The desk has India's {c['label']} rice crop {abs(c['change']):.0f}% smaller" if c.get("change") is not None else "El Niño weakens the monsoon in India"
        return f("nino", "El Niño", .5, .8, "El Niño is cutting Asian rice crops", t + (", and Southeast Asia's dry-season crop is growing now." if b.get("k") == 1 else "."), "ri-geo")
    for g in (stocks, crop, exports, asia, world, fair, nino): safe(F, g)
    return F


# ---------------------------------------------------------------- palm oil
def palm():
    F, P = [], J("data/palm/palm.json") or {}

    def stocks():
        k = P["kpi"]; g = k["stocks_vs5"]; m = next((x for x in MO if x.startswith(P["asof_label"][:3])), P["asof_label"])
        return f("stocks", "Malaysian stocks", -g / 60, 1.3, f"Malaysia's stocks are {abs(g):.0f}% {side(g, 'above', 'below')} normal", f"Malaysia ended {m} with {k['stocks'] / 1e6:.2f} million tonnes, {abs(g):.0f}% {side(g, 'above', 'below')} the five-year average. The desk sees {P['projection']['base'] / 1e6:.2f} million a month later.", "po-sd")

    def exports():
        g = P["kpi"]["exports_mom"]; return f("exports", "Malaysian exports", g / 25, .6, f"Malaysia's exports {side(g, 'rose', 'fell')} {abs(g):.0f}% in the month", f"Malaysia exported {P['kpi']['exports'] / 1e6:.2f} million tonnes in the month, {abs(g):.0f}% {side(g, 'more', 'less')} than the month before.", "po-ex")

    def fair():
        x = P["prices"]["fit"] if "fit" in P["prices"] else P["fit"]; g = -x["gap_pct"]
        return f("fair", "Value against stocks", g / 20, .8, f"the price is {abs(g):.0f}% {side(-g, 'above', 'below')} what stocks and soybean oil imply", f"Stocks and soybean oil together have gone with a price near {x['fair_myr']:,.0f} ringgit, {abs(g):.0f}% {side(g, 'above', 'below')} the market.", "po-px")

    def indonesia():
        t = enso_net("Palm oil", "Indonesia"); r = (((J("data/enso/enso.json") or {}).get("notes") or {}).get("timing") or {}).get("rows", {}).get("Palm oil|Indonesia", {}).get("net", "")
        b = next((x for x in re.split(r"(?<=[.])\s", r) if "B50" in x or "export" in x), None)
        return f("indonesia", "Indonesia", .6, .9, "Indonesia is keeping more oil at home", b if b.endswith(".") else b + ".", "po-sd") if b else None

    def nino():
        t = enso_net("Palm oil", "Malaysia"); return f("nino", "El Niño", .4, .6, "El Niño should cut yields later in 2027", t + ".", "po-geo") if t else None
    for g in (stocks, exports, fair, indonesia, nino): safe(F, g)
    return F


# ---------------------------------------------------------------- energy
def natgas():
    F, S = [], ((J("data/energy/sd.json") or {}).get("markets") or {}).get("NG") or {}
    E = lambda t: f"energy/ng/{t}"

    def storage():
        s = S["stocks"]; p = (S.get("projection") or [{}])[0]; g = s["dev_pct"]
        return f("storage", "Storage", -g / 12, 1.3, f"storage is {abs(g):.0f}% {side(g, 'above', 'below')} the five-year average", f"Storage holds {s['value']:,} Bcf, {abs(g):.0f}% {side(g, 'above', 'below')} the five-year average" + (f", and at the usual pace ends March near {p['projected']:,} Bcf against {p['avg5']:,}." if p.get("projected") else "."), E("storage"))

    def weather():
        """price takes in a forecast the same day; only a shift of 20 or more degree days has carried on, for about three days"""
        W_ = J("data/energy/wx/winter.json"); w, fo = W_["forecast"], W_.get("follow"); g = w["dev"]; t = f"The two-week forecast is {abs(g):.0f} degree days {'warmer' if g < 0 else 'colder'} than normal ({abs(w['pct']):.0f}%)"
        if fo: return f("weather", "Two-week weather", side(w["chg"], 1, -1), 1.3, f"the forecast turned {abs(w['chg']):.0f} degree days {'warmer' if w['chg'] < 0 else 'colder'} between settlements", t + f" after moving {abs(w['chg']):.0f} {'warmer' if w['chg'] < 0 else 'colder'} between settlements. Shifts of 20 or more have carried on for about three days.", E("weather"))
        return f("weather", "Two-week weather", g / 60, .8, f"the next two weeks look {'warmer' if g < 0 else 'colder'} than normal", t + ". The market prices a forecast the same day, so only a shift of 20 or more from here is a signal.", E("weather"))

    def fair():
        m = next(x for x in J("data/overview/overview.json")["markets"] if x["sym"] == "NG").get("fair") or {}; g = m.get("gap_pct")
        return f("fair", "Value against storage", g / 15, .7, f"the price is {abs(g):.0f}% {side(-g, 'above', 'below')} what storage implies", f"Storage at this level has gone with about ${m['value']:.2f} at Henry Hub, {abs(g):.0f}% {side(g, 'above', 'below')} the market. Such gaps have closed within four weeks {S['fair']['walk_forward']['hit']}% of the time.", E("sd")) if g is not None else None

    def output():
        r = next(x for x in S["balance"]["rows"] if x["name"] == "Dry production"); g = r["chg_ya_pct"]
        return f("output", "Production", -g / 8, .7, f"US gas output is {side(g, 'up', 'down')} {abs(g):.0f}% on the year", f"US dry gas output averaged {r['avg']:.0f} Bcf a day over twelve months, {abs(g):.0f}% {side(g, 'more', 'less')} than the twelve before.", E("prod"))

    def lng():
        r = next(x for x in J("data/energy/outlook/lng.json")["read"] if "EIA has exports" in x); m = re.search(r"reaching ([\d.]+) Bcf/d in the last quarter of (\d{4}), \+([\d.]+)", r)
        return f("lng", "LNG exports", float(m[3]) / 8, .6, f"LNG exports should grow by {float(m[3]):.0f} Bcf a day by the end of {m[2]}", f"EIA has LNG exports reaching {m[1]} Bcf a day in the last quarter of {m[2]}, {m[3]} more than now.", E("lng"))
    for g in (storage, weather, fair, output, lng): safe(F, g)
    return F


def _world_oil():
    w = J("data/energy/outlook/production.json")["world"]; return w


def crude():
    F, S = [], ((J("data/energy/sd.json") or {}).get("markets") or {}).get("CL") or {}
    E = lambda t: f"energy/cl/{t}"

    def cushing():
        s = S["stocks"]; g = 100 * (s["cushing"] / s["cushing_avg5"] - 1); c = s["dev_pct"]
        return f("cushing", "US stocks", -(g * .5 + c * .5) / 8, 1.0, f"Cushing holds {abs(g):.0f}% {side(g, 'more', 'less')} crude than normal", f"Cushing holds {s['cushing']:.1f} million barrels, {abs(g):.0f}% {side(g, 'above', 'below')} the five-year average; all US commercial crude is {'in line with' if abs(c) < 1 else f'{abs(c):.0f}% ' + side(c, 'above', 'below')} average.", E("stocks"))

    def world():
        b = dict(_world_oil()["build"]); k = next((x for x in b if x.endswith("H1") and int(x[:4]) == date.today().year + (date.today().month > 6)), list(b)[-1]); g = b[k]
        return f("world", "World balance", -g / 3, 1.2, f"EIA has world stocks {side(g, 'building', 'falling')} by {abs(g):.1f} million barrels a day in early {k[:4]}", f"EIA has supply {side(g, 'above', 'below')} demand by {abs(g):.1f} million barrels a day in the first half of {k[:4]}.", E("prod"))

    def spare():
        w = _world_oil(); a, b = w["spare_now"], w["spare_ya"]
        return f("spare", "Spare capacity", (1.5 - a) / 1.8, .9, f"OPEC has almost no spare capacity" if a < .5 else f"OPEC has {a:.1f} million barrels a day of spare capacity", (f"EIA puts OPEC's spare capacity near zero against {b:.1f} million barrels a day a year ago, so any new outage goes straight into the price." if a < .3 else f"OPEC's spare capacity is {a:.1f} million barrels a day against {b:.1f} million a year ago."), E("prod"))

    def output():
        r = next(x for x in S["balance"]["rows"] if x["name"] == "Production"); g = r["chg_ya_pct"]
        return f("output", "US production", -g / 6, .5, f"US output is {side(g, 'up', 'down')} {abs(g):.1f}% on the year", f"US crude output averages {r['avg'] / 1000:.1f} million barrels a day, {abs(g):.1f}% {side(g, 'more', 'less')} than a year ago.", E("prod"))

    def curve():
        x = S["fair"]; g = x["actual"]
        return f("curve", "Front spread", g / 1.5, .7, f"nearby crude costs ${abs(g):.2f} {side(g, 'more', 'less')} than the next month", f"The nearest contract trades ${abs(g):.2f} {side(g, 'over', 'under')} the next: refiners {'still pay up for prompt barrels' if g > 0 else 'are not short of prompt barrels'}.", E("rv"))
    for g in (cushing, world, spare, output, curve): safe(F, g)
    return F


def product(k):
    F, S = [], ((J("data/energy/sd.json") or {}).get("markets") or {}).get(k) or {}; Y = J("data/energy/summary.json") or {}
    E = lambda t: f"energy/{k.lower()}/{t}"; nm = "distillate" if k == "HO" else "gasoline"

    def stocks():
        s = S["stocks"]; g = s["dev_pct"]; d = s["days"] - s["days_avg5"]
        return f("stocks", f"US {nm} stocks", -(g / 6 * .5 + d / 3 * .5), 1.2, f"US {nm} stocks are {abs(g):.0f}% {side(g, 'above', 'below')} normal", f"US {nm} stocks are {s['value']:.0f} million barrels, {abs(g):.0f}% {side(g, 'above', 'below')} the five-year average, or {s['days']:.0f} days of supply against a usual {s['days_avg5']:.0f}.", E("stocks"))

    def crack():
        x = S["fair"]; g = x["gap"]
        return f("crack", "Refining margin", -g / 25, .6, f"the refining margin is ${abs(g):.0f} a barrel {side(g, 'richer', 'poorer')} than stocks imply", f"The {nm} margin is ${x['actual']:.0f} a barrel, ${abs(g):.0f} {side(g, 'above', 'below')} what stocks usually imply. In tests such gaps closed within four weeks {x['walk_forward']['hit']}% of the time.", E("refining"))

    def supply():
        R = {r["name"]: r for r in S["balance"]["rows"]}; p, m = R["Refinery production"], R["Imports"]; now, ya = p["avg"] + m["avg"], p["avg_ya"] + m["avg_ya"]; g = 100 * (now / ya - 1)
        return f("supply", "Output and imports", -g / 8, .8, f"US {nm} supply is {side(g, 'up', 'down')} {abs(g):.0f}% on the year", f"Refineries and imports supply {now / 1000:.1f} million barrels a day of {nm}, {abs(g):.0f}% {side(g, 'more', 'less')} than a year ago.", E("refining"))

    def runs():
        u = Y["refinery_util"]["value"]
        return f("runs", "Refinery runs", -(u - 92) / 10, .5, f"refineries run at {u:.0f}% of capacity", f"Refineries run at {u:.1f}% of capacity" + (", near their limit: more product now, no room to add later." if u > 95 else "."), E("refining"))

    def oil():
        g = fund_score(crude()); return f("oil", "Crude oil", g, .6, f"the crude oil evidence points {side(g, 'up', 'down')}", f"Crude is most of the price, and the crude evidence points {side(g, 'up', 'down')}.", "energy/cl/outlook") if abs(g) > .08 else None
    for g in (stocks, crack, supply, runs, oil): safe(F, g)
    return F


# ---------------------------------------------------------------- metals
def metal(key, sym):
    F, M = [], ((J("data/metals/metals.json") or {}).get("metals") or {}).get(key) or {}; T = lambda t: f"metals/{sym.lower()}/{t}"; nm = M.get("name", key).lower()

    def dollar():
        d = M["drivers"]["dxy"] if "drivers" in M else J("data/metals/metals.json")["metals"]["gold"]["drivers"]["dxy"]; g = d["chg_1m_pct"]
        return f("dollar", "The dollar", -g / 3, .8, f"the dollar is {side(g, 'up', 'down')} {abs(g):.1f}% in a month", f"The dollar index is {d['last']:.1f}, {side(g, 'up', 'down')} {abs(g):.1f}% in a month and {side(d['chg_3m_pct'], 'up', 'down')} {abs(d['chg_3m_pct']):.1f}% in three.", T("sd"))

    def yields():
        d = M["drivers"]["real10"]; g = d["chg_3m"]
        return f("yields", "Real yields", -g / .4 - (.3 if d["last"] > 2.5 else 0), 1.0, f"real yields are {'high' if d['last'] > 2 else 'low'} at {d['last']:.1f}%", f"The ten-year real yield is {d['last']:.2f}%, {side(g, 'up', 'down')} {abs(g):.2f} points in three months. Gold pays no interest, so high real yields weigh on it.", T("sd"))

    def banks():
        t = next(x["txt"] for x in M["factors"] if x["name"] == "Central banks"); m = re.search(r"bought ([\d,]+) t in (\d{4})-Q(\d) \(([+\-]\d+)% y/y", t); g = float(m[4])
        return f("banks", "Central banks", clip(g / 60, -.8, .8), .9, f"central banks bought {abs(g):.0f}% {side(g, 'more', 'less')} gold than a year earlier", f"Central banks bought {m[1]} tonnes in the {['first', 'second', 'third', 'fourth'][int(m[3]) - 1]} quarter, {abs(g):.0f}% {side(g, 'more', 'less')} than a year earlier.", T("sd"))

    def etf():
        e = M["etf_daily"]; t = e["total"]; g = 100 * t["chg_1m"] / (t["v"] - t["chg_1m"]); y = 100 * t["chg_ytd"] / (t["v"] - t["chg_ytd"]); u = {"t": "tonnes", "Moz": "million ounces", "koz": "thousand ounces"}.get(e["unit"], e["unit"])
        s_ = f"exchange-traded funds are {side(g, 'buying', 'selling')} {nm} again after {side(y, 'buying', 'selling')} {abs(y):.0f}% this year" if g * y < 0 and abs(g) > 1 and abs(y) > 5 else f"exchange-traded funds have {side(y, 'added', 'sold')} {abs(y):.0f}% of their {nm} this year" if abs(y) >= 4 else f"fund holdings of {nm} are little changed"
        return f("etf", "Fund holdings", g / 3 + y / 40, .6, s_, f"Exchange-traded funds hold {t['v']:,.0f} {u}, {sg(t['chg_1m'], 1 if abs(t['chg_1m']) < 10 else 0)} in a month and {sg(t['chg_ytd'], 0)} this year.", T("etf"))

    def fair():
        x = M["fit"]; g = x["gap_pct"]
        return f("fair", "Value against drivers", -g / 15, .5, f"gold is {abs(g):.0f}% {side(g, 'above', 'below')} what yields and the dollar imply", f"Real yields and the dollar together have gone with about ${x['fair']:,.0f}; gold trades {abs(g):.0f}% {side(g, 'above', 'below')} that.", T("sd"))

    def ratio():
        r = M["ratio"]; q = r["pct10"]
        return f("ratio", "Silver against gold", (q - 50) / 60, .6, f"silver is {'cheap' if q > 60 else 'dear' if q < 40 else 'fairly priced'} against gold", f"An ounce of gold buys {r['last']:.0f} ounces of silver, the {ordn(q)} percentile of ten years.", T("px"))

    def industry():
        c = next(x for x in J("data/overview/overview.json")["markets"] if x["sym"] == "HG")["price"]["chg_1m"]
        return f("industry", "Industrial demand", c / 8, .8, f"copper is {side(c, 'up', 'down')} {abs(c):.0f}% in a month", f"Copper is {side(c, 'up', 'down')} {abs(c):.1f}% in a month; about half of silver demand is industrial.", "metals/hg/outlook")

    def lme():
        l = M["lme"]; q = l["stock_pct5"]; c = l["stock_chg_1m"]; ls = 100 * c / l["stock"]
        return f("lme", "LME stocks", (50 - q) / 55 - ls / 30, 1.2, f"LME stocks are {'close to a five-year low' if q < 10 else 'near a five-year high' if q > 90 else 'around normal'}", f"The LME holds {l['stock']:,.0f} tonnes, {'lower than on ' + str(round(100 - q)) if q < 50 else 'higher than on ' + str(round(q))} of 100 days in five years, {side(c, 'up', 'down')} {abs(c):,.0f} in a month.", T("sd"))

    def spread():
        l = M["lme"]; g = l["cash_3m"]; q = l["cash_3m_pct5"]
        return f("spread", "LME spread", (q - 50) / 60, .8, f"nearby metal costs ${abs(g):.0f} {side(g, 'more', 'less')} than three months out", f"Cash {nm} trades ${abs(g):.0f} a tonne {side(g, 'over', 'under')} three-month metal, the {ordn(q)} percentile of five years: {'nearby supply is tight' if g > 0 else 'nearby supply is ample'}.", T("px"))

    def icsg():
        t = next(x["txt"] for x in M["factors"] if x["name"] == "ICSG balance"); m = re.search(r"(\d{4}) Jan-(\w{3}): (surplus|deficit) (\d+) kt", t); g = float(m[4]) * (1 if m[3] == "surplus" else -1)
        return f("icsg", "World balance", -g / 400, 1.0, f"the world made {abs(g):.0f} thousand tonnes {side(g, 'more', 'less')} refined copper than it used", f"The copper study group has the world {abs(g):.0f} thousand tonnes in {m[3]} from January to {next(x for x in MO if x.startswith(m[2]))} {m[1]}.", T("sd"))

    def output():
        i = M["iai"]; g, x = i["world_yoy_pct"], i["exchina_yoy_pct"]
        return f("output", "World output", -g / 3 - x / 12, .8, f"output outside China is {side(x, 'up', 'down')} {abs(x):.0f}%", f"World smelters made {i['world']:,.0f} thousand tonnes in {mon(i['month'])}, {P_(g, 1)} on the year: China {P_(i['china_yoy_pct'], 1)}, everyone else {P_(x, 1)}.", T("sd"))

    def midwest():
        m = M["midwest"]; g = m["chg_1m"]
        return f("midwest", "US premium", g / 12, .5, f"the US Midwest premium is {side(g, 'up', 'down')} {abs(g):.0f}% in a month", f"US buyers pay {m['last'] * 100:.1f}¢ a pound over the LME price, {side(g, 'up', 'down')} {abs(g):.0f}% in a month.", T("px"))

    def wpic():
        t = next(x["txt"] for x in M["factors"] if x["name"] == "WPIC balance"); m = re.search(r"sees (\d{4}) in (deficit|surplus) (\d+) koz; (\d{4}) (deficit|surplus) (\d+) koz", t); a = float(m[3]) * (1 if m[2] == "deficit" else -1); b = float(m[6]) * (1 if m[5] == "deficit" else -1)
        return f("wpic", "World balance", (a * .65 + b * .35) / 350, 1.2, f"the market moves into {m[2]} in {m[1]}", f"The World Platinum Investment Council has {m[4]} in {m[5]} by {m[6]} thousand ounces and {m[1]} in {m[2]} by {m[3]} thousand.", T("sd"))

    def jm():
        t = next(x["txt"] for x in M["factors"] if x["name"] == "JM balance"); m = re.search(r"\((\w+ \d{4})\) puts (\d{4}) in (deficit|surplus) (\d+) koz", t); g = float(m[4]) * (1 if m[3] == "deficit" else -1)
        return f("jm", "Johnson Matthey's balance", g / 500, .5, f"Johnson Matthey has {m[2]} in {m[3]} by {m[4]} thousand ounces", f"Johnson Matthey's {m[1]} report has {m[2]} in {m[3]} by {m[4]} thousand ounces.", T("sd"))

    def lease():
        s = M["price"]["spreads"][0]; g = s["lease_pct"]
        return f("lease", "Cost to borrow metal", g / 6, .8, f"metal costs {g:.1f}% a year to borrow", f"The front spread implies a lease rate of {g:.1f}% a year: {'metal is scarce to borrow' if g > 1 else 'metal is easy to borrow'}.", T("px"))

    def cars():
        t = next(x["txt"] for x in M["factors"] if x["name"] == "Autocatalyst demand"); m = re.search(r"demand (\d{4}) ([\d,]+) koz \(([+\-][\d.]+)% y/y", t); g = float(m[3])
        return f("cars", "Car catalysts", g / 8, 1.0, f"car makers use {abs(g):.0f}% {side(g, 'more', 'less')} palladium", f"Car catalysts take {int(m[2].replace(',', '')) / 1000:.1f} million ounces in {m[1]}, {abs(g):.1f}% {side(g, 'more', 'less')} than a year before, as electric cars replace petrol ones.", T("sd"))

    def relative():
        q = M.get("ratio_gold") or {}
        if key == "platinum" and q: return f("relative", "Platinum against gold", (50 - q["pct10"]) / 60, .5, "platinum is cheap against gold" if q["pct10"] < 30 else "platinum is not cheap against gold", f"An ounce of platinum costs {q['last']:.2f} ounces of gold, the {ordn(q['pct10'])} percentile of ten years.", T("px"))
        r = J("data/metals/metals.json")["metals"]["platinum"]["ratio_pd"]; return f("relative", "Palladium against platinum", (r["pct10"] - 50) / 60, .5, "palladium is cheap against platinum" if r["pct10"] > 70 else "palladium is not cheap against platinum", f"An ounce of platinum buys {r['last']:.2f} ounces of palladium, the {ordn(r['pct10'])} percentile of ten years.", T("px"))
    for g in {"gold": (yields, dollar, banks, etf, fair), "silver": (ratio, industry, dollar, etf), "copper": (lme, icsg, spread, dollar), "aluminum": (lme, spread, output, midwest, dollar),
              "platinum": (wpic, lease, etf, relative, dollar), "palladium": (jm, cars, lease, etf, relative, dollar)}[key]: safe(F, g)
    return F


_ct = None
def cotton():
    """the softs desk keeps the cotton models: its factors are read from its live site data, or from the last run here if that fails"""
    global _ct
    if _ct is None:
        try:
            with urllib.request.urlopen(SOFTS_RAW, timeout=25) as r: F = json.load(r)["markets"]["CT"]["factors"]
        except Exception as e:
            print("  softs desk not reachable, last copy used:", type(e).__name__); F = (((J("data/insight/insight.json") or {}).get("markets") or {}).get("CT") or {}).get("factors", [])
        _ct = [{**q, "tab": q["tab"] if q["tab"].startswith("http") else SOFTS + q["tab"]} for q in F if q["k"] not in ("trend", "season", "index") and not q.get("risk")]
    return [dict(q) for q in _ct]


FUND = {**{s: (lambda s=s: grain(s)) for s in GR}, "CT": cotton, "HE": hogs, "LE": cattle, "GF": feeders, "DC": lambda: milk("III"), "GDK": lambda: milk("IV"), "FCPO": palm, "ZR": rice,
        "NG": natgas, "CL": crude, "HO": lambda: product("HO"), "RB": lambda: product("RB"), **{s: (lambda k=k, s=s: metal(k, s)) for k, s in (("gold", "GC"), ("silver", "SI"), ("copper", "HG"), ("aluminum", "ALI"), ("platinum", "PL"), ("palladium", "PA"))}}
def fund_factors(sym): return FUND[sym]() if sym in FUND else []


def _t(a, b, c): return {"funds": a, "trend": b, "season": c}
TABS = {**{s: _t(f"g/{GR[s][0]}/g-flows", f"g/{GR[s][0]}/g-outlook", f"g/{GR[s][0]}/g-seas") for s in GR}, "CT": _t(SOFTS + "ct-flows", SOFTS + "ct-outlook", SOFTS + "ct-seas"), "HE": _t("h-flows", "h-outlook", "h-seas"), "LE": _t("c-flows", "c-outlook", "c-seas"),
        "GF": _t("c-flows", "c-outlook", "c-seas"), "DC": _t("d-flows", "d-outlook", "d-seas"), "GDK": _t("d-flows", "d-outlook", "d-seas"), "ZR": _t("ri-flows", "ri-outlook", "ri-seas"), "FCPO": _t("po-px", "po-outlook", "po-seas"),
        **{s: _t(f"energy/{s.lower()}/flows", f"energy/{s.lower()}/outlook", f"energy/{s.lower()}/seas") for s in ("NG", "CL", "HO", "RB")}, **{s: _t(f"metals/{s.lower()}/flows", f"metals/{s.lower()}/outlook", f"metals/{s.lower()}/seas") for s in ("GC", "SI", "HG", "ALI", "PL", "PA")}}


def extra_tabs(sym):
    """first line for tabs whose subject is not a price factor"""
    X = {}
    def put(k, fn):
        try:
            v = fn()
            if v: X[k] = v
        except Exception as e: print("  tab line skipped:", k, type(e).__name__, e)
    if sym in GR or sym in ("HE", "LE"):
        def rv():
            L = [x for x in J("data/grains/derived/rv.json")["markets"][sym]["spreads"] if x.get("pctile") is not None]; x = max(L, key=lambda x: abs(x["pctile"] - 50)); q = x["pctile"]
            a, b = re.sub(r"\s*\(.*", "", x["pair"]).split(" / "); u = "¢" if sym not in ("ZM",) else ""
            return f"{a} trades {'' if u else '$'}{abs(x['spread']):.2f}{u} {side(x['spread'], 'over', 'under')} {b}, " + (years_text(q, x["hist_n"]) + ": the spread furthest from normal." if abs(q - 50) > 25 else "and no calendar spread is far from its usual level.")
        put(f"g/{GR[sym][0]}/g-rv" if sym in GR else {"HE": "h-rv", "LE": "c-rv"}[sym], rv)
    if sym == "NG":
        put("energy/ng/pipes", lambda: J("data/energy/outlook/pipelines.json")["read"]["NG"][0])
    if sym == "CL":
        put("energy/cl/pipes", lambda: J("data/energy/outlook/pipelines.json")["read"]["CL"][0])
    return X


REP = {"WASDE": "WASDE / Crop Production", "Grain Stocks": "Grain Stocks", "Hogs and Pigs": "Hogs and Pigs", "Cattle on Feed": "Cattle on Feed", "Natural Gas Storage": "EIA storage", "Petroleum Status": "EIA petroleum"}
def event_move(sym, names):
    """the usual size of the move on the report day, from the desk's report study"""
    m = ((J("data/grains/derived/report_reaction.json") or {}).get("markets") or {}).get(sym) or {}; best = None
    for k, r in (m.get("reports") or {}).items():
        if any(w.lower() in n.lower() and (w.lower() in k.lower()) for n in names for w in ("WASDE", "Grain Stocks", "Hogs and Pigs", "Cattle on Feed", "Natural Gas Storage", "Petroleum")) and (best is None or r["exp_move"] > best): best = r["exp_move"]
    return f"usual move ±{best:,.{2 if best < 10 else 0}f}{m.get('unit', '').split('/')[0] if '¢' in m.get('unit', '') else ''}" if best else None


def extras(M):
    """small extracts for the front page: the spreads furthest from normal, regions at weather risk, flash sales, live tested rules, the call record"""
    out = {"spreads": [], "weather": [], "flash": [], "rules": [], "record": None}
    try:
        for sym, m in (J("data/grains/derived/rv.json") or {}).get("markets", {}).items():
            L = [x for x in m["spreads"] if x.get("pctile") is not None and x.get("hist_n", 0) >= 8]
            if not L: continue
            x = max(L, key=lambda x: abs(x["pctile"] - 50)); out["spreads"].append({"sym": sym, "pair": re.sub(r"\s*\(.*", "", x["pair"]), "v": x["spread"], "unit": x.get("unit") or m.get("unit"), "pct": round(x["pctile"]), "med": x.get("hist_med"), "n": x["hist_n"], "chg": x.get("chg_5d")})
        out["spreads"] = sorted((x for x in out["spreads"] if abs(x["pct"] - 50) >= 35 and x["sym"] != "CT"), key=lambda x: -abs(x["pct"] - 50))[:8]
    except Exception as e: print("  spreads skipped:", e)
    try:
        for r in sorted((J("data/weather/weather.json") or {})["regions"], key=lambda r: (-r["risk"], -r["sensitivity"])):
            st = max(r["stages"], key=lambda s: s["sensitivity"]) if r["stages"] else None
            if r["risk"] >= 1 and st and len(out["weather"]) < 5: out["weather"].append({"where": r["region"], "sym": r["markets"][0], "crop": st["crop"], "stage": st["stage"], "risk": r["risk"], "p30": r["past30_mm"], "n30": r["past30_normal"], "f16": r["next16_mm"], "n16": r["next16_normal"], "tmax": r["tmax_next16"], "hot": r["tmax_anom"]})
    except Exception as e: print("  weather skipped:", e)
    try: out["flash"] = [{"d": x["t"][:10], "t": x.get("text") or x["title"]} for x in (J("data/brief/latest.json") or {}).get("flash", [])][:3]
    except Exception as e: print("  flash skipped:", e)
    out["rules"] = [{k: r.get(k) for k in ("rule", "contract", "sym", "side", "futures", "estimate", "unit", "edge_usd", "hit", "sharpe", "since")} for r in rules() if r.get("estimate") is not None]
    try:
        T = J("data/brief/scorecard.json"); a = T["view"]["all"]; out["record"] = {"n": T["calls_logged"], "first": T["first_call"], "h": {k: {q: a[k][q] for q in ("n", "n_eff", "hit", "base", "avg_pct")} for k in ("1d", "5d", "20d") if k in a}}
    except Exception as e: print("  record skipped:", e)
    try:
        Z = {x["k"]: x["t"] for x in M["ZS"]["factors"]}; out["pages"] = {"#g/sa": " ".join(Z[k] for k in ("brazil_wx", "conab", "argentina") if k in Z)}
    except Exception as e: print("  page lines skipped:", e)
    return out


if __name__ == "__main__":
    build(sys.modules[__name__])
