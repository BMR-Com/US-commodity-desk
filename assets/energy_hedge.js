// Energy desk: "Producer hedging" and "Customer hedging" tabs (natural gas and crude oil sub-desks).
// Data: data/energy/hedging/hedging.json (models/energy_hedging.py from the hand-kept filing tables in
// data/energy/hedging/manual/). Same idea as the softs desk's hedge-book and consumer tabs.
const EnergyHedge = (() => {
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const n = (v, d = 2) => v == null || v === '' || isNaN(v) ? '–' : (+v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
  const sg = (v, d = 2) => v == null ? '–' : `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : ''}">${v > 0 ? '+' : ''}${n(v, d)}</span>`;
  const md = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\*(.+?)\*/g, '<i>$1</i>');
  function notes(txt) {   // small markdown subset: headings, bullets, paragraphs (tables shown as text)
    return String(txt || '').split('\n').map(l => {
      if (/^#{1,3} /.test(l)) return `<h3>${md(l.replace(/^#+ /, ''))}</h3>`;
      if (/^\s*- /.test(l)) return `<li>${md(l.replace(/^\s*- /, ''))}</li>`;
      if (/^\|/.test(l)) return /^\|[\s|-]+\|$/.test(l) ? '' : `<div class="note" style="font-family:monospace">${esc(l)}</div>`;
      return l.trim() ? `<p>${md(l)}</p>` : '';
    }).join('').replace(/(<li>.*?<\/li>)+/gs, m => `<ul class="read">${m}</ul>`);
  }
  const link = r => r.source_url ? `<a href="${esc(r.source_url)}" target="_blank" rel="noopener">${esc(r.filing || r.source || 'source')}</a>` : esc(r.filing || r.source || '');

  async function producers(el, mk) {
    const H = await getJSON('data/energy/hedging/hedging.json').catch(() => null);
    if (!H) { el.innerHTML = '<div class="card"><p class="note">Hedge-book data not built yet.</p></div>'; return; }
    const gas = mk === 'NG', K = gas ? H.gas : H.oil, st = H.strip[gas ? 'NG' : 'CL'], g = K.group, y = H.year;
    const unit = gas ? '$/MMBtu' : '$/bbl', vu = gas ? 'Bcf' : 'MMbbl';
    const cos = Object.entries(K.by_company).filter(([, a]) => (a.total_bcf ?? a.total_mmbbl) > 0)
      .sort((a, b) => (b[1].total_bcf ?? b[1].total_mmbbl) - (a[1].total_bcf ?? a[1].total_mmbbl));
    const tot = cos.reduce((s, [, a]) => s + (a.total_bcf ?? a.total_mmbbl), 0);
    const perDay = gas ? `${n(tot / 365, 1)} Bcf/d` : `${n(tot * 1000 / 365, 0)} kb/d`;
    const read = gas
      ? `The listed gas producers below have about <b>${n(tot / 1000, 2)} Tcf</b> (${perDay}) of ${y} Henry Hub hedged. Swaps average <b>$${n(g.swap_price)}</b> against a ${y} strip of <b>$${n(st?.avg, 3)}</b> (${st?.date}), so the swap book is ${sg(g.swap_vs_strip)} ${unit} in the money for producers (about $${n(Math.abs(g.mtm_musd) / 1000, 1)} bn on swaps alone). Collars: floor $${n(g.floor)}, ceiling $${n(g.ceiling)}. Producers are well protected below $3.20–3.50, so a low price does not force them to cut output quickly; above $4.50–5.00 a large part of their upside is sold, so producer hedge selling caps rallies in the deferred months.`
      : `The listed oil producers below have about <b>${n(tot, 0)} MMbbl</b> (${perDay}) of ${y} oil price hedges. Swaps average <b>$${n(g.swap_price)}</b> against a ${y} WTI strip of <b>$${n(st?.avg, 2)}</b> (${st?.date}), ${sg(g.swap_vs_strip)} $/bbl, so producers locked in less than today's curve; collars sit at $${n(g.floor)} floor / $${n(g.ceiling)} ceiling. Most floors are $50–65 (crash insurance), and the largest US producers (XOM, CVX, COP, EOG, APA, OXY for 2027) do not hedge, so most US oil supply is unhedged and responds to price.`;
    el.innerHTML = `<div class="card"><h2>${gas ? 'Natural gas' : 'Crude oil'} producers: ${y} hedge books <span class="note">Q3 2026 filings · built ${esc(H.generated)}</span></h2>
      <p>${read}</p>
      <div class="kpi-row" style="display:flex;flex-wrap:wrap;gap:18px;margin:8px 0">
        <div><div class="note">${y} hedged (listed)</div><b>${n(tot, gas ? 0 : 1)}</b> ${vu}</div>
        <div><div class="note">swaps (vol · avg)</div><b>${n(g.swap_vol, gas ? 0 : 1)}</b> ${vu} · <b>$${n(g.swap_price)}</b></div>
        <div><div class="note">collars (vol · floor/ceiling)</div><b>${n(g.collar_vol, gas ? 0 : 1)}</b> ${vu} · $${n(g.floor)}/$${n(g.ceiling)}</div>
        <div><div class="note">${y} strip (${st?.date || ''})</div><b>$${n(st?.avg, gas ? 3 : 2)}</b></div>
        <div><div class="note">swaps vs strip</div><b>${sg(g.swap_vs_strip)}</b> ${unit}</div></div></div>
      <div class="grid g2" style="margin-top:12px">
        <div class="card"><h2>${y} volume hedged by company <span class="note">${vu}</span></h2><div class="chart"><canvas id="ehVol"></canvas></div></div>
        <div class="card"><h2>Hedge prices vs the ${y} strip <span class="note">${unit}</span></h2><div class="chart"><canvas id="ehPx"></canvas></div>
          <p class="note">Bars: average swap, collar floor and ceiling. Line: ${y} strip average. ${gas ? 'The strip is winter-heavy (Jan ' + n(st?.months?.F, 3) + ', Apr ' + n(st?.months?.J, 3) + ', Dec ' + n(st?.months?.Z, 3) + ').' : ''}</p></div></div>
      <div class="card" style="margin-top:12px"><h2>By company, ${y}</h2><div class="tbl"><table>
        <tr><th class="l">Company</th><th>Swaps (${vu})</th><th>Swap ${unit}</th><th>Collars${gas ? '' : '/puts'} (${vu})</th><th>Floor</th><th>Ceiling</th><th>Sold put</th><th>Total</th><th>Swap vs strip</th></tr>
        ${cos.map(([t, a]) => `<tr><td class="l"><b>${esc(t)}</b> <span class="note">${esc(a.company)}${a.fiscal ? ' (fiscal Oct–Sep)' : ''}</span></td>
          <td>${n(a.swap_bcf ?? a.swap_mmbbl, gas ? 0 : 1)}</td><td>${a.swap_price != null ? n(a.swap_price) : '–'}</td>
          <td>${n((a.collar_bcf ?? a.collar_mmbbl) + (a.put_mmbbl || 0), gas ? 0 : 1)}</td><td>${a.floor != null ? n(a.floor) : a.put_strike != null ? n(a.put_strike) + ' <span class="note">puts</span>' : '–'}</td>
          <td>${a.ceiling != null ? n(a.ceiling) : a.put_strike != null ? '<span class="note">open</span>' : '–'}</td><td>${a.sold_put != null ? n(a.sold_put) : '–'}</td>
          <td><b>${n(a.total_bcf ?? a.total_mmbbl, gas ? 0 : 1)}</b></td><td>${a.swap_price != null && st ? sg(a.swap_price - st.avg) : '–'}</td></tr>`).join('')}</table></div>
        ${!gas && K.non_hedgers?.length ? `<p class="note"><b>No ${y} oil hedges disclosed:</b> ${K.non_hedgers.map(x => esc(x.ticker)).join(', ')}, plus OXY (2026 collar only). Diamondback hedges with puts only (upside open).</p>` : ''}
        ${gas ? '<p class="note">Expand Energy (the largest producer) gives only totals in its 10-Q (about 55% of 2027 hedged per its slides, secondary source), so it is not in the totals. EQT is buying Range; Devon now includes Coterra.</p>' : ''}
        <p class="note">${esc(H.method)}</p></div>
      <div class="card" style="margin-top:12px"><details><summary><b>All hedge rows with sources</b> (${K.rows.length} rows, every period and basis hedge)</summary><div class="tbl"><table>
        <tr><th class="l">Company</th><th class="l">Period</th><th class="l">Instrument</th>${gas ? '' : '<th class="l">Index</th>'}<th>Volume</th><th>Swap</th><th>Floor</th><th>Ceiling</th><th>Sold put</th><th class="l">As of · source</th><th class="l">Note</th></tr>
        ${K.rows.map(r => `<tr><td class="l">${esc(r.ticker)}</td><td class="l">${esc(r.period)}</td><td class="l">${esc(r.instrument)}</td>${gas ? '' : `<td class="l">${esc(r.index)}</td>`}
          <td>${gas ? `${esc(r.volume)} ${esc(r.volume_unit)}` : r.volume_bbl ? n(r.volume_bbl / 1e6, 2) + ' MMbbl' : r.volume_bpd ? n(+r.volume_bpd, 0) + ' b/d' : '–'}</td>
          <td>${esc(r.swap_price || '–')}</td><td>${esc(r.floor || '–')}</td><td>${esc(r.ceiling || '–')}</td><td>${esc(r.sold_put || '–')}</td>
          <td class="l">${esc(r.as_of)} · ${link(r)}${String(r.source_type).startsWith('secondary') ? ' <span class="note">(secondary)</span>' : ''}</td><td class="l note" style="max-width:300px">${esc(r.note)}</td></tr>`).join('')}</table></div></details>
        <details style="margin-top:8px"><summary><b>Company notes and changes since Q2</b></summary>${notes(H.notes[gas ? 'gas_producers' : 'oil_producers'])}</details></div>`;
    const lab = cos.map(([t]) => t.replace(/ \(.+\)/, ''));
    chart('ehVol', { type: 'bar', data: { labels: lab, datasets: [
      { label: 'swaps', data: cos.map(([, a]) => a.swap_bcf ?? a.swap_mmbbl), backgroundColor: '#2c6fbb' },
      { label: gas ? 'collars / three-ways' : 'collars / three-ways', data: cos.map(([, a]) => a.collar_bcf ?? a.collar_mmbbl), backgroundColor: '#d68910' },
      ...(gas ? [] : [{ label: 'puts only', data: cos.map(([, a]) => a.put_mmbbl || 0), backgroundColor: '#7a9a3a' }])] },
      options: { indexAxis: 'y', scales: { x: { stacked: true, title: { display: true, text: vu } }, y: { stacked: true } } } });
    chart('ehPx', { type: 'bar', data: { labels: lab, datasets: [
      { label: 'swap', data: cos.map(([, a]) => a.swap_price), backgroundColor: '#2c6fbb' },
      { label: 'floor', data: cos.map(([, a]) => a.floor ?? a.put_strike), backgroundColor: '#7a9a3a' },
      { label: 'ceiling', data: cos.map(([, a]) => a.ceiling), backgroundColor: '#d68910' },
      { type: 'line', label: `${y} strip`, data: cos.map(() => st?.avg), borderColor: '#c0392b', borderDash: [5, 3], pointRadius: 0, borderWidth: 2 }] },
      options: { scales: { y: { beginAtZero: false, title: { display: true, text: unit } } } } });
  }

  const ROLE_ORDER = { LNG: 1, 'utility (LDC)': 2, 'airline (with refinery)': 5, 'transport (rail)': 8, utility: 2, 'gas utility': 2, generator: 3, 'power generator': 3, industrial: 4, airline: 5, cruise: 6, refiner: 7, transport: 8 };
  async function customers(el, mk) {
    const H = await getJSON('data/energy/hedging/hedging.json').catch(() => null);
    if (!H) { el.innerHTML = '<div class="card"><p class="note">Hedge data not built yet.</p></div>'; return; }
    const gas = mk === 'NG';
    const isGas = r => /gas|lng|power|feedgas/i.test(r.commodity) || /LNG|utility|generator|industrial/i.test(r.role);
    const C = H.consumers.filter(r => gas ? isGas(r) : !isGas(r));
    const roles = [...new Set(C.map(r => r.role))].sort((a, b) => (ROLE_ORDER[a] || 9) - (ROLE_ORDER[b] || 9));
    const read = gas
      ? 'Gas buyers hedge little at fixed prices, and by design. LNG exporters (Cheniere, Venture Global) buy feedgas at the floating Henry Hub price and pass it through Henry Hub-indexed fees, so they are steady, price-insensitive buyers rather than hedgers. Utilities run regulator-approved programmes capped at roughly 20–50% of winter or annual volume and lean on storage, which is the highest pre-winter level since 2016. Generators hedge power output (Vistra ~98% of 2027, NRG 75–90%), so their gas burn shows up as ratable buying. Nobody on the buying side is visibly short and forced to chase, which is why squeezes this winter need weather, not hedging flow.'
      : 'US oil and fuel buyers are close to unhedged for 2027: Southwest ended its programme in 2025, American does not hedge, JetBlue had none at 30 September, United and Alaska disclose none, Delta relies on its refinery, Carnival does not hedge, and UPS, FedEx and Union Pacific use fuel surcharges. European airlines are 50–80% hedged for 2027 but only 25–40% for 2028, and they have been adding cover on dips at much higher prices. So the forward buying that meets producer selling comes mainly from European airlines and cruise lines; US consumers buy spot and pass costs on.';
    el.innerHTML = `<div class="card"><h2>${gas ? 'Natural gas buyers' : 'Oil and fuel buyers'}: how much is hedged <span class="note">company filings and calls · built ${esc(H.generated)}</span></h2><p>${read}</p></div>
      ${roles.map(role => `<div class="card" style="margin-top:12px"><h2>${esc(role[0].toUpperCase() + role.slice(1))}</h2><div class="tbl"><table>
        <tr><th class="l">Company</th><th class="l">Commodity</th><th class="l">Period</th><th class="l">Hedged</th><th class="l">Level</th><th class="l">Instrument</th><th class="l">Policy</th><th class="l">Change</th><th class="l">As of · source</th></tr>
        ${C.filter(r => r.role === role).map(r => `<tr><td class="l"><b>${esc(r.company)}</b> <span class="note">${esc(r.ticker)}</span></td><td class="l">${esc(r.commodity)}</td><td class="l">${esc(r.period)}</td>
          <td class="l"><b>${esc(r.pct_hedged || '–')}</b></td><td class="l">${esc(r.hedge_level || '–')} <span class="note">${esc(r.unit || '')}</span></td><td class="l note" style="max-width:200px">${esc(r.instrument)}</td>
          <td class="l note" style="max-width:320px">${esc(r.policy_summary)}</td><td class="l note">${esc(r.change_vs_prior || '')}</td>
          <td class="l">${esc(r.as_of)} · ${link(r)}${String(r.source_type).startsWith('secondary') ? ' <span class="note">(secondary)</span>' : ''}</td></tr>`).join('')}</table></div></div>`).join('')}
      <div class="card" style="margin-top:12px"><details><summary><b>Notes, takeaways and gaps</b></summary>${notes(H.notes.consumers)}</details></div>`;
  }
  return { producers, customers };
})();
