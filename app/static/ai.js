/* ============================================================================
   StarShield — Experimental AI Decision Layer (client)
   Wires the dark cockpit to the existing backend:
     GET  /api/ai/status
     POST /api/ai/recommend   { manifest }
     POST /api/ai/chat        { manifest, prediction_context, question }
   No frameworks, no dependencies — same vanilla style as app.js.
   ============================================================================ */
const $ = (id) => document.getElementById(id);

/* ── Sample manifests (mirror ai_layer/sample_manifests) ─────────────────── */
const SAMPLES = {
  datacenter: {
    manifest_version: "1.0", manifest_type: "configuration_hello",
    description: "Clean datacenter: full PQ support, low latency, no middlebox",
    client: { supports_tls13: true, supports_pq: true, supports_hybrid: true, supports_cert_compression: true, supports_session_resumption: true },
    path: { mtu: 1500, rtt_ms: 5, packet_loss_pct: 0.0, connection_state: "full" },
    deployment: { environment: "production", fallback_enabled: false },
    middleboxes: []
  },
  satellite: {
    manifest_version: "1.0", manifest_type: "configuration_hello",
    description: "Satellite link: high RTT, low MTU, packet loss, size-limited middlebox",
    client: { supports_tls13: true, supports_pq: true, supports_hybrid: true, supports_cert_compression: true, supports_session_resumption: true },
    path: { mtu: 1280, rtt_ms: 600, packet_loss_pct: 2.0, connection_state: "full" },
    deployment: { environment: "production", fallback_enabled: true },
    middleboxes: [{ present: true, blocks_unknown_keyshare: false, clienthello_size_limit: true, legacy_tls12_behavior: false }]
  },
  legacy_no_fb: {
    manifest_version: "1.0", manifest_type: "configuration_hello",
    description: "Legacy middlebox blocks unknown key shares, no classical fallback configured",
    client: { supports_tls13: true, supports_pq: true, supports_hybrid: true, supports_cert_compression: false, supports_session_resumption: true },
    path: { mtu: 1500, rtt_ms: 30, packet_loss_pct: 0.0, connection_state: "full" },
    deployment: { environment: "production", fallback_enabled: false },
    middleboxes: [{ present: true, blocks_unknown_keyshare: true, clienthello_size_limit: false, legacy_tls12_behavior: false }]
  },
  legacy_fb: {
    manifest_version: "1.0", manifest_type: "configuration_hello",
    description: "Legacy middlebox blocks unknown key shares, classical fallback enabled",
    client: { supports_tls13: true, supports_pq: true, supports_hybrid: true, supports_cert_compression: false, supports_session_resumption: true },
    path: { mtu: 1500, rtt_ms: 30, packet_loss_pct: 0.0, connection_state: "full" },
    deployment: { environment: "production", fallback_enabled: true },
    middleboxes: [{ present: true, blocks_unknown_keyshare: true, clienthello_size_limit: false, legacy_tls12_behavior: false }]
  },
};

/* ── State ───────────────────────────────────────────────────────────────── */
let LAST_MANIFEST = null;      // the manifest that produced LAST_RESULT
let LAST_RESULT   = null;      // latest /api/ai/recommend response
let chatBusy = false;

const esc = (s) => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

/* ── 1 · Status pills ────────────────────────────────────────────────────── */
async function loadStatus(){
  const row = $('statusRow'), badges = $('badgeRow');
  try{
    const r = await fetch('/api/ai/status');
    if(!r.ok) throw new Error('HTTP ' + r.status);
    const s = await r.json();
    const rep = s.training_report || {};
    const ready = !!s.model_ready;

    row.innerHTML = [
      pill(ready ? 'ok' : 'warn', 'Model', ready ? 'Ready' : 'Not trained'),
      pill('', 'Agreement', (rep.agreement_pct != null ? rep.agreement_pct + '%' : '—')),
      pill('', 'Label space', (rep.classes ? rep.classes.join(' / ') : 'CFG-A / CFG-C')),
      pill('', 'Scenarios', (rep.n_scenarios != null ? rep.n_scenarios.toLocaleString() : '—')),
    ].join('');

    badges.innerHTML = [
      '<span class="tag accent">Proof-of-concept</span>',
      '<span class="tag accent">Balanced-policy AI prototype</span>',
      '<span class="tag">Current trained label space: CFG-A / CFG-C</span>',
      '<span class="tag">Agreement with StarShield decision engine</span>',
      '<span class="tag warn">Not trained on real production traces</span>',
    ].join('');
  }catch(e){
    row.innerHTML = pill('warn', 'Model status', 'unavailable');
    badges.innerHTML = errbox('Could not reach /api/ai/status — ' + e.message);
  }
}
function pill(state, k, v){
  return `<div class="pill-stat"><span class="dot ${state}"></span><div><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div></div></div>`;
}
function errbox(msg){ return `<div class="errbox"><span class="lab">ERROR</span><span>${esc(msg)}</span></div>`; }

