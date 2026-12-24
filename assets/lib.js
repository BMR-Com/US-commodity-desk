// Shared helpers for the US Commodity Desk pages.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const fmt = (v, d = 2) => v == null || isNaN(v) ? '–' : Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const sgn = (v, d = 1, suf = '') => { if (v == null || isNaN(v)) return '–'; v = +(+v).toFixed(d) || 0; return `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : ''}">${v > 0 ? '+' : ''}${fmt(v, d)}${suf}</span>`; };
const cache = {};
async function getJSON(u) { if (!cache[u]) cache[u] = fetch(u + '?v=' + Date.now().toString().slice(0, 8)).then(r => r.json()); return cache[u]; }
async function getCSV(u) {
  if (!cache[u]) cache[u] = fetch(u + '?v=' + Date.now().toString().slice(0, 8)).then(r => r.text()).then(t => {
    const [h, ...rows] = t.trim().split(/\r?\n/); const cols = h.split(',');
    return rows.map(r => { const v = r.split(','); const o = {}; cols.forEach((c, i) => { const x = v[i]; o[c] = x === '' || x === undefined ? null : isNaN(+x) ? x : +x; }); return o; });
  });
  return cache[u];
}
const charts = {};
// one look for every chart on the desk; runs once Chart.js is in
const ISO = /^(\d{4})-(\d\d)(?:-(\d\d))?/;
function chartLook() {
  if (chartLook.done || typeof Chart === 'undefined') return; chartLook.done = true;
  const d = Chart.defaults, mo = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  d.font.family = '"Public Sans",system-ui,-apple-system,"Segoe UI",sans-serif'; d.font.size = 11; d.color = '#5d685f'; d.borderColor = '#ebe9e0';
  d.elements.line.borderWidth = 1.8; d.elements.line.borderJoinStyle = 'round'; d.elements.point.hoverRadius = 4; d.elements.bar.borderRadius = 2;
  Object.assign(d.plugins.legend, { align: 'start' }); const gl = d.plugins.legend.labels.generateLabels;
  // legend keys: a short line for lines, a block for bars and areas
  Object.assign(d.plugins.legend.labels, { usePointStyle: true, pointStyleWidth: 16, boxWidth: 14, boxHeight: 7, padding: 12, color: '#3d4841', generateLabels: ch => gl(ch).map(l => { const ds = ch.data.datasets[l.datasetIndex]; if (!ds) return l; const ln = (ds.type || ch.config.type) === 'line' && ds.borderWidth !== 0, first = c => Array.isArray(c) ? c[c.length - 1] : c;
    return Object.assign(l, ln ? { pointStyle: ds.showLine === false ? 'circle' : 'line', lineWidth: 2.4, strokeStyle: first(ds.borderColor) || l.strokeStyle, fillStyle: first(ds.borderColor) || l.fillStyle } : { pointStyle: 'rectRounded', lineWidth: 0, fillStyle: first(ds.backgroundColor) || l.fillStyle }); }) });
  Object.assign(d.plugins.tooltip, { backgroundColor: 'rgba(18,35,26,.95)', cornerRadius: 7, padding: 9, titleFont: { weight: '600', size: 11.5 }, boxPadding: 4, usePointStyle: false });
  // dates on category axes read "12 Dec" or "Dec 25", never 2025-12-12
  const season = L => Array.isArray(L) && L.length > 1 && L.every(x => { const m = /^(\d{4})[-/](\d\d)$/.exec(x); return m && +m[2] === (+m[1] + 1) % 100; });   // 2010-11 is a season, not November
  const nice = (l, long) => { const m = ISO.exec(l); if (!m || typeof l !== 'string' || +m[2] < 1 || +m[2] > 12) return l; const M = mo[+m[2] - 1]; return long ? `${m[3] ? +m[3] + ' ' : ''}${M} ${m[1]}` : m[3] && !nice.wide ? `${+m[3]} ${M}` : `${M} ${m[1].slice(2)}`; };
  d.set('scales.category', { ticks: { callback(v) { const l = this.getLabelForValue(v), L = this.chart.data.labels || [], a = L[0], b = L[L.length - 1]; if (season(L)) return l; nice.wide = typeof a === 'string' && typeof b === 'string' && ISO.test(a) && ISO.test(b) && Math.abs(new Date(b.slice(0, 10)) - new Date(a.slice(0, 10))) > 300 * 864e5; return nice(l); } } });
  d.plugins.tooltip.callbacks.title = it => { const t = it.length ? (it[0].label || '') : ''; return ISO.test(t) && !season(it[0].chart.data.labels) ? nice(t, true) : t; };
}
const PAL = ['#2f6b3a', '#c0392b', '#2c6fbb', '#d68910', '#7d3c98', '#17a589', '#7f8c8d', '#a04000'];
function chart(id, cfg) {
  chartLook(); if (charts[id]) charts[id].destroy();
  const base = { responsive: true, maintainAspectRatio: false, animation: false, interaction: { mode: 'index', intersect: false },
    plugins: { legend: { labels: { font: { size: 11.5 } } }, tooltip: { bodyFont: { size: 11.5 } } },
    scales: { x: { ticks: { font: { size: 11 }, maxRotation: 0, autoSkip: true, autoSkipPadding: 14, maxTicksLimit: 10 }, grid: { display: false } },
              y: { ticks: { font: { size: 11 }, maxTicksLimit: 7 }, border: { display: false }, grid: { color: '#ebe9e0' } } } };
  cfg.options = deepMerge(base, cfg.options || {});
  charts[id] = new Chart(document.getElementById(id), cfg);
  return charts[id];
}
function deepMerge(a, b) { const o = Array.isArray(a) ? [...a] : { ...a }; for (const k in b) o[k] = b[k] && typeof b[k] === 'object' && !Array.isArray(b[k]) && a[k] && typeof a[k] === 'object' ? deepMerge(a[k], b[k]) : b[k]; return o; }
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
// seasonal view: series {month:['2024-01',...], vals:[...]} -> datasets this year, last year, 5y min/max/avg
function seasonal(months, vals) {
  const by = {}; months.forEach((m, i) => { const [y, mm] = m.split('-').map(Number); (by[y] ||= Array(12).fill(null))[mm - 1] = vals[i]; });
  const yrs = Object.keys(by).map(Number).sort(); const cy = yrs.at(-1);
  const prev5 = yrs.filter(y => y < cy).slice(-5);
  const stat = f => Array.from({ length: 12 }, (_, i) => { const xs = prev5.map(y => by[y][i]).filter(v => v != null); return xs.length ? f(xs) : null; });
  return { cy, by, min: stat(x => Math.min(...x)), max: stat(x => Math.max(...x)), avg: stat(x => x.reduce((a, b) => a + b, 0) / x.length), prev5 };
}
function seasonalDatasets(s, label = '') {
  return [
    { label: `5y range`, data: s.max, borderWidth: 0, backgroundColor: 'rgba(47,107,58,.12)', fill: '+1', pointRadius: 0 },
    { label: '_min', data: s.min, borderWidth: 0, pointRadius: 0, fill: false },
    { label: `5y avg`, data: s.avg, borderColor: '#999', borderDash: [4, 3], borderWidth: 1.2, pointRadius: 0 },
    { label: `${s.cy - 1}`, data: s.by[s.cy - 1], borderColor: '#2c6fbb', borderWidth: 1.5, pointRadius: 0 },
    { label: `${s.cy}`, data: s.by[s.cy], borderColor: '#c0392b', borderWidth: 2.4, pointRadius: 2 },
  ];
}
const legendNoMin = { labels: { filter: i => !i.text.startsWith('_'), boxWidth: 14, boxHeight: 6, font: { size: 11.5 } } };
function tabs(root, onShow) {
  $$('nav.tabs button', root).forEach(b => b.onclick = () => {
    $$('nav.tabs button', root).forEach(x => x.classList.toggle('on', x === b));
    $$('.panel', root).forEach(p => p.classList.toggle('on', p.id === b.dataset.tab));
    history.replaceState(null, '', '#' + b.dataset.tab); onShow && onShow(b.dataset.tab);
  });
}
// business days since a date; option-derived reads are hidden once settlements are more than 5 business days old
function bdAge(d) { if (!d) return 999; let n = 0; const t = new Date(d + 'T12:00:00Z'), now = new Date(); while (n < 999) { t.setUTCDate(t.getUTCDate() + 1); if (t > now) break; if (t.getUTCDay() % 6) n++; } return n; }
const optStale = d => bdAge(d) > 5;
const optNote = (d, what) => `<p class="note" style="border-left:4px solid #d4ac0d;padding-left:8px"><b>${what} paused.</b> The latest options settlements on the desk are from ${d || 'an unknown date'} (${bdAge(d)} business days old); implied vols, strikes and premiums that old are not tradable. They return with the next settlement files.</p>`;

