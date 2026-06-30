const $ = (id) => document.getElementById(id);

// provenance: compact labels in tables; full label explained in the "مصدر الثقة" section
const PROV_ICON = {measured:'LAB', standard:'STD', practice:'OPS', literature:'LIT', inherent:'ENG', research:'R&D'};
const PROV_LABEL = {measured:'قسناه واختبرناه عمليًا', standard:'موثّق في معيار رسمي',
  practice:'مستخدم في الصناعة', literature:'مدعوم بأبحاث ودراسات',
  inherent:'استنتاج هندسي', research:'تطوير مستقبلي'};
const PROV_GUIDE = [
  ['LAB','قسناه واختبرناه عمليًا','قاس الفريق الأثر داخل مختبر StarShield: حجم ClientHello، تضخّم الشهادات، أثر MTU وفقدان الحزم.'],
  ['STD','موثّق في معيار رسمي','مدعوم بوثائق معيارية أو مواصفات تقنية مثل IETF / RFC / NIST.'],
  ['OPS','مستخدم في الصناعة','مستخدم في أدوات أو منصّات حقيقية، لكنه قد يحتاج ضبطًا حسب بيئة النشر.'],
  ['LIT','مدعوم بأبحاث ودراسات','مذكور في الأدبيات العلمية، لكنه ليس بالضرورة مقاسًا في مختبرنا.'],
  ['ENG','استنتاج هندسي','مستنتَج من بنية TLS/PQ-TLS نفسها، مثل أن PQ-only يفقد التحوّط الكلاسيكي.'],
  ['R&D','تطوير مستقبلي','اتجاه لاحق خارج نطاق النسخة الحالية، مثل scanner تلقائي أو دمج مع proxy/load balancer.']];

const TIER_AR = {recommended:'موصى به', conditional:'مشروط', baseline:'أساسي', excluded:'مستبعَد', none:'غير متاح','n/a':'غير متاح'};
const EFF_AR = {exclude:'استبعاد', penalize:'عقوبة', advise:'تنبيه'};
const BUCKET_AR = {'Active':'فعّالة','Conditional':'مشروطة','Out-of-context':'خارج السياق',
  'Future / research':'مستقبلية / بحثية','Knowledge / assurance':'معرفية / توكيدية','Testbed-only':'مختبر فقط'};
const BUCKET_CLASS = {'Active':'Active','Conditional':'Conditional','Out-of-context':'Out',
  'Future / research':'Future','Knowledge / assurance':'Knowledge','Testbed-only':'Testbed'};
const INFLUENCE_AR = {ranking:'يؤثّر على الترتيب', severity:'شدّة البيئة', explanation_only:'إيضاح', mitigation_priority:'أولوية حل'};
const ASSUMPTIONS_AR = [
  'الأداة تستنتج من قاعدة معرفتنا؛ لا تفحص الشبكة مباشرة (عمل مستقبلي).',
  'أحجام ClientHello مقيسة في مختبرنا (كلاسيكي 379B، PQ/هجين ~1525–1557B).',
  'تأثيرات الـmiddlebox مبنية على تصريحك + المعايير، لا على قياسنا.',
  'المُختبَر تجريبياً: C4/C5/C7/C14 فقط؛ الباقي معايير / متأصّل.'];
const FUTURE_DEV = [
  'Scanner تلقائي يقيس البيئة بدل الإدخال اليدوي.',
  'Fault-injection لتأكيد C13 تجريبيًا.',
  'دمج StarShield مع proxy/load balancer أو deployment pipeline.',
  'دعم سياسات متعددة مثل security-first وcompatibility-first.',
  'دعم QUIC و0-RTT في نسخة لاحقة.',
  'استخدام AI لاحقًا كمساعد تفسير فوق قاعدة المعرفة، لا بديلًا عن القواعد الموثّقة.'];

