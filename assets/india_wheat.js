// Grains > Wheat > India: desk crop, sowing by state, water, temperature, balance. Data: data/india/wheat.json (models/india_wheat.py).
const IndiaWheat = (() => {
  const n = (v, d = 1) => v == null || isNaN(v) ? '–' : (+v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sg = (v, d = 0, u = '%') => v == null ? '–' : `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : ''}">${+(+v).toFixed(d) > 0 ? '+' : +(+v).toFixed(d) < 0 ? '−' : ''}${n(Math.abs(v), d)}${u}</span>`;
  const M = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' '), dt = s => `${+s.slice(8)} ${M[+s.slice(5, 7) - 1]}`;
  const fresh = (s, days = 45) => (Date.now() - new Date(s)) / 864e5 <= days;      // hand-kept readings leave the page when they age
  const kpi = (l, v, s) => `<div class="card kpi"><div class="lbl">${l}</div><div class="val">${v}</div><div class="sub">${s}</div></div>`;
  const tbl = (h, r) => `<div class="tbl"><table><tr>${h.map((x, i) => `<th class="${i ? '' : 'l'}">${x}</th>`).join('')}</tr>${r.join('')}</table></div>`;
  const line = (label, data, color, o = {}) => ({ label, data, borderColor: color, backgroundColor: color, pointRadius: 0, borderWidth: 1.8, ...o });
  async function mount(el) {
    el.innerHTML = '<div class="card"><p class="note">Loading India wheat…</p></div>';
    const D = await getJSON('data/india/wheat.json').catch(() => null);
    if (!D) { el.innerHTML = '<div class="card"><p class="note">India wheat data not built yet.</p></div>'; return; }
    const P = D.proj, N = D.notes, A = N.area, Q = N.water, K = N.stocks, X = N.price, T = D.temp;
    el.innerHTML = `
      <div class="card"><h2>India wheat, ${P.harvest} harvest <span class="note">sown November–December, cut March–April</span></h2>
        ${D.brief.map(b => `<p><b>${b[0]}.</b> ${b[1]}</p>`).join('')}</div>
      <div class="grid g4" style="margin-top:12px">
        ${kpi(`Desk crop ${P.harvest}`, `${n(P.crop, 0)} Mt`, `range ${n(P.lo, 0)}–${n(P.hi, 0)} · ${sg(P.chg)} vs last season's ${n(P.last)}`)}
        ${kpi('Area', `${n(P.area)} m ha`, `last season ${n(P.area_ly)} · sown so far ${n(A.sown)} (${sg(D.gap, 1)} on the year, ${dt(A.asof)})`)}
        ${fresh(K.asof) ? kpi('Government stocks', `${n(K.fci, 0)} Mt`, `norm ${n(K.norm)} on ${K.norm_date} · ${n(K.omss_sold)} of ${n(K.omss_plan)} Mt sold to mills since October · ${dt(K.asof)}`) : ''}
        ${fresh(X.asof) ? kpi('Market price', `₹${n(X.mandi, 0)}`, `a quintal, all-India average · support price ₹${n(X.msp, 0)} · Delhi ₹${n(X.delhi, 0)} · ${dt(X.asof)}`) : ''}
      </div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>Where the area went <span class="note">m ha sown by ${dt(A.states_asof)}</span></h2>
          ${tbl(['State', 'This year', 'Last year', 'Change', '%'], A.states.map(s => `<tr><td class="l">${s[0]}</td><td>${n(s[1], 2)}</td><td>${n(s[2], 2)}</td><td>${sg(s[1] - s[2], 2, '')}</td><td>${sg(100 * (s[1] / s[2] - 1))}</td></tr>`))}
          <p class="note">${A.switch} Area used in the estimate: ${n(A.view_pct, 0).replace('-', '−')}% on last season, the ${A.view_note}.</p></div>
        <div class="card"><h2>Water: monsoon and reservoirs</h2>
          ${tbl(['State', 'Monsoon vs normal', 'Wheat districts vs last year'], D.rain.map(r => `<tr><td class="l">${r.state}</td><td>${sg(r.vs_norm)}</td><td>${sg(r.vs_ly)}</td></tr>`))}
          ${fresh(Q.asof) ? `<h3 style="margin-top:10px">Reservoirs, % full <span class="note">${dt(Q.asof)}</span></h3>${tbl(['Region', 'Now', 'Year ago'], [...Q.regions.map(r => `<tr><td class="l">${r[0]}</td><td>${n(r[1])}</td><td>${n(r[2])}</td></tr>`), `<tr><td class="l"><b>All India</b></td><td><b>${n(Q.all_pct)}</b></td><td>${sg(Q.vs_ly)} · ${sg(Q.vs_normal, 1)} vs normal</td></tr>`])}` : ''}</div>
      </div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>Temperature over the wheat belt <span class="note">°C, 7-day average, through ${dt(D.weather_through)}</span></h2><div class="chart"><canvas id="iwTemp"></canvas></div>
          <p class="note">Last 30 days against normal: days ${sg(D.anom[0], 1, '°C')}, nights ${sg(D.anom[1], 1, '°C')}. ${fresh(N.outlook.asof, 75) ? N.outlook.text : ''}</p></div>
        <div class="card"><h2>Monsoon over the wheat districts and yield</h2><div class="chart"><canvas id="iwHist"></canvas></div>
          <p class="note">Bars: June–September rain before each harvest, change on the year before (%). Line: change in national yield on the year before.</p></div>
      </div>
      <div class="card" style="margin-top:12px"><h2>Balance sheet <span class="note">million tonnes, April–March year</span></h2>
        ${tbl(['Year', 'Area, m ha', 'Crop', 'Imports', 'Use', 'Exports', 'Ending stocks'], D.bal.map(b => `<tr${/desk/.test(b.year) ? ' style="font-weight:600"' : ''}><td class="l">${b.year}</td><td>${n(b.area)}</td><td>${n(b.crop)}</td><td>${n(b.imp)}</td><td>${n(b.use)}</td><td>${n(b.exp)}</td><td>${n(b.end)}</td></tr>`))}
        <p class="note">USDA through ${D.bal.filter(b => !b.fc).pop().year}. The next year uses the desk crop, with use and trade held at USDA's latest. ${fresh(N.policy.asof, 75) ? N.policy.text : ''}</p></div>
      <div class="card" style="margin-top:12px"><h2>What to watch</h2><ul class="read">${N.watch.map(w => `<li><b>${w[0]}:</b> ${w[1]}</li>`).join('')}</ul>
        <p class="note">Updated ${D.built}. Variables used: ${D.variables.join('; ')}. Sources: India's Ministry of Agriculture (sowing), Central Water Commission (reservoirs), India Meteorological Department, Food Corporation of India, Agmarknet, USDA PSD, NASA POWER (district weather). Research use only.</p></div>`;
    chart('iwTemp', { type: 'line', data: { labels: T.lab.map(m => `${+m.slice(2)} ${M[+m.slice(0, 2) - 1]}`), datasets: [line('day high', T.x, '#c0392b', { borderWidth: 2.4 }), line('normal high', T.nx, '#e3b0a8', { borderWidth: 1.4 }), line('night low', T.n, '#2c6fbb', { borderWidth: 2.4 }), line('normal low', T.nn, '#b3c9e3', { borderWidth: 1.4 })] },
      options: { scales: { x: { ticks: { maxTicksLimit: 7 } }, y: { title: { display: true, text: '°C' } } } } });
    chart('iwHist', { data: { labels: D.hist.map(h => h.y), datasets: [{ type: 'line', label: 'yield change, %', data: D.hist.map(h => h.ychg), borderColor: '#24402a', backgroundColor: '#24402a', borderWidth: 1.8, pointRadius: 2, yAxisID: 'y1' },
      { type: 'bar', label: 'monsoon rain, change %', data: D.hist.map(h => h.mon), backgroundColor: D.hist.map(h => h.mon < 0 ? '#d9a441' : '#8fb4dc'), yAxisID: 'y' }] },
      options: { scales: { y: { min: -80, max: 80, title: { display: true, text: 'rain, %' } }, y1: { position: 'right', min: -16, max: 16, grid: { display: false }, title: { display: true, text: 'yield, %' } } } } });
  }
  return { mount };
})();
