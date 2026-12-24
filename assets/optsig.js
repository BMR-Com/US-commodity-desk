// Options and open interest: this week's ideas, where volatility stands, and the detail for each market. Same file on both desks.
// Data: data/optsig/optsig.json (weekly). Softs also: data/optsig/vol_ideas.json, data/optsig/support_ideas.json, data/options/roll.json.
// OptSig.card(el, syms) on a market's tab; OptSig.show() for the softs Trade ideas page; OptSig.block(sym, m) for one market's detail.
const OptSig = (() => {
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])), cap = s => s ? s[0].toUpperCase() + s.slice(1) : '';
  const n = (v, d = 1) => v == null || isNaN(v) ? '–' : Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sg = (v, d = 1) => v == null ? '–' : `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : ''}">${v > 0 ? '+' : v < 0 ? '−' : ''}${n(Math.abs(v), d)}</span>`;
  const ordn = v => { if (v == null || isNaN(v)) return '–'; const k = Math.round(v); return k + (k % 100 >= 11 && k % 100 <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[k % 10] || 'th')); };
  const day = d => d ? new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }) : '';
  const pd = (p, t) => p == null ? '–' : `<span class="pd"${t ? ` title="${esc(t)}"` : ''}><b><u class="${p >= 85 || p <= 15 ? 'x' : ''}" style="left:${p}%"></u></b><i>${ordn(p)}</i></span>`;
  const plural = l => l.replace('straddle(s)', /^\w+ 1 /.test(l) ? 'straddle' : 'straddles'), tidy = s => s.replace(/\(vega-neutral\)/, '').replace(/ ?ATM /g, ' at-the-money ').replace(/\bpts?\b/g, 'points').replace(/\bpct\b/g, 'percentile').replace(/3m\s*[−–-]\s*6m/g, '3-month less 6-month').replace(/\b(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (has been|is in)\b/g, (_, m, v) => ({ Jan: 'January', Feb: 'February', Mar: 'March', Apr: 'April', Jun: 'June', Jul: 'July', Aug: 'August', Sep: 'September', Oct: 'October', Nov: 'November', Dec: 'December' })[m] + ' ' + v).replace(/sugar no\. 11/g, 'sugar').trim();
  const NM = { KC: 'Coffee', SB: 'Sugar', CC: 'Cocoa', CT: 'Cotton' }, nm = (s, x) => NM[s] || (x && x.name) || s;
  const why = t => t.replace(/^1-month skew: calls rich/, 'Calls dear against puts at one month').replace(/^1-month skew: puts rich/, 'Puts dear against calls at one month').replace(/: has tended to be followed by/, ', a pattern followed by');
  const memo = {}, J = u => memo[u] || (memo[u] = fetch(u + '?v=' + Date.now().toString().slice(0, 8)).then(r => r.ok ? r.json() : null).catch(() => null)), soft = () => !!(window.DESK && DESK.volIdeas);
  const load = () => J('data/optsig/optsig.json').then(d => { if (d && !d.checked) { d.checked = 1; for (const k of Object.keys(d.markets)) if (optStale(d.markets[k].asof)) { d.stale = d.stale || d.markets[k].asof; delete d.markets[k]; } } return d; });
  const loadVI = () => soft() ? J('data/optsig/vol_ideas.json') : Promise.resolve(null), loadSU = () => soft() ? J('data/optsig/support_ideas.json') : Promise.resolve(null), loadRO = () => soft() ? J('data/options/roll.json') : Promise.resolve(null);
  const fresh = V => V && V.readings && !optStale(Object.values(V.readings).map(r => r.date).sort().pop()) ? V : null;

  // ---------- one table with every live idea ----------
  function read(O, s, lean) {
    const m = ((O && O.markets) || []).find(x => x.sym === s); if (!m || !m.view) return '–';
    const a = /bull/.test(m.view) ? 'bullish' : /bear/.test(m.view) ? 'bearish' : 'neutral';
    return `<span class="vb ${m.shade}">${esc(cap(m.view))}</span>${lean && a !== 'neutral' ? ` <span class="note">${a === lean ? 'agrees' : 'disagrees'}</span>` : ''}`;
  }
  // what a spread collects or costs at the latest futures close (support_ideas.json, prices)
  const cost = (S, s, a) => { const p = ((S && S.prices) || {})[s]; if (!p || p.structure !== a) return ''; const m = v => '$' + (Math.round(v / 10) * 10).toLocaleString('en-US');
    return `<br><span class="note">${p.sell ? `Collects about ${m(p.usd)} a lot and can lose ${m(p.usd_lost)}` : `Costs about ${m(p.usd)} a lot, the most it can lose`}; breaks even at ${n(p.breakeven, p.breakeven > 1000 ? 0 : 1)} (${day(p.date_now)} futures, ${day(p.vol_date)} vols).</span>`; };
  function ideas(d, V, S, O, syms) {
    const ok = s => !syms || syms.includes(s), M = (d && d.markets) || {}, dir = [], vol = [];
    Object.keys(M).filter(s => ok(s) && M[s].idea.lean !== 'neutral').sort((a, b) => Math.abs(M[b].score) - Math.abs(M[a].score)).forEach(s => { const m = M[s], [a, b] = m.idea.structure.split(/: (.*)/);
      dir.push(`<tr><td class="l">${Shell.tick(s)} <b>${esc(nm(s, m))}</b></td><td class="l"><b class="${m.idea.lean === 'bullish' ? 'up' : 'dn'}">${esc(a)}</b>${b ? `<br><span class="note">${esc(cap(b))}.</span>` : ''}${cost(S, s, a)}</td><td class="l">${m.active.map(x => esc(why(x.text)) + '.').join('<br>')}</td><td class="l">${read(O, s, m.idea.lean)}</td><td class="l">${esc(cap((m.active[0] || {}).strength || ''))}</td></tr>`); });
    Object.entries((S && S.markets) || {}).filter(([s, m]) => ok(s) && m.state === 'fired' && m.idea).forEach(([s, m]) => { const I = m.idea, o = I.options, dp = I.entry > 1000 ? 0 : 2;
      dir.push(`<tr><td class="l">${Shell.tick(s)} <b>${esc(nm(s, m))}</b></td><td class="l"><b class="up">${esc(I.side)} ${esc(m.contract)} from ${n(I.entry, dp)}, stop ${n(I.stop, dp)}, target ${n(I.target, dp)}</b>${o && !optStale(o.vol_date) ? `<br><span class="note">Or ${esc(o.structure[0].toLowerCase() + o.structure.slice(1))}${o.credit != null ? ` for about ${n(o.credit, dp)}` : ''}</span>` : ''}</td><td class="l">Held its 200-day average on ${day(m.fired)} after a selloff, while the spread and cash stayed firm. Now ${n(I.now, dp)}.</td><td class="l">${read(O, s, 'bullish')}</td><td class="l">Tested, few cases</td></tr>`); });
    ((fresh(V) || {}).ideas || []).filter(i => ok(i.sym)).forEach(i => { const [a, b] = tidy(i.title).split(/: (.*)/);
      vol.push(`<tr><td class="l">${Shell.tick(i.sym)} <b>${esc(nm(i.sym, i))}</b></td><td class="l"><b>${esc(b ? cap(b) : a)}</b>${b ? `<br><span class="note">${esc(a)}</span>` : ''}</td><td class="l">${esc(tidy(i.why[0]))}</td><td class="l">${read(O, i.sym)}</td><td class="l">${esc(cap(i.conviction))}</td></tr>`); });
    if (!dir.length && !vol.length) return '';
    const one = dir.length && vol.length, grp = (t, r) => r.length ? (one ? `<tr class="gr"><td class="l" colspan="5">${t}</td></tr>` : '') + r.join('') : '';
    return `<div class="tbl"><table class="plain ideas"><thead><tr><th class="l">Market</th><th class="l">Idea</th><th class="l">Why now</th><th class="l">Desk read</th><th class="l">Confidence</th></tr></thead><tbody>${grp('Price direction', dir)}${grp('Volatility, hedged with futures, so not a view on price', vol)}</tbody></table></div>`;
  }
  const quiet = (d, syms) => { const M = (d && d.markets) || {}, q = Object.keys(M).filter(s => (!syms || syms.includes(s)) && M[s].idea.lean === 'neutral').map(s => nm(s, M[s])); return q.length ? `<p class="note">No direction signal from options this week: ${esc(q.join(', '))}.</p>` : ''; };
  function closed(S, syms) {
    const L = Object.entries((S && S.markets) || {}).filter(([s, m]) => (!syms || syms.includes(s)) && ['stopped', 'target', 'watch', 'approaching'].includes(m.state)).map(([s, m]) => { const I = m.idea || {}, dp = (I.entry || 0) > 1000 ? 0 : 2;
      return m.state === 'approaching' ? `${nm(s, m)} is selling off toward its 200-day average (${n(m.ma200, m.ma200 > 1000 ? 0 : 2)}).` : `${nm(s, m)} touched its 200-day average on ${day(m.fired)}; from ${n(I.entry, dp)} it ${m.state === 'stopped' ? 'fell through the stop' : m.state === 'target' ? `reached ${n(I.target, dp)}` : `is now ${n(I.now, dp)}`}.`; });
    return L.length ? `<p><b>Other tests of the 200-day average.</b> ${esc(L.join(' '))} Neither had a confirming signal, so ${L.length > 1 ? 'they were not trades' : 'it was not a trade'}.</p>`.replace('Neither had', L.length > 2 ? 'None had' : L.length > 1 ? 'Neither had' : 'It had no').replace('It had no a', 'It had no') : '';
  }

  // ---------- where volatility stands ----------
  function stands(d, V, syms) {
    const R = (fresh(V) || {}).readings || {}, K = Object.keys(R).filter(s => !syms || syms.includes(s)); if (!K.length) return '';
    const say = (r, x) => [x.iv_minus_rv_pct >= 80 ? 'dear against recent moves' : x.iv_minus_rv_pct <= 20 ? 'cheap against recent moves' : '', r.s36_pct >= 80 ? 'nearby dear against later months' : r.s36_pct <= 20 ? 'nearby cheap against later months' : '', r.rr_pct >= 85 ? 'calls dear against puts' : r.rr_pct <= 15 ? 'puts dear against calls' : ''].filter(Boolean).join('; ') || 'nothing unusual';
    const q = v => v == null ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + n(Math.abs(v)), c = (v, p, t) => `<td class="l"><span class="vp"><b>${v}</b>${pd(p, t)}</span></td>`;
    return `<div class="tbl"><table class="plain stands"><thead><tr><th class="l">Market</th><th class="l">1-month implied, since 2005</th><th>Realized, 20 days</th><th class="l">Implied less realized, 3 years</th><th class="l">3-month less 6-month, since 2005</th><th class="l">Calls less puts, since 2005</th><th class="l">Reading</th></tr></thead><tbody>
      ${K.map(s => { const m = (d && d.markets[s]) || {}, r = R[s], x = m.vol || {}; return `<tr><td class="l"><span class="nw">${Shell.tick(s)} <b>${esc(nm(s, m))}</b></span></td>${c(n(r.atm_1m) + '%', r.atm_1m_pct)}<td>${n(r.rv20)}%</td>${c(q(x.iv_minus_rv), x.iv_minus_rv_pct)}${c(q(r.s36), r.s36_pct)}${c(q(r.rr25), r.rr_pct)}<td class="l">${esc(cap(say(r, x)))}.</td></tr>`; }).join('')}</tbody></table></div>`;
  }
  const legs = (V, syms) => { const L = ((fresh(V) || {}).ideas || []).filter(i => !syms || syms.includes(i.sym)); return L.length ? `<details><summary>Legs, hedging and risk of each volatility idea</summary><div class="two">${L.map(i => `<section class="ib"><h3>${Shell.tick(i.sym)} ${esc(nm(i.sym, i))}: ${esc(tidy(i.title))}</h3><ul>${i.legs.map(l => `<li>${esc(tidy(plural(l)))}</li>`).join('')}</ul>${i.why.slice(1).map(w => `<p>${esc(tidy(w))}</p>`).join('')}<p><b>Risk.</b> ${esc(tidy(i.risk))}</p></section>`).join('')}</div></details>` : ''; };
  function roll(R, syms) {
    const M = (R && R.markets) || {}, K = Object.keys(M).filter(k => !syms || syms.includes(k)); if (!K.length) return '';
    return `<div class="card"><h2>Front-month roll</h2>${K.map(k => { const r = M[k]; return `<p>${Shell.tick(k)} <b>${esc(r.name)} ${esc(r.label)}: ${esc(r.state)} roll.</b> ${esc(r.T0_kind)} ${day(r.T0) || esc(r.T0)}, ${r.k} business days away, with ${r.rem}% of open interest left${r.pct != null ? `, the ${ordn(r.pct)} percentile of past rolls` : ''}. ${esc(r.text || '')}</p>`; }).join('')}<p class="note">${esc(R.note || '')}</p></div>`;
  }

  // ---------- one market in detail ----------
  function block(sym, m) {
    const I = m.idea, R = m.read, V = m.vol, U = m.us_vol, w = (v, p) => v == null ? '' : p;
    const vol = V ? `<div class="tbl"><table class="plain"><thead><tr><th class="l">Tenor</th><th>At the money</th><th>10% below</th><th>10% above</th><th>Above less below</th><th class="l">1 year</th><th class="l">3 years</th><th class="l">Since 2005</th><th>Usual this month</th></tr></thead><tbody>
        ${V.tenors.map(t => `<tr><td class="l">${esc(t.tenor)}</td><td><b>${n(t.atm)}</b></td><td>${n(t.p90)}</td><td>${n(t.c110)}</td><td>${sg(t.skew)}</td><td class="l">${pd(t.pct_1y)}</td><td class="l">${pd(t.pct_3y)}</td><td class="l">${pd(t.pct_all)}</td><td>${n(t.month_median)}</td></tr>`).join('')}</tbody></table></div>
        <p>1-month implied vol has moved ${sg(V.iv_chg_1w)} points in a week and ${sg(V.iv_chg_1m)} in a month. It stands ${sg(V.iv_minus_rv)} points against the last 20 days' realized vol (${ordn(V.iv_minus_rv_pct)} percentile of three years). Calls trade ${sg(V.rr25)} points against puts at 25 delta (${ordn(V.rr25_pct_3y)} percentile).</p>` :
      U && U.atm ? `<p><b>Volatility.</b> ${esc(cap(U.label || 'front month'))} implied ${n(U.atm)}% against ${n(U.rv20)}% realized over 20 days${U.pct_hist != null ? `, the ${ordn(U.pct_hist)} percentile of the desk's ${U.hist_days} days of CME history` : ''}${U.rr25 != null ? `; calls ${sg(U.rr25, 2)} points against puts at 25 delta` : ''}.</p>` : '';
    return `<section class="ib"><h3>${Shell.tick(sym)} ${esc(nm(sym, m))}: ${esc(I.lean)} <span class="note">settlements of ${day(m.asof)}</span></h3>
      <p><b class="${I.lean === 'bullish' ? 'up' : I.lean === 'bearish' ? 'dn' : ''}">${esc(I.structure)}.</b></p>
      ${m.active.length ? `<ul>${m.active.map(a => `<li>${esc(why(a.text))} <span class="note">(${esc(a.strength)})</span></li>`).join('')}</ul>` : ''}
      <p><b>Positioning.</b> ${esc(cap(R.quadrant))} over 20 days: price ${sg(R.r20)}%, futures open interest ${sg(R.oi_chg20)}% (${ordn(R.oi_chg20_pct)} percentile).${w(R.call_share, ` Calls are ${n(R.call_share, 0)}% of option open interest, the ${ordn(R.call_share_pct)} percentile of three years`)}${w(R.call_vol_share, `, and ${n(R.call_vol_share, 0)}% of the week's option volume`)}${w(R.call_share, '.')}${w(R.call_oi_chg20, ` Over 20 days call open interest moved ${sg(R.call_oi_chg20)}% and put open interest ${sg(R.put_oi_chg20)}%.`)}</p>
      ${vol}${I.risk ? `<p class="note">${esc(I.risk)}</p>` : ''}</section>`;
  }
  const detail = (d, syms) => { const K = Object.keys((d && d.markets) || {}).filter(s => !syms || syms.includes(s)); return K.length ? `<details class="card more"><summary>Positioning, volatility and strikes${K.length > 1 ? ' for each market' : ''}</summary>${K.map(s => block(s, d.markets[s])).join('')}</details>` : ''; };

  async function build(syms) {
    const [d, V, S, R, O] = await Promise.all([load(), loadVI(), loadSU(), loadRO(), Shell.overview()]), T = ideas(d, V, S, O, syms), St = stands(d, V, syms), as = Object.values((d && d.markets) || {}).map(m => m.asof).sort().pop();
    if (!d) return ''; if (!as) return `<div class="card"><h2>Ideas from options and open interest</h2>${optNote(d.stale, 'Options read')}</div>`;
    return `<div class="card"><h2>${syms ? 'Trade ideas' : 'Live ideas'} <span class="note">options settlements of ${day(as)}</span></h2>${T}${quiet(d, syms)}${closed(S, syms)}</div>
      ${St ? `<div class="card"><h2>Where volatility stands</h2>${St}${legs(V, syms)}<p class="note">Percentages are implied volatility a year. Calls less puts is the 25-delta risk reversal. Options with less than 15 days left are never used.</p></div>` : ''}${roll(R, syms)}${detail(d, syms)}
      ${syms ? '' : '<p class="note">Direction ideas come from patterns in price, open interest and options that held up in both halves of 2006 to 2026; most such patterns did not. Volatility ideas are modelled from constant-maturity vols, not fills, and later months trade wide. Check live prices. Research only, not investment advice.</p>'}`;
  }
  async function card(el, syms) { const d = await load(); if (d && syms.some(s => d.markets[s])) el.innerHTML = `<div class="stack" style="margin-top:14px">${await build(syms)}</div>`; }
  async function show() {
    const el = document.getElementById('optsig'); history.replaceState(null, '', '#ideas');
    el.innerHTML = '<div class="card"><p class="note">Loading…</p></div>';
    el.innerHTML = `<div class="wrap"><div class="stack">${await build(null) || '<div class="card"><p class="note">Not built yet.</p></div>'}</div></div>`;
  }
  return { card, show, load, block };
})();