const CONFIG_DISPLAY = {
  'CFG-A':{name:'Classical TLS', ar:'TLS كلاسيكي', far:'تبادل مفاتيح كلاسيكي + مصادقة كلاسيكية', fen:'Classical KEX + Classical Auth', summary:'الأكثر توافقًا مع الأنظمة الحالية، لكنه لا يوفّر حماية ما بعد الكم.', risk:'لا يحقّق هدف الانتقال إلى PQ-TLS'},
  'CFG-B':{name:'PQ Authentication Only', ar:'مصادقة PQ فقط', far:'تبادل مفاتيح كلاسيكي + مصادقة ما بعد الكم', fen:'Classical KEX + PQ Auth', summary:'يعزل أثر مصادقة ما بعد الكم، لكنه لا يوفّر تبادل مفاتيح مقاومًا للكم.', risk:'لا يحمي تبادل المفاتيح من تهديد الكم لاحقًا'},
  'CFG-C':{name:'Balanced Hybrid', ar:'هجين متوازن', far:'تبادل مفاتيح هجين + مصادقة كلاسيكية', fen:'Hybrid KEX + Classical Auth', summary:'أفضل توازن بين حماية ما بعد الكم وقابلية النشر الحالية.', risk:'حجم ClientHello أكبر من TLS الكلاسيكي'},
  'CFG-D':{name:'Full Hybrid', ar:'هجين كامل', far:'تبادل مفاتيح هجين + مصادقة ما بعد الكم', fen:'Hybrid KEX + PQ Auth', summary:'الأقوى أمنيًا في مرحلة الانتقال (حماية كلاسيكية وكمية معًا)، لكنه أثقل بسبب مصادقة PQ.', risk:'تضخّم رحلة المصادقة والشهادات بسبب ML-DSA'},
  'CFG-E':{name:'PQ-only Key Exchange', ar:'تبادل مفاتيح PQ فقط', far:'تبادل مفاتيح ما بعد الكم فقط + مصادقة كلاسيكية', fen:'PQ-only KEX + Classical Auth', summary:'تبادل مفاتيح بعد-كمي، لكنه يفقد التحوّط الكلاسيكي.', risk:'غياب التحوّط الكلاسيكي أثناء الانتقال'},
  'CFG-F':{name:'Full PQ-only', ar:'PQ كامل فقط', far:'تبادل مفاتيح ما بعد الكم فقط + مصادقة ما بعد الكم', fen:'PQ-only KEX + PQ Auth', summary:'أكثر اندفاعًا نحو PQ، لكنه أعلى مخاطرة توافقية وأقل نضجًا للنشر العام.', risk:'نضج أقل، حجم أكبر، ومخاطر توافق أعلى'}};

const STATUS_AR = {deployable:'قابل للنشر', conditional:'قابل للنشر بشروط', not_suitable:'غير مناسب لهذه البيئة', operational_fallback:'بديل تشغيلي مؤقت'};
const PROB_AR = {
  C1:'تصلّب الأجهزة الوسيطة ضد TLS 1.3', C2:'رفض key-share كبير/مجهول', C3:'تضخّم سلسلة الشهادات',
  C4:'تضخّم رحلة المصادقة PQ', C5:'تأخّر محكوم بزمن الرحلة (RTT)', C6:'ضغط ميزانية QUIC',
  C7:'تضخّم التأخّر بفقدان الحزم', C8:'كلفة حساب PQ', C9:'خطر إعادة تشغيل 0-RTT',
  C10:'عدم يقين التركيب الهجين', C11:'غياب التحوّط الكلاسيكي في PQ-only', C12:'نضج منظومة PQ',
  C13:'عتبة حجم ClientHello', C14:'تمدّد ClientHello وضغط الـMTU'};
const PROB_HUMAN = {
  C1:'أجهزة وسيطة قديمة قد تتعامل بشكل خاطئ مع بنية TLS 1.3.',
  C2:'أجهزة شبكة قديمة قد ترفض مفاتيح حديثة أو غير معروفة.',
  C3:'سلسلة الشهادات والبيانات الملحقة قد تكبّر رحلة الخادم.',
  C4:'مصادقة ما بعد الكم قد تزيد حجم الشهادات ورحلة المصادقة.',
  C5:'زمن الرحلة العالي يجعل المصافحة مكلفة زمنيًا.',
  C7:'فقدان الحزم قد يزيد إعادة الإرسال ويبطّئ المصافحة.',
  C8:'عمليات PQ تضيف بعض الكلفة الحسابية.',
  C10:'تركيب الأمان الهجين يجب أن يستخدم combiner موثّق.',
  C11:'PQ-only يفقد التحوّط الكلاسيكي أثناء مرحلة الانتقال.',
  C12:'نضج المنظومة والتشغيل حول PQ ما زال يتطوّر.',
  C13:'قد توجد عتبة حجم داخل proxy أو خادم تمنع ClientHello الكبير.',
  C14:'حجم رسالة البداية قد يكون كبيرًا وقد يتشظّى على الشبكات المقيّدة.'};
