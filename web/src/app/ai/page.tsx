"use client";

/* ============================================================================
   Experimental AI Decision Layer — native StarShield web route (/ai)
   Same paper/scientific identity as the roadmap: roadmap-background, IBM Plex
   Arabic + JetBrains Mono, bg-card/primary/accent tokens, 0.75rem radius,
   subtle framer-motion. Talks to FastAPI via the existing /api proxy (:8000).
   ============================================================================ */

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight,
  BrainCircuit,
  CirclePlay,
  Database,
  LoaderCircle,
  Send,
  Sparkles,
  TriangleAlert,
} from "lucide-react";

/* ── Sample Configuration Hello manifests (mirror ai_layer/sample_manifests) ── */
const SAMPLES: Record<string, { label: string; hint: string; manifest: unknown }> = {
  datacenter: {
    label: "Datacenter Clean",
    hint: "MTU 1500 · RTT 5ms · no middlebox",
    manifest: {
      manifest_version: "1.0", manifest_type: "configuration_hello",
      description: "Clean datacenter: full PQ support, low latency, no middlebox",
      client: { supports_tls13: true, supports_pq: true, supports_hybrid: true, supports_cert_compression: true, supports_session_resumption: true },
      path: { mtu: 1500, rtt_ms: 5, packet_loss_pct: 0.0, connection_state: "full" },
      deployment: { environment: "production", fallback_enabled: false },
      middleboxes: [],
    },
  },
  satellite: {
    label: "Satellite Constrained",
    hint: "MTU 1280 · RTT 600ms · 2% loss",
    manifest: {
      manifest_version: "1.0", manifest_type: "configuration_hello",
      description: "Satellite link: high RTT, low MTU, packet loss, size-limited middlebox",
      client: { supports_tls13: true, supports_pq: true, supports_hybrid: true, supports_cert_compression: true, supports_session_resumption: true },
      path: { mtu: 1280, rtt_ms: 600, packet_loss_pct: 2.0, connection_state: "full" },
      deployment: { environment: "production", fallback_enabled: true },
      middleboxes: [{ present: true, blocks_unknown_keyshare: false, clienthello_size_limit: true, legacy_tls12_behavior: false }],
    },
  },
  legacy_no_fb: {
    label: "Legacy Middlebox: No Fallback",
    hint: "blocks key-share · fallback off",
    manifest: {
      manifest_version: "1.0", manifest_type: "configuration_hello",
      description: "Legacy middlebox blocks unknown key shares, no classical fallback configured",
      client: { supports_tls13: true, supports_pq: true, supports_hybrid: true, supports_cert_compression: false, supports_session_resumption: true },
      path: { mtu: 1500, rtt_ms: 30, packet_loss_pct: 0.0, connection_state: "full" },
      deployment: { environment: "production", fallback_enabled: false },
      middleboxes: [{ present: true, blocks_unknown_keyshare: true, clienthello_size_limit: false, legacy_tls12_behavior: false }],
    },
  },
  legacy_fb: {
    label: "Legacy Middlebox: With Fallback",
    hint: "blocks key-share · fallback on",
    manifest: {
      manifest_version: "1.0", manifest_type: "configuration_hello",
      description: "Legacy middlebox blocks unknown key shares, classical fallback enabled",
      client: { supports_tls13: true, supports_pq: true, supports_hybrid: true, supports_cert_compression: false, supports_session_resumption: true },
      path: { mtu: 1500, rtt_ms: 30, packet_loss_pct: 0.0, connection_state: "full" },
      deployment: { environment: "production", fallback_enabled: true },
      middleboxes: [{ present: true, blocks_unknown_keyshare: true, clienthello_size_limit: false, legacy_tls12_behavior: false }],
    },
  },
};

const SUGGESTED = [
  { q: "ليش ما اختار CFG-D؟", rtl: true },
  { q: "What if fallback is disabled?", rtl: false },
  { q: "Why did the model choose CFG-A?", rtl: false },
  { q: "What are the deployment risks?", rtl: false },
  { q: "Is this production-ready?", rtl: false },
];

/* ============================================================================
   Arabic display dictionaries — PRESENTATION LAYER ONLY.
   These translate the raw API ids into judge-friendly Arabic. They do NOT touch
   the model, the API response, or any decision logic. Technical terms that must
   stay verbatim (CFG-A/CFG-C, TLS 1.3, ML-KEM, ML-DSA, X25519, PQC) are kept.
   ============================================================================ */

