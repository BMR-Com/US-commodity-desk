// Crop progress and crop estimate (corn, soybeans, HRW, SRW, spring wheat). Data: data/grains/derived/crop_estimate.json
const CropEst = (() => {
  let D = null;
  const MAP = { corn: ['corn'], soybeans: ['soybeans'], meal: ['soybeans'], oil: ['soybeans'], wheat: ['srw', 'hrs'], kc: ['hrw'] };
  const load = async () => D ||= await getJSON('data/grains/derived/crop_estimate.json').catch(() => null);
  const ST = { IA: 'Iowa', IL: 'Illinois', NE: 'Nebraska', MN: 'Minnesota', IN: 'Indiana', SD: 'South Dakota', KS: 'Kansas', OH: 'Ohio', WI: 'Wisconsin', MO: 'Missouri', ND: 'North Dakota', MI: 'Michigan', TX: 'Texas', OK: 'Oklahoma', CO: 'Colorado', MT: 'Montana', KY: 'Kentucky', TN: 'Tennessee', AR: 'Arkansas', NC: 'North Carolina', PA: 'Pennsylvania', MS: 'Mississippi', LA: 'Louisiana', ID: 'Idaho', WA: 'Washington', VA: 'Virginia', GA: 'Georgia' };
  const pct = (a, b, d = 1) => a && b ? sgn(100 * (a / b - 1), d) + '%' : '–';
  const cur = c => c.path[c.path.length - 1];
  const dmy = s => new Date(s + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });

  // one bar: likely range, with the estimate, USDA, last season and the five-season average marked
  function rangeBar(c) {
    const P = c.production, marks = [[P.central, c.final ? 'Estimate before final' : 'Estimate', '#1f6f3a', 1], [c.final || c.usda.production, c.final ? 'NASS final' : 'USDA', '#c0392b', 1], [c.last.production, `${c.last.year}`, '#2c5a8a', 0], [c.avg5, '5-yr avg', '#777', 0]].filter(m => m[0]);
    const all = marks.map(m => m[0]).concat([P.lo95, P.hi95]), lo0 = Math.min(...all), hi0 = Math.max(...all), pad = (hi0 - lo0) * 0.08, lo = lo0 - pad, hi = hi0 + pad, W = 640, X = v => 10 + (W - 20) * (v - lo) / (hi - lo);
    const put = (rows, side) => { const end = []; return rows.sort((a, b) => a[0] - b[0]).map(m => { const t = `${m[1]} ${fmt(m[0], 0)}`, w = t.length * 6.4 + 8, x = Math.max(2, Math.min(W - w - 2, X(m[0]) - w / 2)); let r = 0; while (end[r] != null && end[r] > x) r++; end[r] = x + w; return { m, t, x: x + w / 2, r, side }; }); };
    const up = put(marks.filter(m => m[3]), 1), dn = put(marks.filter(m => !m[3]), 0), ru = Math.max(0, ...up.map(k => k.r)) + 1, rd = Math.max(0, ...dn.map(k => k.r)) + 1, y = 12 + ru * 17, H = y + 26 + rd * 17;
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:760px;height:auto;display:block" role="img" aria-label="Production estimate and range">
      <rect x="${X(P.lo95)}" y="${y}" width="${X(P.hi95) - X(P.lo95)}" height="16" rx="3" fill="#1f6f3a" opacity=".16"/><rect x="${X(P.lo68)}" y="${y}" width="${X(P.hi68) - X(P.lo68)}" height="16" rx="3" fill="#1f6f3a" opacity=".32"/>
      ${[...up, ...dn].map(k => `<line x1="${X(k.m[0])}" x2="${X(k.m[0])}" y1="${k.side ? y - 3 : y}" y2="${k.side ? y + 16 : y + 20}" stroke="${k.m[2]}" stroke-width="${k.m[3] ? 3 : 2}"/><text x="${k.x}" y="${k.side ? y - 7 - k.r * 17 : y + 33 + k.r * 17}" text-anchor="middle" font-size="12" font-weight="${k.m[3] ? 700 : 400}" fill="${k.m[2]}">${k.t}</text>`).join('')}</svg>`;
  }

  function headline(c) {
    const P = c.production, p = cur(c), wheat = c.basis === 'production', y = c.yield_;
    const u = c.usda.production;
    if (c.final) return `NASS put the ${c.crop_year} crop at <b>${fmt(c.final, 0)} mil bu</b> (${pct(c.final, c.last.production)} on ${c.last.year}). The desk's last estimate before that was ${fmt(P.central, 0)}, a miss of ${pct(P.central, c.final)}.`;
    if (wheat && !u) return `First read on the ${c.crop_year} crop: <b>${fmt(P.central, 0)} mil bu</b>, ${pct(P.central, c.last.production, 0)} on ${c.last.year} and ${pct(P.central, c.avg5, 0)} against the five-season average. The range is wide (95% ${fmt(P.lo95, 0)}–${fmt(P.hi95, 0)}): autumn ratings say little about the final crop, and planted area is ${c.planted.assumed ? `assumed at ${fmt(c.planted.assumed, 1)}m acres in the main states` : 'not yet known'} until USDA's seedings report in January.`;
    return `The ${c.crop_year} crop is estimated at <b>${fmt(P.central, 0)} mil bu</b> (95% ${fmt(P.lo95, 0)}–${fmt(P.hi95, 0)})${y ? `, a yield of <b>${fmt(y.central, 1)} bu/ac</b> (${fmt(y.lo95, 1)}–${fmt(y.hi95, 1)}) on ${fmt(c.usda.harvested, 1)}m harvested acres` : ''}. USDA has ${fmt(u, 0)}${y ? ` and ${fmt(c.usda.yield_, 1)} bu/ac` : ''}, ${Math.abs(P.central / u - 1) < 0.0005 ? 'so the two agree: USDA\'s field surveys now carry almost all the weight' : `so the gap is ${pct(P.central, u)}`}. The crop is ${pct(P.central, c.last.production)} on ${c.last.year}.`;
  }

  const MIDX = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const dayLab = d => { const t = new Date(Date.UTC(2025, 0, 1 + d)); return `${t.getUTCDate()} ${MIDX[t.getUTCMonth()]}`; };
  const axis = { type: 'linear', ticks: { callback: dayLab, maxTicksLimit: 9 } };

  function block(c, id) {
    const p = cur(c), unit = c.basis === 'yield' ? 'bu/ac' : 'mil bu', dp = c.basis === 'yield' ? 1 : 0;
    const share = v => v == null ? '–' : fmt(v, dp);
    return `<div class="card" style="margin-bottom:12px"><h2>${c.name}: ${c.crop_year} crop <span class="note">ratings to ${dmy(c.ratings_to)}</span></h2>
        <p>${headline(c)}</p>${rangeBar(c)}
        <p class="note">Production, million bushels. Dark band: two seasons in three; light band: 19 in 20.</p></div>
      <div class="grid g2" style="margin-bottom:12px">
        <div class="card"><h2>How the estimate moved</h2>${c.path.length > 1 ? `<div class="chart"><canvas id="${id}Path"></canvas></div>` : '<p class="note">The path starts with the autumn ratings; the next step is April, when spring ratings resume, then USDA\'s first forecast in May.</p>'}
          <div class="tbl"><table><tr><th class="l">As of</th><th>Ratings only</th><th>USDA</th><th>Estimate</th><th>Typical miss</th><th>USDA miss</th><th>Over / under</th></tr>
          ${c.path.map(s => `<tr><td class="l">${dmy(s.asof)}</td><td>${share(s.model)}</td><td>${share(s.usda)}</td><td><b>${share(s.est)}</b></td><td>${fmt(s.median_miss, 1)}% <span class="note">(worst ${fmt(s.worst, 0)}%)</span></td><td>${s.rmse_usda == null ? '–' : fmt(s.rmse_usda, 1) + '%'}</td><td>${s.over} / ${s.n - s.over}</td></tr>`).join('')}</table></div>
          <p class="note">${unit}. Typical miss: median distance from the final crop at that date in ${p.n} past seasons, each left out of its own test; USDA miss is its root-mean-square error at the same date. Over / under: seasons the estimate finished too high or too low.</p></div>
        <div class="card"><h2>Crop ratings</h2><div class="chart"><canvas id="${id}Rate"></canvas></div><p class="note">Rating index, 0 (all very poor) to 100 (all excellent), weighted by planted acres${c.planted.states ? ` in ${c.planted.states.map(s => ST[s] || s).join(', ')}` : ' in the 18 largest states'}. Grey: the previous five seasons.</p></div>
      </div>
      <div class="grid g2" style="margin-bottom:12px">
        <div class="card"><h2>Crop progress</h2>${c.progress.length ? `<div class="ctrls"><select id="${id}Stage">${c.progress.map((s, i) => `<option value="${i}" ${i === c.progress.length - 1 ? 'selected' : ''}>${s.stage}</option>`).join('')}</select></div><div class="chart"><canvas id="${id}Prog"></canvas></div>
          <div class="tbl"><table><tr><th class="l">Stage</th><th>Last report</th><th>Now</th><th>Last season</th><th>5-yr avg</th></tr>${c.progress.map(s => `<tr><td class="l">${s.stage}</td><td>${dmy(s.date)}</td><td><b>${fmt(s.now, 0)}%</b></td><td>${s.last == null ? '–' : fmt(s.last, 0) + '%'}</td><td>${s.avg5 == null ? '–' : fmt(s.avg5, 0) + '%'}</td></tr>`).join('')}</table></div>` : '<p class="note">Progress reports for this crop start with planting.</p>'}</div>
        <div class="card"><h2>Ratings by state</h2><div class="tbl"><table><tr><th class="l">State</th><th>Planted, m ac</th><th>Index</th><th>vs last season</th><th>vs 5-yr avg</th></tr>
          ${c.states.slice(0, 12).map(s => { const g = v => v == null ? '<td>–</td>' : `<td style="background:${v >= 0 ? `rgba(46,139,62,${Math.min(.6, v / 35)})` : `rgba(192,57,43,${Math.min(.6, -v / 35)})`}">${sgn(v, 0)}</td>`; return `<tr><td class="l">${ST[s.state] || s.state}</td><td>${fmt(s.planted, 1)}</td><td><b>${fmt(s.idx, 0)}</b></td>${g(s.last == null ? null : s.idx - s.last)}${g(s.avg5 == null ? null : s.idx - s.avg5)}</tr>`; }).join('')}</table></div>
          <p class="note">Same time of season. ${c.planted.year !== c.crop_year ? `Acres are ${c.planted.year} plantings.` : ''}</p>
          <h3>Past seasons at this date (${unit})</h3><div class="tbl"><table><tr><th class="l">Crop</th>${c.history.slice(-8).map(h => `<th>${h.year}</th>`).join('')}</tr><tr><td class="l">Estimate</td>${c.history.slice(-8).map(h => `<td>${share(h.est)}</td>`).join('')}</tr><tr><td class="l">Final</td>${c.history.slice(-8).map(h => `<td>${share(h.final)}</td>`).join('')}</tr><tr><td class="l">Miss</td>${c.history.slice(-8).map(h => `<td>${sgn(h.miss, 1)}%</td>`).join('')}</tr></table></div></div>
      </div>`;
  }

  function draw(c, id) {
    const line = (label, d, color, o = {}) => ({ label, data: d.map(p => ({ x: p[0], y: p[1] })), borderColor: color, pointRadius: 0, borderWidth: 1.6, ...o });
    const P = c.path, k = c.basis === 'yield' ? 1 : 0, lab = P.map(s => dmy(s.asof).replace(/ \d{4}$/, ''));
    const lohi = q => P.map(s => s.est * Math.exp(q * 2.09 * s.sd));
    if (P.length > 1) chart(id + 'Path', { type: 'line', data: { labels: lab, datasets: [{ label: '95% high', data: lohi(1), borderWidth: 0, pointRadius: 0, backgroundColor: 'rgba(31,111,58,.14)', fill: '+1' }, { label: '95% low', data: lohi(-1), borderWidth: 0, pointRadius: 0 },
      { label: 'Estimate', data: P.map(s => s.est), borderColor: '#1f6f3a', borderWidth: 2.6, pointRadius: 3 }, { label: 'USDA', data: P.map(s => s.usda), borderColor: '#c0392b', borderWidth: 1.6, pointRadius: 3, borderDash: [4, 3], spanGaps: true },
      { label: 'Trend', data: P.map(s => s.trend), borderColor: '#999', borderWidth: 1.2, pointRadius: P.length === 1 ? 3 : 0, borderDash: [2, 3] }] },
      options: { plugins: { legend: { labels: { filter: i => !/^95%/.test(i.text) } } }, scales: { y: { ticks: { callback: v => fmt(v, k ? 0 : 0) } } } } });
    chart(id + 'Rate', { type: 'line', data: { datasets: [...c.rating.avg.map(a => line('_', a, 'rgba(120,120,120,.35)', { borderWidth: 1 })), line(`${c.crop_year - 1}`, c.rating.prev, '#2c5a8a'), line(`${c.crop_year}`, c.rating.cur, '#c0392b', { borderWidth: 2.6 })] },
      options: { plugins: { legend: { labels: { filter: i => i.text !== '_' } } }, scales: { x: axis } } });
    const sel = document.getElementById(id + 'Stage'); if (!sel) return;
    const prog = () => { const s = c.progress[+sel.value]; chart(id + 'Prog', { type: 'line', data: { datasets: [line('5-yr average', s.avg, '#999', { borderDash: [4, 3] }), line(`${c.crop_year - 1}`, s.prev, '#2c5a8a'), line(`${c.crop_year}`, s.cur, '#c0392b', { borderWidth: 2.6 })] }, options: { scales: { x: axis, y: { min: 0, max: 100 } } } }); };
    sel.onchange = prog; prog();
  }

  async function mount(el, com) {
    el.innerHTML = '<div class="card"><p class="note">Loading…</p></div>';
    const d = await load(); if (!d) { el.innerHTML = '<div class="card"><p class="note">Crop estimate not built yet.</p></div>'; return; }
    const cs = (MAP[com] || []).map(k => [k, d.crops[k]]).filter(x => x[1]);
    el.innerHTML = cs.map(([k, c]) => block(c, 'ce_' + k)).join('') + `<p class="note" style="margin:4px 2px">Inputs: USDA NASS weekly crop condition and progress by state, planted acreage, yield and production; USDA's own forecasts from August (corn, soybeans) and May or July (wheat). Each estimate starts from the trend, moves with ratings, then blends in USDA according to how close each has come in the past. Updated ${d.generated}.</p>`;
    cs.forEach(([k, c]) => draw(c, 'ce_' + k));
  }
  // one line for the Outlook readout
  async function line(com) {
    const d = await load(); if (!d) return '';
    return (MAP[com] || []).map(k => d.crops[k]).filter(Boolean).map(c => `<b>${c.name} ${c.crop_year}:</b> ${headline(c).replace(/<\/?b>/g, '')}`).join(' ');
  }
  return { mount, line };
})();
