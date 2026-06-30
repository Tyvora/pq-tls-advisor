// StarShield constellation data: nodes, connections, and per-node panel content.

export type NodeId =
  | "core"
  | "tls"
  | "lab"
  | "results"
  | "kb"
  | "advisor";

export interface ConstellationNode {
  id: NodeId;
  index: number;
  titleAr: string;
  titleEn: string;
  subtitleAr: string;
  icon: string; // single glyph or short label
  // Position in viewport % (0-100). Asymmetric, organic.
  x: number;
  y: number;
  // Node radius in px (relative scale on desktop)
  r: number;
  // Float motion variant
  float: "a" | "b" | "none";
  // Accent color key
  accent: "primary" | "accent" | "neutral" | "warning";
  // Short tagline shown under the title in the constellation
  tagline: string;
}

export const NODES: ConstellationNode[] = [
  {
    id: "core",
    index: 1,
    titleAr: "المشكلة الأساسية",
    titleEn: "Core Problem",
    subtitleAr: "سؤال البحث المركزي",
    icon: "01",
    x: 50,
    y: 50,
    r: 82,
    float: "none",
    accent: "primary",
    tagline: "PQC داخل TLS 1.3 — توافق وكلفة",
  },
  {
    id: "tls",
    index: 2,
    titleAr: "TLS 1.3 والخلفية العلمية",
    titleEn: "Scientific Background",
    subtitleAr: "أين يدخل PQC؟",
    icon: "02",
    x: 75,
    y: 22,
    r: 56,
    float: "a",
    accent: "accent",
    tagline: "Key Exchange · Authentication",
  },
  {
    id: "lab",
    index: 3,
    titleAr: "المختبر والتجارب",
    titleEn: "Experimental Lab",
    subtitleAr: "بنية تجريبية قابلة للتكرار",
    icon: "03",
    x: 84,
    y: 50,
    r: 56,
    float: "b",
    accent: "neutral",
    tagline: "Docker · OQS · netem · tcpdump",
  },
  {
    id: "results",
    index: 4,
    titleAr: "النتائج",
    titleEn: "Results",
    subtitleAr: "قياسات ميدانية",
    icon: "04",
    x: 75,
    y: 78,
    r: 56,
    float: "a",
    accent: "accent",
    tagline: "ClientHello · Cert · Latency",
  },
  {
    id: "kb",
    index: 5,
    titleAr: "قاعدة المعرفة",
    titleEn: "Knowledge Base",
    subtitleAr: "نمذجة المعرفة",
    icon: "05",
    x: 25,
    y: 78,
    r: 56,
    float: "b",
    accent: "neutral",
    tagline: "YAML → SQLite runtime",
  },
  {
    id: "advisor",
    index: 6,
    titleAr: "كيف بُني نظام القرار",
    titleEn: "How the Decision System Was Built",
    subtitleAr: "قاعدة المعرفة والقواعد والقيود",
    icon: "06",
    x: 25,
    y: 22,
    r: 56,
    float: "a",
    accent: "primary",
    tagline: "CFG-A…F · Balanced Policy",
  },
];

export interface Connection {
  from: NodeId;
  to: NodeId;
  kind: "core" | "flow" | "feedback";
  label?: string;
}

// Layout concept:
//   - Core sits at the geometric center.
//   - The 5 perimeter nodes form a clockwise research journey:
//       Core → TLS (upper-right) → Lab (right) → Results (lower-right)
//         → KB (lower-left) → Advisor (upper-left) → back to TLS (feedback)
//   - The Core→TLS link is part of the journey (kind: "flow").
//   - The other Core→X links are subtle "spokes" showing the central hub
//     concept without competing with the perimeter journey.
export const CONNECTIONS: Connection[] = [
  // Subtle spokes (Core as central hub)
  { from: "core", to: "lab", kind: "core" },
  { from: "core", to: "results", kind: "core" },
  { from: "core", to: "kb", kind: "core" },
  { from: "core", to: "advisor", kind: "core" },
  // Journey flow (Core → TLS → Lab → Results → KB → Advisor)
  { from: "core", to: "tls", kind: "flow" },
  { from: "tls", to: "lab", kind: "flow" },
  { from: "lab", to: "results", kind: "flow" },
  { from: "results", to: "kb", kind: "flow" },
  { from: "kb", to: "advisor", kind: "flow" },
  // Feedback loop closes the perimeter
  { from: "advisor", to: "tls", kind: "feedback" },
];

