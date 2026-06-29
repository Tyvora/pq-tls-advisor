# StarShield — PQ-TLS Decision Advisor

> An **evidence-based, rule-driven, explainable** decision-support tool for
> migrating TLS 1.3 to post-quantum cryptography. You describe your network
> environment; StarShield reasons over a validated knowledge base (built from
> real lab experiments + standards + literature) and returns a **deployment plan**:
> the recommended configuration, the risks in *your* environment, the actions to
> take before deploying, and an operational fallback when post-quantum options
> cannot run reliably.

<p align="center"><img src="app/static/logo.jpeg" alt="StarShield" height="120"></p>

---

## 1. The problem

NIST standardized post-quantum algorithms — **ML-KEM** (FIPS 203, replaces
Diffie-Hellman) and **ML-DSA** (FIPS 204, replaces RSA/ECDSA). But these objects
are **much larger** than their classical counterparts, which creates *practical*
problems inside TLS 1.3: ClientHello fragmentation, certificate-flight inflation,
latency/loss amplification, and rejection by legacy middleboxes.

StarShield is **not** a benchmark study. It is a **reasoning tool**: given the
characteristics of a network environment, it recommends the most suitable PQ-TLS
deployment strategy and *explains why*, distinguishing what we **measured** from
what is **standards / literature / inherent**.

## 2. How it decides

The tool evaluates six candidate configurations (KEX × Authentication) under a
**Balanced** policy and presents the result from **three angles**:

| Perspective | Config | Meaning |
|-------------|--------|---------|
| **Most secure** | CFG-D (Full Hybrid) | Hybrid KEX + ML-DSA — max defense-in-depth |
| **Most compatible** | CFG-A (Classical TLS) | Works almost everywhere, but no PQ protection |
| **Recommended** | usually CFG-C (Balanced Hybrid) | Best balance for *this* environment |

Each carries a **deployability status** (deployable / conditional / not-suitable /
operational-fallback) that changes with the environment. Evidence that
**differentiates** configurations (size, middlebox compatibility) changes the
*ranking*; environment-wide effects (RTT, loss) raise *severity* and
*mitigation priority* but do **not** dishonestly re-rank — because our experiments
showed handshake times are near-identical across modes.

Every problem and mitigation carries an honest **provenance badge**:
🧪 lab-measured · 📘 standard · 🏭 industry · 📚 literature · ⚙️ engineering · 🧭 future.

## 3. Architecture (layers)

```
 lab/  (Docker experiments)  ──►  real measurements
                                        │
 knowledge/  (YAML)  ──build_kb──►  database/kb.sqlite   (validated knowledge base)
                                        │ reads
                                        ▼
 engine/  (decision.py + rules)  ──►  recommend(context)  → ranked configs + plan
                                        │
 app/  (FastAPI + single-page UI)  ──►  http://127.0.0.1:8000/
```

- **Knowledge is authored as YAML, never edited as SQLite.** `build_kb.py`
  validates it (structural + semantic) and compiles it to `kb.sqlite`. Nothing
  enters the database without passing `strict` validation.
- **The engine reuses the same rule-evaluation primitives the validator/tests
  use** (via `engine/rules.py`), so the decision is computed by exactly the logic
  the tests check.

## 4. Repository structure

```
design/            Closed design docs (CORE_PROBLEMS, CONFIGURATION_MATRIX,
                   KNOWLEDGE_BASE_SCHEMA, BATCH6B_MITIGATION_MANIFEST)
lab/               Docker lab: 4 experiments + shared helpers + results (raw/summary)
knowledge/         The knowledge base as 30 YAML files (problems, mitigations,
                   relations, rules, signals, references)
database/          schema.sql + kb.sqlite (generated build artifact)
database_build/    build_kb.py (validator + compiler) · example_recommendation.py
database_tests/    test_kb_build.py (knowledge-base tests)
engine/            rules.py (shim) · decision.py (decision engine) · presets.yaml
engine_tests/      test_decision.py (decision acceptance tests)
app/               main.py (FastAPI) · static/ (index.html, app.js, style.css, logo)
docs_official/     Submitted deliverables (paper, poster, abstract, logo)
requirements.txt   pyyaml, fastapi, uvicorn
```

## 5. Running it

```bash
pip install -r requirements.txt

# (optional) rebuild the knowledge base from YAML
python database_build/build_kb.py --mode strict

# run the advisor
uvicorn app.main:app --reload
# then open http://127.0.0.1:8000/  and click a preset scenario
```

### Tests

```bash
python database_tests/test_kb_build.py     # knowledge-base tests (5)
python engine_tests/test_decision.py       # decision acceptance tests (9)
```

## 6. What is real, and what is scope

**Experimentally measured by us (4 of 14 problems):**
- ClientHello size: classical **379 B** → PQ/hybrid **~1525–1557 B** (multi-segment).
- Certificate size: RSA **791 B** → ML-DSA-65 **5520 B** (7×) / ML-DSA-87 **7478 B** (9.5×).
- Latency vs RTT: round-trip-dominated; modes near-identical.
- Packet loss: handshake time ≈ **2.5×** from 0% → 5% loss.

The other ten problems are surfaced as **standards / literature / inherent** and
labeled as such — never claimed as experimentally validated.

**Knowledge base:** 14 core problems · 35 causal mitigations · 6 configurations ·
53 problem↔mitigation relations · 84 applicability cells. `strict` build passes;
tests 5/5 (KB) and 9/9 (engine).

**MVP scope (frozen):** Lab Mode · Balanced policy · TLS 1.3 over TCP · manual
environment input. **Future work:** automatic scanner (live measurement),
fault-injection validation of C13, proxy/load-balancer integration, multi-policy,
QUIC, and AI as an *explanation assistant over the knowledge base* (not a
replacement for the documented rules).

## 7. Project

**StarShield: PQ-TLS Decision Advisor** — TechTalent student scientific
competition. The honesty model (measured vs cited, no overclaiming) is a core
design principle, not an afterthought.
