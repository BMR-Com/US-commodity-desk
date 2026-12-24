"""Energy hedge books: producers (gas, oil) and consumers (LNG, utilities, generators, airlines, cruise, refiners).

Reads the hand-kept files in data/energy/hedging/manual/ (from Q3 2026 10-Qs / 8-Ks; refresh after each results
season) and writes data/energy/hedging/hedging.json for the Energy desk tabs "Producer hedging" and
"Customer hedging" (assets/energy_hedge.js).

Aggregation (calendar 2027 by default):
  swaps   = price swaps (basis, roll, differential, physical and swaption rows excluded)
  collars = rows with a floor (two-way, three-way, long puts; sold put kept separately)
  strip   = mean of the 12 monthly settlements for the year in data/contracts/{NG,CL}.csv (last date)
Numbers are only what the filings print; nothing is estimated except Bcf/bbl conversions from daily rates.
"""
import csv, json, math, os, re, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAN = os.path.join(ROOT, 'data', 'energy', 'hedging', 'manual')
OUT = os.path.join(ROOT, 'data', 'energy', 'hedging', 'hedging.json')
MC = 'FGHJKMNQUVXZ'
QDAYS = {'Q1': 90, 'Q2': 91, 'Q3': 92, 'Q4': 92}


def num(x):
    try:
        v = float(str(x).replace(',', ''))
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def rows(name):
    p = os.path.join(MAN, name)
    if not os.path.exists(p):
        return []
    with open(p, newline='', encoding='utf-8') as f:
        return [{k: (v.strip() if isinstance(v, str) else v) for k, v in r.items()} for r in csv.DictReader(f)]


def strip(sym, year):
    p = os.path.join(ROOT, 'data', 'contracts', f'{sym}.csv')
    if not os.path.exists(p):
        return None
    by = {}
    with open(p, newline='') as f:
        for r in csv.DictReader(f):
            c = r['contract']
            if c.endswith(str(year)) and num(r['close']) is not None:
                by.setdefault(c[len(sym)], {})[r['date']] = num(r['close'])
    if len(by) < 12:
        return None
    dates = {}
    for m, h in by.items():
        for d in h:
            dates[d] = dates.get(d, 0) + 1
    d = max((x for x, n in dates.items() if n >= 9), default=None)      # a month that has expired keeps its last settlement
    if d is None:
        return None
    months = {m: (by[m].get(d) if by[m].get(d) is not None else by[m][max(x for x in by[m] if x <= d)]) for m in MC if any(x <= d for x in by[m])}
    if len(months) < 12:
        return None
    return {'year': year, 'date': d, 'avg': round(sum(months.values()) / 12, 3), 'months': months}


def is_price_hedge(inst):
    s = inst.lower()
    return not any(k in s for k in ('basis', 'roll', 'differential', 'physical', 'swaption', 'counterparty', 'total', 'none', 'n/a', 'call (short)', 'put (short)', 'purchased'))


def in_year(period, year):
    p = str(period)
    return str(year) in p and not re.search(r'\d{4}\s*-\s*\d{4}', p)


def wavg(pairs):
    pairs = [(v, p) for v, p in pairs if v and p is not None]
    tv = sum(v for v, _ in pairs)
    return (round(sum(v * p for v, p in pairs) / tv, 2) if tv else None), tv


def agg_gas(R, year):
    out = {}
    by = {}
    for r in R:
        if in_year(r['period'], year):
            by.setdefault(r['ticker'], []).append(r)
    for t, rs in by.items():
        has_cy = any(not re.match(r'Q\d', r['period']) and is_price_hedge(r['instrument']) and num(r['volume_bcf']) for r in rs)
        use = [r for r in rs if (not re.match(r'Q\d', r['period'])) == has_cy] if has_cy else rs
        sw, co, cei, sp = [], [], [], []
        for r in use:
            if not is_price_hedge(r['instrument']):
                continue
            v = num(r['volume_bcf'])
            if num(r['swap_price']) is not None and 'swap' in r['instrument'].lower():
                sw.append((v, num(r['swap_price'])))
            elif num(r['floor']) is not None:
                co.append((v, num(r['floor'])))
                c = num(r['ceiling'])
                if c is None:   # EQT prints the call leg on its own row for the same period
                    m = [num(x['ceiling']) for x in use if x['period'] == r['period'] and num(x['ceiling']) is not None]
                    c = m[0] if m else None
                cei.append((v, c))
                if num(r['sold_put']) is not None:
                    sp.append((v, num(r['sold_put'])))
                else:
                    m = [num(x['sold_put']) for x in use if x['period'] == r['period'] and num(x['sold_put']) is not None]
                    if m:
                        sp.append((min(v, num([x for x in use if x['period'] == r['period'] and num(x['sold_put']) is not None][0]['volume_bcf']) or v), m[0]))
        sp_, svol = wavg(sw)
        fl, cvol = wavg(co)
        ce, _ = wavg(cei)
        spp, spv = wavg(sp)
        co_name = rs[0]['company']
        out[t] = {'company': co_name, 'swap_bcf': round(svol, 1), 'swap_price': sp_, 'collar_bcf': round(cvol, 1), 'floor': fl, 'ceiling': ce,
                  'sold_put': spp, 'sold_put_bcf': round(spv, 1) if spv else None, 'total_bcf': round(svol + cvol, 1),
                  'fiscal': any('FY' in r['period'] for r in use)}
    return out