// ============ Panel content data ============

export const CORE_TENSIONS = [
  { ar: "انتفاخ ClientHello", en: "ClientHello inflation", hint: "379 → 1557 B" },
  { ar: "ضغط الشهادات", en: "Certificate bloat", hint: "RSA 791 → ML-DSA-87 7478 B" },
  { ar: "ضغط MTU", en: "MTU pressure", hint: "1500 / 1280" },
  { ar: "فقدان الحزم", en: "Packet loss", hint: "0 / 1 / 5 %" },
  { ar: "مخاطر Middlebox", en: "Middlebox risk", hint: "TCP segmentation" },
  { ar: "زمن الوصول", en: "Latency", hint: "RTT 0 → 300 ms" },
  { ar: "التوافق", en: "Compatibility", hint: "Legacy stacks" },
  { ar: "مفاضلات الترحيل", en: "Migration tradeoffs", hint: "Hybrid vs PQ-only" },
];

export const TLS_FLOW = [
  { ar: "ClientHello", en: "ClientHello", note: "تبادل المفاتيح الأولي" },
  { ar: "Key Share", en: "Key Share", note: "X25519 / ML-KEM / Hybrid" },
  { ar: "Certificate", en: "Certificate", note: "RSA / ML-DSA" },
  { ar: "Secure Channel", en: "Secure Channel", note: "قناة مشفّرة" },
];

export const PQC_INSERTION = [
  {
    ar: "تبادل المفاتيح",
    en: "Key Exchange",
    items: ["ML-KEM", "Hybrid (X25519MLKEM768)"],
  },
  {
    ar: "المصادقة",
    en: "Authentication",
    items: ["ML-DSA-65 / 87", "RSA legacy"],
  },
];

export const CONFIGS = [
  { id: "CFG-A", kex: "X25519", auth: "RSA", kind: "classical" },
  { id: "CFG-B", kex: "X25519", auth: "ML-DSA", kind: "hybrid-auth" },
  { id: "CFG-C", kex: "X25519MLKEM768", auth: "RSA", kind: "hybrid-kex" },
  { id: "CFG-D", kex: "X25519MLKEM768", auth: "ML-DSA", kind: "full-hybrid" },
  { id: "CFG-E", kex: "MLKEM768", auth: "RSA", kind: "pq-kex" },
  { id: "CFG-F", kex: "MLKEM768", auth: "ML-DSA", kind: "full-pq" },
];

export const LAB_GROUPS = [
  { id: "clienthello_and_mtu", ar: "حجم ClientHello و MTU", focus: "حجم، تجزئة، حدود الشبكة" },
  { id: "packet_loss", ar: "فقدان الحزم", focus: "0% / 1% / 5%" },
  { id: "handshake_latency", ar: "زمن المصافحة", focus: "RTT 0/20/100/300 ms" },
  { id: "combined_worst_case", ar: "الحالة الأسوأ المركّبة", focus: "MTU 1280 + فقدان + RTT عالي" },
];

export const LAB_TOOLS = [
  { name: "Docker", role: "عزل بيئي متكرر" },
  { name: "OpenSSL / OQS", role: "مصافحة PQ-TLS" },
  { name: "Linux netem", role: "محاكاة الشبكة" },
  { name: "tcpdump", role: "التقاط الحزم" },
  { name: "Python helpers", role: "أتمتة وتحليل" },
];

export const LAB_VARIABLES = {
  mtu: ["1500", "1280"],
  rtt: ["0", "20", "100", "300"],
  loss: ["0%", "1%", "5%"],
  measured: ["Handshake size", "Certificate size", "Latency", "Segments"],
};

export const RESULTS_CLIENTHELLO = [
  { label: "Classical", value: 379, unit: "B", segs: 1, tone: "ok" },
  { label: "PQ-only", value: 1525, unit: "B", segs: 2, tone: "warn" },
  { label: "Hybrid", value: 1557, unit: "B", segs: 2, tone: "warn" },
];

export const RESULTS_CERTS = [
  { label: "RSA-2048", value: 791, mult: 1, tone: "ok" },
  { label: "ML-DSA-65", value: 5520, mult: 7, tone: "warn" },
  { label: "ML-DSA-87", value: 7478, mult: 9.5, tone: "warn" },
];

