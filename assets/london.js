// London and European benchmarks beside the US contracts. Data: data/london/summary.json (models/london.py, every weekday evening).
// London.energy(host, 'CL' | 'HO' | 'NG')  ·  London.lme(host)
const London = (() => {
  const load = () => getJSON('data/london/summary.json');
  const day = s => { const [y, m, d] = s.split('-'); return `${+d} ${MON[+m - 1]} ${y}`; };
  const s1 = (v, d, u = '') => v == null ? '–' : sgn(v, d) + u;
  const rank = p => p == null ? '' : p >= 90 ? 'higher than 9 days in 10 over ten years' : p <= 10 ? 'lower than 9 days in 10 over ten years' : `higher than ${p}% of days over ten years`;
  const kp = a => `<div class="kpi-row" style="display:flex;flex-wrap:wrap;gap:18px;margin:6px 0 10px">${a.filter(Boolean).map(([k, v, n]) => `<div><div class="note">${k}</div><b>${v}</b>${n ? ` <span class="note">${n}</span>` : ''}</div>`).join('')}</div>`;
  const sg = v => v == null ? '–' : (v > 0 ? '+' : '') + fmt(v, 1) + '%';
  const cv = id => `<div class="chart short"><canvas id="${id}"></canvas></div>`;
  const line = (id, lab, sets, unit) => chart(id, { type: 'line', data: { labels: lab, datasets: sets.map(s => ({ pointRadius: 0, borderWidth: 1.6, spanGaps: true, tension: 0, ...s })) }, options: { plugins: { legend: { display: sets.length > 1 } }, scales: { y: { title: { display: true, text: unit, font: { size: 10 } } } } } });
  const head = (e, dp) => kp([[`${e.front} contract`, `${fmt(e.last, dp)} ${e.unit}`, day(e.asof)], ['1 week', s1(e.chg_1w, 1, '%')], ['1 month', s1(e.chg_1m, 1, '%')], ['52-week range', `${fmt(e.range52[0], dp)} – ${fmt(e.range52[1], dp)}`],
    ['First month less second', `${s1(e.m1m2, dp)} ${e.unit}`, rank(e.m1m2_pct)]]);
  const months = (e, dp, gd) => `<details><summary class="note">Prices by delivery month</summary><div class="tbl"><table><tr><th class="l">Delivery</th><th>${day(e.curve.dates[0])}</th><th>${day(e.curve.dates[1])}</th><th>${day(e.curve.dates[2])}</th><th>${e.gap.name}<br><span class="note">${e.gap.unit}</span></th></tr>
    ${e.curve.m.map((m, i) => { const g = e.gap.by_month.find(x => x[0] === m); return `<tr><td class="l">${m}</td><td>${fmt(e.curve.now[i], dp)}</td><td>${fmt(e.curve.week[i], dp)}</td><td>${fmt(e.curve.month[i], dp)}</td><td>${g ? sgn(g[1], gd) : '–'}</td></tr>`; }).join('')}</table></div></details>`;
  const SRC = 'ICE Futures Europe settlements through TradingView, updated every weekday evening.';
  const box = (h, inner) => `<div class="card" style="margin-top:12px"><h2>${h}</h2>${inner}</div>`;

  async function energy(host, mk) {
    const L = (await load()).energy;
    if (mk === 'CL') {
      const e = L.BRN;
      host.innerHTML = box('Brent crude <span class="note">London, $/bbl</span>', head(e, 2) + `<h3>WTI less Brent, same delivery month <span class="note">$/bbl, 3 years</span></h3>` + cv('lonA') + months(e, 2, 2) +
        `<p class="note">${SRC} Both prices are for the same delivery month, so the line does not jump when one contract expires before the other.</p>`);
      line('lonA', e.gap.d, [{ label: 'WTI less Brent', data: e.gap.v, borderColor: '#2f6b3a' }], '$/bbl');
    } else if (mk === 'HO') {
      const e = L.ULS, c = e.crack, n = c.v.length, r = c.v.slice(-252);
      host.innerHTML = box('Gasoil <span class="note">European diesel, London, $ a tonne</span>', head(e, 2) + `<div class="grid g2"><div><h3>Refinery margin over Brent <span class="note">$/bbl</span></h3>${cv('lonA')}<p class="note">${fmt(c.v[n - 1], 2)} on ${day(c.d[n - 1])}; 52-week range ${fmt(Math.min(...r), 1)} – ${fmt(Math.max(...r), 1)}.</p></div>
        <div><h3>Gasoil less US diesel <span class="note">¢/gal, same delivery month, 5-day average</span></h3>${cv('lonB')}<p class="note">Above zero, Europe pays more than New York and US barrels are drawn across the Atlantic.</p></div></div>` + months(e, 2, 1) + `<p class="note">${SRC} A tonne is counted as 7.45 barrels. Gasoil settles three hours before New York, so single days are noisy.</p>`);
      line('lonA', c.d, [{ label: 'Gasoil less Brent', data: c.v, borderColor: '#d68910' }], '$/bbl'); line('lonB', e.gap.d, [{ label: 'Gasoil less US diesel', data: e.gap.v, borderColor: '#2c6fbb' }], '¢/gal');
    } else if (mk === 'NG') {
      const t = L.TTF, u = L.NBP, by = (e, m) => (e.gap.by_month.find(x => x[0] === m) || [])[1], um = Object.fromEntries(u.hist.d.map((d, i) => [d, u.hist.usd[i]]));
      host.innerHTML = box('European gas <span class="note">front month, $/MMBtu</span>', kp([['Dutch gas (TTF)', `${fmt(t.hist.usd.at(-1), 2)}`, `${fmt(t.last, 2)} €/MWh, ${t.front}, ${day(t.asof)}`], ['UK gas (NBP)', `${fmt(u.hist.usd.at(-1), 2)}`, `${fmt(u.last, 1)} p/therm, ${u.front}`], ['Dutch gas, 1 month', s1(t.chg_1m, 1, '%')], ['Dutch gas less Henry Hub', `${s1(t.gap.last, 2)} $/MMBtu`, 'same delivery month']]) + cv('lonA') +
        `<details><summary class="note">Premium over Henry Hub by delivery month</summary><div class="tbl"><table><tr><th class="l">Delivery</th><th>Dutch gas<br><span class="note">€/MWh</span></th><th>less Henry Hub<br><span class="note">$/MMBtu</span></th><th>UK gas<br><span class="note">p/therm</span></th><th>less Henry Hub<br><span class="note">$/MMBtu</span></th></tr>
        ${t.curve.m.map((m, i) => { const j = u.curve.m.indexOf(m); return `<tr><td class="l">${m}</td><td>${fmt(t.curve.now[i], 2)}</td><td>${s1(by(t, m), 2)}</td><td>${j < 0 ? '–' : fmt(u.curve.now[j], 1)}</td><td>${s1(by(u, m), 2)}</td></tr>`; }).join('')}</table></div></details>
        <p class="note">ICE Futures Europe and ICE Endex settlements through TradingView, updated every weekday evening. The premium pays for liquefying, shipping and regasifying US gas; when it shrinks below that cost, export cargoes get cancelled.</p>`);
      line('lonA', t.hist.d, [{ label: 'Dutch gas (TTF)', data: t.hist.usd, borderColor: '#2c6fbb' }, { label: 'UK gas (NBP)', data: t.hist.d.map(d => um[d] ?? null), borderColor: '#d68910', borderWidth: 1.1 }, { label: 'Henry Hub', data: t.hh, borderColor: '#c0392b' }], '$/MMBtu');
    }
  }

  async function lme(host) {
    const L = (await load()).lme, K = ['cu', 'al', 'zn', 'pb', 'ni', 'sn'], col = { cu: '#b5651d', al: '#2c6fbb', zn: '#7f8c8d', pb: '#2f6b3a', ni: '#7d3c98', sn: '#c0392b' };
    host.innerHTML = box('London Metal Exchange: cash against three months <span class="note">all six metals</span>', `<div class="tbl"><table><tr><th class="l">Metal</th><th>Cash, $/t</th><th>3-month, $/t</th><th>Cash premium</th><th>% of price</th><th>12-month high</th><th>Record since 2008</th><th>Stocks, t</th><th>1 month</th></tr>
      ${K.map(k => { const m = L[k]; return `<tr><td class="l"><b>${m.name}</b></td><td>${fmt(m.cash, 0)}</td><td>${fmt(m.m3, 0)}</td><td>${sgn(m.gap, 0)}</td><td>${sgn(m.gap_pct, 1, '%')}</td><td>${sg(m.year_hi)} <span class="note">${day(m.year_hi_d)}</span></td><td>${sg(m.all_hi)} <span class="note">${day(m.all_hi_d)}</span></td><td>${fmt(m.stock, 0)}</td><td>${sgn(m.stock_1m, 0)}</td></tr>`; }).join('')}</table></div>
      <h3>Cash premium over three months <span class="note">% of the three-month price, 3 years</span></h3>${cv('lonLme')}
      <p class="note">A cash premium means metal is short right now. It has reached several percent in a squeeze and can vanish in days when metal is delivered or the exchange steps in. Official prices on ${day(L.cu.asof)} via westmetall.com.</p>`);
    line('lonLme', L.al.hist.d, K.map(k => { const m = Object.fromEntries(L[k].hist.d.map((d, i) => [d, L[k].hist.v[i]])); return { label: L[k].name, data: L.al.hist.d.map(d => m[d] ?? null), borderColor: col[k], borderWidth: 1.3 }; }), '%');
  }
  return { energy, lme };
})();
