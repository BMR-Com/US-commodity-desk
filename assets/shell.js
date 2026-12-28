// Desk shell, shared by the softs desk and the US commodity desk (keep the two copies identical; per-desk settings are in index.html, window.DESK).
// Sidebar and phone drawer, market header, grouped sub-tabs, "on this page" jump list, and the light clean-up applied to every tab
// after it renders: friendly dates, long method notes folded behind "Notes and sources".
const Shell = (() => {
  const D = window.DESK, esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const C = { CT: '#3f6ea8', SB: '#3c8d5a', KC: '#7a4a26', CC: '#b0552f', ZC: '#b8860b', ZS: '#6f8f2f', ZM: '#8b7a3a', ZL: '#a88a1c', ZW: '#a8742f', KE: '#8f5a24', ZR: '#5d8a72', HE: '#b8606f', LE: '#8c4b3a', GF: '#a8674f', DC: '#4f7fae', GDK: '#7a9ab8',
    FCPO: '#c46a2a', NG: '#2f7fb5', CL: '#444b52', HO: '#86592c', RB: '#a33b55', GC: '#a8831c', SI: '#7c8791', HG: '#b0653a', ALI: '#74838e', PL: '#5f7687', PA: '#75708f' };
  const color = s => C[s] || 'var(--acc)', tick = s => `<i class="tk" style="--c:${color(s)}">${esc(s === 'FCPO' ? 'PO' : s === 'GDK' ? 'IV' : s)}</i>`;

  // ---------- sub-tab groups: [group, [tab ids]]; ids not present on a page are skipped ----------
  const grain = p => [['Outlook', ['outlook', 'seas']], ['Supply and demand', ['sd', 'wasde', 'crop', 'india']], ['Exports', ['esr']], ['Positions and spreads', ['flows', 'rv']], ['Reference', ['primer', 'geo']]].map(([g, a]) => [g, a.map(x => p + x)]);
  const SUB = {
    ctTabs: [['Outlook', ['ct-outlook', 'ct-reports', 'ct-seas']], ['Supply', ['ct-crop', 'ct-wasde', 'ct-ams', 'ct-india', 'ct-aus']], ['Demand', ['ct-esr', 'ct-china', 'ct-retail']], ['Delivery and cash', ['ct-certs', 'ct-deliv', 'ct-basis', 'ct-loan']], ['Positions and spreads', ['ct-flows', 'ct-oncall', 'ct-rv']], ['Reference', ['ct-primer', 'ct-geo']]],
    suTabs: [['Outlook', ['su-outlook', 'su-reports', 'su-seas']], ['Brazil', ['su-cs', 'su-eth', 'su-exp', 'su-wx']], ['India and Asia', ['su-india', 'su-asia']], ['World', ['su-bal', 'su-white', 'su-eu']], ['London', ['su-lon']], ['Positions and spreads', ['su-flows', 'su-hedge', 'su-rv', 'su-deliv']], ['Reference', ['su-primer', 'su-geo']]],
    kcTabs: [['Outlook', ['kc-outlook', 'kc-reports', 'kc-seas']], ['Brazil', ['kc-br', 'kc-cecafe', 'kc-wx']], ['Other origins', ['kc-orig', 'kc-col', 'kc-diffs']], ['World and demand', ['kc-bal', 'kc-cons', 'kc-arb']], ['London', ['kc-lon']], ['Certified stocks', ['kc-certs', 'kc-cprof', 'kc-deliv', 'kc-newc']], ['Positions and spreads', ['kc-flows', 'kc-rv']], ['Reference', ['kc-primer', 'kc-geo']]],
    ccTabs: [['Outlook', ['cc-outlook', 'cc-news', 'cc-seas']], ['Supply', ['cc-prod', 'cc-tree', 'cc-wx']], ['Demand and balance', ['cc-bal', 'cc-grind']], ['London', ['cc-lon']], ['Stocks and positions', ['cc-certs', 'cc-flows', 'cc-rv']], ['Reference', ['cc-primer']]],
    gTabs: grain('g-'), hTabs: grain('h-'), cTabs: grain('c-'), dTabs: grain('d-'),
    eTabs: [['Outlook', ['outlook', 'seas', 'news']], ['Weather and stocks', ['weather', 'storage', 'model', 'stocks']], ['Supply and demand', ['sd', 'refining', 'prod', 'lng', 'pipes']], ['Positions and spreads', ['flows', 'rv', 'prodhedge', 'custhedge']], ['Reference', ['primer', 'geo']]],
    mtTabs: [['Outlook', ['outlook', 'seas', 'news']], ['Prices', ['px', 'etf']], ['Supply and demand', ['sd']], ['Fund positions', ['flows']], ['Reference', ['primer', 'status']]],
    riTabs: [['Outlook', ['ri-outlook', 'ri-seas']], ['Supply and demand', ['ri-sd', 'ri-crop', 'ri-world', 'ri-why', 'ri-ex']], ['Prices', ['ri-px']], ['Fund positions', ['ri-flows']], ['Reference', ['ri-primer', 'ri-geo']]],
    poTabs: [['Outlook', ['po-outlook', 'po-seas']], ['Supply and demand', ['po-sd', 'po-ex', 'po-wasde']], ['Prices and spreads', ['po-px']], ['Reference', ['po-primer', 'po-geo']]]
  };
  const NAMES = { geo: 'Origins and weather', flows: 'Fund positions', rv: 'Spreads and vol', seas: 'Seasonality and patterns', reports: 'Research reports', deliv: 'Deliveries', certs: 'Certified stocks' };
  const RENAME = { 'cc-certs': 'Certified stocks', 'kc-cprof': 'Certs in detail', 'kc-certs': 'Certs and curve', 'kc-newc': 'Contract rules, old and new', 'ct-certs': 'Certified stocks', 'ct-basis': 'Basis', 'ct-aus': 'Brazil and Australia', 'su-cs': 'Centre-South crush', 'su-wx': 'Cane weather', 'su-eth': 'Ethanol parity', 'su-asia': 'India and Thailand', 'su-india': 'India in depth',
    'su-deliv': 'Deliveries', 'kc-br': 'Basis and exports', 'kc-wx': 'Weather', 'kc-cecafe': 'Daily registrations', 'kc-orig': 'Colombia, Vietnam, ICO', 'kc-col': 'Centrals and Colombia', 'cc-tree': 'Trees and farm prices', 'cc-wx': 'Weather', 'ct-retail': 'Retail and apparel', 'kc-cons': 'Stocks and roasters', 'cc-grind': 'Grinds and makers', 'cc-bal': 'World balance' };

  // ---------- which markets the page is about ----------
  const COM = { corn: 'ZC', soybeans: 'ZS', meal: 'ZM', oil: 'ZL', wheat: 'ZW', kc: 'KE' };
  function syms(c) {
    const h = location.hash;
    if (c === 'grains') { const k = (h.match(/^#g\/(\w+)/) || [])[1]; return COM[k] ? [COM[k]] : []; }
    if (c === 'energy') { const k = (h.match(/^#energy\/(ng|cl|ho|rb)\b/i) || [])[1]; return k ? [k.toUpperCase()] : ['NG']; }
    if (c === 'metals') { const k = (h.match(/^#metals\/(gc|si|hg|ali|pl|pa)\b/i) || [])[1]; return k ? [k.toUpperCase()] : ['GC']; }
    return (D.sym || {})[c] || [];
  }
  const tabId = () => { const h = location.hash.slice(1); const m = h.match(/(?:^|\/)([a-z]{1,2}-[a-z]+)$/); return m ? m[1] : (h.match(/^(?:energy|metals)\/\w+\/(\w+)/) || [])[1] || ''; };

  // ---------- data ----------
  let ov, ins;
  const overview = () => ov || (ov = getJSON('data/overview/overview.json').catch(() => null));
  const insight = () => ins || (ins = getJSON('data/insight/insight.json').catch(() => null));
  const n = (v, d = 2) => v == null || isNaN(v) ? '–' : Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const pct = (v, suf) => v == null ? '' : `<span class="${v > 0 ? 'up' : v < 0 ? 'dn' : ''}">${v > 0 ? '+' : v < 0 ? '−' : ''}${n(Math.abs(v), 1)}%</span> <span class="note">${suf}</span>`;
  const cap = s => s ? s[0].toUpperCase() + s.slice(1) : '';
  const meter = (l, v) => `<span class="mt" title="${l}: ${v == null ? 'no data' : (v > 0 ? '+' : '') + v.toFixed(2)} on a −1 to +1 scale"><i>${l}</i><b><u style="${v == null ? '' : v >= 0 ? `left:50%;width:${Math.min(50, 50 * v)}%;background:var(--up)` : `right:50%;width:${Math.min(50, -50 * v)}%;background:var(--dn)`}"></u></b></span>`;
  function range(m) { const L = m.levels || {}, p = m.price; if (!p || !(L.hi52 > L.lo52)) return ''; const x = Math.max(0, Math.min(100, 100 * (p.last - L.lo52) / (L.hi52 - L.lo52))), dp = p.dp ?? 2;
    return `<span class="rg" title="52-week range ${n(L.lo52, dp)} to ${n(L.hi52, dp)}"><i>${n(L.lo52, dp)}</i><b><u style="left:${x}%"></u></b><i>${n(L.hi52, dp)}</i></span>`; }

  // ---------- page header ----------
  let headKey = '';
  async function head() {
    const c = current(), S = syms(c), host = $('#pagehead'), t = tabId(); if (!host) return;
    const key = [c, S.join(), t, S.length ? '' : location.hash].join('|'); if (key === headKey) return; headKey = key;
    const P = (D.pages || {})[location.hash] || (D.pages || {})[c];
    if (!S.length) {
      const I = await insight(), L = c === 'overview' ? I : null, T1 = ((I && I.pages) || {})[location.hash]; if (key !== headKey) return;
      const px = L && L.asof;
      host.innerHTML = P ? `<div class="ph"><h1>${esc(P[0])}</h1>${px ? `<p>Closing prices of ${nice(px)}</p>` : ''}${(L && L.lead) || T1 ? `<p class="lead">${esc((L && L.lead) || T1)}</p>` : P[1] ? `<p>${esc(P[1])}</p>` : ''}</div>` : ''; document.title = `${P ? P[0] + ' · ' : ''}${D.name}`; return; }
    const [O, I] = await Promise.all([overview(), insight()]); if (key !== headKey) return;
    const ms = S.map(s => (O?.markets || []).find(m => m.sym === s && !m.error)).filter(Boolean);
    document.title = `${(ms[0] || {}).name || (P || [''])[0]} · ${D.name}`;
    host.innerHTML = ms.length ? ms.map(m => { const p = m.price || {}, pp = m.parts || {}, X = I?.markets?.[m.sym];
      const read = X ? (t && X.tabs && X.tabs[t]) || (/(outlook|^$)/.test(t) ? '' : null) : null;
      return `<div class="mkh" style="--mk:${color(m.sym)}"><div class="mkh-a"><h1>${tick(m.sym)}${esc(m.name)}</h1><div class="mkh-p"><b>${n(p.last, p.dp)}</b> <span class="note">${esc(p.unit || '')} · ${esc(p.contract || '')}</span></div><div class="mkh-c">${pct(p.chg_1w, 'week')}${pct(p.chg_1m, 'month')}</div>${range(m)}</div>
        <div class="mkh-b"><span class="vb ${m.shade}">${esc(cap(m.view))}</span>${meter('Fundamentals', pp.fundamental)}${meter('Technicals', pp.technical)}${meter('Fund flows', pp.cot)}${meter('Season', pp.seasonal)}</div>
        ${m.gate && Math.abs(m.gate.raw) > Math.abs(m.score) + 0.005 ? `<p style="margin:8px 0 0;font-size:13px;line-height:1.45"><b>Held at ${esc(m.view)}.</b> A strong view needs fundamentals, technicals and fund flows to agree. ${m.gate.gates.map(g => `${g.ok ? '<b style="color:var(--up)">✓</b>' : '<b style="color:var(--dn)">✗</b>'} ${g.name}${g.why ? ': ' + esc(g.why) : ''}`).join(' · ')}</p>` : ''}
        ${m.flag ? (b => `<p style="margin:6px 0 0;font-size:13px;line-height:1.45"><b style="color:var(--${b ? 'dn' : 'up'})">⚑ Red flag for ${b ? 'bulls' : 'bears'}.</b> The ${b ? 'rally' : 'sell-off'} to ${n(m.flag.b.px, p.dp)} came with RSI ${m.flag.b.rsi.toFixed(0)}, against ${m.flag.a.rsi.toFixed(0)} at ${n(m.flag.a.px, p.dp)}, and MACD has turned ${b ? 'down' : 'up'}. ${n(m.flag.mid, p.dp)}, the ${b ? 'low' : 'high'} between the two, ${m.flag.broke ? 'has given way' : 'has not given way yet'}; a close ${b ? 'above' : 'below'} ${n(m.flag.off, p.dp)} cancels the warning.</p>`)(m.flag.side === 'bear') : ''}
        ${read ? `<p class="lead">${esc(read)}</p>` : ''}</div>`; }).join('') : (P ? `<div class="ph"><h1>${S.map(tick).join('')}${esc(P[0])}</h1></div>` : '');
  }

  // ---------- navigation ----------
  const current = () => $('nav.comm button.on')?.dataset.c || '';
  function side() {
    const open = v => { document.body.classList.toggle('nav-open', v); $('#menuBtn').setAttribute('aria-expanded', v); };
    const nav = $('nav.comm'), B = Object.fromEntries($$('button[data-c]', nav).map(b => [b.dataset.c, b]));
    (D.groups || []).forEach(([g, ids]) => {
      const h = document.createElement('div'); h.className = 'gl'; h.textContent = g; nav.append(h);
      ids.forEach(i => { const b = B[i], k = (D.mk || {})[i];
        if (k) { const a = document.createElement('a'); a.className = 'nl'; a.href = k.url || k.base + k.t; a.dataset.k = i; a.innerHTML = `${k.plain ? '' : tick(i)}<span>${esc(k.n)}</span>${k.plain ? '' : `<em data-s="${i}"></em>`}${k.url ? '<i class="ext" title="Opens the softs desk">↗</i>' : ''}`;
          // stay on the same kind of tab when moving between markets of one section
          if (!k.url) a.onclick = e => { if (e.metaKey || e.ctrlKey || e.shiftKey) return; e.preventDefault(); open(false); const t = current() === k.c && k.base.length > 1 && !k.plain ? tabId() : ''; go(k.base + (t || k.t)); };
          nav.append(a); return; }
        if (!b) return; const s = (D.sym || {})[i];
        b.innerHTML = `${s ? tick(s[0]) : ''}<span>${esc((D.short || {})[i] || b.textContent)}</span>${s && s.length === 1 ? `<em data-s="${s[0]}"></em>` : i === 'status' ? '<em id="lateN"></em>' : ''}`; nav.append(b); });
    });
    $('#menuBtn').onclick = () => open(!document.body.classList.contains('nav-open'));
    $('#scrim').onclick = () => open(false);
    if (D.mk) { const shown = new Set((D.groups || []).flatMap(g => g[1])); $$('button[data-c]', nav).forEach(b => { if (!shown.has(b.dataset.c)) b.hidden = true; }); marks(); addEventListener('desk:nav', marks); }
    addEventListener('keydown', e => { if (e.key === 'Escape') open(false); });
    nav.addEventListener('click', e => { if (e.target.closest('button[data-c]')) { open(false); scrollTo(0, 0); } });
    overview().then(O => (O?.markets || []).forEach(m => { const e = $(`em[data-s="${m.sym}"]`, nav), v = m.price && m.price.chg_1w; if (e && v != null) { e.textContent = (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1) + '%'; e.className = v > 0 ? 'u' : v < 0 ? 'd' : ''; e.title = 'Change on the week'; } }));
  }
  // the market lines in the sidebar follow the page
  function marks() { const c = current(), S = syms(c); $$('nav.comm .nl').forEach(a => { const k = D.mk[a.dataset.k], v = !k.url && k.c === c && (k.plain ? location.hash.startsWith(k.base + k.t) : S.includes(a.dataset.k)); a.classList.toggle('on', v); if (v) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); }); }
  // module code writes the hash with history.replaceState, which fires no event: announce it
  ['replaceState', 'pushState'].forEach(k => { const f = history[k].bind(history); history[k] = (...a) => { const r = f(...a); queueMicrotask(() => dispatchEvent(new Event('desk:nav'))); return r; }; });
  addEventListener('hashchange', () => dispatchEvent(new Event('desk:nav')));

  // links such as #ct-wasde or #g/corn/g-sd open the right section and tab from anywhere on the site
  const go = (h, push = true) => { const c = D.route && D.route(h), b = c && $(`nav.comm button[data-c="${c}"]`); if (!b) return false; if (push && h !== location.hash) history.pushState(null, '', h); b.click(); scrollTo(0, 0); return true; };
  document.addEventListener('click', e => { const a = e.target.closest('a[href^="#"]'); if (!a || a.onclick || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey) return; const h = a.getAttribute('href'); if (h.length < 2 || (D.route && !D.route(h))) return; if (go(h)) e.preventDefault(); });
  addEventListener('popstate', () => { if (location.hash.length > 1) go(location.hash, false); });

  const last = {};
  function group(nav) {
    const G = SUB[nav.id]; if (!G) return;
    const id = b => b.dataset.t || b.dataset.tab, bs = $$('button', nav).filter(b => b.style.display !== 'none'); if (!bs.length) return;
    let bar = nav.previousElementSibling; if (!bar || !bar.classList.contains('tgroups')) { bar = document.createElement('div'); bar.className = 'tgroups'; bar.setAttribute('role', 'tablist'); nav.before(bar); nav.classList.add('sub'); }
    bar.style.display = nav.style.display;
    if (bs.some(b => !b.dataset.g)) {
      const M = Object.fromEntries(bs.map(b => [id(b), b]));
      bar.innerHTML = '';
      G.forEach(([g, ids]) => { const have = ids.filter(i => M[i]); if (!have.length) return;
        have.forEach(i => { const b = M[i], k = i.replace(/^[a-z]+-/, ''); b.dataset.g = g; b.textContent = RENAME[i] || NAMES[k] || b.textContent.replace(/^\d+ · /, ''); nav.append(b); });
        const a = document.createElement('span'); a.className = 'tg'; a.role = 'tab'; a.tabIndex = 0; a.textContent = g; a.dataset.g = g;
        a.onclick = () => { const w = last[nav.id + g]; (w && w.isConnected ? w : M[have[0]]).click(); }; a.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); a.onclick(); } }; bar.append(a); });
      bs.filter(b => !b.dataset.g).forEach(b => { b.dataset.g = 'Other'; b.textContent = b.textContent.replace(/^\d+ · /, ''); });
    }
    const on = bs.find(b => b.classList.contains('on')), g = on && on.dataset.g; if (on) last[nav.id + g] = on;
    $$('.tg', bar).forEach(a => { const v = a.dataset.g === g; a.classList.toggle('on', v); a.setAttribute('aria-selected', v); });
    bs.forEach(b => b.classList.toggle('off', b.dataset.g !== g));
    nav.classList.toggle('one', bs.filter(b => b.dataset.g === g).length < 2);
  }

  // ---------- clean-up after a tab renders ----------
  const MO = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], Y = String(new Date().getFullYear());
  const RX = /(?<![\w/.\-=])((?:19|20)\d\d)-(0[1-9]|1[0-2])-([0-2]\d|3[01])(?:T(\d\d:\d\d)(?::\d\d)?Z?)?(?![\w\-/])/g;
  const nice = s => s.replace(RX, (m, y, mo, d, t) => `${+d} ${MO[mo - 1]}${y === Y ? '' : ' ' + y}${t ? ' ' + t : ''}`);
  const SKIP = { SCRIPT: 1, STYLE: 1, OPTION: 1, TEXTAREA: 1, CODE: 1, PRE: 1, SELECT: 1 };
  function dates(root) {
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: x => SKIP[x.parentNode.nodeName] ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT }); let x;
    while ((x = w.nextNode())) { const v = x.nodeValue; if (v.length > 9 && v.includes('-')) { const s = nice(v); if (s !== v) x.nodeValue = s; } }
  }
  function notes(root) {
    $$('p.note', root).forEach(p => {
      if (p.dataset.nf || p.closest('details,.keep,.mkh,.ph,.nt,footer')) return; p.dataset.nf = 1;
      const card = p.closest('.card'); if (!card || p.textContent.length < 190 || p.querySelector('input,select,button,canvas,table,svg,iframe')) return;
      if (![...card.querySelectorAll('*')].some(e => e !== p && !p.contains(e) && !e.contains(p) && !/^H\d$/.test(e.tagName) && !e.closest('h2,h3,details.nt') && (e.textContent.trim() || /CANVAS|IMG|INPUT|svg/i.test(e.tagName)))) return;     // the note is all the card says
      const before = p.previousElementSibling; let d = before && before.matches && before.matches('details.nt') ? before : null;
      if (!d) { d = document.createElement('details'); d.className = 'nt'; d.innerHTML = '<summary>Notes and sources</summary>'; p.before(d); }
      d.append(p);
    });
  }
  // long written briefs ("Heading. text", five or more of them) become one line each: heading and first sentence, the rest on a click
  function briefs(root) {
    const sent = t => { const m = t.match(/^.{45,}?[.!?](?=\s+[A-Z₹"“(\d])/); const x = (m ? m[0] : t).trim(); return x.length > 230 ? x.slice(0, 215).replace(/\s\S*$/, '') + '…' : x; };
    $$('.card', root).forEach(card => {
      if (card.dataset.bf || card.closest('details,.mc')) return;
      const P = $$('p', card).filter(p => p.closest('.card') === card && !p.closest('details,td,li') && !p.classList.contains('note')).map(p => {
        const b = p.firstElementChild, prev = p.previousElementSibling;
        if (b && b.tagName === 'B' && p.firstChild === b && /[.:]$/.test(b.textContent.trim())) return { p, head: b.textContent.trim().replace(/[.:]$/, ''), b };
        if (prev && (/^H[34]$/.test(prev.tagName) || prev.classList.contains('h')) && !prev.querySelector('a,button,select')) return { p, head: prev.textContent.trim(), h: prev };
        return null; }).filter(Boolean);
      const L = P.filter(o => o.p.textContent.length > 240 && !o.p.querySelector('input,select,button')); if (P.length < 5 || L.length < 3) return; card.dataset.bf = 1;
      P.forEach((o, i) => { if (i === 0 || (o.b && o.p.textContent.length < 170)) return;
        const d = document.createElement('details'), sm = document.createElement('summary'), full = o.p.textContent.slice(o.b ? o.b.textContent.length : 0).trim(), fs = sent(full); d.className = 'bi';
        sm.innerHTML = `<b>${esc(o.head)}.</b> <span>${esc(fs)}</span>`; o.p.before(d); if (o.b) o.b.remove(); if (o.h) o.h.remove(); d.append(sm, o.p); });
    });
  }
  // very long pages open as an outline: the first sections in full, the rest as titles to click
  const opened = new Set();
  function outline() {
    const sec = $$('.content > section').find(s => s.style.display !== 'none'); if (!sec || sec.id === 'overview' || sec.id === 'options' || /-lon$/.test(location.hash)) return;
    const key = location.hash, C = $$('.card', sec).filter(c => { const h = c.querySelector(':scope > h2, :scope > .sec'); return h && h.offsetParent && !c.parentElement.closest('.card') && !c.closest('details'); });
    const fresh = C.filter(c => !c.dataset.ol); if (!fresh.length) return;
    if (!C.some(c => c.dataset.ol) && (C.length < 9 || sec.scrollHeight < 6200)) return;
    let y = 0; C.forEach((c, i) => { const h = c.querySelector(':scope > h2, :scope > .sec'); if (c.dataset.ol) return; c.dataset.ol = 1; y = c.offsetTop - sec.offsetTop;
      const id = key + '|' + h.textContent.trim().slice(0, 60); if (i < 4 || y < 2600 || opened.has(id) || opened.has(key + '|*')) return;
      c.classList.add('fold'); h.tabIndex = 0; h.setAttribute('role', 'button'); h.setAttribute('aria-expanded', 'false');
      const open = e => { if (e && e.target.closest('a,button,select,input')) return; const f = c.classList.toggle('fold'); h.setAttribute('aria-expanded', !f); f ? opened.delete(id) : opened.add(id); if (!f) dispatchEvent(new Event('resize')); };
      h.addEventListener('click', open); h.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } }); c.unfold = () => c.classList.contains('fold') && open(); });
    const F = C.filter(c => c.classList.contains('fold')); if (F.length < 3 || $('.openall', sec)) return;
    const b = document.createElement('button'); b.className = 'btn openall'; b.textContent = `Open all ${F.length} sections below`; b.onclick = () => { opened.add(key + '|*'); $$('.card.fold', sec).forEach(c => c.unfold && c.unfold()); b.remove(); }; let at = F[0]; while (at.parentElement.matches('.grid')) at = at.parentElement; at.before(b);
  }
  // wide prose cells keep a readable width; the table scrolls inside its card instead
  function cells(root) { $$('.tbl td.l:not([data-w])', root).forEach(t => { const n = t.textContent.trim().length; t.dataset.w = n > 90 ? 2 : n > 42 ? 1 : n < 13 ? 'n' : 0; }); }
  function toc() {
    const sec = $$('.content > section').find(s => s.style.display !== 'none'); if (!sec) return;
    const nav = $$('nav.tabs.sub', sec).pop(); if (!nav) return;
    let sel = $('select.toc', nav.parentNode); const hs = $$('.card > h2', sec).filter(h => h.offsetParent && !h.parentNode.parentNode.closest('.card') && h.textContent.trim());
    if (hs.length < 5) { sel && sel.remove(); return; }
    const names = hs.map(h => { const c = h.cloneNode(true); $$('.note,button,select,.pill,.chip', c).forEach(e => e.remove()); return c.textContent.trim().replace(/\s+/g, ' ').slice(0, 70); }), key = names.join('|');
    if (sel && sel.dataset.k === key) return;
    if (!sel) { sel = document.createElement('select'); sel.className = 'toc'; sel.setAttribute('aria-label', 'Jump to a section on this page'); const bar = nav.previousElementSibling; innerWidth >= 900 && bar && bar.classList.contains('tgroups') ? bar.append(sel) : nav.after(sel); }
    sel.dataset.k = key; sel.innerHTML = '<option value="">On this page</option>' + names.map((t, i) => `<option value="${i}">${esc(t)}</option>`).join('');
    sel.onchange = () => { const h = hs[sel.value]; sel.value = ''; if (h && h.parentNode.unfold) h.parentNode.unfold(); if (h) scrollTo({ top: h.getBoundingClientRect().top + scrollY - 104, behavior: 'smooth' }); };
  }
  let tm;
  const polish = () => { clearTimeout(tm); tm = setTimeout(() => { const r = $('.content'); $$('nav.tabs', r).forEach(group); dates(r); notes(r); briefs(r); cells(r); outline(); toc(); }, 60); };

  function start() {
    side();
    addEventListener('desk:nav', () => { head(); polish(); });
    new MutationObserver(polish).observe($('.content'), { childList: true, subtree: true });
    new MutationObserver(ms => { if (ms.some(m => m.target.closest && m.target.closest('nav.tabs'))) polish(); }).observe($('.content'), { attributes: true, attributeFilter: ['class'], subtree: true });
    new MutationObserver(() => { head(); polish(); }).observe($('nav.comm'), { attributes: true, attributeFilter: ['class'], subtree: true });
    head(); polish();
  }
  return { start, go, tick, color, nice, overview, insight, meter, range, cap, syms };
})();