/* active_risks[].risk  →  Arabic title + explanation */
const RISK_AR: Record<string, { title: string; explanation: string }> = {
  risk_c13_clienthello_size_limit: {
    title: "حد أقصى لحجم رسالة بدء الاتصال",
    explanation:
      "يوجد جهاز وسيط في الشبكة قد يرفض رسالة بدء الاتصال إذا أصبحت كبيرة بسبب خوارزميات ما بعد الكم.",
  },
  risk_c14_clienthello_size: {
    title: "رسالة بدء الاتصال أصبحت أكبر",
    explanation:
      "خوارزميات ما بعد الكم تزيد حجم الرسالة الأولى في الاتصال، وهذا قد يسبب تجزئة أو مشاكل في الشبكات المحدودة.",
  },
  risk_c4_pq_auth_bloat: {
    title: "شهادات ما بعد الكم أكبر من المعتاد",
    explanation:
      "استخدام توقيعات ما بعد الكم في الشهادات يزيد حجم البيانات المرسلة، لذلك فضّل النظام إبقاء التوثيق الكلاسيكي في هذا السيناريو.",
  },
  risk_c7_loss_amplification: {
    title: "فقدان الشبكة يزيد أثر الرسائل الكبيرة",
    explanation:
      "عند وجود فقدان في الشبكة، الرسائل الكبيرة تصبح أكثر عرضة لإعادة الإرسال، مما قد يزيد زمن الاتصال.",
  },
  risk_c5_high_rtt: {
    title: "زمن استجابة الشبكة مرتفع",
    explanation:
      "المشكلة الأساسية هنا ليست الخوارزمية فقط، بل أن الشبكة نفسها بطيئة، لذلك يصبح تقليل عدد الاتصالات الكاملة مهمًا.",
  },
  risk_c2_unknown_keyshare_middlebox: {
    title: "جهاز وسيط قد يرفض مفاتيح غير معروفة",
    explanation:
      "بعض أجهزة الشبكة القديمة قد لا تتعامل جيدًا مع مفاتيح ما بعد الكم أو النمط الهجين.",
  },
  risk_c11_pq_only_no_hedge: {
    title: "الخيار الكمّي الخالص بلا حماية كلاسيكية احتياطية",
    explanation:
      "إذا استخدمنا خيار ما بعد الكم فقط، نفقد الطبقة الكلاسيكية الاحتياطية، وهذا غير مناسب في بيئات غير مستقرة.",
  },
  risk_c12_pq_maturity: {
    title: "تقنيات ما بعد الكم ما زالت حديثة",
    explanation:
      "خوارزميات ما بعد الكم معيارية وحديثة، لكن انتشارها وتشغيلها العملي ما زال في مرحلة انتقالية.",
  },
};

/* top_factors ids → Arabic short names. Covers the FULL feature namespace
   (kb_features.extract_features) so a raw id can never leak into the demo. */
const FACTOR_AR: Record<string, string> = {
  // ── the judge-facing core (as specified) ──
  hybrid_available: "النمط الهجين متاح",
  pq_only_available: "خيار ما بعد الكم ممكن",
  fallback_available: "يوجد خيار رجوع آمن",
  middlebox_present: "يوجد جهاز وسيط في الشبكة",
  middlebox_hard_block: "الجهاز الوسيط قد يمنع الاتصال",
  risk_c13_clienthello_size_limit: "حد حجم رسالة البدء",
  risk_c2_unknown_keyshare_middlebox: "رفض مفاتيح غير معروفة",
  risk_c11_pq_only_no_hedge: "غياب الحماية الكلاسيكية الاحتياطية",
  rtt_ms: "زمن استجابة الشبكة",
  mtu: "حد حجم الحزمة",
  risk_c12_pq_maturity: "حداثة تقنيات ما بعد الكم",
  // ── extended coverage (never shown raw) ──
  loss_pct: "نسبة فقدان الحزم",
  mtu_constrained: "حجم الحزمة محدود",
  mtu_very_constrained: "حجم الحزمة محدود جدًا",
  high_rtt: "زمن استجابة مرتفع",
  severe_rtt: "زمن استجابة مرتفع جدًا",
  packet_loss_present: "يوجد فقدان في الشبكة",
  severe_loss: "فقدان مرتفع في الشبكة",
  size_limit_present: "حد أقصى لحجم رسالة البدء",
  middlebox_legacy_tls12: "جهاز وسيط بسلوك TLS قديم",
  production_environment: "بيئة إنتاج",
  testbed_environment: "بيئة اختبار",
  internal_environment: "بيئة داخلية",
  session_resumed: "جلسة مُستأنَفة",
  pq_auth_available: "توثيق ما بعد الكم متاح",
  session_resumption_available: "استئناف الجلسة متاح",
  cert_compression_available: "ضغط الشهادات متاح",
  risk_c4_pq_auth_bloat: "حجم شهادات ما بعد الكم",
  risk_c14_clienthello_size: "حجم رسالة البدء",
  risk_c7_loss_amplification: "تضخيم أثر فقدان الشبكة",
  risk_c5_high_rtt: "زمن استجابة الشبكة مرتفع",
  measured_risk_count: "مخاطر مقيسة مخبريًا",
  standard_risk_count: "مخاطر من المعايير",
  literature_risk_count: "مخاطر من الأدبيات",
  inherent_risk_count: "مخاطر أصيلة",
};

