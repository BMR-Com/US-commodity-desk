// EU deforestation rule (EUDR) section for the primers. Same file in the softs and US commodity desks.
// Eudr.add(host, key) puts one card at the end of a primer; key: coffee, cocoa, soybeans, meal, oil, palm, beef.
// Export shares come from data/eudr.json (models/eudr.py); coffee and cocoa stocks from the certified-stock files.
const Eudr = (() => {
  const RISK = { std: ['Standard', '#d68910'], low: ['Low', '#2f6b3a'] };
  const LOWSET = new Set(['United States', 'Vietnam', 'India', 'Ghana', 'Canada', 'Ukraine', 'Uruguay', 'Thailand', 'Australia', 'New Zealand', 'China', 'Turkey', 'Burundi', 'Rwanda', 'Papua New Guinea']);
  const risk = c => LOWSET.has(c) ? 'low' : 'std';
  const link = (u, t) => `<a href="${u}" target="_blank" rel="noopener">${t}</a>`;
  const rows = R => R.map(r => `<tr>${r.map(x => `<td class="l">${x}</td>`).join('')}</tr>`).join('');
  const table = (head, R) => `<div class="tbl"><table class="plain"><tr>${head.map(h => `<th class="l">${h}</th>`).join('')}</tr>${rows(R)}</table></div>`;
  const box = (l, v, s) => `<div class="card kpi"><div class="lbl">${l}</div><div class="val">${v}</div><div class="sub">${s || ''}</div></div>`;
  const nf = (v, d = 0) => v == null ? '–' : (+v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });

  const RULE = what => `<h3>The rule in plain words</h3>
    <ul class="read"><li>From <b>30 December 2026</b>, ${what} can enter the EU only with proof that production was legal and did not use land cleared of forest after <b>31 December 2020</b>.</li>
    <li>The proof is a map point for every farm plot, filed online by the EU importer before customs clears the goods. One unmapped farm in a mixed lot can stop the whole lot.</li>
    <li>Small importers have until <b>30 June 2027</b>. So some goods without papers can still go in through small buyers for six months.</li>
    <li>Countries are ranked. <b>Low risk</b> means less paperwork and 1% of importers checked; <b>standard risk</b> means full paperwork and 3% checked. Maps are needed either way. The largest fines must reach at least 4% of a company's yearly EU sales.</li></ul>`;
  const BASE = [['https://eur-lex.europa.eu/eli/reg/2023/1115/oj', 'Regulation (EU) 2023/1115'], ['https://polygon-one.com/en/eudr-current-status', 'dates and status, 24 Dec 2026'], ['https://eudrguide.com/countries/', 'country risk list']];

  const C = {
    coffee: { name: 'coffee', what: 'coffee', short: 'The rule splits coffee into two kinds: mapped coffee that Europe can use, and unmapped coffee that it cannot. Europe buys about 40% of the world\'s coffee trade, and about nine in ten bags of ICE arabica stock sit there.',
      share: [['Burundi', 91, 2024], ['Honduras', 66, 2024], ['Rwanda', 60, 2024], ['Uganda', 56, 2024], ['Ethiopia', 34, 2024], ['Colombia', 23, 2026]], shareNote: 'Burundi, Honduras, Rwanda, Uganda and Ethiopia: 2024, EU and close neighbours, from the European Coffee Federation. Colombia: 12 months to October 2026, from its export registry.',
      head: ['Origin', 'EU purchases, 2025', 'Where it stands', 'Likely effect'],
      origins: [['<b>Brazil</b>', '1,005,000 t (34%)', 'Standard risk. Large, registered farms are the easiest to map', 'Gains share. Brazil can fill gaps left by others'],
        ['<b>Vietnam</b>', '587,000 t (20%)', 'Low risk. Small farms, but the state has the means to map them', 'Mostly keeps its trade; robusta supply to Europe looks safest here'],
        ['<b>Uganda</b>', '262,000 t (9%)', 'Standard risk. About 60% of farmers were mapped in early 2026', 'Exposed: over half of its coffee goes to Europe'],
        ['<b>Colombia</b>', '163,000 t (6%)', 'Standard risk. Strong farm registry', 'Little affected; the US is its main buyer'],
        ['<b>Honduras</b>', '137,000 t (5%)', 'Standard risk. Two-thirds of exports go to Europe', 'Exposed. Unmapped lots look for US buyers or ICE stores in US ports'],
        ['<b>Ethiopia</b>', 'about 4.5%', 'Standard risk. Millions of tiny plots, mixed at washing stations', 'Most at risk. Unmapped lots shift to the Middle East, China and the US'],
        ['<b>Indonesia</b>', 'about 4%', 'Standard risk. Small farms near forest', 'Some robusta diverted to Asia and the US']],
      watch: ['Transition bags should fall every month from now. If they do not, holders have found no other buyer.', 'New Brazil coffee sent for grading in Antwerp now needs papers. A drop in bags waiting for grading in January is a paperwork effect, not a sign of tight supply.', 'Watch price gaps between mapped and unmapped coffee from the same origin, and more certified coffee in US ports.', 'Europe stocked up before the deadline, so imports may look weak in the first quarter without demand being weak.', 'Instant coffee joins the rule on 30 December 2027.'],
      src: [['https://www.ice.com/publicdocs/rulebooks/futures_us/8_Coffee.pdf', 'ICE Coffee C rules, Appendix VIII'], ['https://www.ice.com/publicdocs/contractregs/105_SECTION_GGGG.pdf', 'ICE Robusta rules'], ['https://ec.europa.eu/eurostat/group/products-eurostat-news/w/ddn-20261001-1', 'Eurostat coffee imports 2025'], ['https://www.ecf-coffee.org/wp-content/uploads/2026/06/ECF_Economic-Impact-of-Coffee-in-Europe.pdf', 'European Coffee Federation'], ['https://www.africanexponent.com/eudr-2026-how-the-eu-deforestation-regulation-is-reshaping-african-coffee-exports/', 'Uganda mapping']] },
    cocoa: { name: 'cocoa', what: 'cocoa beans, butter, powder and chocolate', short: 'Cocoa is the market where the rule bites hardest. Europe buys about 60% of all cocoa traded, most of it from millions of small West African farms. London futures now need the papers; New York futures do not.',
      share: [['Cameroon', 74.7, 2024], ['Nigeria', 57.8, 2024], ["Côte d'Ivoire", 57.4, 2024], ['Ghana', 53.7, 2024]], shareNote: 'Cocoa beans, average of 2021 to 2024, Fitch Solutions.',
      head: ['Origin', 'EU bean purchases, 2025', 'Where it stands', 'Likely effect'],
      origins: [["<b>Côte d'Ivoire</b>", '500,000 t (38%)', 'Standard risk. 1.1 million farmers registered, but an EU-funded study found 56% of cocoa bought through middlemen or not traceable', 'Mapped beans earn a premium; the rest goes to Asia and the US'],
        ['<b>Nigeria</b>', '175,000 t (13%)', 'Standard risk. No national system; single exporters run their own', 'Most exposed. Already the largest origin in London stocks'],
        ['<b>Cameroon</b>', '152,000 t (11%)', 'Standard risk. About a third of growers located by April 2025', 'Exposed: three-quarters of its beans go to the EU'],
        ['<b>Ghana</b>', '145,000 t (11%)', 'Low risk. National system running, 1.24 million farms mapped', 'Best placed in West Africa'],
        ['<b>Ecuador</b>', '112,000 t (8%)', 'Standard risk. Larger farms, mapping drive under way', 'Can serve both: mapped beans to Europe, the rest to New York']],
      watch: ['London against New York. If mapped beans are scarce, London should gain. If unmapped beans pile up, New York should weaken.', 'London stocks: old beans have until December 2027 to leave, so expect them to be delivered early rather than held.', 'Origins in New York stocks: more West African beans arriving there would show Europe is turning them away.', 'European grinders stocked up before the deadline, so first-quarter imports may drop without a fall in grinding.'],
      src: [['https://tradeinformer.com/institutional-trading/ice-details-cocoa-delivery-eudr-rules', 'ICE London cocoa delivery rules'], ['https://cufixedincome.substack.com/p/clean-beans', 'London stock classes and origins'], ['https://www.cocoaintel.com/eudr-cocoa-readiness-mapped-not-compliant/', 'EU imports and readiness by origin'], ['https://norvanreports.com/ghana-risks-remaining-a-cocoa-superpower-but-a-chocolate-value-lightweight/', 'export dependence on the EU']] },
    soy: { what: 'soybeans, soybean meal and soybean oil', watch: ['The premium of Argentine meal over Brazilian meal. It was about $25 a tonne in November.', 'Brazilian meal shipments to Europe in January to March. They hit a record 1.9 million t in November as buyers stocked up, so a drop is likely.', 'US weekly export sales to the EU and the Netherlands, Spain and Germany.'],
      head: ['Origin', 'Sold to the EU, 2025', 'Where it stands', 'Likely effect'],
      origins: [['<b>Brazil</b>', '11.4 million t of meal, 5.7 million t of beans', 'Standard risk. The European feed industry expects about 70% of its meal to pass, leaving a gap of about 4 million t', 'Loses some share, mostly beans and meal from the newer northern areas. Unmapped soy goes to Asia, where Brazil sells most of its beans anyway'],
        ['<b>Argentina</b>', '4.1 million t of meal', 'Standard risk, but 90–100% of meal is expected to pass through its national tracing scheme', 'Gains meal sales and a premium'],
        ['<b>United States</b>', '4.5 million t of beans', 'Low risk. 90–100% expected to pass, but farm maps are still needed', 'Gains some bean demand. Little meal goes to the EU today'],
        ['<b>Canada, Ukraine</b>', '0.8 and 1.3 million t of beans', 'Low risk', 'Small gains'],
        ['<b>Paraguay</b>', '0.3 million t of meal', 'Standard risk. 90–100% expected to pass', 'Small gains, if tracing holds']],
      src: [['https://bichosdecampo.com/wp-content/uploads/2026/09/fefac.pdf', 'European feed industry readiness study, Sept 2026'], ['https://www.hellenicshippingnews.com/eu-deforestation-rules-move-soymeal-prices-more-than-ships/', 'Argentine premium'], ['https://businessmirror.com.ph/2026/12/21/soy-piles-up-at-european-ports-ahead-of-deforestation-rules/', 'stock build in European ports'], ['https://www.usda.gov/sites/default/files/documents/europes-unjustified-trade-barrier-report.pdf', 'USDA report, 17 Dec 2026']] },
    palm: { what: 'palm oil, palm kernel oil and palm kernel meal', short: 'Europe is a small buyer of palm oil, so the rule changes who pays a premium more than it changes the world price.',
      head: ['Origin', 'Sales to the EU', 'Where it stands', 'Likely effect'],
      origins: [['<b>Indonesia</b>', 'about 1.9 million t, 4% of output', 'Standard risk. Small farmers grow about 40% of the crop and are hard to map', 'Large estates keep Europe; small-farm oil goes to India, China and home biodiesel'],
        ['<b>Malaysia</b>', 'about 1.1 million t, 5–6% of output', 'Standard risk. National certification covers most growers', 'Better placed; can take some of Indonesia\'s European sales'],
        ['<b>Others</b>', 'Colombia, Guatemala, Honduras, Papua New Guinea', 'Standard risk, except Papua New Guinea (low). Several already sell certified oil to Europe', 'Small gains'] ],
      watch: ['Premiums for certified palm oil against ordinary oil. That is where the effect shows, not in Bursa futures.', 'Diesel made from palm oil is not on the list, so it can still enter. The oil itself cannot without papers.', 'Soap and more palm-based chemicals join on 30 December 2027.', 'Unmapped oil pushed to India and China would widen palm\'s discount to soybean oil.'],
      src: [['https://zerodeforestationhub.eu/wp-content/uploads/2026/10/59_Insights-from-EUDR-preparedness-exercise-in-the-palm-oil-sector.pdf', 'Spanish authority test on palm oil, sales to the EU'], ['https://polygon-one.com/en/eudr-palm-oil', 'palm products covered'], ['https://aseanmarketresearch.com/insights/articles/eudr-deadlines-push-asean-palm-oil-into-real-traceability-and-faster-compliance', 'small-farm share']] },
    beef: { what: 'live cattle and beef', short: 'The effect on CME cattle is close to nil. The EU takes only about 1–3% of US and Brazilian beef exports. It matters mainly for South American beef and for European meat prices.',
      head: ['Origin', 'Sold to the EU, 2025', 'Where it stands', 'Likely effect'],
      origins: [['<b>Brazil</b>', '80,000 t', 'Standard risk. Animals change farms, and the first farm is rarely recorded', 'Some European sales at risk; China and the US matter far more'],
        ['<b>Argentina</b>', '61,000 t', 'Standard risk', 'The most exposed large seller, about 9% of its exports'],
        ['<b>United States</b>', '13,000 t', 'Low risk. Every farm the animal lived on must still be listed', 'Extra paperwork on a small, high-priced trade'],
        ['<b>Australia, New Zealand</b>', 'little', 'Low risk', 'Could fill gaps within EU import quotas']],
      watch: ['Hides and leather were taken off the list in September 2026, so by-products of US and Brazilian packers are no longer caught.', 'Meat from pigs and poultry is not covered, but their soybean meal is, so European feed costs rise.', 'Brazilian beef turned away from Europe would add to supply for China and the US.'],
      src: [['https://aeroz.io/eudr', 'products removed in 2026'], ['https://polygon-one.com/en/eudr-for-us-exporters', 'US exporters'], ['https://www.usda.gov/sites/default/files/documents/europes-unjustified-trade-barrier-report.pdf', 'USDA report, 17 Dec 2026']] },
  };
  const SOY = {
    soybeans: 'US beans rank as low risk, so Europe may buy more of them. The gain is modest: the EU takes about one-ninth of US bean exports, and Brazil sells most of its beans to China, where the rule does not apply.',
    meal: 'Soybean meal is where the soy trade changes most. Europe is the largest importer, Brazil supplies about half, and part of Brazil\'s meal cannot yet be traced.',
    oil: 'Soybean oil is covered, but Europe buys very little of it from overseas. The effect reaches oil through the crush: more meal demand in Argentina and the US means more oil made there.' };
  const conf = k => SOY[k] ? { ...C.soy, short: SOY[k] } : C[k];

  // ── certified stock blocks ──
  const KCDIS = [['Mar 2027', .75], ['May', 1.25], ['Jul', 1.75], ['Sep', 2.25], ['Dec', 3], ['Mar 2028', 4.5]];
  async function coffeeCerts(id) {
    const x = await getCSV('data/coffee/ice_certs.csv'), by = {}, org = {};
    x.forEach(r => { if (r.section !== 'certified' && r.section !== 'transition') return; const d = by[r.date] ||= { certified: 0, transition: 0, eu: 0 }; d[r.section] += +r.bags || 0; if (r.section === 'certified' && /ANT|HA\/BR|BAR/.test(r.port)) d.eu += +r.bags || 0; });
    const all = Object.keys(by).filter(d => by[d].certified && by[d].transition).sort(), last = all.at(-1), L = by[last];
    x.forEach(r => { if (r.date === last && r.section === 'transition') org[r.origin] = (org[r.origin] || 0) + (+r.bags || 0); });
    const top = Object.entries(org).sort((a, b) => b[1] - a[1])[0], d = all.filter(t => t >= '2026-09-01');
    return { html: `<h3>Certified stocks</h3><div class="grid g3">${box(`Bags without EU papers · ${last}`, nf(L.transition), `${nf(100 * L.transition / L.certified)}% of all certified arabica; ${top[0]} is ${nf(100 * top[1] / L.transition)}% of them`)}
        ${box('Cost of delivering them in March', '0.75¢/lb', '$281 a contract, growing 0.25¢ each month')}${box('Same cost by December 2027', '3.00¢/lb', '$1,125 a contract; 4.50¢ by March 2028')}</div>
      <div class="grid g2" style="margin-top:10px"><div><h3>Certified arabica: with and without the EU problem</h3><div class="chart"><canvas id="${id}s"></canvas></div></div>
      <div><h3>What a holder loses, by contract month (¢/lb)</h3><div class="chart"><canvas id="${id}d"></canvas></div></div></div>
      <ul class="read" style="margin-top:8px"><li>ICE sorts coffee in its European ports into three groups. <b>Old</b> (shipped before 29 June 2023): full price. <b>Transition</b> (shipped later, graded before 30 December 2026, no papers): still deliverable, at a growing discount. <b>New</b> (graded from 30 December 2026): must have papers.</li>
      <li>A large European roaster cannot use transition coffee. The holder can sell it outside the EU, sell it to a small EU importer before July, or deliver it on the exchange.</li>
      <li><b>For spreads:</b> the discount rises about half a cent every two months, on top of storage, finance and age. That gives holders a reason to deliver in March or May rather than wait, which weighs on the nearby month. It also means the headline stock overstates what a European roaster can use.</li>
      <li><b>Later on:</b> once the old bags are gone, new stock must be mapped. Mapped coffee is worth more to roasters than to the exchange, so European stocks may refill more slowly.</li>
      <li><b>London robusta:</b> same idea. Stock without papers in EU and UK stores loses $5 a tonne for each month of 2027, then $10 a month from January 2028. Stores in US ports are exempt.</li></ul>`,
      draw() {
        chart(id + 's', { type: 'bar', data: { labels: d, datasets: [{ label: 'without EU papers', data: d.map(t => by[t].transition / 1000), backgroundColor: '#d68910', stack: 's' }, { label: 'all other certified', data: d.map(t => (by[t].certified - by[t].transition) / 1000), backgroundColor: '#2f6b3a', stack: 's' }] }, options: { scales: { x: { stacked: true }, y: { stacked: true, title: { display: true, text: 'thousand bags' } } } } });
        chart(id + 'd', { type: 'bar', data: { labels: KCDIS.map(r => r[0]), datasets: [{ label: '¢/lb off the invoice', data: KCDIS.map(r => r[1]), backgroundColor: '#c0392b' }] }, options: { plugins: { legend: { display: false } }, scales: { y: { title: { display: true, text: '¢/lb' } } } } });
      } };
  }
  async function cocoaCerts(id) {
    const x = await getCSV('data/cocoa/ice_certs_daily.csv'), by = {}, org = {};
    x.forEach(r => { if (r.section === 'certified') by[r.date] = (by[r.date] || 0) + (+r.lots || 0); });
    const d = Object.keys(by).sort(), last = d.at(-1);
    x.forEach(r => { if (r.date === last && r.section === 'certified') { const k = /Ecuador/.test(r.origin) ? 'Ecuador' : r.origin; org[k] = (org[k] || 0) + (+r.lots || 0); } });
    const wa = ['Ivory Coast', 'Ghana', 'Nigeria', 'Cameroon', 'Togo', 'Sierra Leone'].reduce((s, k) => s + (org[k] || 0), 0);
    return { html: `<h3>Certified stocks: London and New York now follow different rules</h3><div class="grid g3">${box('London stock that needs papers to keep full price · 30 Oct', '99%', 'of 87,700 t; ICE does not say how much already has them. Nigeria 34%, Ecuador 30%, Côte d\'Ivoire 15%, Cameroon 9%')}
        ${box('Discount in London, 2027 months', '£100/t', '£1,000 a contract; none if papers are added')}${box(`New York stock · ${last}`, nf(by[last] * 10) + ' t', `${nf(by[d[0]] * 10)} t on ${d[0]}; Ecuador ${nf(100 * (org.Ecuador || 0) / by[last])}%, West Africa ${nf(100 * wa / by[last])}%`)}</div>
      <ul class="read" style="margin-top:8px"><li><b>London:</b> beans graded from 30 December 2026 need papers. Beans already in store without papers can be delivered through December 2027 at £100 a tonne off, then not at all. Beans shipped before 29 June 2023 keep full price, but only about 500 t were left.</li>
      <li><b>New York:</b> its stores are in US ports, so there is no such rule. It becomes the natural home for beans that Europe will not take.</li>
      <li><b>For spreads:</b> the discount is flat all year, but the right to deliver ends in December 2027. Owners should clear old beans in the first half, so March and May 2027 carry the weakest beans. December 2027 is the last way out. From 2028 London delivers only mapped beans.</li>
      <li><b>For London against New York:</b> two forces pull apart. In 2027 London can still deliver discounted beans, which holds it down. After that it prices mapped cocoa only, which should lift it. The later the month, the more London should gain on New York.</li></ul>
      <h3>New York certified cocoa (tonnes)</h3><div class="chart short"><canvas id="${id}s"></canvas></div>`,
      draw() { chart(id + 's', { type: 'line', data: { labels: d, datasets: [{ label: 'certified', data: d.map(t => by[t] * 10), borderColor: '#2f6b3a', borderWidth: 2, pointRadius: 0 }] }, options: { plugins: { legend: { display: false } }, scales: { y: { ticks: { callback: v => nf(v) } } } } }); } };
  }

  async function add(host, key) {
    const c = conf(key); if (!c || !host) return;
    const id = 'eudr_' + key, el = document.createElement('div');
    el.className = 'card'; el.id = 'eudr-' + key; el.style.marginTop = '12px';
    host.appendChild(el);
    const E = await getJSON('data/eudr.json').catch(() => null);
    let certs = null;
    try { if (key === 'coffee') certs = await coffeeCerts(id); if (key === 'cocoa') certs = await cocoaCerts(id); } catch (e) { certs = null; }
    if (!el.isConnected) return;
    const live = ((E || {}).exports || {})[key] || [], yr = live.length ? Math.max(...live.map(r => r.year)) : null;
    const S = [...live.filter(r => r.share > 0).map(r => [r.country, r.share, r.year]), ...(c.share || [])].sort((a, b) => b[1] - a[1]);
    el.innerHTML = `<h2>Europe's deforestation rule (EUDR): what it changes for ${c.name || { soybeans: 'soybeans', meal: 'soybean meal', oil: 'soybean oil', palm: 'palm oil', beef: 'cattle and beef' }[key]}</h2>
      <p>${c.short}</p>
      <div class="grid g2"><div>${RULE(c.what)}</div>
      ${S.length ? `<div><h3>Share of each country's exports sold to the EU</h3><div class="chart" style="height:${Math.max(170, 60 + 26 * S.length)}px"><canvas id="${id}x"></canvas></div><p class="note keep">Orange: standard risk. Green: low risk. ${live.length ? `${c.share ? live.filter(r => r.share > 0).map(r => r.country).join(', ') + ': ' : ''}UN trade data for ${yr}, counting each country's 15 largest buyers, so shares are at least this high.` : ''} ${c.shareNote || ''}</p></div>` : ''}</div>
      ${certs ? certs.html : ''}
      <h3>Who is affected</h3>${table(c.head, c.origins)}
      <h3>What to watch</h3><ul class="read">${c.watch.map(w => `<li>${w}</li>`).join('')}</ul>
      <p class="note">"Likely effect" and the spread points are this desk's reading, not a forecast from the sources. Written 28 December 2026. Sources: ${[...BASE, ...c.src].map(s => link(...s)).join(' · ')}.</p>`;
    if (S.length) chart(id + 'x', { type: 'bar', data: { labels: S.map(r => r[0]), datasets: [{ label: '% of exports', data: S.map(r => r[1]), backgroundColor: S.map(r => RISK[risk(r[0])][1]) }] }, options: { indexAxis: 'y', interaction: { mode: 'nearest', axis: 'y' }, plugins: { legend: { display: false }, tooltip: { callbacks: { label: q => `${nf(q.raw, 1)}% · ${RISK[risk(S[q.dataIndex][0])][0].toLowerCase()} risk · ${S[q.dataIndex][2]}` } } }, scales: { x: { min: 0, ticks: { callback: v => v + '%' }, grid: { color: '#ebe9e0' } }, y: { ticks: { autoSkip: false }, grid: { display: false } } } } });
    if (certs) certs.draw();
    if (location.hash.includes('eudr')) el.scrollIntoView();
  }
  return { add };
})();