const ACTION_AR = {
  'M-SINGLE-HYBRID-GROUP':'استخدم مجموعة هجينة موحّدة واحدة لتقليل حجم ClientHello.',
  'M-AVOID-MULTIPLE-KEYSHARES':'تجنّب إرسال عدة key-shares تخمينية في ClientHello.',
  'M-PMTUD-MSS':'اضبط MTU/MSS واختبر المسار الفعلي قبل الاعتماد.',
  'M-CERTIFICATE-COMPRESSION':'فعّل ضغط الشهادات لتقليل حجم رحلة المصادقة.',
  'M-CACHED-INFORMATION':'استخدم Cached Information للاتصالات المتكرّرة.',
  'M-CLIENTHELLO-PADDING':'استخدم ClientHello Padding بعيدًا عن الحدود السيّئة.',
  'M-SESSION-RESUMPTION':'فعّل Session Resumption لتقليل تكلفة المصافحات المتكرّرة.',
  'M-0RTT-EARLY-DATA':'استخدم 0-RTT لتسريع بدء البيانات (مع ضوابط إعادة التشغيل).',
  'M-EDGE-TERMINATION':'استخدم إنهاء عند الحافة (CDN/Edge) لتقصير زمن الرحلة.',
  'M-TCP-IW10':'اضبط نافذة TCP الابتدائية (IW10) لتقليل أثر الفقدان.',
  'M-STAGED-ROLLOUT':'انشر تدريجيًا مع مراقبة الفشل بدل نشر كامل دفعة واحدة.',
  'M-CLASSICAL-CERT-TRANSITION':'أبقِ شهادة كلاسيكية أثناء الانتقال لتفادي تضخّم المصادقة.',
  'M-CONTROLLED-FALLBACK':'طبّق سياسة fallback متحكّمة بدون downgrade صامت.',
  'M-HYBRID-FALLBACK-POLICY':'اعرض المجموعتين (كلاسيكية وPQ) لاسترداد التوافق.',
  'M-MIDDLEBOX-COMPAT-MODE':'فعّل وضع التوافق مع الأجهزة الوسيطة (CCS/session_id).',
  'M-RESTRICT-PQONLY-INTERNAL':'احصر PQ-only في بيئات داخلية متحكّمة.',
  'M-CERT-CHAIN-MINIMIZATION':'قلّل طول سلسلة الشهادات.',
  'M-OPTIMIZED-MLKEM-LIBS':'استخدم مكتبات ML-KEM محسّنة للأداء.',
  'M-OPENSSL35-BASELINE':'اعتمد OpenSSL 3.5 كأساس إنتاجي.'};

let LAST = null, PRIORITY = new Set(), techOpen = false;
const reduceMotion = () => window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const tierAr = (t) => TIER_AR[t] || t || 'غير متاح';
const statusText = (status) => STATUS_AR[status] || status || '';
function provBadge(kind){ return `<span class="badge b-${kind}" title="${PROV_LABEL[kind]||kind}">${PROV_ICON[kind]||'REF'}</span>`; }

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
  if(box.firstElementChild && presets[0]) {
    box.firstElementChild.classList.add('active');
    applyPreset(presets[0].context);
  }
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
  techOpen = false;
  const results = $('results');
  const shouldTransition = !reduceMotion() && !!LAST;
  if(shouldTransition) {
    results.classList.add('is-updating');
    await new Promise(resolve => setTimeout(resolve, 120));
  }
  const r = await (await fetch('/api/recommend', {method:'POST',
    headers:{'Content-Type':'application/json'}, body: JSON.stringify(gatherContext())})).json();
  LAST = r; render(r, r.recommended);
  results.classList.remove('is-updating');
  if(!reduceMotion()) {
    results.classList.add('has-updated');
    setTimeout(() => results.classList.remove('has-updated'), 620);
  }
}

