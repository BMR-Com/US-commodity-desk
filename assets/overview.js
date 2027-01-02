// Front page, shared by the softs desk and the US commodity desk (keep the two copies identical).
// Data: data/overview/overview.json (prices, reads, levels), data/insight/insight.json (the case for each market, price path, what
// would change it), data/calendar/calendar.json, and on the softs desk what_changed.json, alerts and the track record.
// Also exports the evidence board used on every Outlook tab.
const Overview = (() => {
  const D = window.DESK, esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const f = (v, d = 2) => v == null || isNaN(v) ? '–' : Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sg = (v, d = 1, u = '%') => v == null || isNaN(v) ? '–' : `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : ''}">${v > 0 ? '+' : v < 0 ? '−' : ''}${f(Math.abs(v), d)}${u}</span>`;
  const MO = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], day = d => `${+d.slice(8, 10)} ${MO[+d.slice(5, 7) - 1]}`;
  const ord = n => { n = Math.round(n); const t = n % 100; return n + (t >= 11 && t <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th'); };
  const get = u => getJSON(u).catch(() => null), cap = s => s ? s[0].toUpperCase() + s.slice(1) : '';
  const home = s => (D.home || {})[s] || Object.entries(D.sym || {}).map(([c, a]) => a.includes(s) ? c : null).filter(Boolean)[0];

  const link = s => { const h = home(s) || ''; return /^http/.test(h) ? h : '#' + h; };       // cotton on the US desk opens the softs desk

  // ---------- evidence: one bar per factor, right = supports a higher price, left = points lower ----------
  const force = x => x.d * x.w;
  function evidence(X, o = {}) {
    const F = (X.factors || []).filter(x => !x.risk && Math.abs(force(x)) >= 0.06).sort((a, b) => force(b) - force(a)), mx = Math.max(0.01, ...F.map(x => Math.abs(force(x))));
    if (!F.length) return '<p class="note">No clear evidence either way.</p>';
    const row = x => { const v = 50 * force(x) / mx; return `<a class="${v > 0 ? 'u' : 'd'}" href="${/^http/.test(x.tab) ? x.tab : '#' + x.tab}" title="${esc(x.t)}"><span>${esc(x.name)}</span><b><u style="${v > 0 ? 'left:50%' : 'right:50%'};width:${Math.max(2, Math.abs(v)).toFixed(1)}%"></u></b>${o.full ? `<em>${esc(x.t)}</em>` : ''}</a>`; };
    return `<div class="tor${o.full ? ' full' : ''}"><div class="tor-h"><span></span><b><i>lower</i><i>higher</i></b>${o.full ? '<em></em>' : ''}</div>${F.map(row).join('')}</div>`;
  }
  const risk = X => (X.factors || []).find(x => x.risk);
  const flips = X => (X.flips || []).length ? `<ul class="flip">${X.flips.map(w => `<li class="${w.k}"${w.full ? ` title="${esc(w.full)}"` : ''}><span>${esc(w.t)}${w.move ? ` <i>${esc(w.move)}</i>` : ''}</span> <b>${esc(w.sub)}</b></li>`).join('')}</ul>` : '';

  // ---------- price path with the levels that matter ----------
  const COL = { fund: '#7a4b00', flow: '#6a2c91', tech: '#2c5a8a' };
  const NM = { 'Desk fair': 'Fair value', "Fair on USDA's balance": 'Fair on USDA data', 'Funds buy above': 'Funds start buying', 'Funds sell below': 'Funds start selling', 'Ethanol parity (spot)': 'Ethanol parity', 'India import break-even': 'India breaks even' };
  const RANK = a => a.kind === 'fund' ? 0 : a.kind === 'flow' ? 1 : /200/.test(a.name) ? 2 : /Support|Resist/.test(a.name) ? 3 : 4;
  function levelsFor(m, max = 6) {
    const px = m.price.last, out = [];
    [...(m.anchors || [])].filter(a => a.kind !== 'band' && !/B3 futures/.test(a.name) && Math.abs(a.px / px - 1) < 0.2).sort((a, b) => RANK(a) - RANK(b) || Math.abs(a.px - px) - Math.abs(b.px - px))
      .forEach(a => { if (out.length < max && !out.some(b => Math.abs(b.px / a.px - 1) < 0.004)) out.push({ name: NM[a.name] || a.name, px: a.px, kind: a.kind }); });
    return out;
  }
  function priceMap(m, X) {
    const p = m.price, P = X && X.px; if (!p) return '';
    const L = levelsFor(m), dp = p.dp ?? 2, c = P && P.c && P.c.length > 20 ? P.c : null;
    if (!c && !L.length) return '';
    const nl = Math.max(3, ...L.map(l => l.name.length)), pl = Math.max(...L.map(l => f(l.px, dp).length), f(p.last, dp).length), W = 410, H = 236, R = Math.round(Math.max(150, 27 + nl * 6 + pl * 6.9)), T = 10, B = 20, all = (c || []).concat(L.map(l => l.px), p.last); let lo = Math.min(...all), hi = Math.max(...all); const pad = (hi - lo) * 0.05 || 1; lo -= pad; hi += pad;
    const x = i => 2 + (W - R - 8) * i / Math.max(1, (c || [1]).length - 1), y = v => T + (H - T - B) * (hi - v) / (hi - lo);
    const band = (m.anchors || []).find(a => a.kind === 'band' && a.hi > lo && a.px < hi && /fair/i.test(a.name));
    const lab = [...L.map(l => ({ ...l, y: y(l.px) })), { name: 'Now', px: p.last, y: y(p.last), kind: 'now' }].sort((a, b) => a.y - b.y); const gap = 14.5;
    lab.forEach((l, i) => { l.ly = i ? Math.max(l.y, lab[i - 1].ly + gap) : Math.max(l.y, T + 4); });
    const over = lab.length ? lab[lab.length - 1].ly - (H - B + 2) : 0; if (over > 0) for (let i = lab.length - 1, lim = H - B + 2; i >= 0; i--, lim = lab[i + 1].ly - gap) if (lab[i].ly > lim) lab[i].ly = lim; else break;
    const xr = W - R - 6, ticks = []; if (c) { let last = ''; P.d.forEach((d, i) => { const k = d.slice(0, 7); if (k !== last && last && i > 6 && i < c.length - 6) ticks.push([x(i), MO[+d.slice(5, 7) - 1]]); last = k; }); }
    const tk = ticks.length > 5 ? ticks.filter((_, i) => i % 2 === ticks.length % 2) : ticks;
    return `<svg class="pmap" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(m.name)} ${esc(p.contract)}: price path and key levels">
      ${band ? `<rect x="2" y="${y(Math.min(band.hi, hi))}" width="${xr - 2}" height="${Math.max(2, y(Math.max(band.px, lo)) - y(Math.min(band.hi, hi)))}" fill="#e0a83a" opacity=".16"><title>${esc(band.name)} ${f(band.px, dp)} to ${f(band.hi, dp)}</title></rect>` : ''}
      ${tk.map(([a, t]) => `<line x1="${a}" x2="${a}" y1="${T}" y2="${H - B}" stroke="#eeece4"/><text x="${a}" y="${H - 6}" font-size="11" text-anchor="middle" fill="#7a847c">${t}</text>`).join('')}
      ${lab.filter(l => l.kind !== 'now').map(l => `<line x1="2" x2="${xr}" y1="${l.y}" y2="${l.y}" stroke="${COL[l.kind]}" stroke-width="1" stroke-dasharray="${l.kind === 'tech' ? '2 3' : '5 3'}" opacity=".75"/><path d="M${xr} ${l.y}L${xr + 9} ${l.ly}" stroke="${COL[l.kind]}" stroke-width=".8" fill="none" opacity=".6"/>`).join('')}
      ${c ? `<polyline fill="none" stroke="${Shell.color(m.sym)}" stroke-width="2" stroke-linejoin="round" points="${c.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')}"/>` : ''}
      <circle cx="${c ? x(c.length - 1) : xr}" cy="${y(p.last)}" r="3.6" fill="#18211b" stroke="#fff" stroke-width="1.5"/>
      ${lab.map(l => `<text x="${xr + 13}" y="${l.ly + 4}" font-size="11.5" fill="${l.kind === 'now' ? '#18211b' : COL[l.kind]}"${l.kind === 'now' ? ' font-weight="700"' : ''}>${esc(l.name)}</text><text x="${W - 2}" y="${l.ly + 4}" font-size="11.5" text-anchor="end" fill="${l.kind === 'now' ? '#18211b' : COL[l.kind]}"${l.kind === 'now' ? ' font-weight="700"' : ''}>${f(l.px, dp)}</text>`).join('')}</svg>`;
  }

  // ---------- board: one line per market ----------
  function bar(X) { const v = X && X.net; return v == null ? '–' : `<span class="nb" title="${X.up} factors support a higher price, ${X.dn} point lower"><b><u style="${v >= 0 ? `left:50%;width:${50 * Math.min(1, v)}%;background:var(--up)` : `right:50%;width:${50 * Math.min(1, -v)}%;background:var(--dn)`}"></u></b><i>${X.up} up, ${X.dn} down</i></span>`; }
  function dot(m) { const c = m.cot; if (!c || c.pct3 == null) return '–'; return `<span class="pd" title="Managed money net ${f(c.net, 0)} lots, ${ord(c.pct3)} percentile of three years"><b><u style="left:${c.pct3}%" class="${c.pct3 >= 85 || c.pct3 <= 15 ? 'x' : ''}"></u></b><i>${ord(c.pct3)}</i></span>`; }
  const recurring = /weekly export sales|on-call|Commitments of Traders|Index rebalance|BCOM weights/;
  function next(C, s) { const t = new Date().toISOString().slice(0, 10), e = ((C && C.events) || []).filter(e => e.date >= t && e.importance >= 3 && e.markets.includes(s) && !recurring.test(e.event)).sort((a, b) => a.date < b.date ? -1 : 1)[0]; return e ? `<b>${day(e.date)}</b> ${esc(e.event.replace(/\s*\(.*$/, ''))}` : '–'; }
  function board(ms, I, C) {
    const gn = m => (D.board || {})[m.group] || m.group, G = [...new Set(ms.map(gn))], long = ms.length > 8, row = m => { const p = m.price, X = I && I.markets[m.sym], L = m.levels || {}, big = X && X.week_x >= 1.5;
      return `<tr><td class="l mk"><a href="${link(m.sym)}">${Shell.tick(m.sym)}${esc(m.name)}</a></td><td><b>${f(p.last, p.dp)}</b><span class="note"> ${esc(p.unit || '')}</span></td><td>${sg(p.chg_1w)}${big ? `<span class="xn" title="This week's move against a normal week at 20-day realized volatility">${f(X.week_x, 1)}× normal</span>` : ''}</td><td>${sg(p.chg_1m)}</td><td>${Shell.range(m)}</td><td>${bar(X)}</td><td>${dot(m)}</td><td><span class="vb ${m.shade}">${esc(cap(m.view))}</span></td>${long ? '' : `<td class="l nx">${next(C, m.sym)}</td>`}</tr>`; };
    return `<div class="card fp-board${long ? ' long' : ''}"><div class="tbl"><table><thead><tr><th class="l">Market</th><th>Price</th><th>Week</th><th>Month</th><th>52-week range</th><th>Evidence</th><th>Funds, 3-year<br>percentile</th><th>Desk read</th>${long ? '' : '<th class="l">Next big date</th>'}</tr></thead><tbody>${G.map(g => (G.length > 1 ? `<tr class="gr"><td colspan="${long ? 8 : 9}" class="l">${esc(g)}</td></tr>` : '') + ms.filter(m => gn(m) === g).map(row).join('')).join('')}</tbody></table></div></div>`;
  }

  // ---------- one card per market: the case, the evidence, the levels ----------
  function caseCard(m, X, o = {}) {
    const p = m.price, r = risk(X);
    return `<article class="card mc" id="ov-${m.key}" style="--mk:${Shell.color(m.sym)}"><div class="mc-a"><h2><a href="${link(m.sym)}">${Shell.tick(m.sym)}${esc(m.name)}</a> <span class="note">${esc(p.contract)}</span> <span class="vb ${m.shade}">${esc(cap(m.view))}</span></h2>
        <p class="hl">${esc(X.headline || 'The evidence is balanced.')}</p>${r ? `<p class="pos"><b>Positioning:</b> ${esc(r.s)}.</p>` : ''}
        ${(m.alerts || []).map(a => `<p class="pos"><b>${a.new ? 'New today' : 'Alert'}:</b> ${esc(a.text)}</p>`).join('')}
        ${X.flips && X.flips.length ? `<h3>What would change it</h3>${flips(X)}` : ''}</div>
      <div class="mc-b"><h3>The evidence</h3>${evidence(X)}</div><div class="mc-c"><h3>Price and the levels that matter</h3>${priceMap(m, X)}</div></article>`;
  }

  // ---------- where the evidence and the funds disagree ----------
  function crowdMap(ms, I) {
    const P = ms.map(m => ({ m, X: I && I.markets[m.sym] })).filter(o => o.X && o.X.net != null && o.m.cot && o.m.cot.pct3 != null); if (P.length < 3) return '';
    const sm = innerWidth < 700, W = sm ? 360 : 620, H = sm ? 300 : 330, L = sm ? 2 : 14, R = L, T = 26, B = 56, mx = Math.max(0.6, ...P.map(o => Math.abs(o.X.net))) * 1.12, x = v => L + (W - L - R) * v / 100, y = v => T + (H - T - B) * (mx - v) / (2 * mx);
    const Q = P.map(o => ({ s: o.m.sym, n: o.m.name, x: x(o.m.cot.pct3), y: y(o.X.net), o })).sort((a, b) => a.y - b.y);
    for (let k = 0; k < 40; k++) for (let i = 0; i < Q.length; i++) for (let j = i + 1; j < Q.length; j++) { const dx = Q[j].x - Q[i].x, dy = Q[j].y - Q[i].y; if (Math.abs(dx) < 34 && Math.abs(dy) < 20) { const s = (20 - Math.abs(dy)) / 2 + 0.2; Q[i].y -= dy >= 0 ? s : -s; Q[j].y += dy >= 0 ? s : -s; } }
    const lab = s => s === 'FCPO' ? 'PO' : s === 'GDK' ? 'IV' : s, q = (a, b, t, an) => `<text x="${a}" y="${b}" font-size="12" text-anchor="${an}" fill="#7a847c">${t}</text>`;
    return `<div class="card"><h2>Where the evidence and the funds disagree</h2><p>Top left is the interesting corner: the evidence supports higher prices and funds are not in yet. Top right is crowded, so those markets can fall fast if the trend breaks.</p>
      <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block" role="img" aria-label="Evidence against fund positioning by market"><rect x="${L}" y="${T}" width="${x(50) - L}" height="${y(0) - T}" fill="#e8f3ea" rx="4"/><rect x="${x(50)}" y="${T}" width="${W - R - x(50)}" height="${y(0) - T}" fill="#f7f3e3" rx="4"/><rect x="${L}" y="${y(0)}" width="${x(50) - L}" height="${H - B - y(0)}" fill="#f3f2ec" rx="4"/><rect x="${x(50)}" y="${y(0)}" width="${W - R - x(50)}" height="${H - B - y(0)}" fill="#f9e9e5" rx="4"/>
      <line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="#a9afa8"/><line x1="${x(50)}" x2="${x(50)}" y1="${T}" y2="${H - B}" stroke="#a9afa8" stroke-dasharray="3 3"/>
      ${q(L, T - 9, sm ? 'Up, funds not in' : 'Evidence up, funds not in', 'start')}${q(W - R, T - 9, sm ? 'Up, funds in' : 'Evidence up, funds already in', 'end')}${q(L, H - B + 16, sm ? 'Down, funds out' : 'Evidence down, funds already out', 'start')}${q(W - R, H - B + 16, sm ? 'Down, funds long' : 'Evidence down, funds still long', 'end')}
      ${Q.map(o => `<g><title>${esc(o.n)}: evidence ${o.o.X.net > 0 ? '+' : '−'}${Math.abs(o.o.X.net).toFixed(2)}, funds at the ${ord(o.o.m.cot.pct3)} percentile</title><rect x="${Math.max(L, Math.min(W - R - 30, o.x - 15))}" y="${o.y - 9.5}" width="30" height="19" rx="5" fill="${Shell.color(o.s)}" stroke="#fff" stroke-width="1.5"/><text x="${Math.max(L, Math.min(W - R - 30, o.x - 15)) + 15}" y="${o.y + 4}" font-size="11" font-weight="700" text-anchor="middle" fill="#fff">${lab(o.s)}</text></g>`).join('')}
      <text x="${L}" y="${H - 12}" font-size="11.5" fill="#5d685f">${sm ? 'Most short' : 'Funds most short'}</text><text x="${x(50)}" y="${H - 12}" font-size="11.5" text-anchor="middle" fill="#5d685f">${sm ? 'Position, 3-year percentile' : 'Fund position, percentile of three years'}</text><text x="${W - R}" y="${H - 12}" font-size="11.5" text-anchor="end" fill="#5d685f">${sm ? 'Most long' : 'Funds most long'}</text></svg></div>`;
  }

  // ---------- dates that matter ----------
  function agenda(ms, C, days = 35, max = 14) {
    const t = new Date(), a = t.toISOString().slice(0, 10), b = new Date(+t + days * 864e5).toISOString().slice(0, 10), S = new Set(ms.map(m => m.sym)), by = {};
    ((C && C.events) || []).filter(e => e.date >= a && e.date <= b && e.importance >= 2 && e.cat !== 'Holiday' && !/weekly export sales|on-call|BCOM weights|Commitments|rig count|last trading day/.test(e.event) && e.markets.some(s => S.has(s))).forEach(e => { const k = e.date + e.event, o = by[k] ||= { ...e, markets: [] }; o.markets.push(...e.markets.filter(s => S.has(s) && !o.markets.includes(s))); });
    const wkly = new Set(); Object.keys(by).sort().forEach(k => { const o = by[k], n = o.event.replace(/\s*\(.*$/, ''); if (/\bweekly\b/i.test(o.event)) { if (wkly.has(n)) delete by[k]; wkly.add(n); } });
    const us = {}; Object.keys(by).forEach(k => { const o = by[k]; if (!/^(USDA|NASS|Winter wheat seedings)/.test(o.event)) return; const h = us[o.date]; if (!h) { us[o.date] = o; return; } h.also = [...(h.also || []), o.event]; o.markets.forEach(s => h.markets.includes(s) || h.markets.push(s)); h.importance = Math.max(h.importance, o.importance); delete by[k]; });
    Object.values(us).forEach(o => { if (o.also) { const N = [o.event, ...o.also].map(e => e.replace(/^(NASS|USDA) /, '').replace(/\s*\(.*$/, '')); o.event = `USDA: ${N.join(', ')}`; o.estimated = false; } });
    let E = Object.values(by).sort((x, y) => x.date < y.date ? -1 : x.date > y.date ? 1 : y.importance - x.importance); if (E.length > max) E = E.filter(e => e.importance >= 3).slice(0, max);
    if (!E.length) return '';
    return `<div class="card"><h2>Dates that matter <span class="note">next five weeks</span></h2><ul class="ag">${E.map(e => { const m = e.event.match(/^(.*?)\s*\((.*)\)\s*$/), n = m ? m[1] : e.event, note = m && !/^(tentative|date estimated)/.test(m[2]) ? m[2] : ''; return `<li class="${e.importance >= 3 ? 'big' : ''}"><time>${day(e.date)}${e.estimated ? '<i title="Estimated date">est.</i>' : ''}</time><div><span>${esc(n)}</span>${note ? `<p>${esc(note)}</p>` : ''}</div><span class="tks">${e.markets.slice(0, 6).map(Shell.tick).join('')}${e.markets.length > 6 ? `<i class="note">+${e.markets.length - 6}</i>` : ''}</span></li>`; }).join('')}</ul></div>`;
  }

  async function show() {
    const el = document.getElementById('overview'); if (!/^#overview/.test(location.hash)) history.replaceState(null, '', '#overview');
    const [O, I, C] = await Promise.all([Shell.overview(), Shell.insight(), get('data/calendar/calendar.json')]);
    if (!O) { el.innerHTML = '<div class="wrap"><div class="card"><p class="note">The front page has not been built yet.</p></div></div>'; return; }
    const ms = O.markets.filter(m => !m.error && m.price), X = s => I && I.markets[s], has = ms.filter(m => X(m.sym));
    const pick = has.length <= 5 ? has : has.slice().sort((a, b) => Math.abs(X(b.sym).net) - Math.abs(X(a.sym).net)).slice(0, D.cards || 6), rest = has.filter(m => !pick.includes(m));
    el.innerHTML = `<div class="wrap fp">${board(ms, I, C)}
      ${pick.length ? `${rest.length ? '<h2 class="sec">Where the evidence is strongest</h2>' : ''}<div class="cases">${pick.map(m => caseCard(m, X(m.sym))).join('')}</div>` : ''}
      ${rest.length ? `<details class="card more"><summary>The case for the other ${rest.length} markets</summary><div class="cases">${rest.map(m => caseCard(m, X(m.sym))).join('')}</div></details>` : ''}
      <div class="cols"><div>${crowdMap(has, I)}<div id="fpA"></div></div><div>${agenda(ms, C)}<div id="fpB"></div></div></div>
      <details class="nt"><summary>How the evidence is scored</summary><p class="note">Each factor is scored from the desk's own data and models, from −1 (points to a lower price) to +1 (supports a higher price), and weighted by how much it usually matters. Fund positioning is shown but not scored: in the desk's tests, betting against crowded funds has not paid. The desk read blends fundamentals (40%), technicals (30%), fund flows (20%) and season (10%). A strongly bullish or bearish view needs fundamentals, technicals and fund flows all on the same side, with no momentum warning and no crowded funds; each one missing lowers the view by a step. Built ${esc((I && I.generated) || O.generated)}. It sums up the evidence and is not itself a tested trading signal${D.mk ? '; rules that held up in tests are under Trade ideas' : ''}. Research use only, not investment advice.</p></details></div>`;
    if (typeof DeskWatch !== 'undefined' && DeskWatch.frontPage) DeskWatch.frontPage(document.getElementById('fpA'), document.getElementById('fpB')).catch(e => console.error(e));
  }

  // ---------- the Outlook tab, the same for every market: evidence, levels, dates, chart, headlines ----------
  // page(el, { sym, tech: [symbols], tags: [news tags], slot: html placed after the case, after: html at the end, more: [title, fn(el)] })
  const weekly = /weekly export sales|on-call|Commitments of Traders|storage report|petroleum status|Cattle on Feed weekly|weekly/i;
  async function page(el, o) {
    if (!el) return;
    el.innerHTML = `<div class="stack"><div class="stack" data-p="case"><div class="card"><p class="note">Loading…</p></div></div><div data-p="traps"></div>${o.slot || ''}<div data-p="tech"></div>${o.after || ''}<div class="card"><h2>Headlines</h2><div data-p="news"></div></div>${o.more ? `<details class="card more"><summary>${esc(o.more[0])}</summary><div data-p="more"></div></details>` : ''}</div>`;
    const q = n => el.querySelector(`[data-p="${n}"]`), box = q('case'), [O, I, C] = await Promise.all([Shell.overview(), Shell.insight(), get('data/calendar/calendar.json')]);
    if (!box || !box.isConnected) return;
    const m = (O?.markets || []).find(m => m.sym === o.sym && !m.error), X = I && I.markets[o.sym], r = X && risk(X), nm = (D.lower || {})[o.sym] || (m ? m.name.toLowerCase() : '');
    const t = new Date().toISOString().slice(0, 10), wk = new Date(Date.now() + 8 * 864e5).toISOString().slice(0, 10), W = ((C && C.events) || []).filter(e => e.markets.includes(o.sym) && e.date >= t && e.date <= wk && weekly.test(e.event));
    const lv = X ? (X.flips || []).filter(w => w.k !== 'date') : [], ag = m ? agenda([m], C, 45, 8) : '';
    box.innerHTML = `${X ? `<div class="card"><h2>The case for ${esc(nm)}</h2><p class="hl">${esc(X.headline || 'The evidence is balanced.')}</p>${evidence(X, { full: true })}${r ? `<p class="pos"><b>Positioning (shown, not scored):</b> ${esc(r.t)}</p>` : ''}</div>` : ''}
      ${m ? `<div class="grid g2"><div class="card"><h2>Price and the levels that matter</h2>${priceMap(m, X)}${m.vol && m.vol.text ? `<p>${esc(m.vol.text)}</p>` : ''}${m.support && m.support.idea && m.support.state === 'fired' ? `<p><b>Live setup at the 200-day average:</b> ${esc(m.support.idea.side)} ${esc(m.support.idea.instrument)} from ${esc(m.support.idea.entry)}, stop ${esc(m.support.idea.stop)}, target ${esc(m.support.idea.target)}.</p>` : ''}</div>
      <div class="card"><h2>What would change the view</h2>${lv.length ? flips({ flips: lv }) : ''}${ag.replace('<div class="card"><h2>Dates that matter <span class="note">next five weeks</span></h2>', '<h3>Dates</h3>').replace(/<\/div>$/, '')}${W.length ? `<p class="note keep">Also this week: ${W.filter((e, i) => W.findIndex(x => x.event.replace(/\s*\(.*$/, '') === e.event.replace(/\s*\(.*$/, '')) === i).slice(0, 4).map(e => `${esc(e.event.replace(/\s*\(.*$/, ''))}, ${day(e.date)}`).join('; ')}.</p>` : ''}</div></div>` : ''}`;
    if (typeof Traps !== 'undefined') Traps.now(q('traps'), o.sym);
    if (o.tech && typeof Tech !== 'undefined') Tech.mount(q('tech'), o.tech, { part: 'chart' });
    if (o.tags && typeof Intel !== 'undefined') Intel.news(q('news'), { tags: o.tags, n: 8, chips: false });
    if (o.more) { const d = el.querySelector('details.more'); d.addEventListener('toggle', () => { if (d.open && !d.dataset.on) { d.dataset.on = 1; o.more[1](q('more')); } }); }
  }
  // sections that hold two markets (cattle, milk): a switch above the page
  function pages(el, L) {
    if (!el) return; const k = '_ov_' + L.map(o => o.sym).join(''); let cur = L.find(o => o.sym === pages[k]) || L[0];
    const draw = () => { el.innerHTML = `<div class="tbar" style="margin:0 0 10px"><div class="grp">${L.map(o => `<button class="chip ${o === cur ? 'on' : ''}" data-s="${o.sym}">${esc(o.label)}</button>`).join('')}</div></div><div></div>`;
      el.querySelectorAll('[data-s]').forEach(b => b.onclick = () => { cur = L.find(o => o.sym === b.dataset.s); pages[k] = cur.sym; draw(); }); page(el.lastElementChild, cur); };
    draw();
  }
  return { show, page, pages, evidence, priceMap, flips, crowdMap, agenda };
})();
