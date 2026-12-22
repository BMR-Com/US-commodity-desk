// Energy infrastructure and outlook tabs: Production estimates (EIA outlook, basins, drilling), LNG terminals (capacity, use,
// build-out) and Pipelines (projects, border and regional capacity). Data: data/energy/outlook/*.json (models/energy_outlook.py).
const EnergyInfra = (() => {
  const cache = {}, get = k => cache[k] || (cache[k] = getJSON(`data/energy/outlook/${k}.json`).catch(() => null));
  const n = (v, d = 1) => v == null || isNaN(v) ? '–' : (+v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
  const sg = (v, d = 1) => { if (v == null || isNaN(v)) return '–'; const r = +(+v).toFixed(d); return `<span class="${r > 0 ? 'up' : r < 0 ? 'dn' : ''}">${r > 0 ? '+' : r < 0 ? '−' : ''}${n(Math.abs(r), d)}</span>`; };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const MN = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  const mm = m => m ? `${MN[+m.slice(5) - 1]} ${m.slice(0, 4)}` : '–', ms = m => `${MN[+m.slice(5) - 1]} ${m.slice(2, 4)}`;
  const LEFT = new Set(['Operator', 'Top buyers (12 months)', 'Developer', '<Status', 'What it does']);   // text columns
  const tbl = (head, rows) => `<div class="tbl"><table><tr>${head.map((h, i) => `<th class="${!i || LEFT.has(h) ? 'l' : ''}">${String(h).replace(/^</, '')}</th>`).join('')}</tr>${rows.join('')}</table></div>`;
  const kpi = a => `<div class="kpi-row" style="display:flex;flex-wrap:wrap;gap:18px;margin:8px 0">${a.map(x => `<div><div class="note">${x[0]}</div><b>${x[1]}</b>${x[2] ? ` <span class="note">${x[2]}</span>` : ''}</div>`).join('')}</div>`;
  const read = r => `<ul class="read">${(r || []).map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
  const none = el => { el.innerHTML = '<div class="card"><p class="note">EIA outlook files not built yet.</p></div>'; };
  const line = (label, data, color, o = {}) => ({ label, data, borderColor: color, backgroundColor: color, pointRadius: 0, borderWidth: 1.6, spanGaps: false, ...o });
  const HATCH = 'rgba(214,137,16,.16)';
  const axis = t => ({ title: { display: true, text: t, font: { size: 10 } } });

  // ---------- production estimates ----------
  async function production(el, mk) {
    const P = await get('production'); if (!P) return none(el);
    const oil = mk === 'CL', M = P.months, i0 = M.indexOf(`${P.years[0] - 1}-01`), L = P.lines[oil ? 'crude' : 'gas'], u = oil ? 'mb/d' : 'Bcf/d';
    const B = P.basins[oil ? 'oil' : 'gas'], cut = a => a.slice(i0), lab = M.slice(i0).map(ms), D = P.drill.filter(d => d.rigs);
    const T = P.table.filter(r => r.g === mk), tot = T[0], A = P.activity, W = P.world, S = P.storage, k = M.indexOf(P.hist);
    el.innerHTML = `
      <div class="card"><h2>${oil ? 'US crude oil' : 'US dry gas'} production estimates <span class="note">EIA outlook of ${mm(P.issue)}, ${u}</span></h2>${read(P.read[mk])}
        ${kpi([[`${P.years[0]}`, n(tot.y[0], oil ? 2 : 1)], [`${P.years[1]} estimate`, n(tot.y[1], oil ? 2 : 1), sg(tot.rev1_now, 2) + ' vs last month'], [`${P.years[2]} EIA`, n(tot.y[2], oil ? 2 : 1), sg(tot.rev1, 2) + ' vs last month'],
          ...(L.adjusted ? [[`${P.years[2]} desk estimate`, n(L.est_y, 1), sg(L.est_y - L.eia_y, 1) + ' vs EIA']] : [])])}
        <div class="grid g2"><div><div class="chart"><canvas id="eiProd"></canvas></div><p class="note">Shaded: likely range around the ${L.adjusted ? 'desk' : 'EIA'} estimate. History through ${mm(P.hist)}.</p></div>
          <div>${tbl(['', ...P.years, `${P.years[2]} vs last month`, 'vs 3 months ago'], T.map(r => { const d = r.unit === 'mb/d' || r.unit === '$/MMBtu' ? 2 : 1; return `<tr><td class="l">${r.name.startsWith('  ') ? '&emsp;' : ''}${r.name.trim()} <span class="note">${r.unit}</span></td>${r.y.map(v => `<td>${n(v, d)}</td>`).join('')}<td>${sg(r.rev1, 2)}</td><td>${sg(r.rev3, 2)}</td></tr>`; }))}</div></div></div>
      <div class="card" style="margin-top:12px"><h2>By basin: where the growth comes from <span class="note">latest three months to ${mm(P.hist)}, EIA path to ${mm(M[M.length - 1])}</span></h2>
        <div class="grid g2"><div>${tbl(['Basin', u, 'Share', 'vs year ago', `End ${P.years[2]}`, 'Change ahead'], B.map(b => `<tr><td class="l">${b.name}</td><td>${n(b.now, 2)}</td><td>${n(b.share, 0)}%</td><td>${sg(b.yoy, 2)}</td><td>${n(b.end, 2)}</td><td><b>${sg(b.chg, 2)}</b></td></tr>`))}</div>
          <div class="chart"><canvas id="eiBas"></canvas></div></div>${oil ? '' : '<p class="note">Basins are marketed production, which runs above dry gas because it still holds gas liquids.</p>'}</div>
      <div class="card" style="margin-top:12px"><h2>Drilling and wells <span class="note">EIA, ${mm(P.hist)}</span></h2>
        ${tbl(['Basin', 'Rigs', 'Year ago', 'Wells drilled', 'Completed', 'Uncompleted wells', 'Year ago', 'Months of completions', oil ? 'New oil per rig (b/d)' : 'New gas per rig (MMcf/d)', 'Year ago'],
          D.map(d => `<tr><td class="l">${d.name}</td><td>${n(d.rigs, 0)}</td><td>${n(d.rigs_ya, 0)}</td><td>${n(d.drilled, 0)}</td><td>${n(d.done, 0)}</td><td>${n(d.ducs, 0)}</td><td>${n(d.ducs_ya, 0)}</td><td>${n(d.duc_months, 1)}</td><td>${oil ? n(d.oil_rig, 0) : n(d.gas_rig, 1)}</td><td>${oil ? n(d.oil_rig_ya, 0) : n(d.gas_rig_ya, 1)}</td></tr>`))}
        <div class="grid g2" style="margin-top:8px"><div><h3>Rigs and completions, Lower 48</h3><div class="chart short"><canvas id="eiRig"></canvas></div></div><div><h3>Drilled but uncompleted wells</h3><div class="chart short"><canvas id="eiDuc"></canvas></div></div></div>
        <p class="note">Uncompleted wells are supply that can come on without a new rig; a low count in months of completions means output must be held up by drilling.</p></div>
      ${oil && W ? `<div class="card" style="margin-top:12px"><h2>World supply and demand <span class="note">EIA, all liquids, mb/d</span></h2><div class="grid g2">
          <div><h3>Supply against demand</h3><div class="chart"><canvas id="eiWor"></canvas></div><p class="note">Implied stock change (mb/d): ${W.build.map(b => `${b[0]} ${b[1] > 0 ? '+' : b[1] < 0 ? '−' : ''}${n(Math.abs(b[1]), 1)}`).join(' · ')}.</p></div>
          <div><h3>OPEC spare capacity and outages</h3><div class="chart"><canvas id="eiSpare"></canvas></div><p class="note">Spare capacity ${n(W.spare_now, 1)} mb/d in ${mm(P.hist)} against ${n(W.spare_ya, 1)} a year ago.</p></div></div>
        <h3>Largest producers outside the US <span class="note">latest three months</span></h3><div class="grid g2">${[0, 1].map(h => tbl(['Country', 'mb/d', 'vs year ago'], W.producers.filter((_, i) => (i < 8) === !h).map(r => `<tr><td class="l">${r.name}</td><td>${n(r.now, 2)}</td><td>${sg(r.yoy, 2)}</td></tr>`))).join('')}</div></div>` : ''}
      ${!oil && S ? `<div class="card" style="margin-top:12px"><h2>What it means for storage <span class="note">EIA outlook, Bcf at month end</span></h2><div class="grid g2"><div class="chart"><canvas id="eiSto"></canvas></div>
        <div>${tbl(['Year', 'End of winter (March)', 'End of summer (October)'], S.ends.map(e => `<tr><td class="l">${e.y}${`${e.y}-10` > P.hist ? ' <span class="note">forecast</span>' : ''}</td><td>${n(e.mar, 0)}</td><td>${n(e.oct, 0)}</td></tr>`))}
        <p class="note">EIA's March ${P.years[2]} figure moved ${sg(S.rev_mar, 0)} Bcf from last month. The desk's own weekly path is in the Storage model tab.</p></div></div></div>` : ''}
      <p class="note" style="margin-top:8px">Source: EIA Short-Term Energy Outlook, ${mm(P.issue)}; next issue early in the month.</p>`;
    chart('eiProd', { type: 'line', data: { labels: lab, datasets: [
      line('range high', cut(L.hi), 'transparent', { fill: '+1', backgroundColor: HATCH, borderWidth: 0 }), line('range low', cut(L.lo), 'transparent', { borderWidth: 0 }),
      line('EIA now', cut(L.now), '#24402a', { borderWidth: 2.2, segment: { borderDash: c => c.p1DataIndex + i0 > k ? [6, 3] : undefined } }),
      line('last month', cut(L.prev), '#2c6fbb', { borderWidth: 1.2 }), line('a year ago', cut(L.yago), '#999', { borderWidth: 1.2 }),
      ...(L.adjusted ? [line('desk estimate', cut(L.est), '#d68910', { borderWidth: 2.2 })] : [])] },
      options: { plugins: { legend: { labels: { filter: i => !/^range/.test(i.text) } }, tooltip: { filter: i => i.raw != null } }, scales: { y: axis(u) } } });
    const G = B.filter(b => b.chg != null).sort((a, b) => b.chg - a.chg);
    chart('eiBas', { type: 'bar', data: { labels: G.map(b => b.name), datasets: [{ label: 'past year', data: G.map(b => b.yoy), backgroundColor: '#c9cfc9' }, { label: `to end ${P.years[2]}`, data: G.map(b => b.chg), backgroundColor: '#24402a' }] },
      options: { indexAxis: 'y', scales: { x: { ...axis(`change, ${u}`), grid: { color: '#eee' } }, y: { grid: { display: false } } } } });
    const al = A.months.map(ms);
    chart('eiRig', { type: 'line', data: { labels: al, datasets: [line('rigs', A.rigs, '#c0392b'), line('wells completed', A.done, '#2c6fbb'), line('wells drilled', A.drilled, '#999', { borderWidth: 1.1 })] } });
    chart('eiDuc', { type: 'line', data: { labels: al, datasets: [line('uncompleted wells', A.ducs, '#7d3c98')] }, options: { plugins: { legend: { display: false } } } });
    if (oil && W) {
      const f = { segment: { borderDash: c => c.p1DataIndex + i0 > k ? [6, 3] : undefined } };
      chart('eiWor', { type: 'line', data: { labels: lab, datasets: [line('supply', cut(W.supply), '#24402a', f), line('demand', cut(W.demand), '#c0392b', f)] } });
      chart('eiSpare', { type: 'line', data: { labels: lab, datasets: [line('spare capacity', cut(W.spare), '#2c6fbb', f), line('unplanned outages', cut(W.outage), '#d68910')] } });
    }
    if (!oil && S) chart('eiSto', { type: 'line', data: { labels: lab, datasets: [line('working gas', cut(S.path), '#24402a', { segment: { borderDash: c => c.p1DataIndex + i0 > k ? [6, 3] : undefined } })] }, options: { plugins: { legend: { display: false } } } });
  }

  // ---------- LNG terminals ----------
  function gulfMap(svgEl, pts) {
    const W = 760, H = 380, svg = d3.select(svgEl).attr('viewBox', `0 0 ${W} ${H}`), feats = topojson.feature(EnergyGeo.us(), EnergyGeo.us().objects.states).features;
    const box = { type: 'MultiPoint', coordinates: [[-98.6, 25.6], [-88.0, 31.4]] };
    const proj = d3.geoMercator().fitExtent([[0, 0], [W, H]], box), path = d3.geoPath(proj);
    svg.append('g').selectAll('path').data(feats).join('path').attr('d', path).attr('fill', '#eceee9').attr('stroke', '#fff');
    svg.append('g').selectAll('text').data([['Texas', -97.3, 30.7], ['Louisiana', -91.9, 30.75], ['Mississippi', -89.6, 31.1]]).join('text').attr('x', d => proj([d[1], d[2]])[0]).attr('y', d => proj([d[1], d[2]])[1]).attr('font-size', 12).attr('fill', '#9aa39a').attr('text-anchor', 'middle').text(d => d[0]);
    const r = v => 3 + 11 * Math.sqrt((v || 0) / 5), P = pts.filter(p => p.lon != null && p.lon > -98.6 && p.lon < -88 && p.lat < 31.4).map(p => ({ ...p, xy: proj([p.lon, p.lat]) }));
    const g = svg.append('g');
    for (const p of P) {
      g.append('circle').attr('cx', p.xy[0]).attr('cy', p.xy[1]).attr('r', r(p.peak + p.uc)).attr('fill', 'rgba(214,137,16,.35)').attr('stroke', '#b06f0a').attr('stroke-dasharray', p.uc ? '3 2' : null).append('title').text(`${p.name}: ${n(p.peak, 1)} operating, ${n(p.uc, 1)} under construction (Bcf/d peak)`);
      if (p.peak) g.append('circle').attr('cx', p.xy[0]).attr('cy', p.xy[1]).attr('r', r(p.peak)).attr('fill', 'rgba(47,109,179,.6)').attr('stroke', '#1d4f8a').attr('pointer-events', 'none');
    }
    // labels: a column over the Gulf for the crowded Texas-Louisiana border, beside the point elsewhere
    const crowd = P.filter(p => p.lon > -94.2 && p.lon < -93.2).sort((a, b) => b.lat - a.lat), rest = P.filter(p => !crowd.includes(p));
    const txt = p => `${p.name} ${p.peak ? n(p.peak, 1) : ''}${p.uc ? `${p.peak ? ' ' : ''}+${n(p.uc, 1)}` : ''}`;
    crowd.forEach((p, i) => { const x = 470, y = 168 + i * 19; g.append('path').attr('d', `M${p.xy[0]},${p.xy[1]}L${x - 24},${y - 4}L${x - 4},${y - 4}`).attr('fill', 'none').attr('stroke', '#aab').attr('stroke-width', .8); g.append('text').attr('x', x).attr('y', y).attr('class', 'geo-lbl').text(txt(p)); });
    rest.forEach(p => g.append('text').attr('x', p.xy[0] + r(p.peak + p.uc) + 4).attr('y', p.xy[1] + (p.name === 'Freeport' ? 14 : 4)).attr('class', 'geo-lbl').text(txt(p)));
  }
  async function lng(el) {
    const [L, G] = await Promise.all([get('lng'), getJSON('data/energy/geo/natgas.json').catch(() => null)]); if (!L) return none(el);
    const buy = Object.fromEntries(((G && G.terminals && G.terminals.rows) || []).map(r => [r.short, r.top])), O = L.terminals.filter(t => t.peak), U = L.trains.filter(t => t.stage === 1).sort((a, b) => (a.start || '9') < (b.start || '9') ? -1 : 1), t = L.totals;
    const i0 = 0, k = L.months.indexOf(L.hist), yn = +L.hist.slice(0, 4), Y = L.years.filter(y => y.year >= yn - 2);
    const bar = v => `<div style="background:#eceee9;border-radius:3px;height:9px;width:90px;display:inline-block;vertical-align:middle"><div style="height:9px;border-radius:3px;width:${Math.min(100, v)}%;background:${v >= 85 ? '#24402a' : v >= 60 ? '#7f9b84' : '#d68910'}"></div></div>`;
    el.innerHTML = `
      <div class="card"><h2>US LNG export terminals: capacity and use <span class="note">EIA capacity file of ${esc(L.released)}, exports through ${mm(L.through)}, Bcf/d</span></h2>${read(L.read)}
        ${kpi([['Operating, peak', n(t.peak, 1)], ['Operating, nameplate', n(t.base, 1)], ['Exports, latest 3 months', n(t.flow, 1), `${n(100 * t.flow / t.peak, 0)}% of peak`], ['Under construction', n(t.uc, 1)], ['Approved, not started', n(t.approved, 1)]])}
        <div class="geo-wrap"><div><svg class="geo-map" id="eiLmap"></svg><p class="note">Circle size: peak capacity (blue operating, orange under construction). Not shown: Cove Point (Maryland), Elba Island (Georgia). In the chart, trains with only a start year count from December of that year.</p></div>
          <div class="chart" style="height:320px"><canvas id="eiCap"></canvas></div></div></div>
      <div class="card" style="margin-top:12px"><h2>Terminal by terminal</h2>
        ${tbl(['Terminal', 'Nameplate', 'Peak', 'Exports, 3 months', 'Year ago', 'Use of peak', 'Being built', 'Operator', 'Top buyers (12 months)'], O.map(x => `<tr><td class="l"><b>${x.name}</b>, ${x.state}</td><td>${n(x.base, 2)}</td><td>${n(x.peak, 2)}${x.ramp ? '*' : ''}</td><td><b>${n(x.flow, 2)}</b></td><td>${n(x.flow_ya, 2)}</td><td>${bar(x.use)} ${n(x.use, 0)}%</td><td>${x.uc ? n(x.uc, 2) : '–'}</td><td class="l note" style="min-width:150px">${esc(x.op)}</td><td class="l note" style="min-width:190px">${(buy[x.name] || []).join(', ')}</td></tr>`))}
        <p class="note">* includes trains still in commissioning. Nameplate is the guaranteed rate; plants run above it in cold weather, when liquefaction works better.</p>
        <div class="grid g2"><div><h3>Exports by terminal</h3><div class="chart"><canvas id="eiTer"></canvas></div></div><div><h3>Capacity coming on, by start year</h3><div class="chart"><canvas id="eiYr"></canvas></div></div></div></div>
      <div class="card" style="margin-top:12px"><h2>Under construction <span class="note">${n(t.uc, 1)} Bcf/d at peak</span></h2>
        ${tbl(['Project', 'Trains', 'Start', 'Nameplate', 'Peak', 'Developer'], U.map(x => `<tr><td class="l"><b>${esc(x.project)}</b></td><td>${esc(x.train.replace(/^Trains? /, ''))}</td><td>${esc(/^\d{4}-/.test(x.when) ? mm(x.when) : x.when)}</td><td>${n(x.base, 2)}</td><td>${n(x.peak, 2)}</td><td class="l note" style="min-width:150px">${esc(x.op)}</td></tr>`))}
        <h3>Approved, waiting for an investment decision <span class="note">${n(t.approved, 1)} Bcf/d</span></h3>
        ${tbl(['Project', 'Bcf/d', 'State', '<Status'], L.approved.map(x => `<tr><td class="l">${esc(x.project)}</td><td>${n(x.bcfd, 2)}</td><td>${esc(x.state)}</td><td class="l note" style="min-width:240px">${esc(x.status)}</td></tr>`))}</div>`;
    const lab = L.months.map(ms);
    chart('eiCap', { type: 'line', data: { labels: lab, datasets: [line('peak capacity', L.capacity, '#d68910', { stepped: true }), line('nameplate capacity', L.base, '#caa46a', { stepped: true, borderWidth: 1.1 }), line('exports (EIA outlook, dashed)', L.exports, '#24402a', { borderWidth: 2.2, segment: { borderDash: c => c.p1DataIndex > k ? [6, 3] : undefined } })] },
      options: { scales: { y: { ...axis('Bcf/d'), beginAtZero: false } } } });
    chart('eiTer', { type: 'bar', data: { labels: L.use_months.map(ms), datasets: O.filter(x => x.series).map((x, i) => ({ label: x.name, data: x.series, backgroundColor: ['#24402a', '#2c6fbb', '#d68910', '#7f9b84', '#c0392b', '#7d3c98', '#17a589', '#a04000', '#7f8c8d'][i % 9], stack: 's' })) },
      options: { scales: { x: { stacked: true }, y: { stacked: true, ...axis('Bcf/d') } } } });
    chart('eiYr', { type: 'bar', data: { labels: Y.map(y => y.year), datasets: [{ label: 'peak capacity', data: Y.map(y => y.peak), backgroundColor: Y.map(y => y.year < yn ? '#7f9b84' : '#d68910') }] },
      options: { plugins: { legend: { display: false }, tooltip: { callbacks: { afterLabel: c => Y[c.dataIndex].what.join(', ') } } }, scales: { y: axis('Bcf/d') } } });
    try { await EnergyGeo.ready(); const m = el.querySelector('#eiLmap'); if (m) gulfMap(m, L.terminals); } catch (e) { const m = el.querySelector('#eiLmap'); if (m) m.outerHTML = '<p class="note">Map libraries could not load.</p>'; }
  }

  // ---------- pipelines ----------
  const AB = { Alabama: 'AL', Arizona: 'AZ', Arkansas: 'AR', California: 'CA', Colorado: 'CO', Connecticut: 'CT', Delaware: 'DE', Florida: 'FL', Georgia: 'GA', Idaho: 'ID', Illinois: 'IL', Indiana: 'IN', Iowa: 'IA', Kansas: 'KS', Kentucky: 'KY', Louisiana: 'LA', Maine: 'ME', Maryland: 'MD', Massachusetts: 'MA', Michigan: 'MI', Minnesota: 'MN', Mississippi: 'MS', Missouri: 'MO', Montana: 'MT', Nebraska: 'NE', Nevada: 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM', 'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', Ohio: 'OH', Oklahoma: 'OK', Oregon: 'OR', Pennsylvania: 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC', 'South Dakota': 'SD', Tennessee: 'TN', Texas: 'TX', Utah: 'UT', Vermont: 'VT', Virginia: 'VA', Washington: 'WA', 'West Virginia': 'WV', Wisconsin: 'WI', Wyoming: 'WY' };
  function stateMap(svgEl, S) {
    const W = 960, H = 580, svg = d3.select(svgEl).attr('viewBox', `0 0 ${W} ${H}`), feats = topojson.feature(EnergyGeo.us(), EnergyGeo.us().objects.states).features.filter(f => !['02', '15', '72'].includes(f.id));
    const proj = d3.geoAlbersUsa().fitExtent([[10, 26], [W - 10, H - 26]], { type: 'FeatureCollection', features: feats }), path = d3.geoPath(proj);
    svg.append('g').selectAll('path').data(feats).join('path').attr('d', path).attr('fill', '#eceee9').attr('stroke', '#fff');
    const C = Object.fromEntries(feats.map(f => [f.properties.name, path.centroid(f)]));
    Object.assign(C, { Louisiana: [C.Louisiana[0] - 8, C.Louisiana[1]], Michigan: [C.Michigan[0] + 18, C.Michigan[1] + 26], 'Gulf of America': [610, 545] });
    const out = { Mexico: s => ({ Texas: [C.Texas[0] - 30, H - 10], Arizona: [C.Arizona[0], C.Arizona[1] + 90], California: [C.California[0] + 40, C.California[1] + 130], 'New Mexico': [C['New Mexico'][0], C['New Mexico'][1] + 80] })[s] };
    const at = (s, o) => C[s] || (out[s] ? out[s](o) : C[o] ? [C[o][0] + (o === 'New York' ? 10 : 0), 8] : null);
    svg.append('defs').append('marker').attr('id', 'eiArr').attr('viewBox', '0 0 10 10').attr('refX', 8).attr('refY', 5).attr('markerUnits', 'userSpaceOnUse').attr('markerWidth', 10).attr('markerHeight', 10).attr('orient', 'auto').append('path').attr('d', 'M0,0L10,5L0,10z').attr('fill', '#1d4f8a');
    const max = Math.max(...S.map(r => r[2])), g = svg.append('g');
    for (const r of S.slice().reverse()) {
      const a = at(r[0], r[1]), b = at(r[1], r[0]); if (!a || !b || isNaN(a[0]) || isNaN(b[0])) continue;
      const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1, q = [(a[0] + b[0]) / 2 - dy * .14, (a[1] + b[1]) / 2 + dx * .14];
      g.append('path').attr('d', `M${a[0]},${a[1]}Q${q[0]},${q[1]} ${b[0]},${b[1]}`).attr('fill', 'none').attr('stroke', r[3] > 100 ? '#c2570c' : '#2f6db3').attr('stroke-opacity', .62).attr('stroke-width', 1 + 11 * r[2] / max).attr('marker-end', len > 26 ? 'url(#eiArr)' : null)
        .append('title').text(`${r[0]} to ${r[1]}: ${n(r[2] / 1000, 1)} Bcf/d (${r[3] >= 0 ? '+' : '−'}${n(Math.abs(r[3]) / 1000, 1)} in five years)\n${r[4].map(x => `${x[0]} ${n(x[1] / 1000, 1)}`).join('\n')}`);
    }
    svg.append('g').selectAll('text').data(feats).join('text').attr('x', f => C[f.properties.name][0]).attr('y', f => C[f.properties.name][1] + 4).attr('text-anchor', 'middle').attr('class', 'geo-lbl').text(f => ['Rhode Island', 'Connecticut', 'Delaware', 'New Hampshire', 'District of Columbia', 'Vermont', 'Massachusetts', 'New Jersey', 'Maryland'].includes(f.properties.name) ? '' : AB[f.properties.name] || '');
    svg.append('text').attr('x', 610).attr('y', 560).attr('text-anchor', 'middle').attr('class', 'geo-lbl').text('Gulf offshore');
  }
  const PN = { CRD: 'Crude oil', HGL: 'Natural gas liquids', PRD: 'Refined products' };
  const liqTable = (Q, prods) => tbl(['Project', 'Route', 'Status', 'Start', 'Added kb/d', 'Miles', 'What it does'], Q.liquids.filter(p => prods.includes(p.prod)).map(p => `<tr><td class="l"><b>${esc(p.name)}</b><br><span class="note">${esc(p.op)}</span></td><td>${esc(p.from)}${p.to && p.to !== p.from ? ' → ' + esc(p.to === 'GM' ? 'Gulf offshore' : p.to) : ''}</td><td>${esc(p.status)}</td><td>${p.year ? (p.q ? p.q + ' ' : '') + p.year : '–'}</td><td>${p.cap ? n(p.cap / 1000, 0) : '–'}</td><td>${n(p.miles, 0)}</td><td class="l note" style="white-space:normal;min-width:220px">${esc(p.notes)}${p.notes.length >= 260 ? '…' : ''}</td></tr>`));
  async function pipes(el, mk) {
    const Q = await get('pipelines'); if (!Q) return none(el);
    if (mk !== 'NG') {
      const pr = mk === 'CL' ? 'CRD' : 'PRD', H = Q.liq_history[pr], L = Q.liquids.filter(p => p.prod === pr);
      el.innerHTML = `<div class="card"><h2>${PN[pr]} pipelines: projects and capacity <span class="note">EIA liquids pipeline file of ${esc(Q.liq_released)}</span></h2>${mk === 'CL' ? read(Q.read.CL) : ''}
        <div class="grid g2"><div><h3>Capacity added each year <span class="note">thousand b/d, completed projects</span></h3><div class="chart"><canvas id="eiLq"></canvas></div></div>
        <div><h3>Planned start</h3><div class="chart"><canvas id="eiLp"></canvas></div></div></div>
        <h3>Projects <span class="note">completed since ${new Date().getFullYear() - 1}, being built, announced or on hold</span></h3>${liqTable(Q, [pr])}</div>`;
      chart('eiLq', { type: 'bar', data: { labels: H.map(x => x[0]), datasets: [{ label: 'kb/d', data: H.map(x => x[1]), backgroundColor: '#24402a' }] }, options: { plugins: { legend: { display: false } } } });
      const y0 = Math.min(...H.slice(-1).map(x => x[0])), ys = [0, 1, 2, 3, 4].map(i => y0 + i), f = s => ys.map(y => L.filter(p => p.year === y && s(p)).reduce((a, p) => a + (p.cap || 0) / 1000, 0));
      chart('eiLp', { type: 'bar', data: { labels: ys, datasets: [{ label: 'completed', data: f(p => p.status === 'Completed'), backgroundColor: '#24402a' }, { label: 'being built', data: f(p => p.status === 'Construction'), backgroundColor: '#d68910' }, { label: 'announced', data: f(p => p.status === 'Announced'), backgroundColor: '#d9d2c2' }] },
        options: { scales: { x: { stacked: true }, y: { stacked: true, ...axis('kb/d') } } } });
      return;
    }
    const Pm = Q.permian, uses = ['All', ...Q.uses.map(u => u[0])]; let use = 'All', all = false;
    el.innerHTML = `
      <div class="card"><h2>US gas pipelines: capacity and projects <span class="note">EIA project file of ${esc(Q.gas_released)}; state capacity at the end of ${Q.cap_year}</span></h2>${read(Q.read.NG)}
        <div class="geo-wrap"><div><svg class="geo-map" id="eiSmap"></svg><p class="note">Pipe capacity between states (line width, 1 Bcf/d and more). Orange: grew in the last five years. Hover for the pipelines.</p></div>
          <div><h3>Between regions, Bcf/d</h3><div style="max-height:380px;overflow:auto">${tbl(['From → to', `${Q.cap_year}`, '5-yr change'], Q.regions.map(r => `<tr><td class="l">${r.from} → ${r.to}</td><td>${n(r.cap, 1)}</td><td>${sg(r.chg5, 1)}</td></tr>`))}</div></div></div></div>
      <div class="grid g2" style="margin-top:12px"><div class="card"><h2>New capacity by start year <span class="note">Bcf/d</span></h2><div class="chart"><canvas id="eiGy"></canvas></div>
          <p class="note">Projects overlap where one line feeds another, so the sum overstates new gas. Earlier dates tend to slip.</p></div>
        <div class="card"><h2>What the projects serve <span class="note">Bcf/d</span></h2><div class="chart"><canvas id="eiGu"></canvas></div></div></div>
      ${Pm ? `<div class="card" style="margin-top:12px"><h2>Permian: pipe out against gas production</h2>${kpi([['Marketed gas now', n(Pm.now, 1) + ' Bcf/d'], [`EIA, end of ${Pm.end_m.slice(0, 4)}`, n(Pm.end, 1) + ' Bcf/d', sg(Pm.end - Pm.now, 1)]])}
        ${tbl(['Long-haul line', 'Status', 'Start', 'Bcf/d', 'Route', 'What it does'], Pm.projects.map(p => `<tr><td class="l"><b>${esc(p.name)}</b></td><td>${esc(p.status)}</td><td>${p.year || '–'}</td><td>${n(p.cap / 1000, 2)}</td><td>${p.from}${p.to !== p.from ? ' → ' + p.to : ''}</td><td class="l note" style="white-space:normal;min-width:220px">${esc(p.notes)}${p.notes.length >= 260 ? '…' : ''}</td></tr>`))}</div>` : ''}
      <div class="card" style="margin-top:12px"><h2>Border crossings <span class="note">exports in the latest three months to ${mm(Q.border[0] && Q.border[0].through)}</span></h2><div class="grid g2">${Q.border.map(b => `<div><h3>To ${b.to}: ${n(b.flow, 1)} Bcf/d, ${n(100 * b.flow / b.cap, 0)}% of ${n(b.cap, 1)} capacity <span class="note">year ago ${n(b.flow_ya, 1)}</span></h3>${tbl(['Crossing', 'Bcf/d'], b.top.map(x => `<tr><td class="l">${esc(x[0])}</td><td>${n(x[1], 2)}</td></tr>`))}</div>`).join('')}</div></div>
      <div class="card" style="margin-top:12px"><h2>Gas project list</h2><div class="mk-bar" id="eiUse"></div><div id="eiGt"></div></div>
      <div class="card" style="margin-top:12px"><h2>Natural gas liquids lines <span class="note">EIA liquids file of ${esc(Q.liq_released)}</span></h2><p>Gas can only be produced if its liquids have a way out, so these matter for wet-gas basins.</p>${liqTable(Q, ['HGL'])}</div>`;
    const list = () => {
      el.querySelector('#eiUse').innerHTML = uses.map(u => `<button data-u="${u}" class="${u === use ? 'on' : ''}">${u}</button>`).join('');
      el.querySelectorAll('#eiUse button').forEach(b => b.onclick = () => { use = b.dataset.u; list(); });
      const R = Q.gas.filter(p => use === 'All' || p.use === use), sh = all ? R : R.slice(0, 25);
      el.querySelector('#eiGt').innerHTML = tbl(['Project', 'Route', 'Status', 'Start', 'Bcf/d', 'Miles', 'Serves', 'What it does'], sh.map(p => `<tr><td class="l"><b>${esc(p.name)}</b><br><span class="note">${esc(p.op)}</span></td><td>${esc(p.from)}${p.to !== p.from ? ' → ' + esc(p.to) : ''}</td><td>${esc(p.status)}</td><td>${p.year || '–'}</td><td>${p.cap ? n(p.cap / 1000, 2) : '–'}</td><td>${n(p.miles, 0)}</td><td>${esc(p.use)}</td><td class="l note" style="white-space:normal;min-width:220px">${esc(p.notes)}${p.notes.length >= 260 ? '…' : ''}</td></tr>`))
        + (R.length > sh.length ? `<button class="btn" id="eiMore" style="margin-top:6px">Show all ${R.length}</button>` : '');
      const m = el.querySelector('#eiMore'); if (m) m.onclick = () => { all = true; list(); };
    };
    list();
    const Y = Q.years, HY = Q.history.filter(h => h[0] >= Y[0].year - 6 && h[0] < Y[0].year), labs = [...HY.map(h => h[0]), ...Y.map(y => y.year)], pad = HY.map(() => null);
    chart('eiGy', { type: 'bar', data: { labels: labs, datasets: [{ label: 'completed', data: [...HY.map(h => h[1]), ...Y.map(y => y.done)], backgroundColor: '#24402a' }, { label: 'being built', data: [...pad, ...Y.map(y => y.build)], backgroundColor: '#d68910' },
      { label: 'approved', data: [...pad, ...Y.map(y => y.approved)], backgroundColor: '#e6c48a' }, { label: 'applied or announced', data: [...pad, ...Y.map(y => y.other)], backgroundColor: '#dddcd6' }] }, options: { scales: { x: { stacked: true }, y: { stacked: true } } } });
    chart('eiGu', { type: 'bar', data: { labels: Q.uses.map(u => u[0]), datasets: [{ label: 'being built', data: Q.uses.map(u => u[2]), backgroundColor: '#d68910' }, { label: 'planned', data: Q.uses.map(u => +(u[1] - u[2]).toFixed(1)), backgroundColor: '#dddcd6' }] },
      options: { indexAxis: 'y', scales: { x: { stacked: true, grid: { color: '#eee' } }, y: { stacked: true, grid: { display: false } } } } });
    try { await EnergyGeo.ready(); const m = el.querySelector('#eiSmap'); if (m) stateMap(m, Q.states); } catch (e) { const m = el.querySelector('#eiSmap'); if (m) m.outerHTML = '<p class="note">Map libraries could not load.</p>'; }
  }
  return { production, lng, pipes, get };
})();