function render(r, selectedId){
  const byId = id => r.configurations.find(a => a.config_id === id);
  const p = r.perspectives || {};
  PRIORITY = new Set((r.environment || {}).priority_mitigations || []);
  const rec = byId(p.recommended);

  let html = `<div class="results-block result-enter">`;
  html += `<section class="result-row recommendations-section">`;
  html += `<div class="result-section-title">أفضل توصيات النظام <span>Decision Advisor</span></div>`;
  html += `<div class="pcards">`;
  html += pcard('الأقوى أمنيًا', byId(p.most_secure), false);
  html += pcard('الأكثر توافقًا', byId(p.most_compatible), false);
  html += pcard('الموصى به لهذه البيئة', rec, true);
  html += `</div>`;
  html += `</section>`;

  html += `<section class="result-row decision-plan-section">`;
  html += `<div class="decision-stack">`;
  html += `<div class="result-section-title">ملخص القرار <span>Verdict</span></div>`;
  html += decisionSummary(r, rec);
  html += quickIndicators(r, rec);
  html += `</div>`;
  html += `<div class="plan-stack">`;
  html += `<div class="result-section-title">خطة التنفيذ المقترحة <span>Rollout Plan</span></div>`;
  html += renderPlan(r, rec);
  html += `</div>`;
  html += `</section>`;

  html += `<section class="result-row technical-section">`;
  html += `<details class="card technical-card" open><summary>عرض التفاصيل التقنية</summary>${renderTechnical(r, selectedId)}</details>`;
  html += `</section>`;
  html += `</div>`;
  $('results').innerHTML = html;
}

function pcard(label, a, isRec){
  if(!a) return `<div class="pcard"><div class="lbl">${label}</div><div class="sm">غير متاح</div></div>`;
  const d = CONFIG_DISPLAY[a.config_id] || {};
  return `<div class="pcard ${isRec ? 'rec' : ''}">
    <div class="lbl">${label}</div>
    <div class="cname">${a.config_id} — ${d.name || ''}</div>
    <div class="formula-ar">${d.far || ''}</div><div class="formula-en">${d.fen || ''}</div>
    <span class="st ${a.status}">${statusText(a.status)}</span>
    <div class="sm">${d.summary || ''}</div>
    <div class="rk"><span class="risk-label">RISK</span> ${d.risk || ''}</div></div>`;
}

function topRisk(rec){
  const order = {exclude:3, penalize:2, advise:1};
  const t = [...rec.problems.filter(p=>p.effect)].sort((a,b)=>(order[b.effect]||0)-(order[a.effect]||0))[0];
  return t ? (PROB_HUMAN[t.id] || t.title) : (CONFIG_DISPLAY[rec.config_id]||{}).risk || '—';
}

function decisionSummary(r, rec){
  if(!rec) return '';
  const d = CONFIG_DISPLAY[rec.config_id] || {};
  const op = r.verdict === 'operational_fallback';
  const decision = `استخدم ${rec.config_id} — ${d.ar}` + (op ? ' كبديل تشغيلي مؤقت.' : (rec.status==='conditional' ? ' بشروط لهذه البيئة.' : ' لهذه البيئة.'));
  const actions = requiredActions(r, rec);
  const before = actions.length ? actions.slice(0,2).join(' ') : 'البيئة مناسبة؛ اختبر المسار قبل النشر.';
  return `<div class="summary"><h2 style="margin-top:0">ملخّص القرار</h2>
    <div class="row"><span class="k">القرار:</span><span>${decision}</span></div>
    <div class="row"><span class="k">الحالة:</span><span>${statusText(rec.status)}</span></div>
    <div class="row"><span class="k">الخطر الأساسي:</span><span>${topRisk(rec)}</span></div>
    <div class="row"><span class="k">قبل الاعتماد:</span><span>${before}</span></div></div>`;
}

