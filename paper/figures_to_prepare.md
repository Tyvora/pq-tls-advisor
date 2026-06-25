# قائمة الرسوم البيانية المطلوب إعدادها — StarShield

جميع الأرقام مأخوذة مباشرة من ملفات النتائج النهائية. لا تُنشأ بيانات جديدة لأي رسم.

---

## Figure 1 — مقارنة حجم رسالة ClientHello بين أوضاع التشغيل الثلاثة

**النوع**: Bar Chart (أعمدة عمودية)

**مصدر البيانات**: `lab/results/summary/clienthello_and_mtu/single_hybrid_group.json`

| الحقل في JSON | القيمة |
|---|---|
| `summary.classical.clienthello_bytes` | 379 |
| `summary.pq_only.clienthello_bytes` | 1525 |
| `summary.hybrid_single.clienthello_bytes` | 1557 |

**التسميات على المحاور**:
- المحور السيني: وضع التشغيل (Classical / PQ-Only / Hybrid)
- المحور الصادي: حجم ClientHello (بايت)

**ملاحظات التصميم**:
- ضع القيمة الرقمية فوق كل عمود.
- أضف خطًا أفقيًا منقططًا عند ~1460 بايت (قيمة MSS القياسية عند MTU=1500) مع تسمية "MSS ≈ 1460B".
- يُظهر الخط بصريًا تجاوز PQ-Only وHybrid لحد التجزئة.

**مسودة موجودة**: `starshield_clienthello_size.png` + `draw_charts.py` Chart #1.
ملاحظة: المسودة لا تتضمن خط MSS — يُوصى بإضافته.

---

## Figure 2 — عدد مقاطع TCP المقدَّر حسب MTU لكل وضع تشغيل

**النوع**: Grouped Bar Chart أو جدول مرئي (Heatmap-style table)

**مصدر البيانات**: `lab/results/summary/clienthello_and_mtu/single_hybrid_group.json`

| الحقل | القيمة |
|---|---|
| `summary.classical.est_segments_mtu_1500` | 1 |
| `summary.classical.est_segments_mtu_1280` | 1 |
| `summary.pq_only.est_segments_mtu_1500` | 2 |
| `summary.pq_only.est_segments_mtu_1280` | 2 |
| `summary.hybrid_single.est_segments_mtu_1500` | 2 |
| `summary.hybrid_single.est_segments_mtu_1280` | 2 |

**ملاحظات التصميم**:
- استخدم `est_segments` فقط — **لا تستخدم** `packets_mtu_*` أو `max_pkt_len` (تعكس GSO/TSO artifact).
- مجموعتا أعمدة: MTU=1500 وMTU=1280.
- لون مختلف لكل وضع تشغيل.

**مسودة موجودة**: لا توجد مسودة لهذا الرسم. المسودات الموجودة (`starshield_packet_count_by_mtu.png`) تستخدم packet count من tcpdump وهو غير موثوق — **لا تستخدمها**.

---

## Figure 3 — مقارنة أحجام الشهادات الرقمية قبل الضغط وبعده

**النوع**: Grouped Bar Chart (مجموعتا أعمدة: خام وبعد الضغط لكل نوع شهادة)

**مصدر البيانات**: `lab/results/summary/packet_loss/cert_compression.json`

| نوع الشهادة | الحجم الخام (بايت) | بعد الضغط (بايت) | نسبة التضخم vs RSA |
|---|---|---|---|
| RSA-2048 (`summary.rsa2048.raw_der_bytes`) | 791 | 753 | 1.0× |
| ML-DSA-44 (`summary.mldsa44.raw_der_bytes`) | 3991 | 3976 | 5.05× |
| ML-DSA-65 (`summary.mldsa65.raw_der_bytes`) | 5520 | 5495 | 6.98× |
| ML-DSA-87 (`summary.mldsa87.raw_der_bytes`) | 7478 | 7466 | 9.45× |

**ملاحظات التصميم**:
- لكل نوع شهادة عمودان متجاوران: الخام (داكن) والمضغوط (فاتح).
- نسبة التضخم مقارنةً بـRSA-2048 على كل مجموعة أعمدة.
- يُظهر الرسم بصريًا أن الضغط يكاد لا يُقلص شهادات PQ.

**مسودة موجودة**: لا توجد.

---

## Figure 4 — أثر RTT في زمن المصافحة الكاملة عبر أوضاع التشغيل الثلاثة

**النوع**: Line Chart مع error bars

