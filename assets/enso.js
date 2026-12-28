/* El Niño / La Niña tracker: tab + per-country crop cards. Self-contained (shared by the softs desk and the commodity desk).
   Data: data/enso/enso.json (built weekly by models/enso_model.py). */
const Enso = (() => {
  const URL = 'data/enso/enso.json?v=' + Math.floor(Date.now() / 36e5);
  let D = null, P = null;
  const load = () => P || (P = fetch(URL).then(r => r.ok ? r.json() : null).then(j => (D = j)).catch(() => null));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const f1 = v => v == null || isNaN(v) ? '–' : (+v).toFixed(1);
  const sg = v => v == null || isNaN(v) ? '–' : (v > 0 ? '+' : '') + (+v).toFixed(1);
  const pc = v => v == null || isNaN(v) ? '–' : (v > 0 ? '+' : '') + Math.round(v) + '%';
  const css = `<style>.en-chip{display:inline-block;padding:1px 7px;border-radius:9px;font-size:12px;font-weight:600}.en-n{background:#fde4dc;color:#a3321a}.en-l{background:#dbe8fb;color:#1f4f9a}.en-0{background:#eee;color:#555}
    .en-tbl{border-collapse:collapse;width:100%}.en-tbl td,.en-tbl th{padding:4px 7px;font-size:13px;vertical-align:top;text-align:left!important;white-space:normal!important;border-bottom:1px solid #eee}.en-wrap{overflow-x:auto}.en-pos{color:#1b7a3a;font-weight:600}.en-neg{color:#b23a1d;font-weight:600}.en-flt button{margin:0 4px 4px 0}
    .en-bar{display:inline-block;height:9px;border-radius:2px;vertical-align:middle}.en-big{font-size:26px;font-weight:700;line-height:1.1}</style>`;
  const sgn = n => n >= 2 ? '<span class="en-neg">▲▲ wetter/better</span>' : '';
  const effect = (n, txt) => `<span class="${n > 0 ? 'en-pos' : n < 0 ? 'en-neg' : ''}">${n >= 2 ? '++' : n === 1 ? '+' : n === -1 ? '−' : n <= -2 ? '−−' : '0'}</span> ${esc(txt)}`;
  const cls = v => v == null ? '' : v > 1.5 ? 'en-pos' : v < -1.5 ? 'en-neg' : '';

  function oniChart(oni) {
    const W = 900, H = 170, pts = oni.filter(r => +r[1] >= 1950), n = pts.length, x = i => 30 + i * (W - 40) / n, y = v => 85 - v * 26;
    const bars = pts.map((r, i) => { const v = +r[2]; if (Math.abs(v) < 0.5) return ''; return `<rect x="${x(i).toFixed(1)}" y="${Math.min(y(v), y(0)).toFixed(1)}" width="${((W - 40) / n + 0.3).toFixed(2)}" height="${Math.abs(y(v) - y(0)).toFixed(1)}" fill="${v > 0 ? '#d4532f' : '#2f6fc4'}" opacity="${Math.min(1, 0.35 + Math.abs(v) / 3)}"/>`; }).join('');
    const yrs = []; for (let i = 0; i < n; i++) if (pts[i][0] === 'DJF' && (+pts[i][1]) % 10 === 0) yrs.push(`<text x="${x(i)}" y="${H - 4}" font-size="10" fill="#666">${pts[i][1]}</text>`);
    const grid = [-2, -1, 0, 1, 2].map(v => `<line x1="30" x2="${W - 8}" y1="${y(v)}" y2="${y(v)}" stroke="${v ? '#e4e4e4' : '#999'}"/><text x="2" y="${y(v) + 3}" font-size="10" fill="#777">${v > 0 ? '+' : ''}${v}</text>`).join('');
    const pk = [['1982', 2.1], ['1997', 2.4], ['2015', 2.6], ['2026', +pts[n - 1][2]]].map(([yr, v]) => { const i = pts.findIndex(r => r[1] == yr && (r[0] === 'NDJ' || r[0] === 'OND' || r[0] === 'SON')); return i < 0 ? '' : `<text x="${x(i) - 10}" y="${y(v) - 4}" font-size="10" fill="#a3321a">${yr}</text>`; }).join('');
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px" role="img" aria-label="Oceanic Niño Index since 1950">${grid}${bars}${pk}${yrs.join('')}</svg>`;
  }
  // one stacked bar per three-month season, El Niño left to La Niña right; strength bands when NOAA's strength table is present
  function probChart(F) {
    const P = F.cpc_probs || []; if (!P.length) return '';
    const S = Object.fromEntries((F.strength || []).map(r => [r[0], r[1]]));
    const B = Object.keys(S).length ? [['Very strong El Niño (2°C or more)', '#a3321a'], ['Strong', '#d4532f'], ['Weak to moderate El Niño', '#f0a98f'], ['Neutral', '#d9d9d4'], ['La Niña', '#5b8fd6']]
      : [['El Niño', '#d4532f'], ['Neutral', '#d9d9d4'], ['La Niña', '#5b8fd6']];
    const val = r => { const v = S[r[0]]; return !Object.keys(S).length ? [r[1], r[2], r[3]] : v ? [v[8], v[7], v[5] + v[6], v[4], v[0] + v[1] + v[2] + v[3]] : [0, 0, r[1], r[2], r[3]]; };
    const W = 460, h = 20, x0 = 86, w = W - x0 - 4;
    const bars = P.map((r, i) => { const v = val(r), t = v.reduce((a, b) => a + b, 0) || 1; let x = x0;
      return `<text x="0" y="${i * (h + 5) + 14}" font-size="11" fill="#444">${esc(r[0])}</text>` + v.map((a, k) => { const ww = a / t * w, s = `<rect x="${x.toFixed(1)}" y="${i * (h + 5)}" width="${Math.max(0, ww - 1).toFixed(1)}" height="${h}" fill="${B[k][1]}"><title>${esc(r[0])}: ${B[k][0]} ${a}%</title></rect>${ww > 26 ? `<text x="${(x + ww / 2).toFixed(1)}" y="${i * (h + 5) + 14}" font-size="11" text-anchor="middle" fill="${k < B.length - 2 && B[k][1] !== '#f0a98f' ? '#fff' : '#222'}">${a}%</text>` : ''}`; x += ww; return s; }).join(''); }).join('');
    return `<svg viewBox="0 0 ${W} ${P.length * (h + 5)}" style="width:100%;max-width:${W + 60}px" role="img" aria-label="NOAA ENSO probabilities by season">${bars}</svg><div>${B.map(b => `<span style="font-size:12px;margin-right:10px;white-space:nowrap"><i style="display:inline-block;width:10px;height:10px;background:${b[1]};margin-right:4px"></i>${b[0]}</span>`).join('')}</div>`;
  }
  function weeklyChart(w) {
    if (!w || !w.length) return '';
    const W = 420, H = 150, xs = i => 34 + i * (W - 44) / (w.length - 1), vals = w.flatMap(r => [+r.nino34, +r.nino12]), mx = Math.ceil(Math.max(3.5, ...vals)), y = v => 12 + (mx - v) * (H - 40) / mx;
    const line = w.map((r, i) => `${i ? 'L' : 'M'}${xs(i).toFixed(1)},${y(+r.nino34).toFixed(1)}`).join('');
    const l12 = w.map((r, i) => `${i ? 'L' : 'M'}${xs(i).toFixed(1)},${y(+r.nino12).toFixed(1)}`).join('');
    const g = Array.from({ length: mx + 1 }, (_, v) => v).map(v => `<line x1="34" x2="${W - 8}" y1="${y(v)}" y2="${y(v)}" stroke="#eee"/><text x="6" y="${y(v) + 3}" font-size="10" fill="#777">+${v}</text>`).join('');
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px" role="img" aria-label="Weekly Niño-3.4">${g}<path d="${line}" fill="none" stroke="#d4532f" stroke-width="2"/><path d="${l12}" fill="none" stroke="#e7a08a" stroke-width="1.2" stroke-dasharray="3 3"/>
      <text x="${W - 120}" y="14" font-size="10" fill="#d4532f">Niño-3.4</text><text x="${W - 120}" y="26" font-size="10" fill="#c98">Niño-1+2 (Peru coast)</text>
      <text x="34" y="${H - 6}" font-size="10" fill="#666">${w[0].week}</text><text x="${W - 70}" y="${H - 6}" font-size="10" fill="#666">${w[w.length - 1].week}</text></svg>`;
  }
  function pathChart(name) {
    const p = D.paths[name]; if (!p) return '';
    const W = 520, H = 190, M = 37, ks = Object.keys(p), all = ks.flatMap(k => p[k].filter(v => v != null)), lo = Math.max(40, Math.min(60, ...all)), hi = Math.min(220, Math.max(140, ...all));
    const x = i => 36 + i * (W - 46) / (M - 1), y = v => 10 + (hi - v) * (H - 34) / (hi - lo);
    const cols = ['#999', '#b9b9b9', '#c6a15b', '#7a9a5a', '#d4532f', '#8a5cb0', '#2f6fc4', '#c43f8a', '#444'];
    const med = Array.from({ length: M }, (_, i) => { const v = ks.map(k => p[k][i]).filter(v => v != null).sort((a, b) => a - b); return v.length ? v[Math.floor(v.length / 2)] : null; });
    const pl = (arr0, c, w, d) => { const arr = arr0.map(v => v == null ? null : Math.max(lo, Math.min(hi, v))); return `<path d="${arr.map((v, i) => v == null ? '' : `${i && arr[i - 1] != null ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join('')}" fill="none" stroke="${c}" stroke-width="${w}" ${d ? 'stroke-dasharray="4 3"' : ''}/>`; };
    const g = [lo, 100, hi].map(v => `<line x1="36" x2="${W - 8}" y1="${y(v)}" y2="${y(v)}" stroke="${v === 100 ? '#aaa' : '#eee'}"/><text x="2" y="${y(v) + 3}" font-size="10" fill="#777">${Math.round(v)}</text>`).join('');
    const tick = [0, 6, 12, 18, 24, 30, 36].map(i => `<text x="${x(i) - 8}" y="${H - 6}" font-size="10" fill="#666">${['Dec−1', 'Jun', 'Dec', 'Jun+1', 'Dec+1', 'Jun+2', 'Dec+2'][i / 6]}</text>`).join('');
    const leg = ks.map((k, i) => `<span style="color:${cols[i % cols.length]};font-size:12px;margin-right:8px">● ${k}</span>`).join('') + '<span style="font-size:12px"><b>— median</b></span>';
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px">${g}${ks.map((k, i) => pl(p[k], cols[i % cols.length], 1.2)).join('')}${pl(med, '#111', 2.6)}<line x1="${x(6)}" x2="${x(6)}" y1="10" y2="${H - 24}" stroke="#d4532f" stroke-dasharray="2 3"/>${tick}</svg><div>${leg}</div>
      <p class="note">Price indexed to 100 in June of each strong El Niño year (World Bank monthly, nominal US$); axis capped at 40–220.</p>`;
  }

  function mount(el, opts = {}) {
    el.innerHTML = '<div class="card"><p class="note">Loading El Niño / La Niña tracker…</p></div>';
    load().then(() => {
      if (!D) { el.innerHTML = '<div class="card"><p class="note">ENSO data not available yet.</p></div>'; return; }
      const C = D.current, N = D.notes || {}, F = N.forecast || {}, ev = C.event;
      let crop = opts.crop || 'All', group = opts.group || 'Softs';
      const crops = ['All', ...new Set((N.impacts || []).map(r => r.crop))], groups = [...new Set(D.prices.map(r => r.group))];
      const yIdx = {}; D.yields.forEach(r => yIdx[r.crop + '|' + r.country] = r);
      const head = `<div class="card" id="enso-top"><h2>El Niño / La Niña tracker</h2>
        <div class="grid g4">
          <div><div class="note">Phase now</div><div class="en-big">${esc(ev.phase)}</div><div>${esc(ev.strength)} · ${esc(ev.label)}</div></div>
          <div><div class="note">ONI (${C.oni.season} ${C.oni.year})</div><div class="en-big">${sg(C.oni.anom)}°C</div><div>${C.oni.rank === 1 ? 'highest three-month value since 1950' : 'rank ' + C.oni.rank + ' since 1950'}</div></div>
          <div><div class="note">Relative ONI, NOAA's main index (${C.roni ? C.roni.season + ' ' + C.roni.year : ''})</div><div class="en-big">${C.roni ? sg(C.roni.anom) + '°C' : '–'}</div><div>record 2.4 (1982-83); strips out tropical-wide warming</div></div>
          <div><div class="note">Weekly Niño-3.4 (latest ${C.weekly ? C.weekly[C.weekly.length - 1].week : ''})</div><div class="en-big">${C.weekly ? sg(C.weekly[C.weekly.length - 1].nino34) + '°C' : '–'}</div><div>peak ${C.weekly_record ? sg(C.weekly_record.max) + ' (' + C.weekly_record.week + ')' : ''}; Niño-1+2 ${C.weekly ? sg(C.weekly[C.weekly.length - 1].nino12) : ''}</div></div>
        </div>
        <p><b>NOAA:</b> ${esc((C.cpc_status || '').split(/\s*Synopsis/)[0])}${C.cpc_synopsis ? '. ' + esc(C.cpc_synopsis) : ''}</p>
        <div class="grid g2"><div><h3>Oceanic Niño Index, 1950–now</h3>${oniChart(D.oni)}<p class="note">Red: El Niño seasons (≥ +0.5°C), blue: La Niña (≤ −0.5°C).</p></div><div><h3>Weekly sea-surface anomalies</h3>${weeklyChart(C.weekly)}</div></div></div>`;
      const fc = `<div class="card"><h2>NOAA outlook by season</h2><div class="grid g2"><div>
          ${probChart(F)}
          <p class="note">NOAA CPC official probabilities, issued ${esc(F.cpc_issued || '')}; next update ${esc(F.next_cpc || '')}.</p>
          <p>WMO multi-model Niño-3.4: ${(F.wmo_nino34 || []).map(r => `${r[0]} ${sg(r[1])}°C`).join(' · ')}. ${esc(F.iri || '')}</p></div>
        <div><p><b>Read:</b> ${esc(F.read || '')}</p>
          <table class="en-tbl"><tr><th>Event</th><th>ONI peak</th><th>Relative ONI peak</th></tr>${(N.peaks || []).map(r => `<tr><td>${r[0]}</td><td>${f1(r[1])}</td><td>${f1(r[2])}</td></tr>`).join('')}</table>
          <p class="note">"Strongest in 1,000 years" rests on tree-ring reconstructions and only holds on the traditional index if the peak forecasts verify; no agency uses it. WMO: strongest since modern records began in 1950.</p></div></div></div>`;
      const ago = d => (Date.now() - new Date(d)) / 864e5, AG = (N.agencies || []).filter(g => ago(g.date) <= 45).sort((x, y) => x.date < y.date ? 1 : -1);
      const agc = AG.length ? `<div class="card"><h2>What the weather agencies say</h2><div style="overflow-x:auto"><table class="en-tbl"><tr><th>Agency</th><th>Latest</th><th>Now</th><th>Forecast</th><th>How it ends</th></tr>${AG.map(g => `<tr><td style="min-width:120px"><b>${esc(g.name)}</b><br><span class="note">${esc(g.freq)}</span></td><td style="white-space:nowrap">${+g.date.slice(8)} ${'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[+g.date.slice(5, 7) - 1]}</td><td style="min-width:170px">${esc(g.now)}</td><td style="min-width:190px">${esc(g.forecast)}</td><td style="min-width:170px">${esc(g.end)}</td></tr>`).join('')}</table></div><p class="note">NOAA, Australia and Southeast Asia quote a relative index (the central Pacific minus the whole tropics), which reads about 1°C below the traditional index WMO uses.</p></div>` : '';
      const obs = agc + ((N.observed_2026 || []).length ? `<div class="card"><h2>What this El Niño has done so far</h2><table class="en-tbl">${N.observed_2026.map(r => `<tr><td><b>${esc(r[0])}</b></td><td>${esc(r[1])}</td></tr>`).join('')}</table></div>` : '');
      const primer = `<div class="card"><h2>Primer</h2>${(N.primer || []).map(r => `<h3>${esc(r[0])}</h3><p>${esc(r[1])}</p>`).join('')}</div>`;
      const TM = N.timing || null;
      const tmv = l => l ? `<b class="${l === 'reliable' ? 'en-pos' : l === 'weak link' ? 'en-neg' : ''}">${esc(l)}</b>` : '<span class="note">–</span>';
      const pcf = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v) + '%';
      const tmf = r => !r.fc ? '<span class="note">–</span>' : r.fc.map(f => `<b>${pcf(f.change)}</b> <span class="note">${f.label}-${String(f.label + 1).slice(2)} ${esc(f.compare)}${r.fc.length > 1 ? ', ' + esc(f.country) : ''}; 80% range ${pcf(f.lo)} to ${pcf(f.hi)}</span>`).join('<br>');
      const CM = TM && TM.commodities, LY = TM && TM.layers;
      const f0 = v => v == null ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(Math.round(v)) + '%';
      const cmCard = CM ? `<div class="card" id="enso-commodities"><h2>Commodity by commodity: findings and current forecast</h2><p class="note">What the record since 1950 shows at each step (rain, yield, price), then the forecast for this event. As of ${esc(CM.as_of)}.</p><div class="grid g2">${CM.items.map(x => `<div style="border-top:3px solid ${x.bias === 'bull' ? '#c4361c' : x.bias === 'bear' ? '#2f6fc4' : '#999'};padding-top:6px"><h3 style="margin:0 0 4px">${esc(x.c)}</h3><ul style="margin:2px 0 6px;padding-left:18px">${x.find.map(f => `<li>${esc(f)}</li>`).join('')}</ul><p><b>Current forecast:</b> ${esc(x.fc)}</p></div>`).join('')}</div></div>` : '';
      const lyCard = LY ? `<div class="card" id="enso-layers"><h2>Rain, then yield, then price</h2><p class="note">Season rain from NOAA's gauge-based land precipitation (1948 to Nov 2026) over each growing area. Rain explained: share of season-rain swings that follow ocean temperatures; strong-event hit: share of strong El Niño seasons with rain on the expected side (count in brackets); yield explained: share of year-on-year yield changes that follow season rain / ENSO; price follows: in big-yield ENSO years, share with the world price moving the other way. Big years: rain ≥20% off normal on the expected side.</p><div class="en-wrap"><table class="en-tbl"><tr><th>Region</th><th>Rain explained by ENSO</th><th>Strong El Niño hit</th><th>Yield explained by rain / ENSO</th><th>Price follows</th><th>Big years (rain, yield, price)</th></tr>${LY.map(r => `<tr><td><b>${esc(r.name)}</b><br><span class="note">El Niño ${r.r < 0 ? 'drier' : 'wetter'}</span></td><td>${r.rain_skill_drv != null ? Math.max(r.rain_skill, r.rain_skill_drv) : r.rain_skill}%</td><td>${r.strong_dir == null ? '–' : r.strong_dir + '% (' + (r.n_strong || '') + ')'}</td><td>${r.yield_from_rain == null ? '–' : r.yield_from_rain + '% / ' + r.yield_from_enso + '%'}</td><td>${r.price_follow == null ? '–' : r.price_follow + '%'}</td><td class="note">${r.big.filter(e => e.flags.includes('rain')).slice(-8).reverse().map(e => `${esc(e.event)} ${e.phase === 'El Niño' ? 'EN' : 'LN'}: ${f0(e.rain)}${e.yld != null ? ', ' + f0(e.yld) : ''}${e.price != null ? ', ' + f0(e.price) : ''}`).join('; ')}</td></tr>`).join('')}</table></div></div>` : '';
      const timing = TM ? `<div class="card" id="enso-timing"><h2>Timing and starting conditions</h2>
        <p>El Niño changes the odds of rain only in certain months, in certain places, and against whatever soil, dam and reservoir levels a region starts from. As of ${esc(TM.issued)}.</p>
        <div class="grid g2">${TM.rules.map(r => `<div><h3>${esc(r[0])}</h3><p>${esc(r[1])}</p></div>`).join('')}</div>
        <h3>Where each region starts, the net read and the model forecast</h3>
        <div class="en-wrap"><table class="en-tbl"><tr><th>Crop · region</th><th>When ENSO acts · when it shows</th><th>Starting conditions</th><th>Net read</th><th>Model forecast (output change)</th><th>Track record</th></tr>${Object.entries(TM.rows).filter(([k, r]) => r.now || r.fc).map(([k, r]) => { const [c, g] = k.split('|'); return `<tr><td><b>${esc(c)}</b> · ${esc(g)}<br><span class="note">${esc(r.where)}</span></td><td>${esc(r.signal)}<br><span class="note">${esc(r.lag)}</span></td><td>${r.now ? esc(r.now) + ` <span class="note">(${esc(r.asof)})</span>` : '–'}</td><td>${esc(r.net || '–')}</td><td>${tmf(r)}</td><td>${tmv(r.link)}</td></tr>`; }).join('')}</table></div>
        <p class="note">ENSO shifts the odds; weather inside each window, area and technology drive most of the swing. Use it as a tilt in crop models, not as a forecast on its own.</p></div>` : '';
      const BS = D.brazil_states, sv = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v) + '%';
      const bsCard = BS ? `<div class="card" id="enso-brazil-soy"><h2>Brazil soybeans in El Niño years: Rio Grande do Sul gains, the rest does not</h2><div class="grid g2"><div class="chart"><canvas id="cEnBr"></canvas></div>
        <div class="en-wrap"><table class="en-tbl"><tr><th>State (share of crop)</th><th>El Niño years below trend</th><th>Worst</th><th>Last three strong events</th></tr>${BS.map(r => `<tr><td><b>${esc(r.state)}</b>${r.share ? ` (${r.share}%)` : ''}</td><td>${r.nino.below} of ${r.nino.n}</td><td>${sv(r.nino.worst)}</td><td>${r.strong.slice(-3).map(x => `<span style="white-space:nowrap">${x[0]} ${sv(x[1])}</span>`).join('<br>')}</td></tr>`).join('')}</table></div></div>
        <p class="note keep">Median yield against each state's own trend, crops since 1986. El Niño here means moderate or stronger; below trend means by more than 2%. Few events, wide ranges: read it as a tilt between states. The national crop shows little on average, but it fell below trend in both of the last two strong events, led by Mato Grosso.</p></div>` : '';
      const VN = D.vietnam;
      const vnRow = (k, l) => { const e = VN.split[k]; return `<tr><td><b>${l}</b></td><td>${e.grow.dry} of ${e.grow.n}, median ${sv(e.grow.median)}</td><td>${e.flower.dry} of ${e.flower.n}, median ${sv(e.flower.median)}</td></tr>`; };
      const vnCard = VN ? `<div class="card" id="enso-vietnam"><h2>Vietnam robusta: it depends when El Niño starts</h2><div class="grid g2"><div class="chart"><canvas id="cEnVn"></canvas></div>
        <div class="en-wrap"><table class="en-tbl"><tr><th>El Niño began</th><th>Growing season, May–Oct: dry years</th><th>Next flowering, Feb–Apr: dry years</th></tr>${vnRow('early', 'By June')}${vnRow('late', 'July or later')}</table>
        <p>An early start can thin the monsoon that fills the current crop. A late start leaves it alone. Either way the following flowering window is usually dry, which is when irrigation water matters most.</p></div></div>
        <p class="note keep">Central Highlands rain against its own long-run median, events since 1982. Dry rain has not reliably meant a smaller crop; farms irrigate at flowering.</p></div>` : '';
      const prec = `<div class="card"><h2>Historical precedents</h2><table class="en-tbl"><tr><th>Event</th><th>Strength</th><th>What happened</th></tr>${(N.precedents || []).map(r => `<tr><td><b>${r[0]}</b></td><td>${esc(r[1])}</td><td>${esc(r[2])}</td></tr>`).join('')}</table>
        <p class="note">Events since 1950 by NOAA's rule: ${D.events.filter(e => e.phase === 'El Niño').length} El Niño, ${D.events.filter(e => e.phase === 'La Niña').length} La Niña; very strong El Niños: ${D.events.filter(e => e.phase === 'El Niño' && e.strength === 'very strong').map(e => e.label).join(', ')}. Strong El Niños were followed by La Niña within a year in ${D.events.filter((e, i) => e.phase === 'El Niño' && /strong/.test(e.strength) && e.followed_by === 'La Niña').length} of ${D.events.filter(e => e.phase === 'El Niño' && /strong/.test(e.strength) && e.followed_by).length} cases.</p></div>`;
      el.innerHTML = css + head + cmCard + fc + obs + primer + timing + lyCard + vnCard + bsCard +
        `<div class="card" id="enso-impacts"><h2>Impact by crop and country</h2><div class="en-flt" id="enCrop"></div><div class="en-wrap" id="enImp"></div>
          <p class="note">Effect columns: ++/−− strong and reliable, +/− usually, 0 no robust link. "USDA record" = average yield (or output) against its own trend in the market year of past El Niño events, the year after, strong El Niños only, and La Niña events. Confidence H/M/L from consistency of sign, mechanism and precedents.</p></div>` +
        `<div class="card" id="enso-prices"><h2>How prices behaved</h2><div class="en-flt" id="enGrp"></div><div class="en-wrap" id="enPx"></div><div class="grid g2"><div id="enPath"></div><div id="enPathNote"></div></div>
          <p class="note">Median change from June of the event year to the next June ("event year") and over the following year, across past events, against the median of all years since 1960; "up" = share of events in which the price rose. Strong El Niños: ${D.events.filter(e => e.phase === 'El Niño' && /strong/.test(e.strength) && e.complete).map(e => e.year).join(', ')}. Macro cycles (1997 Asian crisis, 2009 recovery, 2015 China slowdown) dominate metals and energy in single years.</p></div>` + prec +
        `<div class="card"><p class="note">Data: NOAA CPC (ONI, relative ONI, weekly Niño indices, ENSO discussion), WMO, IRI, USDA PSD, World Bank Pink Sheet, ABARES, ISMA, ICCO, GAPKI, EIA; precedents from USDA FAS, RBI, FAO and commodity bodies. Method: ${(D.method || []).map(esc).join('; ')}. Updated ${esc(D.updated)}.</p></div>`;
      if (VN && typeof chart === 'function') chart('cEnVn', { type: 'bar', data: { labels: VN.events.map(r => r.label), datasets: [['grow', 'Growing season, May–Oct', '#2f6fc4'], ['flower', 'Next flowering, Feb–Apr', '#c4361c']].map(([k, l, c]) => ({ label: l, data: VN.events.map(r => r[k]), backgroundColor: c })) },
        options: { plugins: { legend: { labels: { boxWidth: 12 } } }, scales: { x: { ticks: { autoSkip: false, maxRotation: 60, font: { size: 10 } } }, y: { title: { display: true, text: 'rain vs normal, %' } } } } });
      if (BS && typeof chart === 'function') chart('cEnBr', { type: 'bar', data: { labels: BS.map(r => r.state.replace('Bahia and the north-east frontier', 'Bahia + N-E')), datasets: [['nino', 'El Niño', '#c4361c'], ['other', 'Neutral or weak', '#9aa3ab'], ['nina', 'La Niña', '#2f6fc4']].map(([k, l, c]) => ({ label: l, data: BS.map(r => r[k].median), backgroundColor: c })) },
        options: { plugins: { legend: { labels: { boxWidth: 12 } } }, scales: { x: { ticks: { autoSkip: false, maxRotation: 40, font: { size: 10 } } }, y: { title: { display: true, text: 'median yield vs trend, %' } } } } });
      const drawImp = () => {
        document.getElementById('enCrop').innerHTML = crops.map(c => `<button class="btn ${c === crop ? 'on' : ''}" data-c="${esc(c)}">${esc(c)}</button>`).join('');
        document.querySelectorAll('#enCrop button').forEach(b => b.onclick = () => { crop = b.dataset.c; drawImp(); });
        const rows = (N.impacts || []).filter(r => crop === 'All' || r.crop === crop);
        document.getElementById('enImp').innerHTML = `<table class="en-tbl"><tr><th>Crop</th><th>Country</th><th>Season / sensitive window</th><th>El Niño</th><th>La Niña</th><th>USDA record: El Niño yr / yr after / strong / La Niña</th><th>Precedents</th><th>Conf.</th></tr>${rows.map(r => {
          const y = r.psd ? yIdx[r.psd[0] + '|' + r.psd[1]] : null;
          const yr = y ? `<span class="${cls(y.nino_E)}">${sg(y.nino_E)}</span> / <span class="${cls(y.nino_E1)}">${sg(y.nino_E1)}</span> / <span class="${cls(Math.min(y.nino_strong_E ?? 0, y.nino_strong_E1 ?? 0))}">${sg(y.nino_strong_E)}, ${sg(y.nino_strong_E1)}</span> / <span class="${cls(y.nina_E)}">${sg(y.nina_E)}</span>%<br><span class="note">${y.basis}, ${y.years}${r.psd[1] !== r.country ? ' (' + r.psd[1] + ')' : ''}</span>` : '<span class="note">–</span>';
          return `<tr id="en-${esc((r.crop + '-' + r.country).replace(/[^a-z0-9]+/gi, '-').toLowerCase())}"><td><b>${esc(r.crop)}</b></td><td>${esc(r.country)}</td><td>${esc(r.season)}<br><span class="note">${esc(r.window)}</span></td><td>${effect(r.nino_sign, r.nino)}</td><td>${effect(r.nina_sign, r.nina)}</td><td>${yr}</td><td>${esc(r.precedents)}</td><td>${esc(r.conf)}</td></tr>`; }).join('')}</table>`;
      };
      let pathSel = null;
      const drawPx = () => {
        document.getElementById('enGrp').innerHTML = ['All', ...groups].map(g => `<button class="btn ${g === group ? 'on' : ''}" data-g="${g}">${g}</button>`).join('');
        document.querySelectorAll('#enGrp button').forEach(b => b.onclick = () => { group = b.dataset.g; pathSel = null; drawPx(); });
        const rows = D.prices.filter(r => group === 'All' || r.group === group);
        const c = v => v == null ? '' : v > 5 ? 'en-pos' : v < -5 ? 'en-neg' : '';
        document.getElementById('enPx').innerHTML = `<table class="en-tbl"><tr><th>Commodity</th><th>Typical year</th><th>El Niño: event yr (up)</th><th>Strong El Niño: event yr (up)</th><th>Strong El Niño: year after</th><th>La Niña: event yr (up)</th><th>La Niña: year after</th><th>Strong El Niños, event year</th></tr>${rows.map(r => {
          const se = Object.entries(r.strong_events || {}).filter(([y, v]) => +y >= 1972 && v.E != null).map(([y, v]) => `${y.slice(2)}: ${pc(v.E)}`).join(' · ');
          return `<tr><td><a href="#" data-p="${esc(r.commodity)}"><b>${esc(r.commodity)}</b></a><br><span class="note">from ${r.from}</span></td><td>${pc(r.base_E)}</td><td class="${c(r.nino_E - r.base_E)}">${pc(r.nino_E)} (${r.nino_E_up}%)</td><td class="${c(r.nino_strong_E - r.base_E)}">${pc(r.nino_strong_E)} (${r.nino_strong_E_up}%, n=${r.nino_strong_E_n})</td><td class="${c(r.nino_strong_E1 - r.base_E1)}">${pc(r.nino_strong_E1)}</td><td class="${c(r.nina_E - r.base_E)}">${pc(r.nina_E)} (${r.nina_E_up}%)</td><td class="${c(r.nina_E1 - r.base_E1)}">${pc(r.nina_E1)}</td><td class="note">${se}</td></tr>`; }).join('')}</table>`;
        document.querySelectorAll('#enPx a[data-p]').forEach(a => a.onclick = e => { e.preventDefault(); pathSel = a.dataset.p; drawPath(); });
        if (!pathSel) pathSel = rows[0] && rows[0].commodity; drawPath();
      };
      const drawPath = () => {
        document.getElementById('enPath').innerHTML = `<h3>${esc(pathSel)}: path through strong El Niños</h3>${pathChart(pathSel)}`;
        const r = D.prices.find(x => x.commodity === pathSel);
        document.getElementById('enPathNote').innerHTML = r ? `<h3>Read</h3><p>Across strong El Niños, ${esc(r.commodity)} moved ${pc(r.nino_strong_E)} in the event year (up in ${r.nino_strong_E_up}% of cases) and ${pc(r.nino_strong_E1)} in the year after, against ${pc(r.base_E)} in a typical year. In La Niña years it moved ${pc(r.nina_E)} and then ${pc(r.nina_E1)}.</p>${r.commodity === 'Natural gas (US)' && D.natgas_winter ? ngNote() : ''}<p class="note">Click a commodity name in the table to change the chart.</p>` : '';
      };
      const ngNote = () => { const s = D.natgas_winter.summary; return `<p><b>Winter, November to March (US gas):</b> strong El Niño winters ${pc(s.nino_strong.median)} median, up in ${s.nino_strong.up}% of ${s.nino_strong.n}; all El Niño winters ${pc(s.nino.median)}; La Niña ${pc(s.nina.median)}; neutral ${pc(s.neutral.median)}. ${esc((N.natgas || {}).eia_stoe || '')}. ${esc((N.natgas || {}).risk || '')}</p>`; };
      drawImp(); drawPx();
      if (opts.anchor) { const t = document.getElementById(opts.anchor); if (t) setTimeout(() => t.scrollIntoView({ behavior: 'smooth' }), 150); }
    });
  }

  // compact card on a crop's country tab, linking to the tracker
  const MAP = {
    'ct-india': ['Cotton', ['India']], 'ct-china': ['Cotton', ['China']], 'ct-aus': ['Cotton', ['Australia']], 'ct-crop': ['Cotton', ['United States']],
    'su-cs': ['Sugar', ['Brazil Centre-South']], 'su-wx': ['Sugar', ['Brazil Centre-South']], 'su-asia': ['Sugar', ['India', 'Thailand']], 'su-india': ['Sugar', ['India']],
    'kc-br': ['Coffee', ['Brazil arabica', 'Brazil conilon']], 'kc-wx': ['Coffee', ['Brazil arabica', 'Brazil conilon']], 'kc-orig': ['Coffee', ['Colombia', 'Vietnam', 'Indonesia']], 'kc-col': ['Coffee', ['Colombia', 'Central America / Honduras']],
    'cc-wx': ['Cocoa', ['Côte d\'Ivoire / Ghana', 'Ecuador']],
    // commodity desk tabs
    'enso-corn': ['Corn', ['United States', 'Argentina', 'South Africa']], 'enso-soy': ['Soybeans', ['Argentina', 'Brazil south', 'Brazil centre-north', 'United States']], 'enso-wheat': ['Wheat', ['Australia', 'Argentina', 'United States (HRW)', 'India', 'Canada / Russia / EU']],
    'enso-meal': ['Fishmeal', ['Peru']], 'enso-rice': ['Rice', ['India', 'Southeast Asia']], 'enso-palm': ['Palm oil', ['Malaysia', 'Indonesia']], 'enso-ng': ['Natural gas', ['United States']]
  };
  function strip(el, tab, link) {
    if (!el) return; el.dataset.enso = tab; const m = MAP[tab]; if (!m) return;      // a newer tab in the same element cancels this one
    load().then(() => {
      if (!D) return;
      const rows = (D.notes.impacts || []).filter(r => r.crop === m[0] && m[1].includes(r.country)); if (!rows.length) return;
      const ev = D.current.event;
      const T = r => ((D.notes.timing || {}).rows || {})[r.crop + '|' + r.country] || {}, first = t => (t.match(/^.*?[.](?=\s|$)/) || [t])[0], nin = ev.phase === 'El Niño';
      const one = rows.map(r => { const t = T(r); return `${rows.length > 1 ? esc(r.country) + ': ' : ''}${esc(first(t.net || (nin ? r.nino : r.nina) || '')).replace(/[.;]$/, '')}`; }).filter(x => !/: $/.test(x)).slice(0, 2).join('. ');
      const html = `<details class="card enso-strip" style="margin-bottom:14px"><summary><b>${ev.phase === 'Neutral' ? 'ENSO is neutral' : esc(ev.phase) + ' (' + esc(ev.strength) + ')'}:</b> ${one}.</summary>
        ${rows.map(r => { const t = T(r); return `<p><b>${esc(r.crop)}, ${esc(r.country)}.</b> ${t.now ? `Now (${esc(t.asof)}): ${esc(t.now)} ` : ''}${t.net ? esc(t.net) : ''}</p><p class="note">El Niño ${effect(r.nino_sign, r.nino)}. La Niña ${effect(r.nina_sign, r.nina)}. Window: ${esc(r.window)}${t.signal ? '; ENSO acts ' + esc(t.signal) : ''}. ${esc(r.precedents)}. Confidence ${esc(r.conf)}${t.link ? '; track record: ' + esc(t.link) : ''}.</p>`; }).join('')}
        <p><a href="#enso" data-enso-go="${esc((rows[0].crop + '-' + rows[0].country).replace(/[^a-z0-9]+/gi, '-').toLowerCase())}">History, outlook and prices on the El Niño page</a></p></details>`;
      let tries = 0, t0 = Date.now();
      const put = () => {
        if (el.dataset.enso !== tab) return;
        const has = el.querySelector('.enso-strip');
        const ready = [...el.querySelectorAll('.card')].some(c => !/Loading|loading…/.test(c.textContent.slice(0, 60))) || (Date.now() - t0 > 3000 && el.children.length > 0 && !/Loading/.test(el.textContent.slice(0, 80)));
        if (!has && ready) {
          el.insertAdjacentHTML('afterbegin', html);
          const a = el.querySelector('[data-enso-go]');
          if (a) a.onclick = e => { e.preventDefault(); window.__ensoAnchor = 'en-' + a.dataset.ensoGo; (link || (() => { const b = document.querySelector('nav button[data-c="enso"]'); b && b.click(); }))(); };
        }
        if (Date.now() - t0 < 20000 && el.isConnected) setTimeout(put, 400);   // tab modules may re-render after async loads
      };
      put();
    });
  }
  function show(sel, opts) { const el = typeof sel === 'string' ? document.querySelector(sel) : sel; const a = window.__ensoAnchor; window.__ensoAnchor = null; mount(el, Object.assign({}, opts, a ? { anchor: a, crop: 'All' } : {})); if (!location.hash.startsWith('#enso')) history.replaceState(null, '', '#enso'); }
  return { mount, strip, show, load };
})();
window.Enso = Enso;
