// Trade ideas page of the US desk: live positions of every rule that held up in tests, the natural gas winter rules, and the weekly options read.
const Ideas = (() => {
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const f = (v, d = 2) => v == null || isNaN(v) ? '–' : Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const get = u => getJSON(u).catch(() => null), cap = s => s ? s[0].toUpperCase() + s.slice(1) : '';
  const { held, rule } = Playbook;

  function gas(W) {
    if (!W) return '';
    const p = W.premium || {}, last = (p.trades || []).slice(-1)[0], fo = W.follow;
    return `<div class="card"><h2>Natural gas winter rules <span class="note">${p.state === 'short' || fo ? 'live' : 'no position now'}</span></h2>
      <p><b>Sell the winter premium.</b> From 1 October, sell March against April when March trades 3% or more above it, and close when the gap is under 1% or on 13 February. ${p.state === 'short' ? `The rule has been short since ${esc(p.since)}.` : `The gap is now ${f(W.price.gap_pct, 1)}%, too small to sell.`}${last ? ` This winter's trade sold at ${f(100 * last.sold, 1)}¢ and closed at ${f(100 * last.bought, 1)}¢.` : ''} It won 19 of 22 winters.</p>
      <p><b>Follow a big change in the forecast.</b> When the two-week forecast moves 20 or more heating degree days between settlements, go with it for three days. ${fo ? `Live: ${esc(fo.side || '')} since ${esc(fo.since || fo.date || '')}.` : `The last move was ${f(Math.abs(W.forecast.chg), 0)} degree days, so there is no signal.`} It made money in 21 of 27 winters.</p><p><a href="#energy/ng/weather">Forecast and history</a></p></div>`;
  }
  function options(O, V) {
    const M = O && O.markets || {}, K = Object.keys(M), on = K.filter(k => M[k].idea.lean !== 'neutral').sort((a, b) => Math.abs(M[b].score) - Math.abs(M[a].score)), off = K.filter(k => M[k].idea.lean === 'neutral'); if (!K.length) return '';
    const read = s => { const m = (V && V.markets || []).find(x => x.sym === s); if (!m || !m.view) return '–'; const a = /bull/.test(m.view) ? 'bullish' : /bear/.test(m.view) ? 'bearish' : 'neutral'; return `<span class="vb ${m.shade}">${esc(cap(m.view))}</span>${a !== 'neutral' ? ` <span class="note">${a === M[s].idea.lean ? 'agrees' : 'disagrees'}</span>` : ''}`; };
    return `<div class="card"><h2>From options and open interest <span class="note">settlements of ${esc(K.map(k => M[k].asof).sort().pop())}</span></h2><p>Patterns in price, open interest and option flow that held up in both halves of 2006 to 2026. They are weaker than the settlement rules above, so check them against the desk's own read.</p>
      ${on.length ? `<div class="tbl"><table class="plain"><thead><tr><th class="l">Market</th><th class="l">Idea</th><th class="l">Signal</th><th class="l">Desk read</th></tr></thead><tbody>${on.map(s => `<tr><td class="l">${Shell.tick(s)} <b>${esc(M[s].name)}</b></td><td class="l"><span class="${M[s].idea.lean === 'bullish' ? 'up' : 'dn'}">${esc(M[s].idea.structure)}</span></td><td class="l">${esc(M[s].active.map(a => a.text.split(':')[0]).join('; '))}</td><td class="l">${read(s)}</td></tr>`).join('')}</tbody></table></div>` : '<p>No market has a signal this week.</p>'}
      ${off.length ? `<p class="note">No signal this week: ${off.map(k => esc(M[k].name)).join(', ')}.</p>` : ''}
      <details><summary>Vol, positioning and strikes for each market</summary><div id="idBlocks"></div></details></div>`;
  }
  async function show() {
    const el = document.getElementById('optsig'); history.replaceState(null, '', '#ideas');
    const [C, H, D, W, O, V] = await Promise.all([get('data/livestock/derived/playbook_cattle.json'), get('data/livestock/derived/playbook_hogs.json'), get('data/dairy/derived/playbook.json'), get('data/energy/wx/winter.json'), OptSig.load(), Shell.overview()]);
    const T = [C, H, D].filter(Boolean).flatMap(p => p.trades.filter(held).map(t => ({ t, since: p.stats_since, asof: p.as_of }))).sort((a, b) => (b.t.positions.length > 0) - (a.t.positions.length > 0) || b.t.stats.sharpe - a.t.stats.sharpe), live = T.filter(x => x.t.positions.length), idle = T.filter(x => !x.t.positions.length), as = T.map(x => x.asof).sort().pop();
    el.innerHTML = `<div class="wrap"><div class="stack">${live.map(x => rule(x.t, x.since)).join('')}${gas(W)}${options(O, V)}
      ${idle.length ? `<details class="card more"><summary>Rules that held up in tests with no position now (${idle.length})</summary><div class="stack">${idle.map(x => rule(x.t, x.since)).join('')}</div></details>` : ''}
      <p class="note">Positions on the settlements of ${esc(as || '–')}. Results assume a fill at settlement for one lot after half a bid-ask spread a side; milk products and feeder cattle are thin, so larger size moves prices. Research only, not investment advice.</p></div></div>`;
    const d = el.querySelector('#idBlocks'); if (d) d.parentElement.addEventListener('toggle', e => { if (e.target.open && !d.innerHTML) d.innerHTML = Object.keys(O.markets).map(s => OptSig.block(s, O.markets[s])).join(''); });
  }
  return { show };
})();
