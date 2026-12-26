"""Brazil heat and dryness: what this season's hot, dry spells mean for soybeans and corn (South America page, front page).

Inputs: data/south_america/heat/* (pipelines/brazil_heat.py), Conab yields and areas. Output: data/south_america/heat/heat.json.
Active December to February; outside that the last file stays and the page hides it.
"""
import json
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd
import heat_core as C

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "south_america"
# town: (name, area, weight in Brazil's soybean crop)
TOWN = {"sorriso": ("Sorriso", "Mato Grosso", 12), "sapezal": ("Sapezal", "Mato Grosso", 6), "primavera": ("Primavera do Leste", "Mato Grosso", 7), "querencia": ("Querência", "Mato Grosso", 5),
        "rioverde": ("Rio Verde", "Goiás and Minas Gerais", 5), "chapadao": ("Chapadão do Céu", "Goiás and Minas Gerais", 3), "cristalina": ("Cristalina", "Goiás and Minas Gerais", 3), "unai": ("Unaí", "Goiás and Minas Gerais", 5.5),
        "lem": ("Luís Eduardo Magalhães", "Bahia, Piauí, Maranhão, Tocantins", 5), "balsas": ("Balsas", "Bahia, Piauí, Maranhão, Tocantins", 3), "urucui": ("Uruçuí", "Bahia, Piauí, Maranhão, Tocantins", 2.5), "pedroafonso": ("Pedro Afonso", "Bahia, Piauí, Maranhão, Tocantins", 3.5),
        "dourados": ("Dourados", "Mato Grosso do Sul and Paraná", 8.5), "maringa": ("Maringá", "Mato Grosso do Sul and Paraná", 6), "cascavel": ("Cascavel", "Mato Grosso do Sul and Paraná", 5), "pontagrossa": ("Ponta Grossa", "Mato Grosso do Sul and Paraná", 3),
        "passofundo": ("Passo Fundo", "Rio Grande do Sul", 7), "cruzalta": ("Cruz Alta", "Rio Grande do Sul", 7)}
END = (2, 20)
hot = lambda x: float((x.tmax >= 33).sum())


def words(o, hist, sv, y):
    """The plain-language read, one line a market."""
    day = lambda d: f"{int(d[8:10])} {C.MO[int(d[5:7]) - 1]}"; s, b = o["soy"], o["belt"]; top = [a for a in o["areas"] if a["rank"] == 1]
    o["title"] = "Brazil heat"
    o["lead"] = (f"From {day(o['from'])} to {day(o['to'])}, afternoons average {b[y]:.1f}°C across the soybean belt, the hottest for these dates since 1992 by {b[y] - max(v for k, v in b.items() if k < y):.1f}°C. " if b[y] >= max(b.values()) else
                 f"From {day(o['from'])} to {day(o['to'])}, afternoons average {b[y]:.1f}°C across the soybean belt against a usual {np.mean([v for k, v in b.items() if k < y]):.1f}°C. ") + (
                 f"{' and '.join([', '.join(a['area'].split(',')[0] for a in top[:-1]), top[-1]['area'].split(',')[0]]) if len(top) > 1 else top[0]['area']} are the hot spots; the south is wet. " if top else "") + f"Days after {day(o['observed_to'])} are forecasts."
    g = 100 * (s["mt"]["mid"] / s["conab"] - 1); u = f" and USDA's {s['usda']:.0f}" if s["usda"] else ""
    c2 = hist[(hist["product"] == "corn_2nd") & (hist.ano_agricola == f"{y - 1}/{y % 100:02d}")].producao_mil_t; c = hist[(hist["product"] == "corn") & (hist.ano_agricola == f"{y - 1}/{y % 100:02d}")].producao_mil_t
    sh = f"The second crop, {100 * c2.iloc[0] / c.iloc[0]:.0f}% of the total," if len(c2) and len(c) else "The second crop, most of the total,"
    o["verdicts"] = [{"sym": "ZS", "name": "Soybeans", "grade": "real" if g <= -1 else "watch" if g <= 1 else "small", "num": f"{s['mt']['mid']:.0f} mt", "sub": f"Conab {s['conab']:.0f}" + (f", USDA {s['usda']:.0f}" if s["usda"] else ""),
        "t": f"Rain and heat so far point to a crop near {s['mt']['mid']:.0f} million tonnes, against Conab's {s['conab']:.0f}{u}. The rest of the summer decides it: about {s['dry']['mt']:.0f} if it stays dry, {s['wet']['mt']:.0f} if the rains return in force."},
        {"sym": "ZC", "name": "Corn", "grade": "small", "num": "too early", "sub": "most is not planted yet", "t": f"{sh} goes in from January to March, and its yield has not followed December heat. It depends on when soybeans come off and on rain in March and April. The first crop grows mostly in the south, which has had plenty of rain."},
        {"sym": "ZM", "name": "Meal and oil", "grade": "watch", "num": "follow soybeans", "sub": "Brazil's crush", "t": "Brazil's crush uses about a third of its crop and is not short of beans at any of these numbers. The effect comes through soybean prices."}]
    o["miss"] = f"Tested on {s['years']} past crops, this reading typically missed the change in yield by {s['miss']:.0f}%, and the worst miss was {max(-s['miss_lo'], s['miss_hi']):.0f}%. No past season had heat like this one."
    o["vars"] = "Daily rain and maximum temperature in each growing area since 1992, the 16-day forecast, and Conab yields and areas."


