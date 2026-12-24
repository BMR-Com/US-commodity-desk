// Trader tools: the trader sheet (Summary page) and the per-market spreads / crush / volatility / report-day view.
const RVView = (() => {
  const G = 'data/grains/derived/';
  const f = (v, d = 2) => v == null || isNaN(v) ? '–' : (+v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }).replace('-', '−');
  const sg = (v, d = 1, suf = '') => v == null || isNaN(v) ? '–' : `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : ''}">${v > 0 ? '+' : ''}${f(v, d)}${suf}</span>`;
  const ord = v => { if (v == null) return '–'; const n = Math.round(v); return n + (n % 100 >= 11 && n % 100 <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th')); };
  const k = v => v == null ? '–' : (v >= 0 ? '+' : '') + (Math.abs(v) >= 1000 ? (v / 1000).toFixed(0) + 'k' : v.toFixed(0));
  const usd = v => v == null ? '–' : '$' + Math.round(v).toLocaleString('en-US');
  const spark = (a, w = 90, h = 22) => { if (!a || a.length < 2) return ''; const mn = Math.min(...a), mx = Math.max(...a), r = mx - mn || 1;
    return `<svg width="${w}" height="${h}" class="spark"><polyline fill="none" stroke="#2f6b3a" stroke-width="1.4" points="${a.map((v, i) => `${(i / (a.length - 1) * w).toFixed(1)},${(h - 2 - (v - mn) / r * (h - 4)).toFixed(1)}`).join(' ')}"/></svg>`; };
  // where today sits between a low and a high, with a tick at the usual level
  const rng = (lo, mid, hi, now, d = 2, suf = '') => { if ([lo, hi, now].some(v => v == null || isNaN(v)) || hi <= lo) return '–'; const a = Math.min(lo, now), b = Math.max(hi, now), x = v => (100 * (v - a) / (b - a)).toFixed(1), out = now > hi || now < lo;
    return `<span class="rg" title="${f(lo, d)}${suf} to ${f(hi, d)}${suf}, usually ${f(mid, d)}${suf}"><i>${f(lo, d)}${suf}</i><b><s style="left:${x(lo)}%;width:${x(hi) - x(lo)}%"></s><em style="left:${x(mid)}%"></em><u class="${out ? 'x' : ''}" style="left:${x(now)}%"></u></b><i>${f(hi, d)}${suf}</i></span>`; };
  const say = r => { if (!r) return ''; const a = r.split(':')[0].replace(/^tight.*/, 'tight').replace(/^wide.*/, 'loose'); return a[0].toUpperCase() + a.slice(1); };
  const dm = t => { const [y, m, d] = t.split('-'); return `${+d} ${MON[m - 1]}`; };

  // ── trader sheet ──
  async function sheet(el) {
    const S = await getJSON('data/summary/sheet.json').catch(() => null);
    if (!S) { el.innerHTML = '<p class="note">Trader sheet not built yet.</p>'; return; }
    const R = S.rows;
    const mv = r => { if (!r.event) return '–'; const n = r.event.replace(/^(NASS|USDA) /, '').replace(/\s*\(.*$/, ''), d = r.event_date || ''; return `<b>${d}</b> ${n}${r.event_move != null ? `<br><span class="note">±${f(r.event_move)} (${usd(r.event_move_usd)}); 1 in 10 ±${f(r.event_p90)}</span>` : ''}`; };
    el.innerHTML = `<div class="tbl"><table class="ts">
      <tr><th class="l">Market</th><th>Last</th><th>Nearest spread</th><th>Of full carry</th><th>Spread, percentile</th><th>Funds net<br>on the week</th><th>10-year<br>percentile</th><th>Export sales<br>against usual</th><th>A normal day</th><th>Volatility,<br>percentile</th><th class="l">Next report and its usual move</th></tr>
      ${R.map(r => `<tr><td class="l"><b>${r.name}</b><br><span class="note">${r.contract || ''}</span></td>
        <td><b>${f(r.last, r.last > 100 ? 2 : 3)}</b><br>${sg(r.chg, 2)}</td>
        <td>${r.spread ? `<b>${f(r.spread_v)}</b><br><span class="note">${r.spread}</span>` : '–'}</td><td>${r.pct_full != null ? `${r.pct_full}%` : '–'}</td><td>${r.spread_pct != null ? ord(r.spread_pct) : '–'}</td>
        <td>${k(r.mm_net)}<br><span class="note">${k(r.mm_dn)}</span></td><td>${ord(r.mm_pct10)}</td>
        <td>${r.esr_pace ? `${Math.round(r.esr_pace * 100)}% / ${Math.round(r.esr_norm * 100)}%` : '–'}</td>
        <td>${r.day_move != null ? `±${f(r.day_move)}<br><span class="note">${usd(r.day_move_usd)}</span>` : '–'}</td><td>${r.hv20 != null ? `${f(r.hv20, 0)}%, ${ord(r.hv_pct)}` : '–'}</td><td class="l" data-w="x"><span class="nw">${mv(r)}</span></td></tr>`).join('')}</table></div>
      <h3 style="margin-top:18px">Between markets</h3><div class="tbl"><table class="plain" style="max-width:760px"><tr><th class="l">Relationship</th><th>Now</th><th>10-year median</th><th>10-year percentile</th><th>20-day change</th></tr>
        ${S.crush ? `<tr><td class="l">Board crush, nearest months ($/bu)</td><td>${f(S.crush.crush)}</td><td>${f(S.crush.crush_med10)}</td><td>${ord(S.crush.crush_pct10)}</td><td>–</td></tr>
        <tr><td class="l">Oil's share of crush value (%)</td><td>${f(S.crush.oil_share, 1)}</td><td>${f(S.crush.share_med10, 1)}</td><td>${ord(S.crush.share_pct10)}</td><td>–</td></tr>` : ''}
        ${S.ratios.map(x => `<tr><td class="l">${x.name} <span class="note">${x.unit}</span></td><td>${f(x.now, x.unit === 'ratio' ? 2 : 1)}</td><td>${f(x.med10, x.unit === 'ratio' ? 2 : 1)}</td><td>${ord(x.pct10)}</td><td>${sg(x.chg_20d, x.unit === 'ratio' ? 2 : 1)}</td></tr>`).join('')}</table></div>
      <p class="note">Curve: nearest spread with % of full carry (storage at the CBOT tariff 0.165¢/bu/day plus interest at the ${S.rate}% T-bill) and its percentile vs the same spread at the same point in the last 15 years. Near full carry = the market is paying to store (ample supply); inverted = nearby scarcity. Funds: managed-money net and weekly change (futures only), 10-year percentile. CTA triggers: price levels where trend-following signals flip. Vol: 20-day realized volatility (percentile vs 10 years) and the 1-σ daily move. Typical catalyst move: median absolute move on that report day since 2006, with the 90th percentile. Flags are rule-based prompts for a closer look, not trade calls. ${S.generated}.</p>`;
  }

  // ── per-market view ──
  async function mount(el, sym) {
    const [R, X] = await Promise.all([getJSON(G + 'rv.json').catch(() => null), getJSON(G + 'report_reaction.json').catch(() => null)]);
    const M = R?.markets?.[sym], E = X?.markets?.[sym];
    if (!M && !E) { el.innerHTML = '<div class="card"><p class="note">Relative-value data not built yet.</p></div>'; return; }
    const V = M?.vol, U = M?.unit || '';
    const crush = (sym === 'ZS' || sym === 'ZM' || sym === 'ZL') && R.crush;
    const fc = M?.spreads?.some(s => s.pct_full != null);
    el.innerHTML = `
      <div class="card"><h2>Calendar spreads${fc ? ' and carry' : ''} <span class="note">${U}, near month less the later one</span></h2><div class="tbl"><table class="plain">
        <thead><tr><th class="l">Spread</th><th>Now</th><th>A contract</th><th>5 days</th><th class="l">Last 60 days</th>${fc ? '<th>Share of full carry</th><th>Usual share</th>' : ''}<th class="l">Same point of the last ${Math.max(...(M?.spreads || []).map(s => s.hist_n || 0))} years</th><th>Percentile</th><th class="l">Reading</th></tr></thead><tbody>
        ${(M?.spreads || []).map(s => `<tr><td class="l"><b class="nw">${s.pair}</b></td><td><b>${f(s.spread)}</b></td><td>${s.usd == null ? '–' : (s.usd < 0 ? '−$' : '$') + Math.abs(s.usd).toLocaleString()}</td><td>${sg(s.chg_5d, 2)}</td><td class="l">${spark(s.path)}</td>
          ${s.full_carry != null ? `<td><b>${s.pct_full}%</b></td><td>${s.hist_pf_med != null ? s.hist_pf_med + '%' : '–'}</td>` : fc ? '<td>–</td><td>–</td>' : ''}
          <td class="l">${rng(s.hist_min, s.hist_med, s.hist_max, s.spread)}</td><td>${ord(s.pctile)}</td><td class="l"><span class="nw" title="${s.read || ''}">${say(s.read)}</span></td></tr>`).join('')}</tbody></table></div>
        <p class="note">The bar runs from the lowest to the highest reading of the same pair at the same number of days before the near month expires; the tick is the usual level. A higher percentile means tighter.${sym === 'KC' ? ' Coffee uses the years since the grading rules changed in May 2019.' : ''} ${fc ? `Full carry is storage (${R.storage?.[sym] ?? 0.165}¢ a bushel a day, CBOT tariff; wheat at the variable-rate floor) plus interest at ${R.rate}% on the near price for the days between the two delivery months.` : ''}</p></div>
      ${crush ? `<div class="grid g2" style="margin-top:12px"><div class="card"><h2>Board crush</h2><div class="tbl"><table><tr><th class="l">Months</th><th>Crush $/bu</th><th>Oil share</th></tr>
          ${crush.curve.map(c => `<tr><td class="l">${c.label}</td><td><b>${f(c.crush)}</b></td><td>${f(c.oil_share, 1)}%</td></tr>`).join('')}</table></div>
          <p class="note">Crush = soybean oil ¢/lb × 0.11 + meal $/st × 0.022 − soybeans $/bu. Front month ${f(crush.front.crush)} $/bu is at the ${ord(crush.front.crush_pct10)} percentile of 10 years (median ${f(crush.front.crush_med10)}); oil share ${f(crush.front.oil_share, 1)}% (${ord(crush.front.share_pct10)} pct, median ${f(crush.front.share_med10, 1)}%). Wide margins pull in crush, adding meal and oil supply and supporting bean demand.</p></div>
        <div class="card"><h2>Crush and oil share, 5 years (weekly)</h2><div style="height:260px"><canvas id="rvCrush"></canvas></div></div></div>` : ''}
      <div class="card" style="margin-top:14px"><h2>Realized volatility</h2>${V ? `<p>A normal day moves ${sym === 'CT' ? 'cotton' : 'the front month'} ${f(V.day_move)} ${U}, or ${usd(V.day_move_usd)} a contract, and a normal week ${f(V.week_move)}. ${V.next_month_med != null ? `The usual reading for ${['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][(+V.hist.date.at(-1).slice(5, 7)) % 12]} is ${f(V.next_month_med, 0)}%; the last 20 days ran at ${f(V.hv20, 0)}%.` : ''}</p>
          <div class="two"><div class="tbl"><table class="plain"><thead><tr><th class="l">Window</th><th>Now</th><th class="l">10th to 90th percentile of ten years</th></tr></thead><tbody>${Object.entries(V.cone).map(([n, c]) => `<tr><td class="l">${n} days</td><td><b>${f(c.now, 1)}%</b></td><td class="l">${rng(c.p10, c.p50, c.p90, c.now, 0, '%')}</td></tr>`).join('')}</tbody></table></div>
          <div style="height:200px;min-width:0;position:relative"><canvas id="rvVol"></canvas></div></div>` : '<p class="note">Not enough history.</p>'}</div>
      <div class="rv-opt"></div>
      ${E ? `<div class="card" style="margin-top:14px"><h2>What reports usually do to price</h2>${(() => { const T = Object.entries(E.reports).sort((a, b) => b[1].ratio - a[1].ratio), mx = Math.max(...T.map(([, x]) => x.ratio), 1); return `<div class="tbl"><table class="plain"><thead><tr><th class="l">Report</th><th>Usual move now</th><th class="l">Times a normal day</th><th>One in ten</th><th>Closed higher</th><th class="l">Last three</th></tr></thead><tbody>
          ${T.map(([t, x]) => `<tr><td class="l"><b>${t}</b> <span class="note">${x.n} since ${x.since}</span></td><td>±${f(x.exp_move)} <span class="note">${usd(x.exp_move_usd)}</span></td><td class="l"><span class="hb"><b><u style="width:${(100 * x.ratio / mx).toFixed(0)}%"></u><em style="left:${(100 / mx).toFixed(0)}%"></em></b> ${f(x.ratio, 1)}</span></td><td>${f(x.p90, 1)}%</td><td>${Math.round(x.up_share * 100)}%</td>
            <td class="l"><span class="nw">${x.last.slice(0, 3).map((l, i, a) => `${new Set(a.map(q => q.date.slice(0, 4))).size > 1 ? l.date.slice(0, 4) : dm(l.date)} ${sg(l.ret, 1, '%')}`).join(' &nbsp; ')}</span></td></tr>`).join('')}</tbody></table></div>`; })()}
          ${E.wasde_sensitivity ? `<p><b>WASDE days.</b> ${E.wasde_sensitivity.note}</p>` : ''}
          <p class="note">Close-to-close move of the front contract on each release day (next day for reports released after the livestock close). A normal day's median move is ${E.normal_abs_med}%; the tick marks it. Prices move on the surprise against the trade estimate, so the USDA-against-USDA measure understates it.</p></div>` : ''}`;
    try { if (typeof OptSig !== 'undefined') OptSig.card(el.querySelector('.rv-opt'), [sym]); } catch (e) { /* optional */ }
    if (crush) chart('rvCrush', { type: 'line', data: { labels: crush.hist.date, datasets: [{ label: 'Crush $/bu', data: crush.hist.crush, borderColor: '#2f6b3a', borderWidth: 1.6, pointRadius: 0, yAxisID: 'y' },
      { label: 'Oil share %', data: crush.hist.share, borderColor: '#d68910', borderWidth: 1.4, pointRadius: 0, yAxisID: 'y2' }] },
      options: { scales: { y: { title: { display: true, text: '$/bu' } }, y2: { position: 'right', grid: { display: false }, title: { display: true, text: 'oil share %' } } } } });
    if (V) {
      const yr = V.hist.date.at(-1).slice(0, 4), cur = Array(12).fill(null);
      V.hist.date.forEach((d, i) => { if (d.startsWith(yr)) cur[+d.slice(5, 7) - 1] = V.hist.hv20[i]; });
      chart('rvVol', { data: { labels: MON, datasets: [{ type: 'bar', label: 'Usual, last ten years', data: V.seasonal, backgroundColor: 'rgba(47,107,58,.25)' }, { type: 'line', label: yr, data: cur, borderColor: '#c0392b', pointRadius: 2, borderWidth: 2 }] },
        options: { scales: { y: { title: { display: true, text: '% annualized' } } } } });
    }
  }
  return { sheet, mount };
})();
