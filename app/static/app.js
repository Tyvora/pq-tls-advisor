const $ = (id) => document.getElementById(id);
const PROV_ICON = {measured:'✔', standard:'📖', literature:'📚',
                   practice:'🛠', research:'🔬', inherent:'⚙'};
const BUCKET_CLASS = {'Active':'Active','Conditional':'Conditional','Out-of-context':'Out',
  'Future / research':'Future','Knowledge / assurance':'Knowledge','Testbed-only':'Testbed'};
let LAST = null;   // last result, for clickable config detail

function provBadge(kind, label){
  return `<span class="badge b-${kind}">${PROV_ICON[kind]||'•'} ${label}</span>`;
}

// ---- presets ----
async function loadPresets(){
  const presets = await (await fetch('/api/presets')).json();
  const box = $('presets');
  box.innerHTML = '';
  presets.forEach(p => {
    const b = document.createElement('button');
    b.className = 'preset';
    b.innerHTML = `<b>${p.name}</b><span>${p.description}</span>`;
    b.onclick = () => { applyPreset(p.context); document.querySelectorAll('.preset').forEach(x=>x.classList.remove('active')); b.classList.add('active'); run(); };
    box.appendChild(b);
  });
}

function applyPreset(c){
  $('mtu').value = c.mtu ?? 1500;
  $('rtt_ms').value = c.rtt_ms ?? 50;
  $('loss_pct').value = c.loss_pct ?? 0;
  $('connection').value = c.connection || 'full';
  $('environment').value = c.environment || 'production';
  const m = c.middlebox || {};
  $('mb_present').checked = !!m.present;
  $('mb_block').checked = !!m.blocks_unknown_keyshare;
  $('mb_size').checked = !!m.clienthello_size_limit;
  $('mb_legacy').checked = !!m.legacy_tls12;
}

function gatherContext(){
  return {
    mtu: +$('mtu').value, rtt_ms: +$('rtt_ms').value, loss_pct: +$('loss_pct').value,
    connection: $('connection').value, environment: $('environment').value,
    middlebox: { present: $('mb_present').checked, blocks_unknown_keyshare: $('mb_block').checked,
                 clienthello_size_limit: $('mb_size').checked, legacy_tls12: $('mb_legacy').checked }
  };
}

// ---- run ----
async function run(){
  const r = await (await fetch('/api/recommend', {method:'POST',
    headers:{'Content-Type':'application/json'}, body: JSON.stringify(gatherContext())})).json();
  LAST = r;
  render(r, r.recommended);
}

function render(r, selectedId){
  const rec = r.configurations.find(a => a.config_id === r.recommended);
  const sel = r.configurations.find(a => a.config_id === selectedId) || rec;
  const tierClass = (rec && rec.tier) ? rec.tier : 'none';

  let html = '';
  // recommended card
  html += `<div class="card"><h2>Recommended configuration</h2><div class="rec">
      <div class="big">${r.recommended || '—'}</div>
      <div><span class="tier ${tierClass}">${rec ? (rec.tier||'n/a') : 'none'}</span>
      <div class="muted">${rec ? rec.role+' · '+rec.kex_class : ''}</div></div>
      <div class="muted" style="margin-left:auto">policy: <b>Balanced</b></div></div></div>`;

  // ranked "why not others"
  html += `<div class="card"><h2>Why this &mdash; and not the others</h2>`;
  r.configurations.forEach(a => {
    const cls = a.config_id===r.recommended ? 'win' : (a.excluded ? 'exc' : '');
    const tier = a.excluded ? 'excluded' : (a.tier||'none');
    const pens = a.penalties.length ? `<span class="pill">penalties: ${a.penalties.join(', ')}</span>`:'';
    html += `<div class="cfgrow ${cls}" onclick="select('${a.config_id}')">
      <div class="cid">${a.config_id}</div>
      <div class="meta">${a.role} · ${a.kex_class}${pens}</div>
      <div><span class="tier ${tier}">${tier}</span></div></div>`;
  });
  html += `<div class="muted" style="margin-top:6px">Click any configuration to see its details.</div></div>`;

  // detail for selected config
  html += renderDetail(sel);

  // assumptions
  html += `<div class="card"><h2>Assumptions &amp; limitations</h2><div class="note"><ul>`;
  r.assumptions.forEach(a => html += `<li>${a}</li>`);
  html += `</ul></div></div>`;

  $('results').innerHTML = html;
}

function renderDetail(a){
  if(!a) return '';
  let h = `<div class="card"><h2>Details &middot; ${a.config_id} ${a.excluded?'<span class="tier excluded">excluded</span>':''}</h2>`;
  h += `<div class="muted">ClientHello ≈ <b>${a.ch_bytes}B</b> ${a.ch_multisegment?'(multi-segment at this MTU)':'(single segment)'}</div>`;

  // problems
  h += `<h3>Applicable problems</h3>`;
  if(!a.problems.length) h += `<div class="muted">None applicable.</div>`;
  a.problems.forEach(p => {
    const eff = p.effect ? `<span class="eff ${p.effect}">${p.effect}</span>` : '';
    h += `<div class="prob"><b>${p.id}</b> ${provBadge(p.provenance,p.badge)} <span>${p.title}</span> <span style="margin-left:auto">${eff}</span></div>`;
  });

  // mitigations
  h += `<h3>Mitigations</h3>`;
  const order = ['Active','Conditional','Out-of-context','Future / research','Knowledge / assurance','Testbed-only'];
  order.forEach(bk => {
    const items = a.mitigations[bk]; if(!items || !items.length) return;
    h += `<div class="bucket"><div class="head"><span class="dot ${BUCKET_CLASS[bk]}"></span> ${bk} <span class="muted">(${items.length})</span></div>`;
    items.forEach(it => {
      h += `<div class="mit">${provBadge(it.provenance,it.badge)} <span>${it.name}</span>${it.reason?`<span class="muted"> — ${it.reason}</span>`:''}</div>`;
    });
    h += `</div>`;
  });
  return h + `</div>`;
}

function select(cid){ if(LAST) render(LAST, cid); }
window.select = select;

loadPresets();
$('run').onclick = run;