/* ── 2 · Editor + validation ─────────────────────────────────────────────── */
function loadSample(key){
  const m = SAMPLES[key];
  $('editor').value = JSON.stringify(m, null, 2);
  validate();
}
function validate(){
  const wrap = $('editorWrap'), msg = $('editorMsg'), txt = $('editor').value.trim();
  if(!txt){ wrap.className = 'editor-wrap'; msg.className = 'editor-msg'; msg.textContent = ''; return null; }
  try{
    const obj = JSON.parse(txt);
    wrap.className = 'editor-wrap valid';
    msg.className = 'editor-msg ok'; msg.textContent = 'Valid JSON ✓';
    return obj;
  }catch(e){
    wrap.className = 'editor-wrap invalid';
    msg.className = 'editor-msg err'; msg.textContent = 'Invalid JSON: ' + e.message;
    return null;
  }
}

/* ── 2b · Run recommendation ─────────────────────────────────────────────── */
async function runRecommend(){
  const manifest = validate();
  if(!manifest){
    $('editorMsg').className = 'editor-msg err';
    $('editorMsg').textContent = 'Fix the JSON before running.';
    return;
  }
  const btn = $('runBtn');
  btn.classList.add('loading'); btn.disabled = true;
  $('resultHint').textContent = 'running…';
  $('resultBody').innerHTML =
    `<div class="skel skel-pred"></div><div class="skel skel-line"></div><div class="skel skel-line s"></div>`;

  try{
    const r = await fetch('/api/ai/recommend', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ manifest })
    });
    if(!r.ok){ const t = await r.text(); throw new Error('HTTP ' + r.status + ' — ' + t.slice(0,180)); }
    const res = await r.json();
    LAST_MANIFEST = manifest; LAST_RESULT = res;
    renderResult(res);
    renderFactors(res.top_factors || []);
    renderRisks(res.active_risks || []);
    resetChat();
  }catch(e){
    $('resultBody').innerHTML = errbox('Recommendation failed — ' + e.message);
    $('factorsBody').innerHTML = ''; $('risksBody').innerHTML = '';
  }finally{
    btn.classList.remove('loading'); btn.disabled = false;
    $('resultHint').textContent = '';
  }
}

/* ── 3 · Render prediction ───────────────────────────────────────────────── */
function renderResult(res){
  const info = res.config_info || {};
  const isClassical = res.prediction === 'CFG-A';
  const conf = Number(res.confidence) || 0;

  const limits = (res.limitations || []).map(l => `<li>${esc(l)}</li>`).join('');

  $('resultBody').innerHTML = `
    <div class="pred ${isClassical ? 'classical' : ''}">
      <div class="ring" id="confRing" style="--pct:0">
        <div class="rc"><div class="num" id="confNum">0%</div><div class="lbl">confidence</div></div>
      </div>
      <div class="pred-body">
        <div class="cfg-id">${esc(res.prediction)}</div>
        <div class="cfg-name">${esc(info.name || '')}</div>
        <div class="kv">
          <div><span class="kk">KEX</span><span class="vv">${esc(info.kex || '—')}</span></div>
          <div><span class="kk">Auth</span><span class="vv">${esc(info.auth || '—')}</span></div>
        </div>
      </div>
    </div>
    <div class="scope-line"><span class="lab">SCOPE</span><span>${esc(res.model_scope || '')}</span></div>
    <ul class="limits">${limits}</ul>`;

  // animate confidence ring + counter
  requestAnimationFrame(() => {
    const ring = $('confRing'); if(ring) ring.style.setProperty('--pct', conf);
    animateNum($('confNum'), conf);
  });
}
function animateNum(el, target){
  if(!el) return;
  const reduce = window.matchMedia('(prefers-reduced-motion:reduce)').matches;
  if(reduce){ el.textContent = target + '%'; return; }
  const start = performance.now(), dur = 1000;
  function step(t){
    const p = Math.min(1, (t - start) / dur);
    const v = (target * (0.5 - Math.cos(Math.PI * p) / 2));
    el.textContent = v.toFixed(1).replace(/\.0$/, '') + '%';
    if(p < 1) requestAnimationFrame(step); else el.textContent = target + '%';
  }
  requestAnimationFrame(step);
}

