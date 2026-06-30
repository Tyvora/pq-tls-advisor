"use client";

import { motion } from "framer-motion";
import { MicroCard, PanelHeader, SectionTitle, toneClass } from "./panel-ui";
import {
  CORE_TENSIONS,
  TLS_FLOW,
  PQC_INSERTION,
  CONFIGS,
  LAB_GROUPS,
  LAB_TOOLS,
  LAB_VARIABLES,
  RESULTS_CLIENTHELLO,
  RESULTS_CERTS,
  RESULTS_RTT,
  RESULTS_LOSS,
  KB_STATS,
  KB_PIPELINE,
  KB_LAYERS,
  ADVISOR_TIERS,
  ADVISOR_PROCESS,
  ADVISOR_BUCKETS,
} from "@/data/starshield";

// ============ 1. Core Problem ============
export function CoreProblemPanel() {
  return (
    <div>
      <PanelHeader
        index={1}
        titleAr="المشكلة الأساسية"
        titleEn="The Core Problem"
        subtitle="سؤال البحث المركزي للترحيل إلى PQC داخل TLS 1.3"
      />

      <MicroCard className="mb-6 border-accent/30 bg-accent/5">
        <div className="flex items-start gap-3">
          <div className="mt-1 text-2xl text-accent">«</div>
          <p className="text-lg leading-relaxed text-foreground md:text-xl">
            كيف نستخدم <span className="font-mono text-accent">PQC</span> داخل{" "}
            <span className="font-mono text-accent">TLS 1.3</span> بدون كسر
            التوافق أو زيادة الكلفة بشكل غير عملي؟
          </p>
        </div>
      </MicroCard>

      <SectionTitle ar="التوترات الجوهرية" en="Core tensions" />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {CORE_TENSIONS.map((t) => (
          <motion.div
            key={t.en}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            className="group rounded-lg border border-border/50 bg-card/30 p-3 transition-colors hover:border-accent/40 hover:bg-card/60"
          >
            <div className="text-sm font-semibold text-foreground">{t.ar}</div>
            <div className="mt-1 font-mono text-[10px] uppercase tracking-wide text-muted-foreground">
              {t.en}
            </div>
            <div className="mt-2 inline-block rounded bg-secondary/40 px-2 py-0.5 font-mono text-[11px] text-accent">
              {t.hint}
            </div>
          </motion.div>
        ))}
      </div>

      <div className="mt-6 rounded-lg border border-border/40 bg-muted/20 p-4 text-sm text-muted-foreground">
        <span className="text-foreground/90 font-semibold">ملاحظة: </span>
        هذه التوترات تظهر في كل قرار نشر — لا تُحل بإزاحة PQC، بل بإدارة دقيقة
        للمفاضلات عبر تكوينات هجينة.
      </div>
    </div>
  );
}