/* prediction → Arabic recommendation title + simple explanation */
const CFG_AR: Record<string, { title: string; explanation: string }> = {
  "CFG-C": {
    title: "CFG-C — النمط الهجين المتوازن",
    explanation:
      "النظام اختار هذا الخيار لأنه يعطي حماية من هجمات ما بعد الكم مع الحفاظ على توافق عملي أفضل.",
  },
  "CFG-A": {
    title: "CFG-A — الرجوع إلى TLS الكلاسيكي",
    explanation:
      "النظام اختار هذا الخيار لأن البيئة قد تمنع النمط الهجين، فالأولوية هنا هي ضمان عمل الاتصال.",
  },
};

const MODEL_SCOPE_AR =
  "نطاق النموذج: نموذج تجريبي لسياسة Balanced. يتنبأ حاليًا بين CFG-A و CFG-C.";

/* Display helpers — Arabic if known, safe fallback otherwise. */
function factorLabel(id: string): string {
  return FACTOR_AR[id] ?? id.replace(/_/g, " ");
}
function riskLabel(id: string): { title: string; explanation: string } {
  return RISK_AR[id] ?? { title: id.replace(/_/g, " "), explanation: "" };
}
/* Limitations are matched on a stable substring (robust to punctuation/encoding). */
function limitationLabel(en: string): string {
  const s = en.toLowerCase();
  if (s.includes("proof of concept"))
    return "طبقة ذكاء اصطناعي تجريبية وليست نظام إنتاج نهائي.";
  if (s.includes("production traces"))
    return "تدرّب النموذج على سيناريوهات مولّدة من StarShield، وليس على حركة إنترنت حقيقية.";
  if (s.includes("agreement"))
    return "نسبة الاتفاق تقيس توافق النموذج مع محرك StarShield، وليست دقة حقيقية في العالم الواقعي.";
  return en;
}

/* ── Types ──────────────────────────────────────────────────────────────── */
interface AiStatus {
  model_ready?: boolean;
  training_report?: { n_scenarios?: number; agreement_pct?: number; classes?: string[]; label_scope_note?: string } | null;
}
interface Risk { risk: string; explanation: string }
interface AiResult {
  prediction: string;
  confidence: number;
  config_info: { name?: string; kex?: string; auth?: string; summary?: string; use_when?: string };
  top_factors: string[];
  active_risks: Risk[];
  limitations: string[];
  model_scope: string;
}
interface ChatMsg { role: "user" | "ai" | "error"; text: string }

