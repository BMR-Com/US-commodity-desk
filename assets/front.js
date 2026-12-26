// Front-page blocks of the US desk, filled into the shared front page (overview.js): crops at weather risk, spreads furthest from normal,
// live positions of tested rules, headlines and the call record. Data: extracts in data/insight/insight.json (models/insight.py).
const DeskWatch = (() => {
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const f = (v, d = 2) => v == null || isNaN(v) ? '–' : Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sn = (v, d = 2) => v == null ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + f(Math.abs(v), d);
  const MO = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], day = d => `${+d.slice(8, 10)} ${MO[+d.slice(5, 7) - 1]}`;
  const cap = s => s ? s[0].toUpperCase() + s.slice(1) : '';

  function weather(L) {
    if (!L || !L.length) return '';
    return `<div class="card"><h2>Crops at weather risk <span class="note">next 16 days</span></h2><ul class="wxl">${L.map(r => { const p = r.n16 ? r.f16 / r.n16 : 1, dry = p < 0.6, hot = r.hot >= 3;
      return `<li>${Shell.tick(r.sym)}<div><b>${esc(r.where)}</b> <span class="note">${esc(r.crop)}, ${esc(r.stage.replace('/', ' and '))}</span>
        <div class="wxb" title="Rain forecast against the 2006–2025 average for the same dates"><i style="width:${Math.min(100, 100 * p).toFixed(0)}%" class="${dry ? 'd' : ''}"></i></div>
        <p>${f(r.f16, 0)} mm of rain forecast against a usual ${f(r.n16, 0)}; ${r.p30 < 0.75 * r.n30 ? `the last 30 days were dry too (${f(r.p30, 0)} of ${f(r.n30, 0)} mm)` : `the last 30 days brought ${f(r.p30, 0)} mm, normal is ${f(r.n30, 0)}`}.${hot ? ` Highs average ${f(r.tmax, 0)}°C, ${f(r.hot, 0)}° above normal.` : ''}</p></div></li>`; }).join('')}</ul></div>`;
  }
  // the Spreads and vol tab of a market
  const tab = s => ({ HE: '#h-rv', LE: '#c-rv', GF: '#c-rv' })[s] || (k => !k ? '#sheet' : k.c === 'metals' ? k.base + 'px' : k.base + k.t.replace('outlook', 'rv'))(DESK.mk[s]);
  function spreads(L) {
    if (!L || !L.length) return '';
    const years = (p, n) => p >= 99 ? `highest of ${n} years` : p <= 1 ? `lowest of ${n} years` : p >= 50 ? `above ${Math.round(p * n / 100)} of ${n} years` : `below ${Math.round((100 - p) * n / 100)} of ${n} years`;
    return `<div class="card"><h2>Spreads furthest from normal</h2><p>Nearer month less the later one, against the same spread at this point of past seasons. A high reading means nearby supply is tight; a low one means the market pays to store.</p><div class="tbl"><table class="plain"><thead><tr><th class="l">Spread</th><th>Now</th><th>Usual</th><th class="l">Against past years</th></tr></thead><tbody>${L.map(x => { const dp = /¢|cwt|bbl/.test(x.unit || '') ? 2 : 3;
      return `<tr><td class="l"><a class="nw" href="${tab(x.sym)}">${Shell.tick(x.sym)}${esc(x.pair)}</a></td><td class="${x.v > 0 ? 'up' : x.v < 0 ? 'dn' : ''}">${sn(x.v, dp)}</td><td>${sn(x.med, dp)}</td><td class="l"><span class="pd nw"><b><u style="left:${x.pct}%" class="x"></u></b><i>${years(x.pct, x.n)}</i></span></td></tr>`; }).join('')}</tbody></table></div></div>`;
  }
  function rules(L) {
    if (!L || !L.length) return '';
    const seen = new Set(), R = L.filter(r => { const k = r.contract + r.side; if (seen.has(k)) return false; seen.add(k); return true; }).filter(r => Math.abs(r.edge_usd || 0) >= 500).sort((a, b) => b.edge_usd - a.edge_usd).slice(0, 6); if (!R.length) return '';
    const dp = u => u === '$/lb' ? 3 : 2;
    return `<div class="card"><h2>Tested rules with a live position</h2><p>Cash-settlement rules that held up in every period tested. The estimate is where the rule expects the contract to settle.</p><div class="tbl"><table class="plain"><thead><tr><th class="l">Position</th><th>Futures</th><th>Estimate</th><th>Edge a lot</th><th>Right</th></tr></thead><tbody>${R.map(r => `<tr><td class="l"><b class="${r.side === 'long' ? 'up' : 'dn'}">${cap(r.side)}</b> ${esc(r.contract)}</td><td>${f(r.futures, dp(r.unit))}</td><td>${f(r.estimate, dp(r.unit))}</td><td>$${f(r.edge_usd, 0)}</td><td>${f(r.hit, 0)}%</td></tr>`).join('')}</tbody></table></div><p><a href="#ideas">All rules, entries and exits</a></p></div>`;
  }
  function record(R) {
    if (!R || !R.h || !R.h['1d']) return '';
    const H = { '1d': 'Next day', '5d': 'Next 5 days', '20d': 'Next 20 days' };
    return `<div class="card"><h2>How the desk's calls have done</h2><p>${f(R.n, 0)} daily calls logged since ${day(R.first)}. Calls a day apart overlap, so the number of independent readings is far smaller.</p><div class="tbl"><table class="plain"><thead><tr><th class="l">Horizon</th><th>Calls</th><th>Independent</th><th>Right</th><th>By chance</th></tr></thead><tbody>${Object.entries(R.h).map(([k, x]) => `<tr><td class="l">${H[k]}</td><td>${f(x.n, 0)}</td><td>${f(x.n_eff, 0)}</td><td>${f(x.hit, 0)}%</td><td>${f(x.base, 0)}%</td></tr>`).join('')}</tbody></table></div></div>`;
  }
  async function frontPage(a, b) {
    const I = await Shell.insight(); if (!I || !a || !b) return;
    a.className = b.className = 'stack';
    const heat = typeof Heat !== 'undefined' ? await Heat.card() : '';   // the heat card covers Brazil, so its places drop out of the risk list
    a.innerHTML = heat + weather((I.weather || []).filter(r => !heat || !/Mato Grosso|Bahia|Goiás|Paraná|Grande do Sul/.test(r.where))) + spreads(I.spreads); 
    b.innerHTML = rules(I.rules) + `<div class="card"><h2>Headlines</h2>${(I.flash || []).map(x => `<p><b>${day(x.d)}, export sale:</b> ${esc(x.t.replace(/^Private exporters reported /, '').replace(/^./, c => c.toUpperCase()))}</p>`).join('')}<div id="fpNews"></div></div>` + record(I.record);
    if (typeof Intel !== 'undefined') Intel.news(document.getElementById('fpNews'), { n: 9, chips: false });
  }
  return { frontPage };
})();