**مصدر البيانات**: `lab/results/summary/handshake_latency/session_resumption.json`
الحقل المستخدم: `summary.{classical/hybrid/pq_only}.profiles[i].full_handshake.avg` و`.std_dev`

| RTT (ms) | Classical avg±std | Hybrid avg±std | PQ-Only avg±std |
|---|---|---|---|
| 0 | 2.385 ± 0.156 | 3.004 ± 0.421 | 2.435 ± 0.072 |
| 20 | 48.136 ± 2.931 | 47.318 ± 0.830 | 48.015 ± 2.998 |
| 100 | 213.237 ± 7.525 | 211.823 ± 3.816 | 213.054 ± 3.017 |
| 300 | 633.334 ± 36.515 | 633.334 ± 36.515 | 633.334 ± 36.515 |

**ملاحظات التصميم**:
- المحور السيني: RTT (ms) بقيم لوغاريتمية أو محددة {0, 20, 100, 300}.
- المحور الصادي: زمن المصافحة (ms).
- Error bars تمثل الانحراف المعياري للعيّنة.
- الخطوط ستكون متراكبة تقريبًا — وهذا هو المقصود (النتيجة العلمية).

**مسودة موجودة**: لا توجد.

---

## Figure 5 — أثر فقدان الحزم في زمن المصافحة — الحالة الأسوأ المجمَّعة

**النوع**: Line Chart مع error bars أو Bar Chart مجمّع

**مصدر البيانات**: `lab/results/summary/combined_worst_case/realistic_deployment.json`
الحقل المستخدم: `summary.{classical/hybrid/pq_only}.profiles[i].avg_ms` و`std_dev_ms`

| نسبة الفقدان | Classical | Hybrid | PQ-Only |
|---|---|---|---|
| 0% | 47.021 | 48.110 | 47.695 |
| 1% | 64.561 | 68.461 | 67.433 |
| 5% | 109.899 | 124.780 | 120.875 |

ملاحظة: `combined_worst_case/realistic_deployment.json` تخزن القيم بشكل مختلف عن التجارب الأخرى — تحقق من مفاتيح JSON الفعلية عند بناء الرسم.

**ملاحظات التصميم**:
- المحور السيني: نسبة فقدان الحزم {0%, 1%, 5%}.
- المحور الصادي: زمن المصافحة (ms).
- أضف تسمية نسبة PQ-Only/Classical فوق كل مجموعة: (1.01×، 1.04×، 1.10×).

**مسودة موجودة**: لا توجد.

---

## Figure 6 — مخطط تدفق البيانات لنظام PQ-TLS Decision Advisor

**النوع**: Architecture/Flow Diagram (صناديق وأسهم)

**المصدر**: تصميم مفاهيمي — لا يستند لبيانات قياسية.

**المحتوى المطلوب**:
```
[ المستخدم ]
    │  إدخال: وضع النشر، MTU، RTT، فقدان الحزم، الخوارزميات
    ▼
[ التحقق من المدخلات ]
    │
    ▼
[ تحديد سيناريو التشغيل والمشكلات المحتملة ]
    │
    ▼
[ محرك التوصية (Rule-Based) ] ◄──► [ قاعدة البيانات ]
    │                                   Problems / Modes / Mitigations
    │                                   Experiment Runs / Measurements
    │                                   Recommendation Rules / Evidence
    ▼
[ مطابقة الحالة مع الأدلة ]
    │
    ▼
[ ترتيب الحلول ]
    │
    ▼
[ عرض النتيجة: التوصية + التجربة الداعمة + القيود ]
```

**ملاحظات التصميم**:
- استخدم نفس لون StarShield الداكن `#14345A`.
- أسهم ثنائية الاتجاه بين المحرك وقاعدة البيانات.
- خط منقط للتمييز بين طبقة المستخدم وطبقة النظام.

**مسودة موجودة**: لا توجد.

---

## ملاحظات تقنية عامة

1. **لا تستخدم** `max_pkt_len` أو `packets_mtu_*` من tcpdump — قيم GSO/TSO مُضخَّمة.
2. جميع قيم أزمنة المصافحة مستخرجة من `openssl s_time` (handshakes/second محوَّلة لـms).
3. الانحراف المعياري هو انحراف العيّنة (n−1) — ليس انحراف المجتمع.
4. Figure 4 ستظهر خطوطًا متراكبة — هذا نتيجة علمية صحيحة، لا خطأ في البيانات.
5. يمكن استخدام `draw_charts.py` كنقطة انطلاق لـFigure 1 مع إضافة خط MSS.