/* ── Page ───────────────────────────────────────────────────────────────── */
export default function AiDecisionLayerPage() {
  const router = useRouter();

  const [status, setStatus] = useState<AiStatus | null>(null);
  const [statusErr, setStatusErr] = useState<string | null>(null);

  const [editor, setEditor] = useState<string>(() => JSON.stringify(SAMPLES.satellite.manifest, null, 2));
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<AiResult | null>(null);
  const [resultErr, setResultErr] = useState<string | null>(null);
  const [lastManifest, setLastManifest] = useState<unknown>(null);

  const [chat, setChat] = useState<ChatMsg[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  /* JSON validity (derived) */
  const jsonError = useMemo(() => {
    if (!editor.trim()) return "Empty manifest.";
    try { JSON.parse(editor); return null; } catch (e) { return (e as Error).message; }
  }, [editor]);

  /* Status on mount */
  useEffect(() => {
    let alive = true;
    fetch("/api/ai/status")
      .then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then((d) => { if (alive) setStatus(d); })
      .catch((e) => { if (alive) setStatusErr(e.message); });
    return () => { alive = false; };
  }, []);

  useEffect(() => { chatEndRef.current?.scrollIntoView({ behavior: "smooth" }); }, [chat, chatBusy]);

  function loadSample(key: string) {
    setEditor(JSON.stringify(SAMPLES[key].manifest, null, 2));
  }

  async function runRecommend() {
    if (jsonError) { setResultErr("صحّح صيغة JSON قبل التشغيل: " + jsonError); return; }
    setRunning(true); setResultErr(null);
    try {
      const manifest = JSON.parse(editor);
      const r = await fetch("/api/ai/recommend", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ manifest }),
      });
      if (!r.ok) { const t = await r.text(); throw new Error("HTTP " + r.status + " — " + t.slice(0, 180)); }
      const data: AiResult = await r.json();
      setResult(data); setLastManifest(manifest); setChat([]);
    } catch (e) {
      setResult(null); setResultErr((e as Error).message);
    } finally { setRunning(false); }
  }

  async function sendChat(question: string) {
    const q = question.trim();
    if (!q || chatBusy) return;
    if (!result) { setChat((c) => [...c, { role: "error", text: "شغّل توصية الذكاء الاصطناعي أولًا." }]); return; }
    setChat((c) => [...c, { role: "user", text: q }]);
    setChatInput(""); setChatBusy(true);
    try {
      const r = await fetch("/api/ai/chat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ manifest: lastManifest, prediction_context: result, question: q }),
      });
      if (!r.ok) { const t = await r.text(); throw new Error("HTTP " + r.status + " — " + t.slice(0, 160)); }
      const data = await r.json();
      setChat((c) => [...c, { role: "ai", text: data.answer || "(no answer)" }]);
    } catch (e) {
      setChat((c) => [...c, { role: "error", text: "تعذّر الشات — " + (e as Error).message }]);
    } finally { setChatBusy(false); }
  }

  const rep = status?.training_report;
  const isClassical = result?.prediction === "CFG-A";

  return (
    <div className="roadmap-background relative min-h-screen w-full bg-background text-foreground" dir="rtl">
      {/* Top bar */}
      <div className="sticky top-0 z-30 flex items-center justify-between border-b border-primary/15 bg-background/85 px-4 py-3 backdrop-blur-md md:px-8">
        <button
          type="button"
          onClick={() => router.push("/")}
          className="group flex items-center gap-2 rounded-full border border-primary/20 bg-card px-4 py-2 text-xs font-semibold text-primary shadow-sm transition-all hover:border-primary/45 hover:bg-background md:text-sm"
        >
          <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
          <span>العودة إلى خريطة المشروع</span>
        </button>
        <div className="flex items-center gap-2">
          <span className="inline-block h-2 w-2 rounded-full bg-primary" />
          <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
            StarShield | Experimental AI Layer
          </span>
        </div>
      </div>

      <div className="relative z-10 mx-auto max-w-6xl px-4 py-8 md:px-8 md:py-12">

        {/* Hero */}
        <motion.header
          initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
          className="mb-8 border-b border-border/60 pb-6"
        >
          <div className="flex items-center gap-3 text-xs uppercase tracking-[0.2em] text-muted-foreground/80">
            <span className="font-mono text-accent">07</span>
            <span className="h-px w-8 bg-accent/40" />
            <span>Experimental AI Layer</span>
          </div>
          <div className="mt-3 flex items-center gap-4">
            <span className="flex h-14 w-14 flex-none items-center justify-center rounded-full border border-accent/70 bg-card shadow-[0_10px_24px_rgba(33,37,47,0.16)] md:h-16 md:w-16">
              <BrainCircuit strokeWidth={1.7} className="h-7 w-7 text-primary md:h-8 md:w-8" />
            </span>
            <div>
              <h1 className="text-3xl font-bold text-foreground md:text-5xl">طبقة الذكاء الاصطناعي</h1>
              <p className="mt-1 font-mono text-xs text-muted-foreground md:text-sm">
                Configuration Hello → AI recommendation → explainable PQ-TLS decision
              </p>
            </div>
          </div>
          <p className="mt-4 max-w-2xl text-sm text-muted-foreground" dir="ltr">
            AI-assisted decision support for StarShield Balanced-policy PQ-TLS deployment.
          </p>

          {/* Status pills */}
          <div className="mt-6 flex flex-wrap items-center gap-2.5" dir="ltr">
            <StatPill state={status?.model_ready ? "ok" : "warn"} k="Model" v={status?.model_ready ? "Ready" : statusErr ? "Unavailable" : "Loading…"} />
            <StatPill k="Agreement" v={rep?.agreement_pct != null ? rep.agreement_pct + "%" : "—"} />
            <StatPill k="Label space" v={rep?.classes ? rep.classes.join(" / ") : "CFG-A / CFG-C"} />
            <StatPill k="Scenarios" v={rep?.n_scenarios != null ? rep.n_scenarios.toLocaleString() : "—"} />
          </div>
          <div className="mt-3 flex flex-wrap gap-2" dir="ltr">
            <Tag accent>Proof-of-concept</Tag>
            <Tag accent>Balanced-policy AI prototype</Tag>
            <Tag>Current trained label space: CFG-A / CFG-C</Tag>
            <Tag>Agreement with StarShield decision engine</Tag>
            <Tag warn>Not trained on real production traces</Tag>
          </div>
          {statusErr && <ErrBox className="mt-3">Could not reach /api/ai/status — {statusErr}</ErrBox>}
        </motion.header>

        {/* Cockpit: input | result */}
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {/* Input */}
          <Card index="01" title="ملف إعدادات البيئة" hint="عدّل أو حمّل عينة" delay={0.05}>
            <div className="grid grid-cols-2 gap-2.5">
              {Object.entries(SAMPLES).map(([key, s]) => (
                <button
                  key={key} type="button" onClick={() => loadSample(key)}
                  className="rounded-lg border border-border/60 bg-card/50 p-2.5 text-left transition-all hover:-translate-y-0.5 hover:border-primary/50 hover:bg-background"
                  dir="ltr"
                >
                  <span className="block text-xs font-semibold text-primary">{s.label}</span>
                  <span className="block font-mono text-[10px] text-muted-foreground">{s.hint}</span>
                </button>
              ))}
            </div>

            <div className={`relative mt-4 overflow-hidden rounded-lg border bg-[#fbfaf6] transition-colors ${jsonError ? "border-rose-500/50" : "border-emerald-700/35"}`}>
              <span className="pointer-events-none absolute right-2 top-1.5 font-mono text-[10px] text-muted-foreground/70">manifest.json</span>
              <textarea
                value={editor} onChange={(e) => setEditor(e.target.value)} spellCheck={false} dir="ltr"
                className="h-72 w-full resize-y bg-transparent px-3.5 py-3.5 font-mono text-[12.5px] leading-relaxed text-foreground outline-none"
              />
            </div>
            <div className="mt-2 min-h-[18px] font-mono text-[11px]" dir="ltr">
              {jsonError
                ? <span className="text-rose-700">Invalid JSON: {jsonError}</span>
                : <span className="text-emerald-700">Valid JSON ✓</span>}
            </div>

            <button
              type="button" onClick={runRecommend} disabled={running || !!jsonError}
              className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground shadow-[0_10px_24px_-10px_rgba(65,83,101,0.7)] transition-all hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {running ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <CirclePlay className="h-4 w-4" />}
              {running ? "جارٍ التشغيل…" : "تشغيل توصية الذكاء الاصطناعي"}
            </button>
          </Card>

          {/* Result */}
          <Card index="02" title="نتيجة توصية الذكاء الاصطناعي" delay={0.1}>
            {resultErr ? (
              <ErrBox>فشل توليد التوصية — {resultErr}</ErrBox>
            ) : running ? (
              <div className="space-y-3">
                <div className="h-36 animate-pulse rounded-xl bg-secondary/60" />
                <div className="h-3 w-4/5 animate-pulse rounded bg-secondary/60" />
                <div className="h-3 w-3/5 animate-pulse rounded bg-secondary/60" />
              </div>
            ) : result ? (
              <ResultView result={result} isClassical={isClassical} />
            ) : (
              <div className="flex min-h-[300px] flex-col items-center justify-center gap-3 text-center text-muted-foreground">
                <span className="flex h-16 w-16 items-center justify-center rounded-full border border-dashed border-primary/30">
                  <Sparkles className="h-6 w-6 text-primary/40" />
                </span>
                <p className="text-sm text-foreground/80">لا توجد توصية بعد</p>
                <p className="max-w-xs text-xs">حمّل عينة أو عدّل الملف ثم شغّل توصية الذكاء الاصطناعي.</p>
              </div>
            )}
          </Card>
        </div>

        {/* Factors | Risks */}
        <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2">
          <Card index="03" title="أهم عوامل القرار" delay={0.05}>
            {result?.top_factors?.length ? (
              <div className="flex flex-wrap gap-2" dir="rtl">
                {result.top_factors.map((f, i) => (
                  <motion.span
                    key={f} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
                    title={f}
                    className="inline-flex items-center gap-2 rounded-full border border-border/70 bg-card/60 px-3 py-1.5 text-xs text-foreground/85"
                  >
                    <span className="flex h-5 w-5 items-center justify-center rounded-full bg-primary text-[10px] font-bold text-primary-foreground">{i + 1}</span>
                    {factorLabel(f)}
                  </motion.span>
                ))}
              </div>
            ) : <Muted>شغّل توصية لعرض أهم عوامل القرار.</Muted>}
          </Card>

          <Card index="04" title="مخاطر المسار النشطة" delay={0.1}>
            {result ? (
              result.active_risks.length ? (
                <div className="space-y-2.5">
                  {result.active_risks.map((r, i) => {
                    const rd = riskLabel(r.risk);
                    return (
                      <motion.div
                        key={r.risk} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
                        className="rounded-lg border border-amber-700/25 border-s-2 border-s-amber-600 bg-amber-50/50 p-3"
                      >
                        <div className="mb-1 flex items-center gap-2">
                          <span className="flex-none rounded border border-amber-700/40 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">خطر في المسار</span>
                          <span className="text-[13px] font-semibold text-foreground/90">{rd.title}</span>
                        </div>
                        <p className="text-[13px] leading-relaxed text-foreground/85">{rd.explanation || r.explanation}</p>
                        <div className="mt-1.5 text-[10px] text-muted-foreground/70">المعرّف التقني: <span className="font-mono" dir="ltr">{r.risk}</span></div>
                      </motion.div>
                    );
                  })}
                </div>
              ) : (
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <span className="rounded border border-emerald-700/40 px-1.5 py-0.5 text-[10px] font-bold text-emerald-700">سليم</span>
                  لا توجد مخاطر مسار نشطة لهذا الملف.
                </div>
              )
            ) : <Muted>تظهر مخاطر المسار هنا بعد تشغيل التوصية.</Muted>}
          </Card>
        </div>

        {/* Chat */}
        <div className="mt-5">
          <Card index="05" title="اسأل الذكاء الاصطناعي عن القرار" delay={0.05}>
            <p className="-mt-2 mb-4 text-[13px] text-muted-foreground">
              الشات يشرح القرار فقط ولا يغيّر التوصية.
            </p>

            <div className="mb-4 flex flex-wrap gap-2">
              {SUGGESTED.map((s) => (
                <button
                  key={s.q} type="button" onClick={() => sendChat(s.q)}
                  dir={s.rtl ? "rtl" : "ltr"}
                  className="rounded-full border border-border/70 bg-card/60 px-3 py-1.5 text-xs text-foreground/80 transition-all hover:border-primary/50 hover:bg-background"
                >
                  {s.q}
                </button>
              ))}
            </div>

            <div className="mb-3 flex max-h-[420px] min-h-[120px] flex-col gap-3 overflow-y-auto rounded-lg border border-border/50 bg-card/30 p-4" dir="ltr">
              {chat.length === 0 ? (
                <p className="m-auto text-center text-sm italic text-muted-foreground/70" dir="rtl">
                  {result ? <>التوصية جاهزة — اسأل عن <b dir="ltr">{result.prediction}</b>.</> : "شغّل توصية الذكاء الاصطناعي أولًا، ثم اسأل عنها."}
                </p>
              ) : (
                <AnimatePresence initial={false}>
                  {chat.map((m, i) => (
                    <motion.div
                      key={i} initial={{ opacity: 0, y: 8, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }}
                      transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
                      className={
                        m.role === "user" ? "max-w-[82%] self-end rounded-2xl rounded-br-md bg-primary px-4 py-2.5 text-[13.5px] leading-relaxed text-primary-foreground"
                        : m.role === "ai" ? "max-w-[82%] self-start rounded-2xl rounded-bl-md border border-border/60 bg-background/70 px-4 py-2.5 text-[13.5px] leading-relaxed text-foreground/90"
                        : "max-w-[82%] self-start rounded-lg border border-rose-500/40 bg-rose-50/60 px-4 py-2.5 text-[13px] text-rose-700"
                      }
                      dir="auto"
                    >
                      {m.role === "ai" && (
                        <span className="mb-1.5 block font-mono text-[10px] font-bold uppercase tracking-wide text-accent" dir="ltr">StarShield AI</span>
                      )}
                      <span className="whitespace-pre-wrap">{m.text}</span>
                    </motion.div>
                  ))}
                </AnimatePresence>
              )}
              {chatBusy && (
                <div className="flex items-center gap-1.5 self-start rounded-2xl rounded-bl-md border border-border/60 bg-background/70 px-4 py-3">
                  <Dot /> <Dot d={0.15} /> <Dot d={0.3} />
                </div>
              )}
              <div ref={chatEndRef} />
            </div>

            <div className="flex gap-2">
              <input
                value={chatInput} onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter") sendChat(chatInput); }}
                placeholder="اسأل عن القرار أو المخاطر أو سيناريو افتراضي…"
                className="flex-1 rounded-lg border border-border/60 bg-[#fbfaf6] px-4 py-3 text-sm text-foreground outline-none transition-colors focus:border-primary/60"
                dir="auto"
              />
              <button
                type="button" onClick={() => sendChat(chatInput)} disabled={chatBusy || !chatInput.trim()}
                className="flex items-center gap-2 rounded-lg bg-primary px-5 text-sm font-semibold text-primary-foreground transition-all hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Send className="h-4 w-4" /> <span className="hidden sm:inline">إرسال</span>
              </button>
            </div>
            <p className="mt-2.5 flex items-center gap-2 text-[11px] text-muted-foreground" dir="rtl">
              <span className="flex-none rounded border border-border/70 px-1.5 py-0.5 text-[9px] font-bold">النزاهة</span>
              الشات لا يغيّر تنبؤ النموذج أبدًا؛ الإعدادات الأخرى تُشرح كسيناريوهات افتراضية.
            </p>
          </Card>
        </div>

        <footer className="mt-10 flex items-center justify-between border-t border-border/50 pt-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground" dir="ltr">
          <span>StarShield | Experimental AI Decision Layer</span>
          <span className="flex items-center gap-1.5"><Database className="h-3 w-3" /> Knowledge distillation · Balanced policy</span>
        </footer>
      </div>
    </div>
  );
}

