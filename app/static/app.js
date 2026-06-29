const $ = (id) => document.getElementById(id);
const PROV_ICON = {measured:'✔', standard:'📖', literature:'📚',
                   practice:'🛠', research:'🔬', inherent:'⚙'};
const PROV_AR = {measured:'مقيس عندنا', standard:'معيار', literature:'أدبيات',
                 practice:'ممارسة صناعية', research:'بحثي / مستقبلي', inherent:'متأصّل / استشاري'};
const TIER_AR = {recommended:'موصى به', conditional:'مشروط', baseline:'أساسي',
                 excluded:'مستبعَد', none:'غير متاح', 'n/a':'غير متاح'};
const EFF_AR = {exclude:'استبعاد', penalize:'عقوبة', advise:'تنبيه'};
const BUCKET_AR = {'Active':'فعّالة', 'Conditional':'مشروطة', 'Out-of-context':'خارج السياق',
  'Future / research':'مستقبلية / بحثية', 'Knowledge / assurance':'معرفية / توكيدية', 'Testbed-only':'مختبر فقط'};
const BUCKET_CLASS = {'Active':'Active','Conditional':'Conditional','Out-of-context':'Out',
  'Future / research':'Future','Knowledge / assurance':'Knowledge','Testbed-only':'Testbed'};
const PROB_AR = {
  C1:'تصلّب الـmiddlebox البنيوي ضد TLS 1.3', C2:'رفض key-share كبير/مجهول',
  C3:'تضخّم سلسلة الشهادات والبيانات الملحقة', C4:'تضخّم رحلة المصادقة PQ',
  C5:'تأخّر الـhandshake المحكوم بزمن الرحلة (RTT)', C6:'ضغط ميزانية ما قبل التحقّق في QUIC',
  C7:'تضخّم التأخّر بسبب فقدان الحزم', C8:'كلفة حساب الـhandshake في PQ',
  C9:'خطر إعادة تشغيل بيانات 0-RTT', C10:'عدم يقين تركيب الأمان الهجين',
  C11:'غياب التحوّط الكلاسيكي في PQ-only', C12:'نضج منظومة وتشغيل PQ',
  C13:'فشل عتبة حجم ClientHello حسب التنفيذ', C14:'تمدّد ClientHello لأكثر من segment وضغط الـMTU'};
const ASSUMPTIONS_AR = [
  'الأداة تستنتج من قاعدة معرفتنا؛ لا تفحص الشبكة مباشرة (عمل مستقبلي).',
  'أحجام ClientHello مقيسة في مختبرنا (كلاسيكي 379B، PQ/هجين ~1525–1557B).',
  'تأثيرات الـmiddlebox مبنية على تصريحك + المعايير، لا على قياسنا.',
  'المُختبَر تجريبياً: C4/C5/C7/C14 فقط؛ الباقي معايير / متأصّل.'];

const INFLUENCE_AR = {ranking:'يؤثّر على الترتيب', severity:'شدّة البيئة', explanation_only:'إيضاح', mitigation_priority:'أولوية حل'};
let LAST = null, PRIORITY = new Set();
const tierAr = (t) => TIER_AR[t] || t || 'غير متاح';
function provBadge(kind, _label){ return `<span class="badge b-${kind}">${PROV_ICON[kind]||'•'} ${PROV_AR[kind]||kind}</span>`; }

async function loadPresets(){
  const presets = await (await fetch('/api/presets')).json();
  const box = $('presets'); box.innerHTML = '';
  presets.forEach(p => {
    const b = document.createElement('button');
    b.className = 'preset';
    b.innerHTML = `<b>${p.name}</b><span>${p.description}</span>`;
    b.onclick = () => { applyPreset(p.context); document.querySelectorAll('.preset').forEach(x=>x.classList.remove('active')); b.classList.add('active'); run(); };
    box.appendChild(b);
  });
}

function applyPreset(c){
  $('mtu').value = c.mtu ?? 1500; $('rtt_ms').value = c.rtt_ms ?? 50; $('loss_pct').value = c.loss_pct ?? 0;
  $('connection').value = c.connection || 'full'; $('environment').value = c.environment || 'production';
  const m = c.middlebox || {};
  $('mb_present').checked = !!m.present; $('mb_block').checked = !!m.blocks_unknown_keyshare;
  $('mb_size').checked = !!m.clienthello_size_limit; $('mb_legacy').checked = !!m.legacy_tls12;
  $('mb_fallback').checked = !!c.fallback;
}

function gatherContext(){
  return { mtu:+$('mtu').value, rtt_ms:+$('rtt_ms').value, loss_pct:+$('loss_pct').value,
    connection:$('connection').value, environment:$('environment').value, fallback:$('mb_fallback').checked,
    middlebox:{ present:$('mb_present').checked, blocks_unknown_keyshare:$('mb_block').checked,
                clienthello_size_limit:$('mb_size').checked, legacy_tls12:$('mb_legacy').checked } };
}

async function run(){
  const r = await (await fetch('/api/recommend', {method:'POST',
    headers:{'Content-Type':'application/json'}, body: JSON.stringify(gatherContext())})).json();
  LAST = r; render(r, r.recommended);
}

