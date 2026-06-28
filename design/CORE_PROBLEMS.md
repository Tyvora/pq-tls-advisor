# StarShield — Core Problems Design Document

> **Status:** Core Problems list **CLOSED** at **14** core problems (2026-06-26).
> This document is the single source of truth for the decision engine. The
> Configuration Matrix and the knowledge-base / code are written **after** this
> document is approved — not before.
>
> **Scope freeze (MVP, judging ~2026-07-03):** Lab Mode only · Balanced policy ·
> TLS 1.3 over TCP · one fault-injection case. QUIC, HRR, real-target scanning,
> multi-policy, and automatic coverage of all problems are **out of MVP**.

---

## 1. Consolidation summary

```
22 mode-specific records  →  14 Core Problems  +  3 reclassified concepts
```

The original literature matrix (`literature_review/outputs/problems_matrix.json`)
recorded problems **per deployment mode**, which duplicated the same causal
problem across Classical / Hybrid / PQ-Only. This document collapses those
duplicates into **causal Core Problems**, and expresses mode/algorithm
differences as **severity modifiers on configurations**, not as separate
problems (many-to-many: a problem applies to many configurations; a mitigation
addresses many problems).

### 1.1 Record → Core Problem map

| Source | Core Problem |
|--------|--------------|
| CLS-01 | C1 — TLS 1.3 Structural Middlebox Ossification |
| CLS-02 | C3 — Certificate Chain & Ancillary Data Expansion |
| CLS-03 | **C13 — Implementation-Specific ClientHello Size Threshold Failure** |
| CLS-04 | C5 — Round-Trip-Dominated Full-Handshake Latency |
| CLS-05 | C9 — 0-RTT Early-Data Replay Risk |
| CLS-06 | C6 — QUIC Pre-Validation Budget Pressure |
| HYB-01 | **C14 — ClientHello Multi-Segment Expansion & Path-MTU Pressure** |
| HYB-02 | C2 — Large/Unknown Key-Share Rejection |
| HYB-03 | C8 — PQ Handshake Computation Cost |
| HYB-04 | C7 — Packet-Loss Handshake Latency Amplification |
| HYB-05 | C6 |
| HYB-06 | C10 — Hybrid Security-Composition Uncertainty |
| HYB-07 | C4 — PQ Authentication Flight Inflation |
| HYB-08 | C5 |
| PQ-01  | C2 (rejection aspect) **+** C11 (no-hedge aspect) — split |
| PQ-02  | C11 — PQ-Only No Classical Security Hedge |
| PQ-03  | *reclassified* → Protocol Design Background |
| PQ-04  | C4 |
| PQ-05  | C6 |
| PQ-06  | C7 |
| PQ-07  | C5 (RTT aspect) **+** *reclassified* → Satellite Network Profile — split |
| PQ-08  | C12 — PQ Ecosystem & Operational Maturity **+** *reclassified* → Capability Gate — split |

### 1.2 Problem families (organisational only — not decision units)

- **ClientHello Size & Transport Constraints:** C13, C14
- **Middlebox / Compatibility:** C1, C2
- **Certificate Flight Size Pressure:** C3, C4
- **Latency & Transport Behaviour:** C5, C6, C7, C8
- **Security & Architecture Advisories (inherent):** C9, C10, C11
- **Ecosystem:** C12

### 1.3 Reclassified concepts (NOT core problems)

| Concept | New home | Reason |
|---------|----------|--------|
| PQ-03 (KEM vs NIKE) | Knowledge Browser → *Protocol Design Background* | A protocol-integration constraint already solved by `draft-ietf-tls-mlkem`; not a network-detectable fault. KEMTLS = alternative architecture / future research. |
| Satellite-specific deployment | *Network Profile* + *Future Work* | No experiment isolates a satellite constraint independent of RTT. The "satellite-aware profile" mitigation becomes a Known Gap. |
| Stack / library capability | *Configuration Selection Gate* | "Does the stack support ML-KEM / this group / this cert type?" is a hard exclusion gate on a configuration, evaluated externally — not a problem to detect. |

---

## 2. Methodology — shared vocabulary

### 2.1 Detectability (per core problem)

| Value | Meaning |
|-------|---------|
| `measured` | Comes directly out of an observation (e.g. ClientHello bytes, handshake time). |
| `inferred` | Concluded from several signals; no single decisive measurement (e.g. suspected middlebox interference). |
| `inherent` | A property of the chosen mode/algorithm, not observable as a fault (e.g. no classical hedge). |
| `externally_verified` | Requires reading server/library configuration (e.g. OpenSSL version, advertised groups). |
| `not_assessable` | Organisational / policy fact the tool cannot know automatically. |

### 2.2 Lab coverage (per core problem) — what StarShield's *current* experiments prove

| Value | Meaning |
|-------|---------|
| `direct` | A current StarShield experiment measures this effect directly. |
| `fault_injection` | Validated by a controlled fault whose ground truth we set. |
| `indirect` | Observed only as part of a larger measurement; not isolated. |
| `none` | Literature-supported only; shown in the Knowledge Browser, **not** claimed as experimentally validated here. |

### 2.3 Findings → candidate causes (the detection contract)