/* ── Result view (prediction + confidence ring) ─────────────────────────── */
function ResultView({ result, isClassical }: { result: AiResult; isClassical: boolean }) {
  const info = result.config_info || {};
  const cfg = CFG_AR[result.prediction];
  return (
    <div>
      <div className={`flex items-center gap-5 rounded-xl border p-5 ${isClassical ? "border-primary/25 bg-secondary/30" : "border-accent/45 bg-accent/[0.06]"}`}>
        <ConfidenceRing pct={Number(result.confidence) || 0} />
        <div className="min-w-0">
          <div className="text-4xl font-bold leading-none text-primary" dir="ltr">{result.prediction}</div>
          <div className="mt-1.5 text-sm font-semibold text-foreground/90">{cfg ? cfg.title : info.name}</div>
          {cfg && <p className="mt-1.5 text-[13px] leading-relaxed text-foreground/75">{cfg.explanation}</p>}
          <div className="mt-3 flex flex-wrap gap-5" dir="ltr">
            <div>
              <div className="font-mono text-[10px] uppercase tracking-wide text-muted-foreground/70">KEX</div>
              <div className="font-mono text-[13px] text-foreground">{info.kex || "—"}</div>
            </div>
            <div>
              <div className="font-mono text-[10px] uppercase tracking-wide text-muted-foreground/70">Auth</div>
              <div className="font-mono text-[13px] text-foreground">{info.auth || "—"}</div>
            </div>
          </div>
        </div>
      </div>

      <div className="mt-4 flex items-start gap-2 rounded-lg border border-border/60 bg-card/50 p-3" dir="rtl">
        <span className="mt-0.5 flex-none rounded border border-accent/50 px-1.5 py-0.5 text-[9px] font-bold text-accent">النطاق</span>
        <span className="text-[12.5px] text-foreground/80">{MODEL_SCOPE_AR}</span>
      </div>

      <ul className="mt-3 space-y-1.5" dir="rtl">
        {result.limitations.map((l) => (
          <li key={l} className="relative ps-4 text-xs text-muted-foreground before:absolute before:start-0 before:top-2 before:h-1 before:w-1 before:rounded-full before:bg-muted-foreground/50">{limitationLabel(l)}</li>
        ))}
      </ul>
    </div>
  );
}