function quickIndicators(r, rec){
  if(!rec) return '';
  const ctx = r.context || {};
  const mtu = ctx.mtu ?? 1500, loss = ctx.loss_pct ?? 0, rtt = ctx.rtt_ms ?? 50;
  const mbBlock = (ctx.middlebox || {}).blocks_unknown_keyshare;
  let pq = rec.kex_class === 'classical' ? 'منخفض' : 'مرتفع';
  if(r.verdict === 'operational_fallback') pq = 'منخفض (خطة مؤقتة)';
  const dep = {deployable:'عالية', conditional:'مشروطة', not_suitable:'منخفضة', operational_fallback:'عالية (بلا PQ)'}[rec.status] || '—';
  let riskLabel = 'مخاطر الأداء', risk = 'منخفضة';
  if(mtu < 1400 || loss >= 3 || rtt >= 200) risk = 'عالية'; else if(mtu < 1500 || loss > 0 || rtt >= 100) risk = 'متوسطة';
  if(mbBlock){ riskLabel = 'مخاطر التوافق'; risk = 'عالية'; }
  const provs = new Set(rec.problems.filter(p=>p.effect).map(p=>p.provenance));
  const ev = provs.has('measured') ? 'مختبر + مراجع' : (provs.has('standard') ? 'معيار + مراجع' : 'تحليل هندسي');
  const inds = [['الأمان بعد الكم', pq], ['قابلية النشر', dep], [riskLabel, risk], ['ثقة الدليل', ev]];
  return `<div class="indicators">` + inds.map(([l,v]) => `<div class="ind"><div class="il">${l}</div><div class="iv">${v}</div></div>`).join('') + `</div>`;
}

function requiredActions(r, rec){
  const prio = new Set(r.environment.priority_mitigations || []);
  const items = [...(rec.mitigations['Active'] || []), ...(rec.mitigations['Conditional'] || [])];
  items.sort((a,b) => (prio.has(b.id)?1:0) - (prio.has(a.id)?1:0));
  const seen = new Set(), out = [];
  for(const it of items){ if(seen.has(it.id)) continue; seen.add(it.id);
    out.push(ACTION_AR[it.id] || it.name); if(out.length >= 5) break; }
  return out;
}

function renderPlan(r, rec){
  if(!rec) return `<div class="card"><b>لا يوجد تكوين صالح لهذه البيئة.</b></div>`;
  const d = CONFIG_DISPLAY[rec.config_id] || {};
  const op = r.verdict === 'operational_fallback';
  let h = `<div class="card plan"><h2>خطة النشر المقترحة</h2>`;
  h += `<h3>الخيار المقترح</h3><div><b>${rec.config_id} — ${d.ar}</b> <span class="st ${rec.status}">${statusText(rec.status)}</span>
    <div class="formula-ar">${d.far}</div><div class="formula-en">${d.fen}</div>
    <div class="muted">${d.summary}</div></div>`;
  (r.environment.banners || []).forEach(b => h += `<div class="banner"><span class="bi">NOTE</span><span>${b.text}</span></div>`);

  const probs = rec.problems.filter(p => p.effect).slice(0,5);
  h += `<h3>مخاطر النشر في هذه البيئة</h3><ul>`;
  if(!probs.length) h += `<li class="muted">لا مخاطر مانعة تُذكر في هذه البيئة.</li>`;
  probs.forEach(p => h += `<li>${PROB_HUMAN[p.id] || p.title} <span class="codetag">(${p.id})</span></li>`);
  h += `</ul>`;

  const actions = requiredActions(r, rec);
  h += `<h3>أهم الإجراءات قبل الاعتماد</h3><ol>`;
  if(!actions.length) h += `<li class="muted">لا إجراءات إلزامية؛ البيئة مناسبة.</li>`;
  actions.forEach(a => h += `<li>${a}</li>`);
  h += `</ol>`;

  h += `<h3>إذا لم تكن الحلول قابلة للتطبيق</h3>`;
  if(op)
    h += `<div class="planB">هذا بديل تشغيلي مؤقت وليس الهدف الأمني النهائي. الهدف التالي هو اختبار fallback أو تحديث المسار حتى يصبح النشر الهجين ممكنًا.</div>`;
  else
    h += `<div class="planB">إذا تعذّر تطبيق الحلول أو ظهرت مشاكل توافق مع middlebox، استخدم <b>CFG-A — TLS كلاسيكي</b> كبديل تشغيلي مؤقت، مع إبقاء PQ-TLS في testbed أو مسار داخلي إلى حين تحسين البيئة.</div>`;
  return h + `</div>`;
}