function render(r, selectedId){
  const rec = r.configurations.find(a => a.config_id === r.recommended);
  const sel = r.configurations.find(a => a.config_id === selectedId) || rec;
  const tc = (rec && rec.tier) ? rec.tier : 'none';

  const VKEY = r.verdict || 'none';
  const VCOLOR = {recommended:'#16a34a', best_viable_pq:'#d97706', operational_fallback:'#dc2626', baseline:'#64748b', none:'#dc2626'};
  const VCLASS = {recommended:'recommended', best_viable_pq:'conditional', operational_fallback:'none', baseline:'baseline', none:'none'};
  const VTEXT = {
    recommended:'موصى به لهذه البيئة (ضوء أخضر).',
    best_viable_pq:'أفضل خيار PQ قابل للنشر — مشروط؛ عالِج العقوبات أدناه قبل الاعتماد.',
    operational_fallback:'بديل تشغيلي — كل خيارات PQ مستبعدة في بيئتك؛ هذا ليس توصية أمنية أولى. راجع الأسباب أدناه.',
    baseline:'أساسي — يعمل لكن بلا حماية كمية (PQ).',
    none:'لا يوجد تكوين صالح لهذه البيئة.'};

  let html = '';
  html += `<div class="card" style="border-inline-start:5px solid ${VCOLOR[VKEY]}"><h2>التكوين الموصى به</h2><div class="rec">
      <div class="big">${r.recommended || '—'}</div>
      <div><span class="tier ${tc}">${rec ? tierAr(rec.tier) : 'غير متاح'}</span>
      <div class="muted">${rec ? rec.role+' · '+rec.kex_class : ''}</div></div>
      <div class="muted" style="margin-inline-start:auto">السياسة: <b>Balanced</b></div></div>
      <div class="verdict ${VCLASS[VKEY]}">${VTEXT[VKEY]}</div></div>`;

  // environment banners (raise severity / mitigation priority, not config ranking)
  const env = r.environment || {banners:[], priority_mitigations:[]};
  PRIORITY = new Set(env.priority_mitigations);
  if (env.banners.length){
    html += `<div class="card"><h2>ملاحظات البيئة</h2>`;
    env.banners.forEach(b => html += `<div class="banner"><span class="bi">⚑</span><span>${b.text}</span></div>`);
    html += `<div class="muted">هذه ترفع شدّة التحذير وأولوية الحلول — لا تغيّر التكوين المختار (RTT/الفقدان يؤثّران على كل الأنماط بالتساوي).</div></div>`;
  }

  html += `<div class="card"><h2>ليش هذا &mdash; وليش ليس الباقي</h2>`;
  r.configurations.forEach(a => {
    const cls = a.config_id===r.recommended ? 'win' : (a.excluded ? 'exc' : '');
    const tier = a.excluded ? 'excluded' : (a.tier||'none');
    const pens = a.penalties.length ? `<span class="pill">عقوبات: ${a.penalties.join(', ')}</span>`:'';
    html += `<div class="cfgrow ${cls}" onclick="select('${a.config_id}')">
      <div class="cid">${a.config_id}</div>
      <div class="meta">${a.role} · ${a.kex_class}${pens}</div>
      <div><span class="tier ${tier}">${tierAr(tier)}</span></div></div>`;
  });
  html += `<div class="muted" style="margin-top:6px">اضغط أي تكوين لرؤية تفاصيله.</div></div>`;

  html += renderDetail(sel);

  html += `<div class="card"><h2>افتراضات وحدود</h2><div class="note"><ul>`;
  ASSUMPTIONS_AR.forEach(a => html += `<li>${a}</li>`);
  html += `</ul></div></div>`;

  $('results').innerHTML = html;
}

function renderDetail(a){
  if(!a) return '';
  let h = `<div class="card"><h2>تفاصيل &middot; ${a.config_id} ${a.excluded?'<span class="tier excluded">مستبعَد</span>':''}</h2>`;
  h += `<div class="muted">ClientHello ≈ <b>${a.ch_bytes}B</b> ${a.ch_multisegment?'(يتجاوز segment واحد عند هذا الـMTU)':'(segment واحد)'}</div>`;

  h += `<h3>المشاكل المنطبقة</h3>`;
  if(!a.problems.length) h += `<div class="muted">لا مشاكل منطبقة.</div>`;
  a.problems.forEach(p => {
    const eff = p.effect ? `<span class="eff ${p.effect}">${EFF_AR[p.effect]||p.effect}</span>` : '';
    const infl = `<span class="infl ${p.influence}">${INFLUENCE_AR[p.influence]||p.influence}</span>`;
    h += `<div class="prob"><b>${p.id}</b> ${provBadge(p.provenance)} <span>${PROB_AR[p.id]||p.title}</span> <span style="margin-inline-start:auto">${eff} ${infl}</span></div>`;
  });

  h += `<h3>الحلول</h3>`;
  ['Active','Conditional','Out-of-context','Future / research','Knowledge / assurance','Testbed-only'].forEach(bk => {
    let items = a.mitigations[bk]; if(!items || !items.length) return;
    items = [...items].sort((x,y) => (PRIORITY.has(y.id)?1:0) - (PRIORITY.has(x.id)?1:0));
    h += `<div class="bucket"><div class="head"><span class="dot ${BUCKET_CLASS[bk]}"></span> ${BUCKET_AR[bk]} <span class="muted">(${items.length})</span></div>`;
    items.forEach(it => {
      const star = PRIORITY.has(it.id) ? `<span class="star">★ أولوية لبيئتك</span> ` : '';
      h += `<div class="mit">${provBadge(it.provenance)} ${star}<span>${it.name}</span>${it.reason?`<span class="muted"> — ${it.reason}</span>`:''}</div>`;
    });
    h += `</div>`;
  });
  return h + `</div>`;
}

function select(cid){ if(LAST) render(LAST, cid); }
window.select = select;

loadPresets();
$('run').onclick = run;