function ConfidenceRing({ pct }: { pct: number }) {
  const R = 34, C = 2 * Math.PI * R;
  return (
    <div className="relative flex-none" style={{ width: 92, height: 92 }}>
      <svg width="92" height="92" viewBox="0 0 92 92" className="-rotate-90">
        <circle cx="46" cy="46" r={R} fill="none" stroke="rgb(65 83 101 / 0.14)" strokeWidth="7" />
        <motion.circle
          cx="46" cy="46" r={R} fill="none" stroke="#415365" strokeWidth="7" strokeLinecap="round"
          strokeDasharray={C}
          initial={{ strokeDashoffset: C }}
          animate={{ strokeDashoffset: C * (1 - pct / 100) }}
          transition={{ duration: 1.1, ease: [0.3, 0.9, 0.3, 1] }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-xl font-bold text-primary tabular-nums" dir="ltr">{pct}%</span>
        <span className="px-1 text-center text-[7px] leading-none text-muted-foreground">ثقة النموذج</span>
      </div>
    </div>
  );
}

/* ── Small building blocks (match roadmap vocabulary) ───────────────────── */
function Card({ index, title, hint, delay = 0, children }: { index: string; title: string; hint?: string; delay?: number; children: React.ReactNode }) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay, ease: [0.22, 1, 0.36, 1] }}
      className="rounded-2xl border border-primary/12 bg-card/80 p-5 shadow-[0_18px_46px_-30px_rgba(33,37,47,0.5)] backdrop-blur-sm"
    >
      <div className="mb-4 flex items-center gap-3">
        <span className="rounded-md border border-accent/40 bg-accent/5 px-2 py-0.5 font-mono text-xs text-accent">{index}</span>
        <h2 className="text-[13px] font-semibold uppercase tracking-wide text-foreground">{title}</h2>
        {hint && <span className="ms-auto font-mono text-[11px] text-muted-foreground/70" dir="ltr">{hint}</span>}
      </div>
      {children}
    </motion.section>
  );
}

