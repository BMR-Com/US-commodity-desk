// "Widow-makers": trades that win often and now and then lose everything. Data: data/specs/traps.json (hand-written, public history only).
// Traps.slot([symbols]) fills itself on a primer; Traps.now(el, sym) shows the ones in season on an Outlook page.
const Traps = (() => {
  let P = null;
  const MN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const load = () => P ||= fetch('data/specs/traps.json?v=' + new Date().toISOString().slice(0, 10)).then(r => r.ok ? r.json() : null).catch(() => null);
  const e = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const pick = (D, S) => D.traps.filter(t => t.s.some(x => S.includes(x)));
  const when = m => m.length ? m.map(x => MN[x - 1]).join(', ') : 'Any time';
  const rules = D => `<details class="nt"><summary>Five rules for spotting them</summary><ul class="read">${D.rules.map(r => `<li>${e(r)}</li>`).join('')}</ul></details>`;
  async function fill() {
    const D = await load(); if (!D) return;
    document.querySelectorAll('.traps-slot').forEach(el => { if (el.dataset.on) return; const L = pick(D, el.dataset.s.split(',')); el.dataset.on = 1; if (!L.length) return;
      el.innerHTML = `<div class="card" style="margin-top:12px"><h2>Widow-makers <span class="note">trades that win often, then lose many wins at once</span></h2><div class="tbl"><table><tr><th class="l">Trade</th><th class="l">Why it tempts</th><th class="l">What breaks it</th><th class="l">What has happened</th><th class="l">Most dangerous</th></tr>${L.map(t => `<tr>${[`<b>${e(t.n)}</b><br>${e(t.trade)}`, e(t.why), e(t.kills), e(t.hist), when(t.m)].map(x => `<td class="l" style="white-space:normal;min-width:130px;vertical-align:top">${x}</td>`).join('')}</tr>`).join('')}</table></div>${rules(D)}</div>`; });
  }
  const slot = S => { setTimeout(fill, 0); return `<div class="traps-slot" data-s="${S.join(',')}"></div>`; };
  async function now(el, sym) {
    const D = await load(); if (!D || !el) return; const m = new Date().getMonth() + 1, A = pick(D, [sym]), L = A.filter(t => t.m.includes(m)), X = L.length ? L : A.slice(0, 1); if (!X.length) return;
    el.innerHTML = `<div class="card"><h2>${L.length ? 'Widow-makers in season' : 'Widow-maker to know'} <span class="note">risk notes, not trade ideas</span></h2>${X.map(t => `<p><b>${e(t.n)}.</b> ${e(t.trade)} ${e(t.kills)} <span class="note">${e(t.hist)}</span></p>`).join('')}${A.length > X.length ? '<p class="note">The Primer lists the others.</p>' : ''}</div>`;
  }
  return { slot, now, fill };
})();