export const RESULTS_RTT = [
  { rtt: "0 ms", latency: 47 },
  { rtt: "20 ms", latency: 88 },
  { rtt: "100 ms", latency: 213 },
  { rtt: "300 ms", latency: 633 },
];

export const RESULTS_LOSS = [
  { loss: "0%", latency: 47 },
  { loss: "1%", latency: 78 },
  { loss: "5%", latency: 114 },
];

export const KB_STATS = [
  { label: "Core problems", value: 14, ar: "مشكلة أساسية" },
  { label: "Mitigations", value: 35, ar: "تخفيف" },
  { label: "Configurations", value: 6, ar: "تكوينات" },
  { label: "Policy", value: "Balanced", ar: "سياسة متوازنة" },
];

export const KB_PIPELINE = [
  { stage: "Problems", ar: "المشكلات" },
  { stage: "Claims", ar: "الادعاءات" },
  { stage: "Signals", ar: "الإشارات" },
  { stage: "Mitigations", ar: "التخفيفات" },
  { stage: "Rules", ar: "القواعد" },
  { stage: "Configurations", ar: "التكوينات" },
  { stage: "Decision reasons", ar: "أسباب القرار" },
];

export const KB_LAYERS = [
  {
    name: "Knowledge",
    ar: "المعرفة",
    desc: "YAML: مشكلات، ادعاءات، إشارات، تخفيفات",
    color: "primary",
  },
  {
    name: "Observation",
    ar: "الملاحظة",
    desc: "نتائج المختبر الميدانية كـ JSON",
    color: "accent",
  },
  {
    name: "Inference",
    ar: "الاستنتاج",
    desc: "قواعد تطابق الإشارات مع التخفيفات",
    color: "neutral",
  },
  {
    name: "Decision",
    ar: "القرار",
    desc: "ترتيب التكوينات + أسباب شفافة",
    color: "primary",
  },
];

export const ADVISOR_TIERS = [
  { tier: "Recommended", ar: "موصى به", color: "ok", desc: "يلائم السياق مباشرة" },
  { tier: "Conditional", ar: "مشروط", color: "warn", desc: "قابل للتطبيق بشروط" },
  { tier: "Baseline", ar: "خط أساس", color: "neutral", desc: "احتياطي كلاسيكي" },
  { tier: "Rejected", ar: "مرفوض", color: "bad", desc: "غير مناسب للسياق" },
];

export const ADVISOR_PROCESS = [
  { step: "Generate", ar: "توليد CFG-A…F", detail: "كل التكوينات الممكنة" },
  { step: "Gates", ar: "بوابات القبول", detail: "MTU / middlebox / التوافق" },
  { step: "Attach", ar: "إرفاق المشكلات", detail: "ربط المشكلات النشطة" },
  { step: "Rank", ar: "ترتيب متوازن", detail: "سياسة Balanced Migration" },
  { step: "Output", ar: "مخرجات شفافة", detail: "Tier + أسباب + دليل" },
];

export const ADVISOR_BUCKETS = [
  { name: "Active", ar: "نشطة", desc: "تخفيفات مطبّقة الآن" },
  { name: "Conditional", ar: "مشروطة", desc: "تعتمد على السياق" },
  { name: "Future", ar: "مستقبلية", desc: "عند نضج PQC" },
  { name: "Knowledge", ar: "معرفية", desc: "توثيق وإرشاد" },
  { name: "Testbed-only", ar: "مختبرية فقط", desc: "غير جاهزة للإنتاج" },
];

export const ADVISOR_EXAMPLE = {
  input: {
    mtu: 1280,
    rtt: "high",
    loss: "present",
    middlebox: "risk",
  },
  output: {
    config: "CFG-C",
    tier: "Recommended",
    kex: "X25519MLKEM768",
    auth: "RSA",
  },
  reason:
    "يوفّر تأسيس مفتاح PQ مع تحوّط كلاسيكي، ويتجنّب انتفاخ شهادات ML-DSA، ويُبقي RSA كخط أساس متوافق.",
  reasonPoints: [
    "PQ key establishment عبر ML-KEM",
    "تحوّط كلاسيكي عبر X25519",
    "تجنّب انتفاخ شهادات ML-DSA",
    "RSA كاحتياطي/خط أساس متوافق",
  ],
};