/* ── 4 · Factors ─────────────────────────────────────────────────────────── */
function renderFactors(factors){
  const box = $('factorsBody');
  if(!factors.length){ box.innerHTML = `<div class="muted" style="color:var(--muted);font-size:13px">No dominant factors reported.</div>`; return; }
  box.innerHTML = `<div class="chips">` + factors.map((f,i) =>
    `<span class="chip" style="animation-delay:${i*0.05}s"><span class="rank">${i+1}</span>${esc(f)}</span>`
  ).join('') + `</div>`;
}

/* ── 5 · Risks ───────────────────────────────────────────────────────────── */
function renderRisks(risks){
  const box = $('risksBody');
  if(!risks.length){
    box.innerHTML = `<div class="risks-none"><span class="lab">CLEAR</span> No active path risks detected for this manifest.</div>`;
    return;
  }
  box.innerHTML = `<div class="risks">` + risks.map((r,i) => `
    <div class="risk" style="animation-delay:${i*0.05}s">
      <div class="risk-top"><span class="lab">PATH RISK</span><span class="rid">${esc(r.risk || '')}</span></div>
      <div class="expl">${esc(r.explanation || '')}</div>
    </div>`).join('') + `</div>`;
}

/* ── 6 · Chat ────────────────────────────────────────────────────────────── */
function resetChat(){
  $('chatLog').innerHTML = `<div class="chat-empty">Recommendation ready — ask a question about <b>${esc(LAST_RESULT.prediction)}</b>.</div>`;
}
function addMsg(role, text, isTyping){
  const log = $('chatLog');
  const empty = log.querySelector('.chat-empty'); if(empty) empty.remove();
  const el = document.createElement('div');
  if(isTyping){ el.className = 'msg typing'; el.innerHTML = '<i></i><i></i><i></i>'; }
  else{
    el.className = 'msg ' + role;
    el.setAttribute('dir', 'auto');   // RTL for Arabic, LTR for English — per first strong char
    el.innerHTML = (role === 'ai' ? '<span class="msg-src">StarShield AI</span>' : '') + esc(text);
  }
  log.appendChild(el);
  log.scrollTop = log.scrollHeight;
  return el;
}
async function sendChat(question){
  question = (question || '').trim();
  if(!question || chatBusy) return;

  if(!LAST_RESULT){
    const log = $('chatLog');
    const empty = log.querySelector('.chat-empty');
    if(empty){ empty.textContent = 'Run an AI recommendation first.'; empty.style.color = '#ffb0b0'; }
    else addMsg('ai', 'Run an AI recommendation first.', false);
    return;
  }

  chatBusy = true; $('chatSend').disabled = true;
  addMsg('user', question, false);
  $('chatInput').value = '';
  const typing = addMsg('', '', true);

  try{
    const r = await fetch('/api/ai/chat', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ manifest: LAST_MANIFEST, prediction_context: LAST_RESULT, question })
    });
    if(!r.ok){ const t = await r.text(); throw new Error('HTTP ' + r.status + ' — ' + t.slice(0,160)); }
    const data = await r.json();
    typing.remove();
    addMsg('ai', data.answer || '(no answer)', false);
  }catch(e){
    typing.remove();
    const log = $('chatLog');
    const box = document.createElement('div');
    box.innerHTML = errbox('Chat failed — ' + e.message);
    log.appendChild(box); log.scrollTop = log.scrollHeight;
  }finally{
    chatBusy = false; $('chatSend').disabled = false;
  }
}

/* ── Wiring ──────────────────────────────────────────────────────────────── */
document.querySelectorAll('.sample-btn').forEach(b =>
  b.addEventListener('click', () => loadSample(b.dataset.sample)));
document.querySelectorAll('.suggest').forEach(b =>
  b.addEventListener('click', () => sendChat(b.dataset.q)));

$('runBtn').addEventListener('click', runRecommend);
$('editor').addEventListener('input', () => { clearTimeout(window._v); window._v = setTimeout(validate, 220); });
$('chatSend').addEventListener('click', () => sendChat($('chatInput').value));
$('chatInput').addEventListener('keydown', (e) => { if(e.key === 'Enter') sendChat($('chatInput').value); });

/* ── Init ────────────────────────────────────────────────────────────────── */
loadStatus();
loadSample('satellite');   // sensible demo default; does NOT auto-run
