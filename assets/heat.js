// Brazil heat and dryness, shared by both desks (keep the two copies identical): the front-page card and the block on weather tabs.
// Data: DESK.heat (data/.../heat.json from models/brazil_heat.py). Shown December to February while the file is fresh.
const Heat = (() => {
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const G = { real: 'Real', watch: 'Watch', small: 'Small so far' };
  const load = async () => { const d = await getJSON(DESK.heat.url).catch(() => null); if (!d || !d.verdicts) return null;
    return (Date.now() - Date.parse(d.built)) / 864e5 > 6 || ![11, 0, 1].includes(new Date().getUTCMonth()) ? null : d; };
  const list = (V, link) => `<div class="ht">${V.map(v => `<div class="ht-r"><div class="ht-n">${Shell.tick(v.sym)}<b>${esc(v.name)}</b><span class="ht-g ${v.grade}">${G[v.grade]}</span></div>
      <div class="ht-v"><b>${esc(v.num)}</b><span>${esc(v.sub)}</span></div><p>${esc(v.t)}${link && DESK.heat.tabs[v.sym] ? ` <a href="${DESK.heat.tabs[v.sym]}">Detail</a>` : ''}</p></div>`).join('')}</div>`;
  async function card() { const d = await load(); return d ? `<div class="card"><h2>${esc(d.title)}: what it does to each crop</h2><p>${esc(d.lead)}</p>${list(d.verdicts, true)}</div>` : ''; }

  async function mount(host, sym) {
    if (!host) return; const d = await load(); if (!d || !document.contains(host)) return;
    const V = sym ? d.verdicts.filter(v => v.sym === sym) : d.verdicts, A = sym && d.belts ? d.areas.filter(a => a.sym === sym) : d.areas, B = d.belts ? d.belts[sym] : d.belt; if (!V.length || !A.length || !B) return;
    const Y = Object.keys(B), v = Y.map(k => B[k]), id = 'cHeat' + (sym || ''), n = Y.length, past = v.slice(0, -1), avg = past.reduce((a, b) => a + b, 0) / past.length;
    const rk = a => a.rank === 1 ? `hottest of ${a.n}` : a.rank === 2 ? `2nd hottest of ${a.n}` : a.rank === 3 ? `3rd hottest of ${a.n}` : a.rank > a.n / 2 ? 'not unusual' : `${a.rank}th hottest of ${a.n}`;
    const so = A.some(a => a.sofar != null);
    host.innerHTML = `<div class="card"><h2>${esc(d.title)}: what it does to ${sym ? 'the crop' : 'each crop'}</h2>${sym ? '' : `<p>${esc(d.lead)}</p>`}${list(V)}
      <div class="grid g2 ht-c"><div><h3>Average afternoon high, ${esc(range(d))}, each season</h3><div class="chart" style="height:230px"><canvas id="${id}"></canvas></div></div>
      <div><h3>By growing area</h3><div class="tbl"><table class="plain"><thead><tr><th class="l">Area</th><th>High, °C</th><th>Usual</th><th class="l">Rank</th><th>Rain, mm</th><th>Usual</th>${so ? '<th>Since 1 Dec</th><th>Usual</th>' : ''}</tr></thead><tbody>
        ${A.map(a => `<tr><td class="l">${esc(a.area)}${a.share ? ` <span class="note">${a.share}%</span>` : ''}</td><td><b>${fmt(a.t, 1)}</b></td><td>${fmt(a.t_n, 1)}</td><td class="l nw">${rk(a)}</td><td class="${a.r < .6 * a.r_n ? 'dn' : ''}">${a.r}</td><td>${a.r_n}</td>${so ? `<td class="${a.sofar < .6 * a.sofar_n ? 'dn' : ''}">${a.sofar}</td><td>${a.sofar_n}</td>` : ''}</tr>`).join('')}</tbody></table></div></div></div>
      ${d.limits && sym === 'KC' ? `<h3 style="margin-top:14px">How close to the damage line</h3><p>${esc(d.limits.t)}</p><div class="tbl"><table class="plain"><thead><tr><th class="l">Area</th><th>Days at 34°C or more since 1 Oct</th><th>Usual</th><th>Longest run, days</th><th class="l">Longest before</th><th>Highest, °C</th><th>Days at 37°C or more</th></tr></thead><tbody>
        ${d.limits.rows.map(r => `<tr><td class="l">${esc(r.area)}</td><td><b>${r.d34}</b></td><td>${r.d34_n}</td><td>${r.run}</td><td class="l">${r.run_max ? `${r.run_max} (${r.run_y - 1}/${String(r.run_y).slice(2)})` : '–'}</td><td>${fmt(r.max, 1)}</td><td>${r.d37}</td></tr>`).join('')}</tbody></table></div><p class="keep">${esc(d.limits.n)}</p>` : ''}
      <p class="note">${esc(d.miss)} Days after ${esc(day(d.observed_to))} are forecasts.${A.some(a => a.share) ? ' Shares are of the soybean crop.' : ''} Inputs: ${esc(d.vars[0].toLowerCase() + d.vars.slice(1))}</p></div>`;
    chart(id, { type: 'line', data: { labels: Y, datasets: [
      { label: 'Each season', data: v.map((x, i) => i < n - 1 ? x : null), borderColor: '#8a8f86', backgroundColor: '#8a8f86', borderWidth: 1.4, pointRadius: 2.5 },
      { label: 'This season', data: v.map((x, i) => i === n - 1 ? x : null), borderColor: '#b3261e', backgroundColor: '#b3261e', showLine: false, pointRadius: 6 },
      { label: 'Average', data: v.map(() => +avg.toFixed(1)), borderColor: '#8a8f86', borderDash: [4, 4], borderWidth: 1.2, pointRadius: 0 }] },
      options: { interaction: { mode: 'nearest', axis: 'x', intersect: false }, scales: { y: { grace: '12%', title: { display: true, text: '°C' } } }, plugins: { tooltip: { filter: i => i.raw != null } } } });
  }
  // tab modules may redraw after late loads, so the block is put back until things settle (same pattern as Enso.strip)
  function strip(el, tab) {
    if (!el) return; el.dataset.heat = tab; const m = Object.entries((DESK.heat || {}).tabs || {}).filter(([, h]) => h === '#' + tab).map(([k]) => k); if (!m.length) return;
    const sym = m.length > 1 ? '' : m[0], t0 = Date.now();
    load().then(d => { if (!d) return; const put = () => { if (el.dataset.heat !== tab) return;
      if (!el.querySelector('.heat-b') && el.querySelector('.card') && !/^\s*Loading/.test(el.textContent)) { const b = document.createElement('div'); b.className = 'heat-b'; b.style.marginBottom = '14px'; el.prepend(b); mount(b, sym); }
      if (Date.now() - t0 < 15000 && el.isConnected) setTimeout(put, 400); }; put(); });
  }
  const M = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], day = x => `${+x.slice(8)} ${M[+x.slice(5, 7) - 1]}`, range = d => `${day(d.from)} to ${day(d.to)}`;
  return { card, mount, strip };
})();