function StatPill({ state, k, v }: { state?: "ok" | "warn"; k: string; v: string }) {
  const dot = state === "ok" ? "bg-emerald-600" : state === "warn" ? "bg-amber-500" : "bg-muted-foreground/50";
  return (
    <div className="flex items-center gap-2.5 rounded-lg border border-border/60 bg-card/70 px-3.5 py-2 backdrop-blur-sm">
      <span className={`h-2 w-2 flex-none rounded-full ${dot}`} />
      <div>
        <div className="font-mono text-[9.5px] uppercase tracking-wide text-muted-foreground">{k}</div>
        <div className="text-sm font-bold tabular-nums text-foreground">{v}</div>
      </div>
    </div>
  );
}

function Tag({ children, accent, warn }: { children: React.ReactNode; accent?: boolean; warn?: boolean }) {
  const cls = accent
    ? "border-accent/45 bg-accent/10 text-primary"
    : warn
    ? "border-amber-600/40 bg-amber-50/60 text-amber-800"
    : "border-border/70 bg-card/50 text-muted-foreground";
  return <span className={`rounded-full border px-2.5 py-1 text-[11.5px] font-medium ${cls}`}>{children}</span>;
}

function Muted({ children }: { children: React.ReactNode }) {
  return <p className="text-[13px] text-muted-foreground">{children}</p>;
}

function ErrBox({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-50/60 p-3 text-[13px] text-rose-700 ${className}`} dir="ltr">
      <TriangleAlert className="mt-0.5 h-4 w-4 flex-none" />
      <span>{children}</span>
    </div>
  );
}

function Dot({ d = 0 }: { d?: number }) {
  return <motion.span className="h-1.5 w-1.5 rounded-full bg-primary" animate={{ opacity: [0.25, 1, 0.25], y: [0, -3, 0] }} transition={{ duration: 1.1, repeat: Infinity, delay: d }} />;
}