// ============ 2. TLS Background ============
export function TlsBackgroundPanel() {
  return (
    <div>
      <PanelHeader
        index={2}
        titleAr="TLS 1.3 + الخلفية العلمية"
        titleEn="Scientific Background"
        subtitle="تدفق المصافحة وأماكن دخول PQC"
      />

      <SectionTitle ar="تدفق TLS 1.3" en="TLS 1.3 flow" />
      <div className="mb-6 flex flex-wrap items-stretch gap-2">
        {TLS_FLOW.map((step, i) => (
          <div key={step.en} className="flex items-stretch gap-2">
            <motion.div
              initial={{ opacity: 0, x: 10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.08, duration: 0.4 }}
              className="min-w-[120px] rounded-lg border border-border/50 bg-card/40 p-3"
            >
              <div className="font-mono text-xs text-accent">{step.en}</div>
              <div className="mt-1 text-sm font-semibold text-foreground">
                {step.ar}
              </div>
              <div className="mt-1 text-[11px] text-muted-foreground">
                {step.note}
              </div>
            </motion.div>
            {i < TLS_FLOW.length - 1 && (
              <div className="flex items-center text-muted-foreground/60">←</div>
            )}
          </div>
        ))}
      </div>

      <SectionTitle ar="أين يدخل PQC؟" en="PQC insertion points" />
      <div className="mb-6 grid grid-cols-1 gap-3 md:grid-cols-2">
        {PQC_INSERTION.map((p) => (
          <MicroCard key={p.en}>
            <div className="text-xs uppercase tracking-wide text-muted-foreground">
              {p.en}
            </div>
            <div className="mt-1 text-base font-semibold text-foreground">
              {p.ar}
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {p.items.map((it) => (
                <span
                  key={it}
                  className="rounded bg-accent/15 px-2 py-1 font-mono text-[11px] text-accent"
                >
                  {it}
                </span>
              ))}
            </div>
          </MicroCard>
        ))}
      </div>

      <SectionTitle ar="التكوينات السببية الست" en="6 causal configurations" />
      <div className="grid grid-cols-2 gap-2 md:grid-cols-3">
        {CONFIGS.map((c) => (
          <div
            key={c.id}
            className={`rounded-lg border p-3 ${
              c.id === "CFG-C"
                ? "border-accent/60 bg-accent/10"
                : "border-border/50 bg-card/30"
            }`}
          >
            <div className="font-mono text-sm font-semibold text-foreground">
              {c.id}
            </div>
            <div className="mt-1.5 text-[11px] leading-snug text-muted-foreground">
              <div>
                <span className="text-foreground/70">KEX:</span>{" "}
                <span className="font-mono text-accent">{c.kex}</span>
              </div>
              <div>
                <span className="text-foreground/70">Auth:</span>{" "}
                <span className="font-mono text-accent">{c.auth}</span>
              </div>
            </div>
          </div>
        ))}
      </div>
      <div className="mt-3 text-[11px] text-muted-foreground">
        <span className="text-accent">●</span> CFG-C مميّز لأنه هجين KEX مع مصادقة
        كلاسيكية — أقل انتفاخاً للشهادة مع تأسيس مفتاح PQ.
      </div>
    </div>
  );
}