The scanner never maps an observation to *one confirmed* problem. It produces a
**finding** with **candidate causes** and a **confidence**, because distinct
core problems can share the same external signature.

```json
{
  "finding": "suspected_large_clienthello_interference",
  "confidence": "medium",
  "confidence_basis": ["heuristic_inference"],
  "candidate_causes": ["C2", "C13"],
  "evidence": ["classical_handshake_succeeded", "large_clienthello_failed"]
}
```

Under fault-injection, ground truth lets us record a separate, higher confidence
about the *validation* (not about the scanner's live inference):

```json
{
  "experimental_validation": {
    "ground_truth": "total_clienthello_size_threshold",
    "matched_candidate": "C13",
    "validation_confidence": "high"
  }
}
```

- **Confidence levels:** `high | medium | low` (no false-precision percentages).
- **Confidence basis:** `direct_measurement | controlled_lab_evidence | standards_reference | heuristic_inference`.

### 2.4 Relationship taxonomy (between mitigations and problems)

`mitigates` · `conditionally_mitigates` · `reduces_impact` · `detects` ·
`provides_assurance` · `prevents_future_occurrence` · `introduces` · `worsens` ·
`conflicts_with`

*(`requires` is **not** a relation_type — a mitigation's requirements are modelled
separately in the four `mitigation_*_requirements` tables; see
`KNOWLEDGE_BASE_SCHEMA.md`.)*

A mitigation is tagged by what it **actually** does, not by association:

- GREASE → `detects` / `prevents_future_occurrence` (surfaces ossification; does
  **not** repair a rejecting middlebox) — **not** `mitigates` C2.
- NIST ACVP → `provides_assurance` (validates implementation correctness) —
  **not** `mitigates` C11; verifying an implementation does not restore the
  missing classical hedge.

### 2.5 Decision unit = **configuration**, not mode

A **configuration** is `Key Exchange + Authentication + Certificate Profile +
Transport + Resumption Policy`. The network is **not** part of the configuration —
`MTU + RTT + Packet Loss + Connection State` form the separate **Evaluation
Context** (see `CONFIGURATION_MATRIX.md` §2). A core problem's severity is attached
to **configurations**, never to the deployment mode alone (e.g. "Hybrid KEX +
classical cert" does **not** incur C4).

### 2.6 Per-problem record schema (the template for §3)

`ID & title` · `Family` · `Root cause` · `TLS / network location` ·
`Observable findings` · `Candidate causes` · `Detectability` · `Lab coverage` ·
`Applicability` · `Observed exposure` · `Impact` · `Severity modifiers` ·
`Mitigations (with relationship + status + source)` · `Relationships` ·
`Validated claims` · `Unsupported claims` · `Evidence & references`

**Applicability / Exposure / Impact are kept separate** — applicability ≠ a
problem occurred, exposure = what was observed, impact = the proven consequence.
Each problem also lists `validated_claims` (what evidence supports) and
`unsupported_claims` (what must **not** be inferred), to stop the engine and the
report from overclaiming.

---

## 3. Core Problem records

> **Template-validation batch.** Four representative records are fully worked
> below, covering every record *type*: a directly-measured problem (C14), a
> shared-signature fault-injection pair (C2 + C13), and an inherent advisory
> (C11). The remaining ten are completed in §3.5–§3.14.

### 3.1 C14 — ClientHello Multi-Segment Expansion & Path-MTU Pressure

- **Family:** ClientHello Size & Transport Constraints
- **Root cause:** Large PQ/hybrid `key_share` extensions inflate the ClientHello
  beyond a single TCP segment (MSS). The first flight then spans multiple
  segments, increasing packet count and sensitivity to loss / path constraints.
  *(Naming note: over TCP the observed effect is multi-segment expansion, not
  necessarily IP fragmentation — we say "fragmentation" only if a pcap shows
  actual IP fragments.)*
- **TLS / network location:** ClientHello / `key_share` → TCP segmentation on the
  client's first flight.
- **Observable findings:** `clienthello_bytes`, `tcp_segment_count`, configured
  `MSS/MTU`, retransmission behaviour under loss.
- **Candidate causes:** C14 (unambiguous when bytes > MSS and segment count > 1).
- **Detectability:** `measured`.
- **Lab coverage:** `direct` — Classical 379 B → Hybrid/PQ ~1525–1557 B; splits
  into 2 TCP segments at MTU 1280.
- **Applicability:**
  - `classical`: possible (classical key share only — minimal)
  - `hybrid_with_pq_keyshare`: true
  - `pq_only`: true
- **Observed exposure:** `clienthello_bytes`: measured · `tcp_segment_count`: measured.
- **Impact:**
  - `handshake_failure`: not_observed
  - `retransmission_increase`: scenario_dependent
  - `latency_increase`: not_proven_by_this_experiment
- **Severity modifiers:** `low_mtu`: increases · `high_packet_loss`: increases ·
  `retransmission_observed`: increases · `handshake_failure`: critical.
- **Mitigations:**
  - Single standardized hybrid group (X25519MLKEM768) — `mitigates` *additional* inflation (does **not** remove base ML-KEM size) — *IETF Draft* — draft-ietf-tls-mlkem
  - Avoid multiple speculative key shares in ClientHello — `mitigates` additional inflation — *Industry Practice*
  - Path MTU Discovery + TCP MSS tuning — `reduces_impact` (does not shrink the ClientHello; lowers black-hole / IP-fragmentation risk) — *Industry Practice*
  - *(QUIC multi-packet Initial handling is **not** a C14 mitigation — it is alternative transport behaviour; see C6 / Configuration Matrix.)*
- **Relationships:** `worsens` C7 (more packets → more loss exposure).
- **Validated claims:**
  - PQ/hybrid ClientHello was substantially larger than classical.
  - The tested ClientHello required multiple TCP segments.
- **Unsupported claims:**
  - Multi-segment transmission always causes failure.
  - IP fragmentation occurred (no pcap evidence of IP fragments).
  - Hybrid always has higher latency than classical.
- **Evidence & references:** `lab/results/summary/clienthello_and_mtu/single_hybrid_group.json`; RFC 8446 §4.1.2.

### 3.2 C2 — Large / Unknown Key-Share Rejection

- **Family:** Middlebox / Compatibility
- **Root cause:** A middlebox or legacy endpoint drops/rejects the ClientHello
  because the `key_share` is **large** or carries an **unknown named group**
  (e.g. X25519MLKEM768). Distinct from C1 (which is about TLS 1.3 *structure*).
- **TLS / network location:** ClientHello / `key_share`.
- **Observable findings:** classical handshake succeeds **and** large/hybrid
  handshake fails to the same endpoint.
- **Candidate causes:** **C2, C13** (shared external signature — see §2.3).
- **Detectability:** `inferred` — concluded from failure shape, not measured.
- **Lab coverage:** `none` — the **planned** MVP fault (a configured total-size
  threshold) will, once executed, validate **C13** only; C2 remains a *candidate
  cause* of the shared finding, **not** experimentally confirmed. The
  unknown-group sub-cause is phase 2.
- **Applicability:** any config sending a PQ/hybrid key share; `classical`: N/A.
- **Observed exposure:** classical succeeds / large handshake fails to the same endpoint — inferred signal only.
- **Impact:**
  - `handshake_failure`: candidate (not attributed to C2 vs C13 by the scanner)
  - Hybrid: recoverable (downgrade/HRR) · PQ-Only: hard failure (no fallback)
- **Severity modifiers:** PQ-Only (no classical fallback) escalates recoverable → critical.
- **Mitigations:**
  - GREASE for unknown extension values — `detects` / `prevents_future_occurrence` (surfaces ossification early; does not repair a rejecting middlebox) — *RFC 8701*
  - Staged rollout with telemetry-based failure detection — `detects` / `reduces_impact` — *Industry Practice*
  - Controlled fallback policy (no silent downgrade to classical) — `reduces_impact` — *Industry Practice*
  - Restrict PQ-only to internal / controlled environments — `mitigates` (avoidance, PQ-Only) — *Industry Practice*
  - Hybrid fallback server policy (advertise both classical and PQ groups) — `reduces_impact` (PQ-Only) — *IETF Draft*
- **Relationships:** `conflicts_with` strict "no-downgrade" security policy
  (fallback re-introduces downgrade exposure); shares finding with C13.
- **Validated claims:**
  - The observed failure shape (classical succeeds / large fails) is consistent with key-share rejection.
- **Unsupported claims:**
  - This project experimentally confirmed middlebox key-share rejection.
  - The live scanner can attribute a real-world failure to C2 rather than C13.
- **Evidence & references:** shared finding only; RFC 8701; PQ-01 / HYB-02 source records.

### 3.3 C13 — Implementation-Specific ClientHello Size Threshold Failure

- **Family:** ClientHello Size & Transport Constraints
- **Root cause:** A server/proxy implementation fails at a specific ClientHello
  size or byte boundary (limited buffer/parser, legacy size assumptions) — a
  bug, **not** an MTU effect and **not** necessarily middlebox policy.
- **TLS / network location:** ClientHello (size threshold at the receiving
  implementation).
- **Observable findings:** success varies across multiple ClientHello sizes;
  classical succeeds, enlarged fails.
- **Candidate causes:** **C2, C13** (shared external signature). The scanner
  cannot attribute the responsible component from behaviour alone.
- **Detectability:** controlled lab with an injected threshold *would be*
  `measured`; unknown real environment = `inferred` / `externally_verified`.
- **Lab coverage:** **`planned` (none yet)** — the large-ClientHello-threshold
  fault is an MVP deliverable **not yet executed**. Until the result file exists,
  the C13 threshold claim is a **future_hypothesis**, not a validated result.
- **Applicability:** any config; exposure rises with ClientHello size
  (Hybrid/PQ > Classical). The cause is implementation, so it is **not**
  intrinsically a Classical problem (its CLS-03 origin was an artefact of
  mode-specific bookkeeping).
- **Observed exposure:** *(expected once the fault runs)* success varies across ClientHello sizes.
- **Impact:** `handshake_failure`: **expected** at the configured threshold (not yet observed).
- **Severity modifiers:** larger ClientHello ↑ likelihood of crossing a threshold.
- **Mitigations:**
  - ClientHello Padding Extension — `conditionally_mitigates` (pad away from a known bad boundary; adds bytes to all connections) — *RFC 7685*
- **Relationships:** shares finding with C2; cannot be disambiguated from C2 by
  the live scanner (only by ground truth, once the fault runs, or alternate-path evidence).
- **Validated claims:** *(none yet — pending fault execution)*
- **Future hypothesis (to validate):**
  - Under a configured total ClientHello size threshold, an enlarged ClientHello would fail while the classical one succeeds.
- **Unsupported claims:**
  - The live scanner can identify which component enforces the threshold.
  - A real-world large-ClientHello failure is due to a size bug (C13) rather than middlebox rejection (C2).
- **Evidence & references:** planned fault model (not yet executed); RFC 7685; CLS-03 source record.

### 3.4 C11 — PQ-Only No Classical Security Hedge

- **Family:** Security & Architecture Advisories (inherent)
- **Root cause:** A PQ-Only key exchange removes the classical fallback, so the
  whole session's confidentiality rests solely on the PQ KEM's assumptions — no
  hedge if a flaw is found in the PQ primitive during the transition era.
- **TLS / network location:** Key exchange (architectural property).
- **Observable findings:** none — this is **not** network-observable.
- **Candidate causes:** n/a (advisory, not detected from traffic).
- **Detectability:** `inherent`.
- **Lab coverage:** `none` (literature / standards advisory).
- **Applicability:** any PQ-Only key-exchange configuration.
- **Observed exposure:** none — not network-observable.
- **Impact:** inherent architectural — loss of the classical hedge; no measurable handshake effect.
- **Severity modifiers:** higher for long-confidentiality-lifetime data
  (policy-dependent, `not_assessable` automatically).
- **Mitigations:**
  - Use hybrid mode during the transition period — `mitigates` (restores the classical hedge) — *IETF Draft*
  - NIST ACVP validation testing — `provides_assurance` (validates implementation correctness; does **not** restore a classical hedge) — *Industry Practice*
- **Relationships:** `conflicts_with` smallest-handshake goals (hybrid is larger
  than PQ-Only); absorbs the "no fallback" aspect of source record PQ-01.
- **Validated claims:**
  - PQ-only configurations lack a classical cryptographic hedge by design.
- **Unsupported claims:**
  - StarShield experimentally proved that PQ-only is insecure.
  - ACVP restores a classical hedge.
- **Evidence & references:** PQ-02 / PQ-01 source records; IETF hybrid KEX rationale.

### 3.5 C1 — TLS 1.3 Structural Middlebox Ossification

- **Family:** Middlebox / Compatibility
- **Root cause:** Legacy middleboxes assume TLS 1.2 structure (fixed version
  value, ChangeCipherSpec presence, extension ordering). TLS 1.3's restructured
  handshake (version 0x0304, encrypted extensions) causes silent drops —
  **independent of PQ or key-share size**.
- **TLS / network location:** ClientHello / overall handshake structure (record + handshake layer).
- **Observable findings:** TLS 1.3 handshake fails on a path where TLS 1.2 succeeds; failure not tied to message size.
- **Candidate causes:** C1 (distinct signature from C2/C13 — C1 reproduces with a *small* TLS 1.3 ClientHello).
- **Detectability:** `inferred` (compare TLS 1.2 vs 1.3 reachability).
- **Lab coverage:** `none` — literature only; the project runs no TLS-1.2-vs-1.3 structural experiment.
- **Applicability:** any TLS 1.3 deployment (precondition gate); not PQ-specific.
- **Observed exposure:** none measured in this project.
- **Impact:** `handshake_failure`: possible on ossified paths — if plain TLS 1.3 fails, PQ deployment is moot (baseline gate).
- **Severity modifiers:** legacy/enterprise paths increase; modern CDN paths decrease (environment, not mode).
- **Mitigations:**
  - Middlebox Compatibility Mode (fake session_id + ChangeCipherSpec) — `mitigates` (disguises TLS 1.3 as a resumed 1.2 session) — *RFC 8446 App. D.4*
  - GREASE — `detects` / `prevents_future_occurrence` — *RFC 8701*
  - Staged rollout / canary deployment — `detects` / `reduces_impact` — *Industry Practice*
- **Relationships:** acts as a **baseline precondition** for C2/C13/C14 — if C1 blocks plain TLS 1.3, PQ paths cannot be assessed.
- **Validated claims:** (none experimental).
- **Unsupported claims:**
  - StarShield measured middlebox ossification rates.
  - The scanner distinguishes C1 from a server-side TLS 1.3 bug without alternate-path evidence.
- **Evidence & references:** RFC 8446 App. D.4; RFC 8701; CLS-01 source record.

### 3.6 C3 — Certificate Chain & Ancillary Data Expansion

- **Family:** Certificate Flight Size Pressure
- **Root cause:** A long X.509 chain (extra intermediates), large extensions, and
  ancillary data (e.g. stapled OCSP, SCTs) inflate the Certificate message —
  independent of whether the certs are classical or PQ.
- **TLS / network location:** Server flight → Certificate message.
- **Observable findings:** total Certificate message bytes, chain depth, per-cert size, ancillary-data size, resulting TCP segment count.
- **Candidate causes:** C3 (distinguishable from C4 only by inspecting per-cert algorithm).
- **Detectability:** `measured` (total flight size and chain depth are observable).
- **Lab coverage:** `none` — the certificate experiment varied **algorithm**, not
  **chain depth**; chain-length causality is not experimentally isolated
  (Knowledge Browser).
- **Applicability:** any configuration (classical or PQ chains).
- **Observed exposure:** Certificate message size measurable when a handshake is observed; chain-depth attribution not isolated in current lab.
- **Impact:** `segmentation_increase`: scenario_dependent; `handshake_failure`: not_observed (size pressure, not a hard fault on its own).
- **Severity modifiers:** `low_mtu`: increases · stapled OCSP/SCT present: increases · co-occurs with C4: amplified.
- **Mitigations:**
  - Certificate Chain Minimization — `mitigates` — *Industry Practice*
  - TLS Certificate Compression — `mitigates` (chain redundancy compresses well) — *RFC 8879*
  - TLS Cached Information Extension — `conditionally_mitigates` (repeat connections) — *RFC 7924*
- **Relationships:** `worsens` C4 — a longer certificate chain increases the
  Certificate message size, and if the chain's certificates use PQ public keys or
  signatures the authentication-flight expansion may increase further; it does
  **not** increase the number of TLS CertificateVerify messages (there is one from
  the server). **OCSP Stapling `worsens` C3** (mitigates revocation latency
  elsewhere but adds flight bytes).
- **Validated claims:** (none experimental for chain depth).
- **Unsupported claims:**
  - StarShield experimentally isolated chain-length effects.
  - Chain size was measured independently of certificate algorithm.
- **Evidence & references:** RFC 8879; RFC 7924; RFC 6961 (OCSP stapling); CLS-02 source record.

### 3.7 C4 — PQ Authentication Flight Inflation

- **Family:** Certificate Flight Size Pressure
- **Root cause:** PQ public keys and signatures (e.g. ML-DSA) inflate the
  authentication flight even with a short chain. Affects both the **Certificate**
  message (PQ key + each CA's PQ signature) and **CertificateVerify** (the
  handshake signature).
- **TLS / network location:** Server flight → Certificate **and** CertificateVerify.
- **Observable findings:** per-certificate size by algorithm; Certificate message bytes; (CertificateVerify size derived from algorithm).
- **Candidate causes:** C4.
- **Detectability:** `measured`.
- **Lab coverage:** **composite** —
  - Certificate DER inflation: `direct` (RSA 791 B → ML-DSA-65 5520 B (7×) / ML-DSA-87 7478 B (9.5×); compression ≈ −0.5% for PQ).
  - CertificateVerify contribution: `standards-derived`, **not** isolated experimentally (ML-DSA signature size is a FIPS 204 property, not separately measured here).
  - *Do not extend `direct` to the whole authentication flight.*
- **Applicability:** **Authentication config**, not mode — only when a PQ
  certificate/signature is used (Hybrid KEX + classical cert → C4 N/A; PQ-only KEX
  + classical cert → C4 N/A; any KEX + ML-DSA cert → C4 applies).
- **Observed exposure:** PQ certificate DER sizes measured directly; CertificateVerify size inferred from algorithm.
- **Impact:** `segmentation_increase`: yes for large PQ certs; `handshake_failure`: not_observed alone; combines with QUIC budget (C6).
- **Severity modifiers:** chain depth (C3) increases · MTU 1280 increases · QUIC amplification limit (C6) increases.
- **Mitigations:**
  - Maintain classical ECDSA certificate during transition — `mitigates` (avoidance — C4 not applicable) — *Industry Practice*
  - TLS Certificate Compression (brotli) — `conditionally_mitigates` (low benefit for high-entropy PQ; measured ≈ negligible) — *RFC 8879*
  - Merkle Tree Certificates — `reduces_impact` (shared proof, fewer per-connection bytes) — *Research / Draft*
  - TLS Cached Information Extension — `conditionally_mitigates` (repeat connections) — *RFC 7924*
  - Short-lived certificates (no OCSP) — `reduces_impact` (removes ancillary; limited effect on the PQ object itself) — *Industry Practice*
- **Relationships:** `worsens` C6 (large server flight vs QUIC 3× budget) and
  `worsens` C7 (larger flight → more packets exposed to loss — inferred);
  `worsened_by` C3 (chain depth multiplies PQ signatures).
- **Validated claims:**
  - PQ certificates were directly measured as substantially larger than RSA.
  - Compression gave negligible benefit for the tested PQ certificates.
- **Unsupported claims:**
  - CertificateVerify size was separately measured.
  - The full authentication flight was experimentally isolated.
  - Compression is useless for *all* PQ chains regardless of structure.
- **Evidence & references:** `lab/results/summary/packet_loss/cert_compression.json`; FIPS 204; RFC 8879; HYB-07 / PQ-04 source records.

### 3.8 C5 — Round-Trip-Dominated Full-Handshake Latency

- **Family:** Latency & Transport Behaviour
- **Root cause:** The full handshake needs a network exchange; on high-RTT paths
  the round-trip cost dominates total handshake time — not the cipher mode.
  Mobile / satellite / WAN are environments that carry high RTT, not separate
  protocol problems.
- **TLS / network location:** TLS 1.3 full handshake + underlying transport path.
- **Observable findings:** configured RTT, full-handshake time, resumed-handshake time, the difference, round-trip count.
- **Candidate causes:** C5.
- **Detectability:** `measured`.
- **Lab coverage:** `direct` — RTT varied 0/20/100/300 ms; all three modes near-identical (~212 ms @ 100 ms RTT).
- **Applicability:** any full-handshake configuration (`handshake_pattern` + `network_profile`), **not** tied to mode.
- **Observed exposure:** handshake time rises directly with RTT; modes measured as near-identical.
- **Impact:** `latency_increase`: directly measured and RTT-dominated; resumption reduces returning-connection cost.
- **Severity modifiers:** high RTT increases · returning connection (resumption) decreases · edge termination decreases · HRR increases.
- **Mitigations:**
  - Session Resumption (PSK) — `conditionally_mitigates` (returning connections; does not help the first full handshake) — *RFC 8446 §2.2*
  - 0-RTT Early Data — `reduces_impact` (app-data startup) — *RFC 8446 §2.3*
  - CDN / Edge Termination — `reduces_impact` (shortens RTT to the TLS endpoint) — *Industry Practice*
  - QUIC transport — `conditionally_mitigates` (lower latency slope; out of MVP) — *RFC 9000*
  - Satellite-local Edge Termination — `reduces_impact` (edge subtype) — *Research / Industry Practice*
- **Relationships:** 0-RTT `introduces` C9; `worsened_by` packet loss (C7 —
  retransmits are costlier at high RTT); HRR `worsens` C5. *Satellite-aware
  deployment profile = Known Gap / Future Work, not a mitigation.*
- **Validated claims:**
  - Within the tested hardware/algorithms, RTT increase dominated total handshake time and the modes were near-identical.
- **Unsupported claims:**
  - The cipher algorithm has no effect on latency in general.
  - PQ is always slower than classical.
  - Results generalise beyond the tested environment.
- **Evidence & references:** `lab/results/summary/handshake_latency/session_resumption.json`; RFC 8446 §2.2–2.3; CLS-04 / HYB-08 / PQ-07 source records.

### 3.9 C6 — QUIC Pre-Validation Budget Pressure

- **Family:** Latency & Transport Behaviour
- **Root cause:** Before address validation, a QUIC server may send at most 3× the
  bytes received from the client (RFC 9000 §8.1). A large server authentication
  flight can exceed this budget and stall. The outcome depends on **client Initial
  bytes received + server auth-flight size + address-validation state** — not on
  the deployment mode.
- **TLS / network location:** QUIC Initial / address-validation phase.
- **Observable findings:** *(QUIC not exercised in MVP)* — would be: client Initial bytes, server flight bytes, whether a Retry/token was issued.
- **Candidate causes:** C6.
- **Detectability:** `inferred` / config-based (depends on the amplification equation).
- **Lab coverage:** `none` — **Knowledge / Future Scope only** (QUIC is out of MVP). No measurements, **no fixed per-mode severity**.
- **Applicability:** `transport == quic` configurations only; severity is computed per-configuration, **not** assigned by Classical/Hybrid/PQ.
- **Observed exposure:** none (not measured).
- **Impact:** `pre_validation_stall`: possible when `server_flight_bytes > 3 × client_bytes_received`.
- **Severity modifiers:** large PQ auth flight (C4) increases · long chain (C3) increases · larger client Initial (more received bytes) decreases pressure · address-validation token present decreases.
- **Mitigations:**
  - QUIC Retry / Address Validation Token — `mitigates` (validates address, lifts the 3× limit) — *RFC 9000 §8*
  - Certificate Compression — `conditionally_mitigates` (smaller server flight fits the budget) — *RFC 8879*
  - Client sends padded QUIC Initial — `reduces_impact` (raises the server's send budget) — *Industry Practice*
- **Relationships:** `worsened_by` C3 and C4; **QUIC Retry `worsens` C5** (adds a round trip).
- **Validated claims:** (none — out of MVP scope).
- **Unsupported claims:**
  - C6 severity is determined by deployment mode.
  - StarShield measured QUIC anti-amplification behaviour.
- **Evidence & references:** RFC 9000 §8.1; CLS-06 / HYB-05 / PQ-05 source records.

### 3.10 C7 — Packet-Loss Handshake Latency Amplification

- **Family:** Latency & Transport Behaviour
- **Root cause:** Packet loss triggers TCP retransmission, inflating handshake
  completion time. A larger handshake (more packets) is *expected* to be more
  exposed to loss, but that amplification is not independently proven in the
  current data.
- **TLS / network location:** Full handshake over the transport path under loss.
- **Observable findings:** configured loss %, handshake time vs loss, retransmission behaviour.
- **Candidate causes:** C7.
- **Detectability:** `measured` (loss effect on handshake time).
- **Lab coverage:** **two separate claims** —
  - Packet-loss effect on handshake time: `direct` (latency ≈ 2.5× from 0% → 5% loss; retransmit-driven).
  - "PQ is more affected because of packet count": `inferred` in current results (mode-comparison-under-loss data exists in `combined_worst_case` but n=12 / noise → not a proven significant difference).
- **Applicability:** any full-handshake configuration under loss; exposure scales with flight size (`handshake_pattern` + `network_profile`).
- **Observed exposure:** loss → measured handshake-time increase; the size→exposure link is inferred.
- **Impact:** `latency_increase`: directly measured under loss; `extra_degradation_from_size`: inferred / not proven.
- **Severity modifiers:** higher loss increases · high RTT increases (retransmits costlier) · larger flight (C4/C14) increases (inferred).
- **Mitigations:**
  - Session Resumption (PSK) — `conditionally_mitigates` (fewer packets on reconnect) — *RFC 8446*
  - TLS Certificate Compression — `reduces_impact` (smaller flight → fewer packets exposed) — *RFC 8879*
  - Tuned TCP Initial Congestion Window (IW10) — `reduces_impact` — *RFC 6928*
  - QUIC (independent stream loss recovery, no HoL blocking) — `conditionally_mitigates` (out of MVP) — *RFC 9000*
  - Edge / CDN termination — `reduces_impact` (shortens the lossy path) — *Industry Practice*
- **Relationships:** `worsened_by` C14 and C4 (more packets → more loss exposure —
  inferred); high RTT (C5) `worsens` the cost of each retransmit.
- **Validated claims:**
  - Raising packet loss directly increased handshake time and retransmissions.
- **Unsupported claims:**
  - PQ / larger flights were proven to degrade *more* than classical under loss in the current results.
- **Evidence & references:** `lab/results/summary/packet_loss/session_resumption.json`; `lab/results/summary/combined_worst_case/realistic_deployment.json`; RFC 6928; HYB-04 / PQ-06 source records.

### 3.11 C8 — PQ Handshake Computation Cost

- **Family:** Latency & Transport Behaviour
- **Root cause:** PQ KEM operations (keygen / encapsulation / decapsulation) add CPU work versus classical key exchange.
- **TLS / network location:** Key derivation (compute), not the network path.
- **Observable findings:** total handshake time (compute not isolated from transport in current data).
- **Candidate causes:** C8.
- **Detectability:** `measured` in principle (CPU time) but **not isolated** here.
- **Lab coverage:** `indirect` — the near-identical total handshake times mean
  **compute was not a dominant factor in the tested overall measurements**; CPU
  cycles and encapsulation/decapsulation were **not** measured separately.
- **Applicability:** any configuration using a PQ/hybrid KEM.
- **Observed exposure:** no isolated compute measurement; only total handshake time observed.
- **Impact:** `compute_latency`: not shown to be dominant in current measurements (no strong performance claim either way).
- **Severity modifiers:** constrained CPU / IoT increases (not tested); RTT or other overhead may mask compute differences.
- **Mitigations:**
  - Optimized ML-KEM libraries (OpenSSL 3.5, AWS s2n-tls, OQS-Provider) — `mitigates` — *Industry Practice*
  - CPU instruction-set acceleration (AVX2, ARM NEON, SHA extensions) — `reduces_impact` — *Industry Practice*
- **Relationships:** distinct from C5 (compute time ≠ network wait); a user-visible "slow handshake" may have either cause, with different fixes.
- **Validated claims:**
  - Compute cost did not appear as the dominant factor in the current total measurements.
- **Unsupported claims:**
  - PQ computation is negligible (CPU cost was never isolated).
  - A strong performance recommendation can be drawn from current data.
- **Evidence & references:** `handshake_latency` experiment (indirect); HYB-03 source record.

### 3.12 C9 — 0-RTT Early-Data Replay Risk

- **Family:** Security & Architecture Advisories (inherent)
- **Root cause:** 0-RTT early data is encrypted from the PSK alone without a fresh
  key exchange, so a recorded early-data flight can be replayed. The risk is
  **introduced by enabling 0-RTT** (itself a C5 latency mitigation).
- **TLS / network location:** Session resumption / 0-RTT early data.
- **Observable findings:** whether the target offers/accepts 0-RTT (capability), not an attack observation.
- **Candidate causes:** C9.
- **Detectability:** `inherent` (present when 0-RTT is enabled) + `not_assessable` for application idempotency (a policy fact).
- **Lab coverage:** `none`.
- **Applicability:** any configuration with 0-RTT early data enabled.
- **Observed exposure:** none (not a measured network fault).
- **Impact:** replay of non-idempotent early-data requests; severity is application/policy-dependent.
- **Severity modifiers:** non-idempotent endpoints (e.g. payments) increase — `not_assessable` automatically.
- **Mitigations:**
  - Server-side anti-replay (single-use session tickets) — `mitigates` — *RFC 8446 §8*
  - Application-layer idempotency enforcement — `mitigates` / `prevents_future_occurrence` — *Industry Practice*
- **Relationships:** **`introduced_by` 0-RTT (a C5 mitigation)** — the canonical
  mitigation→problem edge; the engine must surface C9 whenever it recommends 0-RTT.
- **Validated claims:** (none — advisory).
- **Unsupported claims:**
  - StarShield detects actual replay attacks.
  - 0-RTT is safe for all request types.
- **Evidence & references:** RFC 8446 §8 / §2.3; CLS-05 source record.

### 3.13 C10 — Hybrid Security-Composition Uncertainty

- **Family:** Security & Architecture Advisories (inherent)
- **Root cause:** Combining a classical and a PQ key exchange must use a sound
  combiner; an ad-hoc combination could weaken rather than strengthen security.
  This is a design-assurance concern, not a network fault.
- **TLS / network location:** Key derivation (hybrid combiner).
- **Observable findings:** which named hybrid group / combiner is negotiated (capability), not a fault.
- **Candidate causes:** C10.
- **Detectability:** `inherent` (property of the chosen combiner) / `externally_verified` (which standardized group is used).
- **Lab coverage:** `none`.
- **Applicability:** any hybrid key-exchange configuration.
- **Observed exposure:** none.
- **Impact:** theoretical composition risk if a non-standard combiner is used; addressed by standardized constructions.
- **Severity modifiers:** non-standard / ad-hoc combiner increases; IETF-standardized group decreases.
- **Mitigations:**
  - IETF Hybrid Key Exchange construction (concatenation combiner) — `mitigates` (the vetted construction is what addresses the concern) — *IETF Draft*
  - IANA-assigned named hybrid groups (X25519MLKEM768, SecP256r1MLKEM768) — `provides_assurance` (standardized, interoperable, vetted) — *IETF Draft*
- **Relationships:** `conflicts_with` "smallest handshake" goals (hybrid > PQ-only in size).
- **Validated claims:** (none — advisory).
- **Unsupported claims:**
  - StarShield evaluated the cryptographic soundness of the hybrid combiner.
  - Hybrid is proven weaker or stronger by this project.
- **Evidence & references:** IETF Hybrid KEX draft; HYB-06 source record.

### 3.14 C12 — PQ Ecosystem & Operational Maturity

- **Family:** Ecosystem
- **Root cause:** PQ-TLS tooling, libraries, drafts, and operational experience are
  still maturing — uneven support, shifting drafts, portability and operability
  gaps. This is an **advisory about ecosystem / operational maturity**, not a
  scanner-detectable fault.
- **TLS / network location:** Ecosystem / operations (not a wire event).
- **Observable findings:** none at the protocol layer. *(Whether a specific stack
  supports ML-KEM / a group / a cert type is a **Configuration Capability Gate** in
  the Configuration Matrix — NOT part of C12.)*
- **Candidate causes:** C12.
- **Detectability:** `inherent` / `not_assessable` (general maturity is a judgement, not a measurement).
- **Lab coverage:** `none`.
- **Applicability:** PQ-Only and, to a lesser degree, hybrid deployments (operational dimension).
- **Observed exposure:** none.
- **Impact:** operational risk — deployment / portability / operability difficulty; not a handshake fault.
- **Severity modifiers:** public-Internet rollout increases; controlled internal environment decreases.
- **Mitigations:**
  - OpenSSL 3.5 LTS as a production-ready PQ baseline — `reduces_impact` / `provides_assurance` — *Industry Practice*
  - AWS s2n-tls with ML-KEM production support — `reduces_impact` — *Industry Practice*
  - OQS-Provider + OpenSSL for testbeds — `reduces_impact` (testbed only) — *Industry Practice*
  - Staged internal deployment before public rollout — `reduces_impact` — *Industry Practice*
- **Relationships:** informs the Balanced policy's caution toward PQ-only;
  **stack/library capability checks belong to the Configuration Gate, not here**.
- **Validated claims:** (none — advisory).
- **Unsupported claims:**
  - StarShield measures ecosystem maturity.
  - C12 is a capability gate the scanner evaluates.
- **Evidence & references:** OpenSSL 3.5 / s2n-tls / OQS documentation; NIST PQC migration guidance; PQ-08 source record.

---

## 4. Experimental coverage at a glance

> "**Four completed experimental capabilities cover four Core Problems**
> (C4, C5, C7, C14). **One planned capability** — the large-ClientHello
> fault-injection — *would* validate **C13** once executed; until then C13 is a
> `future_hypothesis` and C2 stays `inferred` / lab_coverage `none`."

| Capability | Core problem(s) | Coverage |
|-----------|-----------------|----------|
| ClientHello / MTU experiment | C14 | direct |
| Handshake-latency (RTT) experiment | C5 | direct |
| Packet-loss experiment | C7 | direct (loss); amplification inferred |
| Certificate-size experiment | C4 | direct (cert object) |
| Fault-injection (large ClientHello) — **PLANNED, not yet run** | C13 (would validate) / C2 (candidate, not validated) | planned / none |

All other core problems are **Knowledge-Coverage** (literature / inherent /
externally-verified) and are surfaced as such — never claimed as experimentally
validated by this project.

---

## 5. Change control

The Core Problems list is closed. Reopen only for: a genuine causal conflict, a
missing source record, or new experimental evidence forcing a split/merge. Next
artefact: **Configuration Matrix** (how detected findings → recommended
configuration), then knowledge base, then code.