def main():
    today = date.today()
    F = json.loads((D / "heat/forecast.json").read_text()); H, last = {}, []
    for k in TOWN:
        fn = D / f"heat/{k}.csv.gz"
        if not fn.exists() or k not in F["towns"]: continue
        f = F["towns"][k]; x = pd.read_csv(fn, index_col=0, parse_dates=True); obs = x.index[-1]
        H[k] = x.combine_first(pd.DataFrame({"p": f["p"], "tmax": f["tmax"]}, index=pd.to_datetime(f["date"]))).dropna(); last.append((obs, H[k].index[-1]))
    obs, end = min(a for a, _ in last), min(b for _, b in last); y = C.season(end)
    if today.month not in (12, 1, 2): print("off season"); return
    s = obs - pd.Timedelta(days=2); w = {k: TOWN[k][2] for k in H}; tw = sum(w.values()); S = {k: C.spell(H[k], y, s, end) for k in H}
    areas = {}
    for k in H: areas.setdefault(TOWN[k][1], []).append(k)
    A = []
    for a, ks in areas.items():
        t = sum(w[k] for k in ks); m = lambda f: round(sum(w[k] * S[k][f] for k in ks) / t, 1); B = C.belt(H, {k: w[k] for k in ks}, y, s, end)
        A.append({"area": a, "share": round(100 * t / sum(v[2] for v in TOWN.values())), "t": m("t"), "t_n": m("t_n"), "rank": 1 + sum(v > B[y] for q, v in B.items() if q < y), "n": len(B), "r": round(m("r")), "r_n": round(m("r_n")), "towns": ", ".join(TOWN[k][0] for k in ks)})
    A.sort(key=lambda r: r["t_n"] - r["t"])
    # ---- soybean yield: change on the year, from rain that soaks in and days above 33 C, 1 December to 20 February
    hist = pd.read_csv(D / "conab_history.csv"); q = hist[hist["product"] == "soybeans"].copy(); q["y"] = q.ano_agricola.str[:4].astype(int) + 1; q = q.set_index("y")
    yl = q.yield_t_ha; dy = np.log(yl).diff(); i = list(range(1997, y)); ks = list(H)
    wet = pd.Series({t: sum(w[k] * C.soak(C.win(H[k], t, (12, 1), END), 60) for k in ks) / tw for t in range(1996, y)})
    hd = pd.Series({t: sum(w[k] * hot(C.win(H[k], t, (12, 1), END)) for k in ks) / tw for t in range(1996, y)})
    X = np.column_stack([wet.diff()[i], hd.diff()[i]]); b, b1 = C.fit(X, dy[i]), C.fit(X[:, :1], dy[i]); err = 100 * ((C.loo(X, dy[i]) + C.loo(X[:, :1], dy[i])) / 2 - dy[i].values)
    J = {k: C.finish(H[k], y, end, END) for k in ks}; yrs = list(J[ks[0]])
    a = {t: sum(w[k] * C.soak(J[k][t], 60) for k in ks) / tw for t in yrs}; h = {t: sum(w[k] * hot(J[k][t]) for k in ks) / tw for t in yrs}
    # rain alone and rain with heat have tested equally well, and the heat term alone moves with the choice of towns: use their average
    chg = lambda wv, hv: 50 * (np.exp(b[0] + b[1] * (wv - wet[y - 1]) + b[2] * (hv - hd[y - 1])) + np.exp(b1[0] + b1[1] * (wv - wet[y - 1])) - 2)
    E = {t: chg(a[t], h[t]) for t in yrs}; N = [chg(wet[t], hd[t]) for t in wet.index]
    sv = pd.read_csv(D / "conab_surveys.csv"); sv = sv[(sv["product"] == "soybeans") & (sv.ano_agricola == f"{y - 1}/{y % 100:02d}")].sort_values("survey").iloc[-1]
    area, ly = sv.area_plantada_mil_ha / 1000, float(yl[y - 1]); mt = lambda c: round(area * ly * (1 + c / 100), 1)
    r = C.q(E.values()); tc = C.terciles(E, a) if len(E) > 4 else {"dry": r["mid"], "wet": r["mid"]}
    usda = None
    try:
        p = pd.read_csv(D / "psd.csv"); p = p[(p.commodity == "soybeans") & (p.country == "BR") & (p.attr == "production") & (p.my == y - 1)].sort_values("month"); usda = round(float(p.value.iloc[-1]) / 1000, 1)
    except Exception as e: print("psd", e)
    soy = {"season": f"{y - 1}/{y % 100:02d}", "chg": r, "mt": {k: mt(v) for k, v in r.items()}, "dry": {"chg": tc["dry"], "mt": mt(tc["dry"])}, "wet": {"chg": tc["wet"], "mt": mt(tc["wet"])}, "normal_mt": mt(float(np.median(N))),
           "conab": round(sv.producao_mil_t / 1000, 1), "usda": usda, "last": round(ly, 2), "area": round(area, 1), "miss": round(float(np.median(np.abs(err))), 1), "miss_lo": round(float(err.min()), 1), "miss_hi": round(float(err.max()), 1), "years": len(i),
           "hot": round(sum(w[k] * hot(C.win(H[k], y, (12, 1), (end.month, end.day))) for k in ks) / tw, 1), "hot_n": round(float(np.mean([sum(w[k] * hot(C.win(H[k], t, (12, 1), (end.month, end.day))) for k in ks) / tw for t in range(1992, y)])), 1)}
    out = {"built": str(today), "observed_to": str(obs.date()), "from": str(s.date()), "to": str(end.date()), "season": y, "belt": C.belt(H, w, y, s, end), "areas": A, "towns": {TOWN[k][0]: S[k] for k in H}, "soy": soy}
    words(out, hist, sv, y)
    (D / "heat/heat.json").write_text(json.dumps(out, ensure_ascii=False, default=float, separators=(",", ":")))
    print(json.dumps(soy, default=float)); print(b.round(4)); [print(r) for r in A]; print(out["belt"])


if __name__ == "__main__": main()
