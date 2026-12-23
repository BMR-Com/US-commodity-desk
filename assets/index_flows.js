/* Index flows tab, shared by the commodity desk and the softs desk. Data: data/index_flows/index_flows.json (models/index_flows.py).
   Opens on the view of the season: rebalance estimate (Nov to third week of Jan), estimate against actual, positions and weights (Feb to Oct).
   Every view starts with a summary written from the numbers (the desk's own group where one is set, softs, else all markets), shows the lots each index's
   money needs against what index traders hold, and ends with both indices' weights for the last two years. */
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
  const usd = v => { const a = Math.abs(v); return a >= 995 ? `$${num(a / 1000, 1)}bn` : `$${num(a)}m`; }, susd = v => (Math.round(v) > 0 ? '+' : Math.round(v) < 0 ? '−\u2060' : '') + usd(v);
  const low = n => /^(WTI|Brent|RBOB|ULSD|KC|Chicago)/.test(n) ? n : n[0].toLowerCase() + n.slice(1), cap = t => t[0].toUpperCase() + t.slice(1), sum = a => a.reduce((x, y) => x + y, 0);
  const by = (rows, f) => rows.filter(r => f(r) != null).sort((a, b) => Math.abs(f(b)) - Math.abs(f(a))), BUY = '#2c6fbb', SELL = '#b3261e', BCO = '#14905f', GSC = '#7c5cbf';
  const kpi = (l, v, s) => `<div class="card kpi"><div class="lbl">${l}</div><div class="val">${v}</div><div class="sub">${s}</div></div>`;
  const css = `.ix{max-width:1280px;margin:0 auto;padding:12px 16px}.ix>.card,.ix>.grid{margin-top:12px}.ix-b{color:#1f5a9e}.ix-s{color:#b3261e}
    .ix-row{display:grid;grid-template-columns:118px minmax(0,1fr) 132px;gap:8px;align-items:center;min-height:23px;font-size:12.5px}.ix-row>:last-child{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
    .ix-t{position:relative;height:16px;background:linear-gradient(#d9d9d3,#d9d9d3) 50% 0/1px 100% no-repeat}.ix-t.zero{background-position:0 0}.ix-t i{position:absolute;top:2px;height:12px;border-radius:2px}
    .ix-t b{position:absolute;top:50%;width:11px;height:11px;margin:-5.5px 0 0 -5.5px;border-radius:50%}.ix-t u{position:absolute;top:50%;height:2px;margin-top:-1px;background:#c9c9c3}
    .ix-h{font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;margin:9px 0 2px}.ix-row.f>:first-child{font-weight:600}
    .ix-key{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:#444;margin:2px 0 6px}.ix-key i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:5px;vertical-align:-1px;box-sizing:border-box}
    .ix-t b.o{border:2px solid #fff;box-sizing:content-box;margin:-7.5px 0 0 -7.5px;background:#1a1a1a}.ix-row.nd{grid-template-columns:118px minmax(0,1fr) 150px}
    .ix table.two th{text-align:right}.ix table.two th:first-child{text-align:left}.ix table.two th.c{text-align:center;border-bottom:2px solid var(--c)}.ix table.two .bl{border-left:1px solid var(--line)}.ix .fix td:first-child,.ix .fix th:first-child{position:sticky;left:0;background:#fff;z-index:1}.ix .fix tr.g td:first-child{background:#f0f6f1}
    .ix table td{font-variant-numeric:tabular-nums}.ix tr.g td{background:#f0f6f1;font-weight:600;color:var(--acc)}.ix tr.f td:first-child{font-weight:600}.ix .kpi .val{font-size:20px}
    .ix-lead{font-size:15px;line-height:1.5;margin:2px 0 0!important;color:var(--ink)!important;max-width:88ch}.ix-say{margin:10px 0 0;padding-left:18px;font-size:13.5px;line-height:1.5;max-width:100ch}.ix-say li{margin:4px 0}
    .ix-tiles{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));gap:10px;margin-top:12px}.ix-tile{border:1px solid var(--line);border-top:3px solid var(--c);border-radius:8px;padding:8px 11px 9px;font-size:12px}
    .ix-tile .h{display:flex;justify-content:space-between;align-items:baseline;gap:6px;font-size:13px}.ix-tile .h span{font-size:11px;font-weight:700;color:var(--c);white-space:nowrap}.ix-tile .v{font-size:19px;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.3}.ix-tile .v small{font-size:12px;font-weight:400;color:#444}
    .ix-tile .k{display:flex;justify-content:space-between;gap:6px;margin-top:6px}.ix-tile .k b,.ix-tile .d b{font-variant-numeric:tabular-nums}.ix-tile .s{color:var(--muted);margin-top:4px}
    .ix-g{display:block;position:relative;height:10px;margin:3px -2px 0 0;background:repeating-linear-gradient(90deg,#e6e6e0 0 calc(10% - 2px),transparent calc(10% - 2px) 10%)}.ix-g i{position:absolute;inset:0;background:repeating-linear-gradient(90deg,var(--c) 0 calc(10% - 2px),transparent calc(10% - 2px) 10%);clip-path:inset(0 calc(100% - var(--v)*10%) 0 0)}
    .ix-2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px 30px;margin-top:6px}.ix-ph{display:flex;justify-content:space-between;align-items:baseline;border-bottom:2px solid var(--c);padding-bottom:3px;font-size:13.5px}.ix-ph span{font-size:17px;font-weight:600;color:var(--c)}
    .ix-pr{--p:8.4px;display:grid;grid-template-columns:106px minmax(0,1fr) 62px 60px 76px;gap:8px;align-items:center;min-height:25px;border-bottom:1px solid var(--line);font-size:12.5px;font-variant-numeric:tabular-nums}.ix-pr>span{text-align:right;white-space:nowrap}.ix-pr>span:first-child{text-align:left}.ix-pr.f>span:first-child{font-weight:600}
    .ix-pr>.t{padding:2px 5px;border-radius:3px}.ix-pr .m{display:flex;align-items:center;justify-content:space-between;gap:6px}.ix-pr .m b{font-weight:600}.ix-pr .m i{flex:none;height:11px;width:calc(var(--n)*var(--p));background:repeating-linear-gradient(90deg,var(--c) 0 calc(var(--p) - 1.6px),transparent calc(var(--p) - 1.6px) var(--p))}
    .ix-pr.hd{font-size:10.5px;color:var(--muted);text-transform:uppercase;letter-spacing:.03em;line-height:1.2;padding:4px 0}.ix-pr.hd>span{white-space:normal}.ix .n{display:none}
    @media (max-width:900px){.ix-2{grid-template-columns:minmax(0,1fr)}.ix-tiles{grid-template-columns:repeat(min(var(--n),3),minmax(0,1fr))}}
    @media (max-width:600px){.ix-tiles{grid-template-columns:1fr 1fr;gap:8px}.ix-tile{padding:7px 9px 8px}.ix-tile .v{font-size:17px}.ix-pr{--p:4.4px;grid-template-columns:84px minmax(0,1fr) 54px 40px 40px;gap:6px;min-height:35px;font-size:12px}.ix-pr .m{flex-direction:column;align-items:flex-start;gap:2px}.ix-pr .m i{height:7px;background:repeating-linear-gradient(90deg,var(--c) 0 calc(var(--p) - 1px),transparent calc(var(--p) - 1px) var(--p))}.ix-pr.hd{min-height:0;font-size:10px}.ix-pr.hd>span:nth-child(2){text-align:left}.ix-pr>span:first-child{white-space:normal;line-height:1.2}.ix .w{display:none}.ix .n{display:inline}.ix-lead{font-size:14.5px}.ix-pr>.t{padding:2px 3px}}
    @media (max-width:600px){.ix{padding:8px}.ix .g4,.ix .g3{grid-template-columns:1fr 1fr;gap:8px}.ix .kpi{padding:9px 11px}.ix .kpi .val{font-size:17px}.ix-row{grid-template-columns:92px minmax(0,1fr) 96px;gap:6px;font-size:12px}.ix-row.nd{grid-template-columns:1fr auto;gap:1px 6px;margin-bottom:5px}.ix-row.nd>span:nth-child(2){grid-row:2;grid-column:1/-1}.ix .fix td,.ix .fix th{padding:4px 5px;font-size:12px}.ix .fix th{font-size:10.5px}.ix-row .w{display:none}}`;

  // rows in the desk's group order; the desk's own markets first
  const ordered = rows => groups.flatMap(g => rows.filter(r => r.group === g));
  const grouped = (rows, cols, tr) => groups.map(g => { const x = rows.filter(r => r.group === g); return x.length ? `<tr class="g"><td colspan="${cols}">${esc(g)}</td></tr>` + x.map(r => `<tr${g === focus ? ' class="f"' : ''}>${tr(r)}</tr>`).join('') : ''; }).join('');
  const lanes = (rows, row) => groups.map(g => { const x = rows.filter(r => r.group === g); return x.length ? `<div class="ix-h">${esc(g)}</div>` + x.map(r => `<div class="ix-row${g === focus ? ' f' : ''}"><span>${esc(r.name)}</span>${row(r)}</div>`).join('') : ''; }).join('');
  const picker = (id, rows) => `<select id="${id}" aria-label="Market">${groups.map(g => { const x = rows.filter(r => r.group === g); return x.length ? `<optgroup label="${esc(g)}">${x.map(r => `<option value="${r.sym}"${r.sym === pick ? ' selected' : ''}>${esc(r.name)}</option>`).join('')}</optgroup>` : ''; }).join('')}</select>`;

  // ---------------------------------------------------------------- summary at the top, and the two-sided picture of length added and cut
  // tiles: {name, lots, usd, oi, day, per_day, extra}; one square = the same share of open interest and of daily volume in every tile
  function tiles(T, words) {
    const top = Math.max(...T.flatMap(t => [Math.abs(t.oi || 0), Math.abs(t.day || 0)]), 0.05), one = [0.1, 0.2, 0.5, 1, 2, 5, 10].find(u => top / u <= 10) || 20;
    const g = (l, v) => `<div class="k"><span>${l}</span><b>${v == null ? '–' : num(Math.abs(v), 1) + '%'}</b></div><span class="ix-g"><i style="--v:${v == null ? 0 : (Math.abs(v) / one).toFixed(2)}"></i></span>`;
    return `<div class="ix-tiles" style="--n:${T.length}">${T.map(t => `<div class="ix-tile" style="--c:${t.lots > 0 ? BUY : t.lots < 0 ? SELL : '#888'}"><div class="h"><b>${esc(t.name)}</b><span>${t.lots > 0 ? '▲ ' + words[0] : t.lots < 0 ? '▼ ' + words[1] : 'No change'}</span></div>
      <div class="v">${num(Math.abs(t.lots))}<small> lots</small></div><div class="d">Length <b class="${col(t.usd)}">${susd(t.usd)}</b></div>${g('Open interest', t.oi)}${g('Daily volume', t.day)}<div class="s">${num(Math.abs(t.per_day))} lots a day</div>${t.extra ? `<div class="s">${t.extra}</div>` : ''}</div>`).join('')}</div>
      <p class="note">One square is ${num(one, one < 1 ? 1 : 0)}%. Open interest is compared with all the lots, daily volume with the lots a day.</p>`;
  }
  const summary = (title, lead, T, words, points) => `<div class="card"><h2>${title}</h2><p class="ix-lead">${lead}</p>${T.length ? tiles(T, words) : ''}${points.some(Boolean) ? `<ul class="ix-say">${points.filter(Boolean).map(p => `<li>${p}</li>`).join('')}</ul>` : ''}</div>`;
  // rows: {name, group, usd, lots, oi, day}
  function picture(rows, title, words, note) {
    const top = Math.max(...rows.map(r => Math.abs(r.usd)), 1), unit = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000].find(u => top / u <= 22) || 2000, mo = Math.max(...rows.map(r => Math.abs(r.oi || 0)), 0.1), md = Math.max(...rows.map(r => Math.abs(r.day || 0)), 0.1);
    const pct = (v, m) => `<span class="t" style="background:rgba(214,137,16,${v == null ? 0 : (0.45 * Math.abs(v) / m).toFixed(2)})">${v == null ? '–' : num(Math.abs(v), 1) + '%'}</span>`;
    const side = (sgn, name) => { const x = by(rows.filter(r => sgn * r.usd > 0), r => r.usd); return x.length ? `<div style="--c:${sgn > 0 ? BUY : SELL}"><div class="ix-ph"><b>${name}</b><span>${susd(sum(x.map(r => r.usd)))}</span></div>
      <div class="ix-pr hd"><span>Market</span><span>Dollars</span><span>Lots</span><span>% of <span class="w">open interest</span><span class="n">OI</span></span><span>% of <span class="w">daily volume</span><span class="n">vol.</span></span></div>
      ${x.map(r => `<div class="ix-pr${r.group === focus ? ' f' : ''}"><span>${esc(r.name)}</span><span class="m"><i style="--n:${(Math.abs(r.usd) / unit).toFixed(2)}"></i><b>${susd(r.usd)}</b></span><span>${sig(r.lots)}</span>${pct(r.oi, mo)}${pct(r.day, md)}</div>`).join('')}</div>` : ''; };
    return `<div class="card"><h2>${title}</h2><div class="ix-2">${side(1, words[0])}${side(-1, words[1])}</div><p class="note">Each block is ${usd(unit).replace('m', ' million').replace(/\.0bn|bn/, ' billion')}. ${note}</p></div>`;
  }

  // ---------------------------------------------------------------- the two indices one by one
  const pw = (v, d = 2) => v == null ? '–' : num(v, d) + '%', both = r => (r.b_lots || 0) + (r.g_lots || 0);
  // the lots each index's money needs, against what index traders hold (farm markets)
  function need() {
    const I = J.index, y = I.years[1], rows = ordered(I.rows), farm = rows.filter(r => r.held != null), top = 1.04 * Math.max(...farm.flatMap(r => [r.b_usd + r.g_usd, r.held_usd])), w = v => (100 * v / top).toFixed(2), n = v => v == null ? '–' : num(v), sp = I.ahead ? 3 : 2;
    const lane = r => `<span class="ix-t zero"><i style="left:0;width:${w(r.b_usd)}%;background:${BCO}"></i><i style="left:calc(${w(r.b_usd)}% + ${r.b_usd && r.g_usd ? 1.5 : 0}px);width:${w(r.g_usd)}%;background:${GSC}"></i><b class="o" style="left:${w(r.held_usd)}%"></b></span><span>${num(both(r))} / <b>${num(r.held)}</b></span>`;
    const chart = groups.map(g => { const x = farm.filter(r => r.group === g); return x.length ? `<div class="ix-h">${esc(g)}</div>` + x.map(r => `<div class="ix-row nd${g === focus ? ' f' : ''}"><span>${esc(r.name)}</span>${lane(r)}</div>`).join('') : ''; }).join('');
    const tr = r => `<td>${esc(r.name)}</td><td class="bl">${pw(r.b)}</td><td>${n(r.b_lots)}</td>${I.ahead ? `<td>${n(r.b_new)}</td>` : ''}<td class="bl">${pw(r.g)}</td><td>${n(r.g_lots)}</td>${I.ahead ? `<td>${n(r.g_new)}</td>` : ''}<td class="bl"><b>${num(both(r))}</b></td>${I.ahead ? `<td>${num((r.b_new || 0) + (r.g_new || 0))}</td>` : ''}<td class="bl"><b>${n(r.held)}</b></td><td class="${r.held == null ? '' : col(r.held - both(r))}">${r.held == null ? '–' : sig(r.held - both(r))}</td><td>${r.held == null ? '–' : num(100 * r.held / both(r)) + '%'}</td>`;
    const fd = sum(farm.map(r => r.b_usd + r.g_usd)), fh = sum(farm.map(r => r.held_usd));
    return `<div class="card"><h2>Lots each index should hold, against what index traders hold</h2><p class="note">$${num(I.bcom, 1)}bn on BCOM and $${num(I.gsci, 1)}bn on S&amp;P GSCI, each spread by that index's own weights today. Bars are in dollars; the figures are lots, needed / <b>held</b>.</p>
      <div class="ix-key"><span><i style="background:${BCO};border-radius:2px"></i>BCOM needs</span><span><i style="background:${GSC};border-radius:2px"></i>S&amp;P GSCI needs</span><span><i style="background:#1a1a1a"></i>Index traders hold (CFTC, ${dm(I.report, true)})</span></div>${chart}
      <div class="tbl fix" style="margin-top:14px"><table class="two"><tr><th rowspan="2">Market</th><th class="c" colspan="${sp}" style="--c:${BCO}">BCOM</th><th class="c" colspan="${sp}" style="--c:${GSC}">S&amp;P GSCI</th><th class="c" colspan="${sp - 1}" style="--c:#888">Both indices</th><th class="c" colspan="3" style="--c:#1a1a1a">Index traders hold</th></tr>
        <tr><th class="bl">Weight now</th><th>Lots now</th>${I.ahead ? `<th>Lots, ${y} weights</th>` : ''}<th class="bl">Weight now</th><th>Lots now</th>${I.ahead ? `<th>Lots, ${y} quantities</th>` : ''}<th class="bl">Lots now</th>${I.ahead ? `<th>Lots, ${y}</th>` : ''}<th class="bl">Lots</th><th>Less both</th><th>% of both</th></tr>
        ${grouped(rows, 3 * sp + 3, tr)}</table></div>
      <p class="note">Lots: index money times weight, divided by the value of a lot at ${dm(I.asof, true)} settlements, in the contract month that index holds. In farm markets the two indices need $${num(fd, 1)}bn and index traders hold $${num(fh, 1)}bn: the CFTC report leaves out a small part of index money. Index traders also follow other indices and single markets, so the two need not match. ${I.ahead ? `The step from now to ${y} is larger than the rebalance estimate, because part of index money does not trade in the five days. ` : ''}The CFTC publishes no index positions for energy and metals.</p></div>`;
  }
  // held against needed, in words: the desk's own markets one by one, or the largest gaps
  function heldLine() {
    const F = ours(J.index.rows).filter(r => r.held != null), q = r => r.held / both(r), x = [...F].sort((a, b) => q(b) - q(a)), t = r => `${low(r.name)} (${num(100 * q(r))}%)`;
    return focus ? `<b>Held against what the two indices need today:</b> ${list(F.map(r => `${low(r.name)} ${num(r.held)} lots against ${num(both(r))}`))}.`
      : `<b>Held as a share of what the two indices need today:</b> most in ${list(x.slice(0, 3).map(t))}; least in ${list(x.slice(-3).reverse().map(t))}.`;
  }
  // reference at the bottom of every view: both indices' weights for the last two years
  function weights() {
    const I = J.index, [y0, y1] = I.years, rows = ordered(I.rows), diff = (a, b) => a == null && b == null ? '–' : sig((b || 0) - (a || 0), 2);
    const side = (name, c, a, b, now, extra) => { const x = rows.filter(r => r[a] != null || r[b] != null); return `<div style="--c:${c}"><div class="ix-ph"><b>${name}</b></div><div class="tbl fix"><table class="two"><tr><th>Market</th><th>${y0}</th><th>${y1}</th><th class="w">Change</th><th>Now</th>${extra ? '<th><span class="w">Quantity change</span><span class="n">Quantity</span></th>' : ''}</tr>
      ${grouped(x, extra ? 6 : 5, r => `<td>${esc(r.name)}</td><td>${pw(r[a])}</td><td><b>${pw(r[b])}</b></td><td class="w ${col((r[b] || 0) - (r[a] || 0))}">${diff(r[a], r[b])}</td><td>${pw(r[now])}</td>${extra ? `<td>${r.qty == null ? '–' : sig(r.qty, 1) + '%'}</td>` : ''}`)}</table></div></div>`; };
    return `<div class="card"><h2>Index weights, ${y0} and ${y1}</h2><div class="ix-2">${side('BCOM', BCO, 'b0', 'b1', 'b')}${side('S&amp;P GSCI', GSC, 'g0', 'g1', 'g', true)}</div>
      <p class="note">BCOM: target weights. S&amp;P GSCI: S&amp;P's reference weights; that index fixes quantities, so its weights move with prices, and the last column is the change in quantity for ${y1}. <span class="w">Change is in points. </span>Now: each index's weight at ${dm(I.asof, true)} settlements${I.ahead ? `, before the January ${y1} change` : ''}.</p></div>`;
  }
  const ours = rows => focus ? ordered(rows).filter(r => r.group === focus) : rows;

  function line(id, dates, vals, label, unit, colour) {
    if (!window.Chart || !document.getElementById(id)) return;
    chart(id, { type: 'line', data: { labels: dates, datasets: [{ label, data: vals, borderColor: colour, borderWidth: 2, pointRadius: 0, pointHoverRadius: 4, tension: 0 }] },
      options: { plugins: { legend: { display: false }, tooltip: { callbacks: { title: c => { const d = dates[c[0].dataIndex]; return `${dm(d, true)} ${d.slice(0, 4)}`; }, label: c => `${label}: ${unit === '$bn' ? '$' + num(c.parsed.y, 1) + 'bn' : num(c.parsed.y) + ' lots'}` } } },
        scales: { x: { ticks: { autoSkip: false, callback: (_, i) => dates.length > 120 ? (i && dates[i].slice(0, 4) !== dates[i - 1].slice(0, 4) ? dates[i].slice(0, 4) : undefined) : i % Math.ceil(dates.length / 6) ? undefined : dm(dates[i]) } }, y: { ticks: { callback: v => unit === '$bn' ? '$' + num(v) + 'bn' : num(v) } } } } });
  }

  // ---------------------------------------------------------------- November to the third week of January
  function estimate() {
    const E = J.estimate, days = E.trade_days, A = J.actual, P = J.path, live = A && A.reports.length && A.year === E.year;
    // summary
    const F = ours(E.rows), heavy = by(F, r => r.pct_day), T = focus ? F : heavy.slice(0, 6), side = (sgn, f = F) => by(f.filter(r => sgn * r.usd_m > 0), r => r.usd_m), names = x => list(x.map(r => low(r.name)));
    const pair = (x, n) => list(x.slice(0, n).map(r => `${low(r.name)} (${susd(r.usd_m)})`)), B = side(1), S = side(-1);
    const net = groups.map(g => [g, sum(E.rows.filter(r => r.group === g).map(r => r.usd_m))]).filter(([, v]) => Math.abs(v) >= 0.1 * Math.max(E.added, E.cut)), sect = sgn => list(net.filter(([, v]) => sgn * v > 0).sort((a, b) => sgn * (b[1] - a[1])).map(([g, v]) => `${low(g)} (${susd(v)})`));
    const lead = focus ? `Index traders ${[B.length && 'buy ' + names(B), S.length && 'sell ' + names(S)].filter(Boolean).join(', and ')} in the January rebalance: ${[B.length && `${usd(sum(B.map(r => r.usd_m)))} of length added`, S.length && `${usd(sum(S.map(r => r.usd_m)))} cut`].filter(Boolean).join(', ')}.`
      : `Index traders add ${usd(E.added)} of length and cut ${usd(E.cut)} in the January rebalance.${sect(-1) && sect(1) ? ` Length moves out of ${sect(-1)} and into ${sect(1)}.` : ''}`;
    const h = heavy[0], next = heavy.slice(1).filter(r => Math.abs(r.pct_day) >= (focus ? 1 : 2));
    const rest = focus ? '' : `; every other market is under ${num(Math.max(...heavy.slice(1 + next.length).map(r => Math.abs(r.pct_day))) + 0.1, 1)}%`;
    const p1 = h && `<b>Heaviest against daily volume:</b> ${low(h.name)}, ${num(Math.abs(h.per_day))} lots a day for five days, ${num(Math.abs(h.pct_day), 1)}% of daily volume${h.pct_oi == null ? '' : ` and ${num(Math.abs(h.pct_oi), 1)}% of open interest in all`}. ${next.length ? `Then ${list(next.map(r => `${low(r.name)} (${num(Math.abs(r.pct_day), 1)}%)`))}${rest}.` : ''}`;
    const p2 = focus ? '' : `<b>Most dollars:</b> ${pair(B, 3)} added; ${pair(S, 3)} cut.`;
    const oi = by(E.rows, r => r.pct_oi), p3 = focus ? '' : `<b>Largest against open interest:</b> ${list(oi.slice(0, 3).map(r => `${low(r.name)} (${num(Math.abs(r.pct_oi), 1)}%)`))}.`;
    const act = v => v > 0 ? 'buying' : 'selling', gap = r => r.lots * r.lots_week_ago < 0 ? Math.abs(r.lots) + Math.abs(r.lots_week_ago) : Math.abs(r.lots) - Math.abs(r.lots_week_ago);
    const mv = E.fixed || !E.week_ago ? [] : (focus ? F : by(F.filter(r => r.adv), r => gap(r) / r.adv).slice(0, 4)).filter(r => Math.abs(gap(r)) >= Math.max(100, 0.03 * Math.abs(r.lots)));
    const p4 = mv.length ? `<b>Change in the estimate since ${dm(E.week_ago, true)}:</b> ${list(mv.map(r => r.lots * r.lots_week_ago < 0 ? `${low(r.name)} from ${num(Math.abs(r.lots_week_ago))} lots of ${act(r.lots_week_ago)} to ${num(Math.abs(r.lots))} of ${act(r.lots)}` : `${low(r.name)} ${act(r.lots)} ${gap(r) > 0 ? 'rose' : 'fell'} by ${num(Math.abs(gap(r)))} to ${num(Math.abs(r.lots))} lots`))}.` : '';
    const ah = by(E.rows, r => r.pct_day)[0], p5 = focus ? `<b>All ${E.rows.length} markets:</b> ${low(ah.name)} ${ah.name.endsWith('s') ? 'are' : 'is'} the heaviest at ${num(Math.abs(ah.pct_day), 1)}% of daily volume. Most dollars go into ${pair(side(1, E.rows), 1)} and out of ${pair(side(-1, E.rows), 1)}.` : '';
    const dn = live ? by(ours(A.rows).filter(r => Math.abs(r.estimate) >= 1000), r => r.usd_est).slice(0, 5) : [], p0 = dn.length ? `<b>Done by ${dm(A.reports.at(-1), true)}, when ${A.due.at(-1)}% was due:</b> ${list(dn.map(r => `${low(r.name)} ${num(100 * r.actual / r.estimate)}%`))}.` : '';
    const top = summary(`${focus ? focus + ': ' : ''}January ${E.year} index rebalance`, lead, T.map(r => ({ name: r.name, lots: r.lots, usd: r.usd_m, oi: r.pct_oi, day: r.pct_day, per_day: r.per_day })), ['Buy', 'Sell'], [p0, p1, p2, p3, p4, heldLine(), p5]);
    const done = live ? `<div class="card"><h2>Done so far: index positions of ${dm(A.reports.at(-1), true)}</h2><div class="tbl"><table><tr><th>Market</th><th>Estimate, lots</th><th>Change since ${dm(A.base)}</th><th>Done</th><th>Due by then</th></tr>
      ${ordered(A.rows).map(r => `<tr><td>${esc(r.name)}</td><td>${sig(r.estimate)}</td><td class="${col(r.actual)}"><b>${sig(r.actual)}</b></td><td>${Math.abs(r.estimate) >= 1000 ? num(100 * r.actual / r.estimate) + '%' : '–'}</td><td>${A.due.at(-1)}%</td></tr>`).join('')}</table></div>
      <p class="note">CFTC index trader positions, farm markets only. Other index buying and selling is in these numbers too.</p></div>` : '';
    const html = `${top}<div class="grid g4">
        ${kpi('Index money', `$${num(E.total)}bn`, `$${num(E.bcom)}bn on BCOM, $${num(E.gsci)}bn on S&amp;P GSCI`)}
        ${kpi('Length, all markets', `+$${num(E.added / 1000, 1)}bn / −$${num(E.cut / 1000, 1)}bn`, `added and cut in January ${E.year}, both indices`)}
        ${kpi('Trade days', `${+days[0].slice(8)}–${dm(days.at(-1))}`, `closes of ${list(days.map(d => String(+d.slice(8))))} January, a fifth a day`)}
        ${kpi('BCOM quantities fix', dm(E.fix_day), E.fixed ? 'set at that day\'s settlements; prices no longer move the lots' : 'at that day\'s settlements; lots move with prices until then')}</div>
      ${done}
      ${picture(E.rows.map(r => ({ name: r.name, group: r.group, usd: r.usd_m, lots: r.lots, oi: r.pct_oi, day: r.pct_day })), 'Length added and cut by market', ['Added', 'Cut'], `Dollars: lots times price. Open interest: all five days' lots against futures open interest (CFTC, ${dm(J.oi_date, true)}); not published for Brent, gasoil and LME metals. Daily volume: lots a day against average daily volume. Darker shading marks a larger share.`)}
      <div class="card"><h2>January ${E.year} index rebalance: estimate by market</h2><div class="tbl"><table><tr><th>Market</th><th>Lots, five days</th><th>For BCOM</th><th>For S&amp;P GSCI</th><th>$ million</th><th>% of OI</th><th>Lots a day</th><th>Daily volume</th><th>% of daily volume</th><th>Range, five days</th></tr>
        ${grouped(E.rows, 10, r => `<td>${esc(r.name)}</td><td class="${col(r.lots)}"><b>${sig(r.lots)}</b></td><td class="${col(r.bcom)}">${sig(r.bcom)}</td><td class="${col(r.gsci)}">${sig(r.gsci)}</td><td>${sig(r.usd_m)}</td><td>${r.pct_oi == null ? '–' : sig(r.pct_oi, 1) + '%'}</td><td class="${col(r.lots)}">${sig(r.per_day)}</td><td>${num(r.adv)}</td><td>${r.pct_day == null ? '–' : sig(r.pct_day, 1) + '%'}</td><td>${sig(r.low)} to ${sig(r.high)}</td>`)}</table></div>
        <p class="note">+ buy, − sell. OI: open interest in futures. Prices to ${dm(E.asof, true)}, index positions as of ${dm(E.report, true)}. Net change across contract months. Dollars added and cut differ in total because the indices also switch contract months at different prices. Daily volume is the average of the last 60 trading days, all months; LME volume is the third-quarter 2026 average.${E.gsci_new ? '' : ` S&amp;P GSCI quantities for ${E.year} are not announced yet, so only BCOM changes are in.`}${J.proxy.length ? ` No fresh price for ${esc(list(J.proxy))}: moved with a related market.` : ''}</p></div>
      ${need()}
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
    // summary
    const F = ours(A.rows), T = focus ? F : by(F, r => r.usd_act).slice(0, 6), big = F.filter(r => Math.abs(r.estimate) >= 1000), ok = r => r.estimate * r.actual > 0, pc = r => num(100 * r.actual / r.estimate) + '%', na = sum(F.map(r => r.usd_act)), ne = sum(F.map(r => r.usd_est));
    const lead = focus ? `Index traders ${na >= 0 ? 'added' : 'cut'} ${usd(na)} of ${low(focus)} length, net, from ${dm(A.base, true)} to ${dm(last, true)}. The estimate was ${susd(ne)}.` : `${A.right} of ${A.of} ag markets moved the estimated way in the January ${A.year} rebalance.`;
    const q1 = focus ? `<b>Lots:</b> ${list(F.map(r => `${low(r.name)} ${sig(r.actual)} against ${sig(r.estimate)} estimated${Math.abs(r.estimate) < 1000 ? '' : ok(r) ? ` (${pc(r)})` : ' (the other way)'}`))}.` : `<b>Closest to the estimate:</b> ${list(by(big.filter(ok), r => 1 / (Math.abs(r.actual / r.estimate - 1) + 0.001)).slice(0, 3).map(r => `${low(r.name)} (${pc(r)} of it)`))}.`;
    const q2 = focus ? `<b>All ag markets:</b> ${A.right} of ${A.of} moved the estimated way.` : `<b>Furthest from it, in dollars:</b> ${list(by(F, r => r.usd_act - r.usd_est).slice(0, 3).map(r => `${low(r.name)} (${susd(r.usd_act)} against ${susd(r.usd_est)})`))}.`;
    const top0 = summary(`${focus ? focus + ': ' : ''}what index traders did in January ${A.year}`, lead, T.map(r => ({ name: r.name, lots: r.actual, usd: r.usd_act, oi: r.pct_oi, day: r.pct_day, per_day: r.per_day, extra: `Estimate ${sig(r.estimate)}` })), ['Added', 'Cut'], [q1, q2, heldLine()]);
    return [`${top0}<div class="grid g3">
        ${kpi('Direction right', `${A.right} of ${A.of}`, 'farm markets with an estimate of 1,000 lots or more')}
        ${kpi('Index positions as of', dm(last), `change since ${dm(A.base, true)}, the last report before trading`)}
        ${kpi('Trade days', `${+A.trade_days[0].slice(8)}–${dm(A.trade_days.at(-1))}`, `${Math.min(A.due.at(-1), 100) / 20} of 5 done by that report`)}</div>
      <div class="card"><h2>January ${A.year} index rebalance: estimate against actual, $ million</h2><div class="ix-key"><span><i style="border:2px solid #2c6fbb;background:#fff"></i>Estimate</span><span><i style="background:#1a1a1a"></i>Actual change in index positions</span></div>${lanes(A.rows, lane)}</div>
      <div class="card"><h2>Estimate against actual, lots</h2><div class="tbl"><table><tr><th>Market</th><th>Estimate</th><th>Actual</th><th>Actual less estimate</th><th>Actual ÷ estimate</th><th>Actual, $ million</th><th>% of OI</th><th>% of daily volume</th>${show.map(i => `<th>By ${dm(A.reports[i])}</th>`).join('')}</tr>
        ${grouped(A.rows, 8 + show.length, r => `<td>${esc(r.name)}</td><td>${sig(r.estimate)}</td><td class="${col(r.actual)}"><b>${sig(r.actual)}</b></td><td>${sig(r.actual - r.estimate)}</td><td>${Math.abs(r.estimate) >= 1000 ? num(r.actual / r.estimate, 2) : '–'}</td><td>${sig(r.usd_act)}</td><td>${r.pct_oi == null ? '–' : sig(r.pct_oi, 1) + '%'}</td><td>${r.pct_day == null ? '–' : sig(r.pct_day, 1) + '%'}</td>${show.map(i => `<td>${sig(r.path[i])}</td>`).join('')}`)}</table></div>
        <p class="note">Estimate fixed at the settlements of the day the new BCOM quantities were set. Actual: change in CFTC index trader net positions, up to three weeks from the last report before trading; it also holds any other index buying and selling in that time. Dollars: lots times price. OI: open interest in futures. % of daily volume: the actual change spread over the five trade days. The CFTC publishes index positions for farm markets only, so energy and metals cannot be compared.</p></div>
      ${need()}`, null];
  }

  // ---------------------------------------------------------------- February to October
  function positions() {
    const P = J.positions, H = J.history, rows = ordered(P.rows);
    const i0 = H.money.dates.findLastIndex(d => d <= P.month_ago), was = i0 >= 0 ? H.money.total[i0] : null, now = H.money.total.at(-1);
    if (!rows.some(r => r.sym === pick)) pick = rows[0].sym;
    // summary: what was added and cut since the report about a week before
    const since = P.week_ago ? dm(P.week_ago, true) : '', F = ours(P.rows).filter(r => r.chg1 != null), flow = by(F, r => r.usd1), T = focus ? F : flow.slice(0, 6), add = sum(F.map(r => Math.max(r.usd1, 0))), cut = -sum(F.map(r => Math.min(r.usd1, 0)));
    const money = `$${num(P.total)}bn${was ? `, ${now >= was ? 'up' : 'down'} ${num(100 * Math.abs(now / was - 1))}% in the four weeks to ${dm(P.report, true)}` : ''}`, m1 = flow[0];
    const lead = focus ? `Index traders hold ${usd(1000 * sum(F.map(r => r.usd_bn)))} of ${low(focus)}. Since ${since} they have ${add >= cut ? 'added' : 'cut'} ${usd(add - cut)}, net.` : `All index money is ${money}. In ag markets index traders have added ${usd(add)} of length since ${since} and cut ${usd(cut)}.`;
    const d = (x, sgn) => list(x.filter(r => sgn * r.usd1 > 0).slice(0, 3).map(r => `${low(r.name)} (${susd(r.usd1)})`)), hv = by(F, r => r.pct_day1);
    const s1 = !m1 ? '' : focus ? `<b>Biggest move:</b> ${low(m1.name)}, ${num(Math.abs(m1.chg1))} lots ${m1.chg1 > 0 ? 'added' : 'cut'} (${susd(m1.usd1)}), ${num(Math.abs(m1.oi1), 1)}% of open interest.` : `<b>Largest adds:</b> ${d(flow, 1) || 'none'}. <b>Largest cuts:</b> ${d(flow, -1) || 'none'}.`;
    const s2 = hv.length ? `<b>Heaviest against daily volume:</b> ${list(hv.slice(0, focus ? 2 : 3).map(r => `${low(r.name)} (${num(Math.abs(r.pct_day1), 1)}% a day)`))}.` : '';
    const s4 = focus ? `<b>Four weeks:</b> ${list(by(F, r => r.chg4).map(r => `${low(r.name)} ${sig(r.chg4)} lots`))}. All index money is ${money}.` : '';
    const top0 = summary(`${focus ? focus + ': i' : 'I'}ndex positions of ${dm(P.report, true)}`, lead, T.map(r => ({ name: r.name, lots: r.chg1, usd: r.usd1, oi: r.oi1, day: r.pct_day1, per_day: r.per_day1, extra: `Holds ${num(r.net)} lots` })), ['Added', 'Cut'], [s1, s2, heldLine(), s4]);
    const pic = flow.length ? picture(P.rows.filter(r => r.chg1 != null).map(r => ({ name: r.name, group: r.group, usd: r.usd1, lots: r.chg1, oi: r.oi1, day: r.pct_day1 })), `Length added and cut, ${dm(P.week_ago, true)} to ${dm(P.report, true)}`, ['Added', 'Cut'], `Dollars: lots times price. Open interest: the change against futures open interest (CFTC, ${dm(J.oi_date, true)}). Daily volume: the change per trading day over the ${P.days1} days, against average daily volume. Farm markets only; the CFTC publishes no index positions for energy and metals.`) : '';
    return [`${top0}<div class="grid g4">
        ${kpi('Total index money', `$${num(P.total)}bn`, was ? `estimate; ${sig(100 * (now / was - 1))}% in the four weeks to ${dm(P.report, true)}` : 'estimate')}
        ${kpi('On BCOM', `$${num(P.bcom)}bn`, 'estimate')}${kpi('On S&amp;P GSCI', `$${num(P.gsci)}bn`, 'estimate')}
        ${kpi('In farm markets', `$${num(P.ags_usd, 1)}bn`, `net index positions of ${dm(P.report, true)}; the part the CFTC publishes`)}</div>
      ${pic}
      ${need()}
      <div class="card"><h2>Index positions by market</h2><div class="tbl"><table><tr><th>Market</th><th>Net lots</th><th>One week</th><th>Four weeks</th><th>% of OI</th><th>$ billion</th></tr>
        ${grouped(P.rows, 6, r => `<td>${esc(r.name)}</td><td><b>${num(r.net)}</b></td><td class="${col(r.chg1)}">${sig(r.chg1)}</td><td class="${col(r.chg4)}">${sig(r.chg4)}</td><td>${num(r.pct_oi, 1)}%</td><td>${num(r.usd_bn, 2)}</td>`)}</table></div>
        <p class="note">Positions as of ${dm(P.report, true)} (CFTC), valued at ${dm(P.asof, true)} settlements. Changes compare with ${dm(P.week_ago)} and ${dm(P.month_ago)}. OI: open interest in futures and options, as in that report. The CFTC does not publish index positions for energy and metals.</p></div>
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
      ${weights()}
      <p class="note" style="margin:12px 2px 0">Inputs: CFTC index trader positions, BCOM target weights and multipliers, S&amp;P GSCI contract production weights, futures settlements and volume. ${src.join(' · ')}. Updated twice a week, with the CFTC report. Built ${esc(J.generated)}. Index money and lots are estimates. Research only, not investment advice.</p></div>`;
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