// ============ 3. Experimental Lab ============
export function LabPanel() {
  return (
    <div>
      <PanelHeader
        index={3}
        titleAr="المختبر والتجارب"
        titleEn="Experimental Lab"
        subtitle="بنية تجريبية قابلة للتكرار عبر Docker و OQS"
      />

      <SectionTitle ar="تدفّق المختبر" en="Lab pipeline" />
      <div className="mb-6 flex flex-wrap items-center gap-2">
        {["Docker / OQS", "TLS scenario", "netem / tcpdump", "JSON results", "Knowledge base"].map(
          (s, i, arr) => (
            <div key={s} className="flex items-center gap-2">
              <motion.div
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.08 }}
                className="rounded-md border border-border/50 bg-card/40 px-3 py-1.5 font-mono text-xs text-foreground"
              >
                {s}
              </motion.div>
              {i < arr.length - 1 && (
                <span className="text-muted-foreground/60">←</span>
              )}
            </div>
          )
        )}
      </div>

      <div className="mb-6 grid grid-cols-1 gap-3 md:grid-cols-2">
        <div>
          <SectionTitle ar="أدوات المختبر" en="Lab tools" />
          <div className="space-y-1.5">
            {LAB_TOOLS.map((t) => (
              <div
                key={t.name}
                className="flex items-center justify-between rounded border border-border/40 bg-card/30 px-3 py-1.5"
              >
                <span className="font-mono text-xs text-accent">{t.name}</span>
                <span className="text-[11px] text-muted-foreground">
                  {t.role}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div>
          <SectionTitle ar="مجموعات التجارب" en="Experiment groups" />
          <div className="space-y-1.5">
            {LAB_GROUPS.map((g) => (
              <div
                key={g.id}
                className="rounded border border-border/40 bg-card/30 px-3 py-1.5"
              >
                <div className="font-mono text-xs text-foreground">{g.id}</div>
                <div className="text-[11px] text-muted-foreground">
                  {g.ar} — {g.focus}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <SectionTitle ar="المتغيرات المقاسة" en="Measured variables" />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <MicroCard>
          <div className="text-[10px] uppercase tracking-wide text-muted-foreground">
            MTU
          </div>
          <div className="mt-1 font-mono text-sm text-foreground">
            {LAB_VARIABLES.mtu.join(" / ")}
          </div>
        </MicroCard>
        <MicroCard>
          <div className="text-[10px] uppercase tracking-wide text-muted-foreground">
            RTT (ms)
          </div>
          <div className="mt-1 font-mono text-sm text-foreground">
            {LAB_VARIABLES.rtt.join(" / ")}
          </div>
        </MicroCard>
        <MicroCard>
          <div className="text-[10px] uppercase tracking-wide text-muted-foreground">
            Packet loss
          </div>
          <div className="mt-1 font-mono text-sm text-foreground">
            {LAB_VARIABLES.loss.join(" / ")}
          </div>
        </MicroCard>
        <MicroCard>
          <div className="text-[10px] uppercase tracking-wide text-muted-foreground">
            Measured
          </div>
          <div className="mt-1 text-[11px] leading-tight text-foreground/90">
            handshake · cert · latency · segments
          </div>
        </MicroCard>
      </div>
    </div>
  );
}

// ============ 4. Results ============
export function ResultsPanel() {
  const maxCh = Math.max(...RESULTS_CLIENTHELLO.map((r) => r.value));
  const maxCert = Math.max(...RESULTS_CERTS.map((r) => r.value));
  const maxRttLat = Math.max(...RESULTS_RTT.map((r) => r.latency));

  return (
    <div>
      <PanelHeader
        index={4}
        titleAr="النتائج"
        titleEn="Results"
        subtitle="قياسات ميدانية من المختبر — أدلة، لا ادّعاءات"
      />

      <SectionTitle ar="حجم ClientHello" en="ClientHello size" />
      <div className="mb-6 grid grid-cols-3 gap-3">
        {RESULTS_CLIENTHELLO.map((r) => (
          <MicroCard key={r.label} className={`${toneClass[r.tone]}`}>
            <div className="text-[10px] uppercase tracking-wide text-muted-foreground">
              {r.label}
            </div>
            <div className="mt-1 font-mono text-2xl font-bold text-foreground">
              {r.value}
              <span className="ml-1 text-sm text-muted-foreground">
                {r.unit}
              </span>
            </div>
            {/* micro bar */}
            <div className="mt-2 h-1.5 overflow-hidden rounded bg-secondary/40">
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${(r.value / maxCh) * 100}%` }}
                transition={{ duration: 0.8, ease: "easeOut" }}
                className="h-full rounded bg-accent/70"
              />
            </div>
            <div className="mt-2 font-mono text-[11px] text-muted-foreground">
              {r.segs} TCP segment{r.segs > 1 ? "s" : ""}
            </div>
          </MicroCard>
        ))}
      </div>

      <SectionTitle ar="حجم الشهادات" en="Certificate size" />
      <div className="mb-6 space-y-2">
        {RESULTS_CERTS.map((c) => (
          <div
            key={c.label}
            className={`rounded border bg-card/30 p-2.5 ${toneClass[c.tone]}`}
          >
            <div className="flex items-center justify-between text-xs">
              <span className="font-mono text-foreground">{c.label}</span>
              <span className="font-mono text-foreground">
                {c.value} B{" "}
                <span className="text-muted-foreground">
                  (≈ {c.mult}× RSA)
                </span>
              </span>
            </div>
            <div className="mt-1.5 h-1.5 overflow-hidden rounded bg-secondary/40">
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${(c.value / maxCert) * 100}%` }}
                transition={{ duration: 0.8 }}
                className={`h-full rounded ${
                  c.tone === "ok" ? "bg-emerald-700/70" : "bg-amber-700/70"
                }`}
              />
            </div>
          </div>
        ))}
        <div className="text-[11px] text-muted-foreground">
          ضغط الشهادات ساعد RSA قليلاً، لكنه أعطى فائدة ضئيلة جداً لـ ML-DSA.
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <div>
          <SectionTitle ar="تأثير RTT" en="RTT → latency" />
          <MicroCard>
            <div className="space-y-1.5">
              {RESULTS_RTT.map((r) => (
                <div key={r.rtt} className="flex items-center gap-2 text-xs">
                  <span className="w-14 font-mono text-muted-foreground">
                    {r.rtt}
                  </span>
                  <div className="h-2 flex-1 overflow-hidden rounded bg-secondary/40">
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${(r.latency / maxRttLat) * 100}%` }}
                      transition={{ duration: 0.7 }}
                      className="h-full rounded bg-sky-800/70"
                    />
                  </div>
                  <span className="w-14 font-mono text-foreground">
                    {r.latency} ms
                  </span>
                </div>
              ))}
            </div>
            <div className="mt-2 text-[11px] text-muted-foreground">
              RTT يهيمن على زمن المصافحة: ~213 ms@100 و ~633 ms@300.
            </div>
          </MicroCard>
        </div>

        <div>
          <SectionTitle ar="تأثير فقدان الحزم" en="Loss → latency" />
          <MicroCard>
            <div className="space-y-1.5">
              {RESULTS_LOSS.map((l) => (
                <div key={l.loss} className="flex items-center gap-2 text-xs">
                  <span className="w-14 font-mono text-muted-foreground">
                    {l.loss}
                  </span>
                  <div className="h-2 flex-1 overflow-hidden rounded bg-secondary/40">
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${(l.latency / 116) * 100}%` }}
                      transition={{ duration: 0.7 }}
                      className="h-full rounded bg-amber-700/70"
                    />
                  </div>
                  <span className="w-14 font-mono text-foreground">
                    {l.latency} ms
                  </span>
                </div>
              ))}
            </div>
            <div className="mt-2 text-[11px] text-muted-foreground">
              الفقدان يرفع Latency من ~47 ms@0% إلى ~112–116 ms@5%.
            </div>
          </MicroCard>
        </div>
      </div>

      <div className="mt-6 rounded-lg border border-amber-700/25 bg-amber-700/5 p-4 text-sm text-amber-900">
        <span className="font-semibold">تجنّب المبالغة: </span>
        StarShield يفصل بين الأدلة المقاسة (ClientHello/cert/latency) وبين
        الادعاءات الاستنتاجية أو التوصوية — لا نقول إن PQ أبطأ دائماً، بل نُظهر
        متى ولماذا.
      </div>
    </div>
  );
}

