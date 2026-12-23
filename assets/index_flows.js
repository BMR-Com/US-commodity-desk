/* Index flows tab, shared by the commodity desk and the softs desk. Data: data/index_flows/index_flows.json (models/index_flows.py).
   Opens on the view of the season: rebalance estimate (Nov to third week of Jan), estimate against actual, positions and weights (Feb to Oct). */
const IndexFlows = (() => {
  const URL = 'data/index_flows/index_flows.json?v=' + Math.floor(Date.now() / 9e5);
  const NAMES = { estimate: 'Rebalance estimate', actual: 'Estimate against actual', positions: 'Positions and weights' };
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  let J = null, view = null, box = null, groups = [], focus = null, pick = null;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const num = (v, d = 0) => v == null || isNaN(v) ? '–' : (v < 0 && Math.abs(v) >= 0.5 / 10 ** d ? '−' : '') + Math.abs(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sig = (v, d = 0) => v == null || isNaN(v) ? '–' : (v > 0 && Math.abs(v) >= 0.5 / 10 ** d ? '+' : '') + num(v, d);
  const dm = (s, long) => { const m = MONTHS[+s.slice(5, 7) - 1]; return `${+s.slice(8, 10)} ${long ? m : m.slice(0, 3)}`; };
  const list = a => a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a.at(-1);
  const col = v => v > 0 ? 'ix-b' : v < 0 ? 'ix-s' : '';
  const kpi = (l, v, s) => `<div class="card kpi"><div class="lbl">${l}</div><div class="val">${v}</div><div class="sub">${s}</div></div>`;
  const css = `.ix{max-width:1280px;margin:0 auto;padding:12px 16px}.ix>.card,.ix>.grid{margin-top:12px}.ix-b{color:#1f5a9e}.ix-s{color:#b3261e}
    .ix-row{display:grid;grid-template-columns:118px minmax(0,1fr) 132px;gap:8px;align-items:center;min-height:23px;font-size:12.5px}.ix-row>:last-child{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
    .ix-t{position:relative;height:16px;background:linear-gradient(#d9d9d3,#d9d9d3) 50% 0/1px 100% no-repeat}.ix-t.zero{background-position:0 0}.ix-t i{position:absolute;top:2px;height:12px;border-radius:2px}
    .ix-t b{position:absolute;top:50%;width:11px;height:11px;margin:-5.5px 0 0 -5.5px;border-radius:50%}.ix-t u{position:absolute;top:50%;height:2px;margin-top:-1px;background:#c9c9c3}
    .ix-h{font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;margin:9px 0 2px}.ix-row.f>:first-child{font-weight:600}
    .ix-key{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:#444;margin:2px 0 6px}.ix-key i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:5px;vertical-align:-1px;box-sizing:border-box}
    .ix table td{font-variant-numeric:tabular-nums}.ix tr.g td{background:#f0f6f1;font-weight:600;color:var(--acc)}.ix tr.f td:first-child{font-weight:600}.ix .kpi .val{font-size:20px}
    @media (max-width:600px){.ix{padding:8px}.ix .g4,.ix .g3{grid-template-columns:1fr 1fr;gap:8px}.ix .kpi{padding:9px 11px}.ix .kpi .val{font-size:17px}.ix-row{grid-template-columns:92px minmax(0,1fr) 96px;gap:6px;font-size:12px}.ix-row .w{display:none}}`;

  // rows in the desk's group order; the desk's own markets first
  const ordered = rows => groups.flatMap(g => rows.filter(r => r.group === g));
  const grouped = (rows, cols, tr) => groups.map(g => { const x = rows.filter(r => r.group === g); return x.length ? `<tr class="g"><td colspan="${cols}">${esc(g)}</td></tr>` + x.map(r => `<tr${g === focus ? ' class="f"' : ''}>${tr(r)}</tr>`).join('') : ''; }).join('');
  const lanes = (rows, row) => groups.map(g => { const x = rows.filter(r => r.group === g); return x.length ? `<div class="ix-h">${esc(g)}</div>` + x.map(r => `<div class="ix-row${g === focus ? ' f' : ''}"><span>${esc(r.name)}</span>${row(r)}</div>`).join('') : ''; }).join('');
  const picker = (id, rows) => `<select id="${id}" aria-label="Market">${groups.map(g => { const x = rows.filter(r => r.group === g); return x.length ? `<optgroup label="${esc(g)}">${x.map(r => `<option value="${r.sym}"${r.sym === pick ? ' selected' : ''}>${esc(r.name)}</option>`).join('')}</optgroup>` : ''; }).join('')}</select>`;
  function line(id, dates, vals, label, unit, colour) {
    if (!window.Chart || !document.getElementById(id)) return;
    chart(id, { type: 'line', data: { labels: dates, datasets: [{ label, data: vals, borderColor: colour, borderWidth: 2, pointRadius: 0, pointHoverRadius: 4, tension: 0 }] },
      options: { plugins: { legend: { display: false }, tooltip: { callbacks: { title: c => { const d = dates[c[0].dataIndex]; return `${dm(d, true)} ${d.slice(0, 4)}`; }, label: c => `${label}: ${unit === '$bn' ? '$' + num(c.parsed.y, 1) + 'bn' : num(c.parsed.y) + ' lots'}` } } },
        scales: { x: { ticks: { autoSkip: false, callback: (_, i) => dates.length > 120 ? (i && dates[i].slice(0, 4) !== dates[i - 1].slice(0, 4) ? dates[i].slice(0, 4) : undefined) : i % Math.ceil(dates.length / 6) ? undefined : dm(dates[i]) } }, y: { ticks: { callback: v => unit === '$bn' ? '$' + num(v) + 'bn' : num(v) } } } } });
  }

  // ---------------------------------------------------------------- November to the third week of January
  function estimate() {
    const E = J.estimate, days = E.trade_days, rows = ordered(E.rows), top = Math.max(...rows.map(r => Math.abs(r.pct_day || 0)), 0.1), A = J.actual, P = J.path;
    const bar = r => { const w = 50 * Math.abs(r.pct_day || 0) / top; return `<span class="ix-t"><i style="${r.pct_day < 0 ? 'right' : 'left'}:50%;width:${w.toFixed(1)}%;background:${r.pct_day < 0 ? '#b3261e' : '#2c6fbb'}"></i></span><span class="${col(r.lots)}"><b>${r.pct_day == null ? '–' : sig(r.pct_day, 1) + '%'}</b><span class="w" style="color:var(--muted)"> ${sig(r.per_day)}</span></span>`; };
    const done = A && A.reports.length && A.year === E.year ? `<div class="card"><h2>Done so far: index positions of ${dm(A.reports.at(-1), true)}</h2><div class="tbl"><table><tr><th>Market</th><th>Estimate, lots</th><th>Change since ${dm(A.base)}</th><th>Done</th><th>Due by then</th></tr>
      ${ordered(A.rows).map(r => `<tr><td>${esc(r.name)}</td><td>${sig(r.estimate)}</td><td class="${col(r.actual)}"><b>${sig(r.actual)}</b></td><td>${Math.abs(r.estimate) >= 1000 ? num(100 * r.actual / r.estimate) + '%' : '–'}</td><td>${A.due.at(-1)}%</td></tr>`).join('')}</table></div>
      <p class="note">CFTC index trader positions, farm markets only. Other index buying and selling is in these numbers too.</p></div>` : '';
    const html = `<div class="grid g4">
        ${kpi('Index money', `$${num(E.total)}bn`, `$${num(E.bcom)}bn on BCOM, $${num(E.gsci)}bn on S&amp;P GSCI`)}
        ${kpi(`To trade in January ${E.year}`, `$${num(E.each_way, 1)}bn each way`, 'bought and sold, both indices together')}
        ${kpi('Trade days', `${+days[0].slice(8)}–${dm(days.at(-1))}`, `closes of ${list(days.map(d => String(+d.slice(8))))} January, a fifth a day`)}
        ${kpi('BCOM quantities fix', dm(E.fix_day), E.fixed ? 'fixed at that day\'s settlements; the estimate no longer moves' : 'at that day\'s settlements; lots move with prices until then')}</div>
      ${done}
      <div class="card"><h2>Rebalance lots a day against average daily volume</h2><p class="note">Lots each day over the five trade days, as a share of the market's average daily volume. Blue buys, red sells.</p>${lanes(E.rows, bar)}</div>
      <div class="card"><h2>January ${E.year} index rebalance: estimate by market</h2><div class="tbl"><table><tr><th>Market</th><th>Lots, five days</th><th>Lots a day</th><th>Average daily volume</th><th>% of daily volume</th><th>Range, five days</th><th>$ million</th><th>BCOM weight now</th><th>${E.year} target</th><th>GSCI quantity</th></tr>
        ${grouped(E.rows, 10, r => `<td>${esc(r.name)}</td><td class="${col(r.lots)}"><b>${sig(r.lots)}</b></td><td class="${col(r.lots)}">${sig(r.per_day)}</td><td>${num(r.adv)}</td><td>${r.pct_day == null ? '–' : sig(r.pct_day, 1) + '%'}</td><td>${sig(r.low)} to ${sig(r.high)}</td><td>${sig(r.usd_m)}</td><td>${r.bcom_now == null ? '–' : num(r.bcom_now, 2) + '%'}</td><td>${r.bcom_target == null ? '–' : num(r.bcom_target, 2) + '%'}</td><td>${r.gsci_qty == null ? '–' : sig(r.gsci_qty, 1) + '%'}</td>`)}</table></div>
        <p class="note">+ buy, − sell. Prices to ${dm(E.asof, true)}, index positions as of ${dm(E.report, true)}. Net change across contract months; BCOM and S&amp;P GSCI together. Daily volume is the average of the last 60 trading days, all months; LME volume is the third-quarter 2026 average.${E.gsci_new ? '' : ` S&amp;P GSCI quantities for ${E.year} are not announced yet, so only BCOM changes are in.`}${J.proxy.length ? ` No fresh price for ${esc(list(J.proxy))}: moved with a related market.` : ''}</p></div>
      ${P && P.dates.length > 3 ? `<div class="card"><h2>How the estimate has moved</h2><div class="ctrls">${picker('ixPick', E.rows)}<span class="note" id="ixPathNote"></span></div><div class="chart short"><canvas id="ixPath"></canvas></div></div>` : ''}`;
    return [html, () => {
      const draw = () => { const v = P.lots[pick], m = E.rows.find(r => r.sym === pick); line('ixPath', P.dates, v, m.name, 'lots', '#2c6fbb'); $('#ixPathNote').textContent = `Five-day lots, daily since ${dm(P.dates[0], true)}: ${sig(v[0])} then, ${sig(v.at(-1))} now`; };
      const s = $('#ixPick'); if (!s) return; s.onchange = () => { pick = s.value; draw(); }; draw();
    }];
  }

  // ---------------------------------------------------------------- after the rebalance
  function actual() {
    const A = J.actual, rows = ordered(A.rows), top = Math.max(...rows.flatMap(r => [Math.abs(r.usd_est), Math.abs(r.usd_act)]), 1), x = v => 50 + 48 * v / top, last = A.reports.at(-1);
    const full = A.reports.findIndex((d, i) => A.due[i] >= 100), show = [...new Set([...A.reports.map((_, i) => i).filter(i => A.due[i] < 100).slice(-2), full, A.reports.length - 1])].filter(i => i >= 0);
    const lane = r => { const a = x(r.usd_est), b = x(r.usd_act); return `<span class="ix-t"><u style="left:${Math.min(a, b).toFixed(1)}%;width:${Math.abs(a - b).toFixed(1)}%"></u><b style="left:${a.toFixed(1)}%;border:2px solid #2c6fbb;background:#fff"></b><b style="left:${b.toFixed(1)}%;background:#1a1a1a"></b></span><span>${sig(r.usd_est)} <span class="w" style="color:var(--muted)">est.</span> / <b>${sig(r.usd_act)}</b></span>`; };
    return [`<div class="grid g3">
        ${kpi('Direction right', `${A.right} of ${A.of}`, 'farm markets with an estimate of 1,000 lots or more')}
        ${kpi('Index positions as of', dm(last), `change since ${dm(A.base, true)}, the last report before trading`)}
        ${kpi('Trade days', `${+A.trade_days[0].slice(8)}–${dm(A.trade_days.at(-1))}`, `${Math.min(A.due.at(-1), 100) / 20} of 5 done by that report`)}</div>
      <div class="card"><h2>January ${A.year} index rebalance: estimate against actual, $ million</h2><div class="ix-key"><span><i style="border:2px solid #2c6fbb;background:#fff"></i>Estimate</span><span><i style="background:#1a1a1a"></i>Actual change in index positions</span></div>${lanes(A.rows, lane)}</div>
      <div class="card"><h2>Estimate against actual, lots</h2><div class="tbl"><table><tr><th>Market</th><th>Estimate</th><th>Actual</th><th>Actual less estimate</th><th>Actual ÷ estimate</th>${show.map(i => `<th>By ${dm(A.reports[i])}</th>`).join('')}</tr>
        ${grouped(A.rows, 5 + show.length, r => `<td>${esc(r.name)}</td><td>${sig(r.estimate)}</td><td class="${col(r.actual)}"><b>${sig(r.actual)}</b></td><td>${sig(r.actual - r.estimate)}</td><td>${Math.abs(r.estimate) >= 1000 ? num(r.actual / r.estimate, 2) : '–'}</td>${show.map(i => `<td>${sig(r.path[i])}</td>`).join('')}`)}</table></div>
        <p class="note">Estimate fixed at the settlements of the day the new BCOM quantities were set. Actual: change in CFTC index trader net positions, up to three weeks from the last report before trading; it also holds any other index buying and selling in that time. The CFTC publishes index positions for farm markets only, so energy and metals cannot be compared.</p></div>`, null];
  }

  // ---------------------------------------------------------------- February to October
  function positions() {
    const P = J.positions, H = J.history, rows = ordered(P.rows), top = 1.05 * Math.max(...rows.flatMap(r => [r.held, r.bcom_target || 0, r.gsci_target || 0]));
    const at = v => (100 * v / top).toFixed(1), i0 = H.money.dates.findLastIndex(d => d <= P.month_ago), was = i0 >= 0 ? H.money.total[i0] : null, now = H.money.total.at(-1);
    const lane = r => `<span class="ix-t zero">${r.bcom_target == null ? '' : `<b style="left:${at(r.bcom_target)}%;border:2.5px solid #2c6fbb;background:#fff" title="BCOM target ${num(r.bcom_target, 2)}%"></b>`}${r.gsci_target == null ? '' : `<b style="left:${at(r.gsci_target)}%;border:2.5px solid #d68910;background:#fff;border-radius:2px;transform:rotate(45deg) scale(.85)" title="S&amp;P GSCI target ${num(r.gsci_target, 2)}%"></b>`}<b style="left:${at(r.held)}%;background:#1a1a1a" title="Held ${num(r.held, 2)}%"></b></span><span><b>${num(r.held, 1)}%</b><span class="w" style="color:var(--muted)"> held</span></span>`;
    if (!rows.some(r => r.sym === pick)) pick = rows[0].sym;
    return [`<div class="grid g4">
        ${kpi('Total index money', `$${num(P.total)}bn`, was ? `estimate; ${sig(100 * (now / was - 1))}% in the four weeks to ${dm(P.report, true)}` : 'estimate')}
        ${kpi('On BCOM', `$${num(P.bcom)}bn`, 'estimate')}${kpi('On S&amp;P GSCI', `$${num(P.gsci)}bn`, 'estimate')}
        ${kpi('In farm markets', `$${num(P.ags_usd, 1)}bn`, `net index positions of ${dm(P.report, true)}; the part the CFTC publishes`)}</div>
      <div class="card"><h2>Weight held against each index's target</h2><p class="note">Share of all index money held in each farm market, against its ${P.target_year} weight in BCOM and in S&amp;P GSCI.</p><div class="ix-key"><span><i style="background:#1a1a1a"></i>Held</span><span><i style="border:2.5px solid #2c6fbb"></i>BCOM target</span><span><i style="border:2.5px solid #d68910;border-radius:2px;transform:rotate(45deg) scale(.85)"></i>S&amp;P GSCI target</span></div>${lanes(P.rows, lane)}</div>
      <div class="card"><h2>Index positions and weights by market</h2><div class="tbl"><table><tr><th>Market</th><th>Net lots</th><th>One week</th><th>Four weeks</th><th>% of OI</th><th>$ billion</th><th>Weight held</th><th>BCOM now</th><th>BCOM target</th><th>GSCI now</th><th>GSCI target</th><th>Over / under</th></tr>
        ${grouped(P.rows, 12, r => { const p = v => v == null ? '–' : num(v, 2) + '%'; return `<td>${esc(r.name)}</td><td><b>${num(r.net)}</b></td><td class="${col(r.chg1)}">${sig(r.chg1)}</td><td class="${col(r.chg4)}">${sig(r.chg4)}</td><td>${num(r.pct_oi, 1)}%</td><td>${num(r.usd_bn, 2)}</td><td><b>${p(r.held)}</b></td><td>${p(r.bcom_now)}</td><td>${p(r.bcom_target)}</td><td>${p(r.gsci_now)}</td><td>${p(r.gsci_target)}</td><td class="${col(r.over)}">${sig(r.over, 2)}</td>`; })}</table></div>
        <p class="note">Positions as of ${dm(P.report, true)} (CFTC), valued at ${dm(P.asof, true)} settlements. Changes compare with ${dm(P.week_ago)} and ${dm(P.month_ago)}. Weight held: the market's index position as a share of total index money. Now: the index's weight at current prices. Targets are for ${P.target_year}; the S&amp;P GSCI ones are S&amp;P's reference weights. Over / under: weight held, in points above or below what the two indices together would hold today. OI: open interest. The CFTC does not publish index positions for energy and metals.</p></div>
      <div class="grid g2"><div class="card"><h2>Total index money, estimate</h2><div class="chart short"><canvas id="ixMoney"></canvas></div><p class="note">$ billion, BCOM and S&amp;P GSCI together, at each CFTC report since 2020.</p></div>
        <div class="card"><h2>Net index position</h2><div class="ctrls">${picker('ixPick', P.rows)}</div><div class="chart short"><canvas id="ixPos"></canvas></div><p class="note">Lots, CFTC index traders, long less short, one reading a week since 2020.</p></div></div>`,
    () => {
      line('ixMoney', H.money.dates, H.money.total, 'Index money', '$bn', '#1a1a1a');
      const s = $('#ixPick'), draw = () => line('ixPos', H.positions.dates, H.positions.net[pick], P.rows.find(r => r.sym === pick).name, 'lots', '#2c6fbb'); s.onchange = () => { pick = s.value; draw(); }; draw();
    }];
  }

  function render() {
    const have = Object.keys(NAMES).filter(k => k === 'estimate' ? J.estimate && J.view !== 'positions' : k === 'actual' ? J.actual && J.view !== 'estimate' : J.positions);
    if (!have.includes(view)) view = have.includes(J.view) ? J.view : have.at(-1);
    const [html, after] = { estimate, actual, positions }[view](), src = Object.entries(J.sources || {}).map(([n, u]) => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(n)} weights</a>`);
    box.innerHTML = `<style>${css}</style><div class="ix"><div class="ctrls" style="margin:0" role="group" aria-label="View">${have.map(k => `<button class="btn${k === view ? ' on' : ''}" data-ix="${k}">${NAMES[k]}</button>`).join('')}</div>
      ${J.missing_weights ? `<div class="callout">The ${J.missing_weights} index weights are not on the desk yet. The rebalance estimate starts when they are loaded.</div>` : ''}${html}
      <p class="note" style="margin:12px 2px 0">Inputs: CFTC index trader positions, BCOM target weights and multipliers, S&amp;P GSCI contract production weights, futures settlements and volume. ${src.join(' · ')}. Built ${esc(J.generated)}. Index money and lots are estimates. Research only, not investment advice.</p></div>`;
    box.querySelectorAll('[data-ix]').forEach(b => b.onclick = () => { view = b.dataset.ix; history.replaceState(null, '', '#flows/' + view); render(); });
    if (after) after();
  }

  async function show(sel, opt = {}) {
    box = document.querySelector(sel); groups = opt.groups || ['Grains & oilseeds', 'Livestock', 'Softs', 'Energy', 'Metals']; focus = opt.focus || null;
    if (!J) J = await fetch(URL).then(r => r.ok ? r.json() : null).catch(() => null);
    if (!J) { box.innerHTML = '<div class="card"><p class="note">Index flows are not built yet.</p></div>'; return; }
    pick = pick || opt.pick || 'CT'; const h = (location.hash.match(/^#flows\/(\w+)/) || [])[1];
    view = NAMES[h] ? h : view; if (!location.hash.startsWith('#flows')) history.replaceState(null, '', '#flows');
    render();
  }
  return { show };
})();