def oil_days(period):
    m = re.match(r'(Q\d)', str(period))
    return QDAYS[m.group(1)] if m else 365


def agg_oil(R, year):
    out = {}
    for r in R:
        if not in_year(r['period'], year) or not is_price_hedge(r['instrument']):
            continue
        if 'basis' in str(r.get('index', '')).lower():
            continue
        v = num(r['volume_bbl'])
        if v is None and num(r['volume_bpd']) is not None:
            v = num(r['volume_bpd']) * oil_days(r['period'])
        if not v:
            continue
        d = out.setdefault(r['ticker'], {'company': r['company'], 'sw': [], 'co': [], 'ce': [], 'sp': [], 'puts': []})
        inst = r['instrument'].lower()
        if num(r['swap_price']) is not None and 'swap' in inst:
            d['sw'].append((v, num(r['swap_price'])))
        elif 'put' in inst and num(r['ceiling']) is None:
            d['puts'].append((v, num(r['floor'])))
        elif num(r['floor']) is not None:
            d['co'].append((v, num(r['floor'])))
            d['ce'].append((v, num(r['ceiling'])))
            if num(r['sold_put']) is not None:
                d['sp'].append((v, num(r['sold_put'])))
    res = {}
    for t, d in out.items():
        sp_, sv = wavg(d['sw']); fl, cv = wavg(d['co']); ce, _ = wavg(d['ce']); spp, spv = wavg(d['sp']); pu, pv = wavg(d['puts'])
        res[t] = {'company': d['company'], 'swap_mmbbl': round(sv / 1e6, 2), 'swap_price': sp_, 'collar_mmbbl': round(cv / 1e6, 2), 'floor': fl, 'ceiling': ce,
                  'sold_put': spp, 'put_mmbbl': round(pv / 1e6, 2), 'put_strike': pu, 'total_mmbbl': round((sv + cv + pv) / 1e6, 2),
                  'total_kbd': round((sv + cv + pv) / 365 / 1e3, 1)}
    return res


def group(agg, vol_sw, vol_co, unit):
    sw = [(a[vol_sw], a['swap_price']) for a in agg.values()]
    co = [(a[vol_co], a['floor']) for a in agg.values()]
    ce = [(a[vol_co], a['ceiling']) for a in agg.values()]
    s, sv = wavg(sw); f, cv = wavg(co); c, _ = wavg(ce)
    return {'swap_vol': round(sv, 2), 'swap_price': s, 'collar_vol': round(cv, 2), 'floor': f, 'ceiling': c, 'unit': unit}


def main():
    G, O, C = rows('gas_producers.csv'), rows('oil_producers.csv'), rows('consumers.csv')
    for r in G + O + C:
        r.pop(None, None)
    y = 2027
    ng, cl = strip('NG', y), strip('CL', y)
    ga, oa = agg_gas(G, y), agg_oil(O, y)
    gg, og = group(ga, 'swap_bcf', 'collar_bcf', 'Bcf'), group(oa, 'swap_mmbbl', 'collar_mmbbl', 'MMbbl')
    # value of the group's swaps against the strip (positive = hedges in the money for producers)
    if ng and gg['swap_price']:
        gg['swap_vs_strip'] = round(gg['swap_price'] - ng['avg'], 2)
        gg['mtm_musd'] = round(gg['swap_vol'] * 1e6 * gg['swap_vs_strip'] / 1e6, 0)  # Bcf ~ million MMBtu
    if cl and og['swap_price']:
        og['swap_vs_strip'] = round(og['swap_price'] - cl['avg'], 2)
        og['mtm_musd'] = round(og['swap_vol'] * og['swap_vs_strip'], 0)
    nonhedgers = [r for r in O if r['instrument'].lower().startswith('none') or 'acquired' in r['instrument'].lower()]
    out = {'generated': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), 'year': y,
           'strip': {'NG': ng, 'CL': cl},
           'gas': {'by_company': ga, 'group': gg, 'rows': G},
           'oil': {'by_company': oa, 'group': og, 'rows': O, 'non_hedgers': [{'company': r['company'], 'ticker': r['ticker'], 'note': r.get('note', '')} for r in nonhedgers]},
           'consumers': C,
           'notes': {k: open(os.path.join(MAN, f'{k}_notes.md'), encoding='utf-8').read() if os.path.exists(os.path.join(MAN, f'{k}_notes.md')) else ''
                     for k in ('gas_producers', 'oil_producers', 'consumers')},
           'method': 'Hand-kept from Q3 2026 10-Q/8-K filings (sources per row). Group figures: volume-weighted, calendar 2027 (NFG fiscal Oct-Sep). '
                     'Basis, roll, differential, physical and counterparty swaption rows are excluded from price-hedge totals. Strip = average of the 12 monthly settlements.'}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print('gas', json.dumps(gg), 'strip', ng and ng['avg'])
    for t, a in ga.items():
        print(' ', t, a)
    print('oil', json.dumps(og), 'strip', cl and cl['avg'])
    for t, a in oa.items():
        print(' ', t, a)


if __name__ == '__main__':
    main()