// ============ 5. Knowledge Base ============
export function KnowledgeBasePanel() {
  return (
    <div>
      <PanelHeader
        index={5}
        titleAr="قاعدة المعرفة"
        titleEn="Knowledge Base"
        subtitle="نمذجة المعرفة في YAML و SQLite"
      />

      <SectionTitle ar="خط الأنابيب" en="Pipeline" />
      <div className="mb-6 flex flex-wrap items-center gap-1.5">
        <span className="font-mono text-[11px] text-muted-foreground">
          knowledge/*.yaml
        </span>
        <span className="text-muted-foreground/60">←</span>
        <span className="font-mono text-[11px] text-accent">
          build_kb.py
        </span>
        <span className="text-muted-foreground/60">←</span>
        <span className="font-mono text-[11px] text-muted-foreground">
          kb.sqlite (runtime)
        </span>
      </div>

      <div className="mb-6 flex flex-wrap items-stretch gap-1.5">
        {KB_PIPELINE.map((p, i) => (
          <div key={p.stage} className="flex items-stretch gap-1.5">
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.06 }}
              className="rounded-md border border-border/50 bg-card/40 px-2.5 py-1.5 text-center"
            >
              <div className="font-mono text-[11px] text-foreground">
                {p.stage}
              </div>
              <div className="text-[10px] text-muted-foreground">{p.ar}</div>
            </motion.div>
            {i < KB_PIPELINE.length - 1 && (
              <div className="flex items-center text-muted-foreground/50">←</div>
            )}
          </div>
        ))}
      </div>

      <SectionTitle ar="إحصاءات المعرفة" en="Knowledge stats" />
      <div className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        {KB_STATS.map((s) => (
          <MicroCard key={s.label} className="text-center">
            <div className="font-mono text-2xl font-bold text-accent">
              {s.value}
            </div>
            <div className="mt-1 text-[10px] uppercase tracking-wide text-muted-foreground">
              {s.label}
            </div>
            <div className="text-[11px] text-foreground/80">{s.ar}</div>
          </MicroCard>
        ))}
      </div>

      <SectionTitle ar="الطبقات المفاهيمية الأربع" en="Four conceptual layers" />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {KB_LAYERS.map((l, i) => (
          <motion.div
            key={l.name}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.08 }}
            className="relative rounded-lg border border-border/50 bg-card/30 p-3"
          >
            <div className="absolute -top-2 right-3 rounded bg-secondary/60 px-1.5 font-mono text-[10px] text-accent">
              L{i + 1}
            </div>
            <div className="font-mono text-sm text-foreground">{l.name}</div>
            <div className="text-[11px] text-muted-foreground">{l.ar}</div>
            <div className="mt-2 text-[11px] leading-snug text-foreground/80">
              {l.desc}
            </div>
          </motion.div>
        ))}
      </div>

      <div className="mt-6 rounded-lg border border-border/40 bg-muted/20 p-4 text-sm text-muted-foreground">
        <span className="text-foreground/90 font-semibold">قاعدة بيانات runtime: </span>
        SQLite يُحمَّل في الذاكرة أثناء التشغيل، ما يسمح بنظام القرار بالاستعلام
        الفوري عن المشكلات والإشارات والتخفيفات دون اتصال خارجي.
      </div>
    </div>
  );
}

// ============ 6. Decision Advisor ============
export function DecisionAdvisorPanel() {
  return (
    <div>
      <PanelHeader
        index={6}
        titleAr="كيف بُني نظام القرار"
        titleEn="How the Decision System Was Built"
        subtitle="قاعدة المعرفة، القواعد، القيود، ومنطق ربط المشكلات بالتخفيفات"
      />

      <SectionTitle ar="عملية القرار" en="Decision process" />
      <div className="mb-6 flex flex-wrap items-stretch gap-1.5">
        {ADVISOR_PROCESS.map((p, i) => (
          <div key={p.step} className="flex items-stretch gap-1.5">
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.07 }}
              className="min-w-[100px] rounded-md border border-border/50 bg-card/40 p-2"
            >
              <div className="font-mono text-[11px] text-accent">{p.step}</div>
              <div className="text-[11px] font-semibold text-foreground">
                {p.ar}
              </div>
              <div className="mt-0.5 text-[10px] text-muted-foreground">
                {p.detail}
              </div>
            </motion.div>
            {i < ADVISOR_PROCESS.length - 1 && (
              <div className="flex items-center text-muted-foreground/50">←</div>
            )}
          </div>
        ))}
      </div>

      <SectionTitle ar="طبقات التوصية" en="Output tiers" />
      <div className="mb-6 grid grid-cols-2 gap-2 md:grid-cols-4">
        {ADVISOR_TIERS.map((t) => (
          <div
            key={t.tier}
            className={`rounded-lg border bg-card/30 p-3 ${toneClass[t.color]}`}
          >
            <div className="font-mono text-xs font-semibold">{t.tier}</div>
            <div className="text-sm text-foreground">{t.ar}</div>
            <div className="mt-1 text-[11px] text-muted-foreground">
              {t.desc}
            </div>
          </div>
        ))}
      </div>

      <SectionTitle ar="المستشار التفاعلي" en="Interactive advisor" />
      <a
        href="/advisor"
        className="mb-6 flex items-center justify-between gap-3 rounded-xl border border-accent/40 bg-accent/5 p-4 transition hover:border-accent/70 hover:bg-accent/10"
      >
        <div>
          <div className="text-sm font-semibold text-foreground">
            افتح المستشار التفاعلي
          </div>
          <div className="mt-0.5 text-[12px] text-muted-foreground">
            أدخل بيئة النشر (MTU، RTT، فقدان، middlebox) واحصل على توصية حيّة من محرّك القرار.
          </div>
        </div>
        <span className="shrink-0 font-mono text-lg text-accent">←</span>
      </a>

      <SectionTitle ar="سلالات التخفيف" en="Mitigation buckets" />
      <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
        {ADVISOR_BUCKETS.map((b) => (
          <div
            key={b.name}
            className="rounded-lg border border-border/40 bg-card/30 p-2.5 text-center"
          >
            <div className="font-mono text-[11px] text-accent">{b.name}</div>
            <div className="text-[11px] text-foreground">{b.ar}</div>
            <div className="mt-1 text-[10px] text-muted-foreground">
              {b.desc}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export const PANELS = {
  core: CoreProblemPanel,
  tls: TlsBackgroundPanel,
  lab: LabPanel,
  results: ResultsPanel,
  kb: KnowledgeBasePanel,
  advisor: DecisionAdvisorPanel,
} as const;