function renderTechnical(r, selectedId){
  const sel = r.configurations.find(a => a.config_id === selectedId) || r.configurations.find(a => a.config_id === r.recommended);
  let h = `<div class="technical-layout"><section class="technical-rankings"><h3>لماذا هذا — وليس الباقي</h3>`;
  r.configurations.forEach(a => {
    const cls = a.config_id===r.recommended ? 'win' : (a.excluded ? 'exc' : '');
    const tier = a.excluded ? 'excluded' : (a.tier||'none');
    const pens = a.penalties.length ? `<span class="pill">عقوبات: ${a.penalties.join(', ')}</span>`:'';
    const nm = (CONFIG_DISPLAY[a.config_id]||{}).name || a.role;
    h += `<div class="cfgrow ${cls}" onclick="select('${a.config_id}')"><div class="cid">${a.config_id}</div><div class="meta">${nm} · ${a.kex_class}${pens}</div><div><span class="tier ${tier}">${tierAr(tier)}</span></div></div>`;
  });
  h += `<div class="muted" style="margin:6px 0">اضغط أي تكوين لرؤية تفاصيله.</div></section><section class="technical-selected">`;
  h += renderDetail(sel);
  h += `</section></div>`;

  h += `<div class="expert-layout"><section><h3>مصدر الثقة في التوصيات</h3><div class="provguide">`;
  PROV_GUIDE.forEach(([ic,t,desc]) => h += `<div class="pg"><div class="pgh"><span class="inline-label">${ic}</span>${t}</div><div class="pgd">${desc}</div></div>`);
  h += `</div></section>`;

  h += `<section><h3>افتراضات وحدود</h3><div class="note"><ul>`;
  ASSUMPTIONS_AR.forEach(a => h += `<li>${a}</li>`); h += `</ul></div></section>`;
  h += `<section><h3>التطوير المستقبلي</h3><ul class="futurelist">`;
  FUTURE_DEV.forEach(f => h += `<li>${f}</li>`); h += `</ul></section></div>`;
  return h;
}

function renderDetail(a){
  if(!a) return '';
  let h = `<div class="bucket"><div class="head">تفاصيل ${a.config_id} ${a.excluded?'<span class="tier excluded">مستبعَد</span>':''}</div>`;
  h += `<div class="muted">ClientHello ≈ <b>${a.ch_bytes}B</b> ${a.ch_multisegment?'(يتجاوز segment واحد عند هذا الـMTU)':'(segment واحد)'}</div>`;
  h += `<h3>المشاكل المنطبقة</h3>`;
  if(!a.problems.length) h += `<div class="muted">لا مشاكل منطبقة.</div>`;
  a.problems.forEach(p => {
    const eff = p.effect ? `<span class="eff ${p.effect}">${EFF_AR[p.effect]||p.effect}</span>` : '';
    const infl = `<span class="infl ${p.influence}">${INFLUENCE_AR[p.influence]||p.influence}</span>`;
    h += `<div class="prob">${provBadge(p.provenance)} <b>${p.id}</b> <span>${PROB_AR[p.id]||p.title}</span> <span style="margin-inline-start:auto">${eff} ${infl}</span></div>`;
  });
  h += `<h3>الحلول</h3>`;
  ['Active','Conditional','Out-of-context','Future / research','Knowledge / assurance','Testbed-only'].forEach(bk => {
    let items = a.mitigations[bk]; if(!items || !items.length) return;
    items = [...items].sort((x,y) => (PRIORITY.has(y.id)?1:0) - (PRIORITY.has(x.id)?1:0));
    h += `<div class="bucket"><div class="head"><span class="dot ${BUCKET_CLASS[bk]}"></span> ${BUCKET_AR[bk]} <span class="muted">(${items.length})</span></div>`;
    items.forEach(it => {
      const star = PRIORITY.has(it.id) ? `<span class="star">أولوية لبيئتك</span> ` : '';
      h += `<div class="mit">${provBadge(it.provenance)} ${star}<span>${it.name}</span>${it.reason?`<span class="muted"> — ${it.reason}</span>`:''}</div>`;
    });
    h += `</div>`;
  });
  return h + `</div>`;
}

function select(cid){ techOpen = true; if(LAST) render(LAST, cid); }
window.select = select;

loadPresets().then(() => run()).catch(() => {});
$('run').onclick = run;
