# StarShield — Configuration Matrix & Decision Logic

> **Status:** **CLOSED** (revision 2). Depends on `design/CORE_PROBLEMS.md`
> (14 core problems, CLOSED). Defines **how the engine moves from detected findings
> to a recommended configuration** — candidate configurations → hard exclusion
> gates → problem classification → transparent tiers. **No hidden
> "if C14 → Hybrid" rules.**
>
> **MVP scope (judging ~2026-07-03):** Lab Mode · Balanced policy · TLS 1.3 over
> **TCP only**. QUIC, HRR, 0-RTT, real-target, and multi-policy are out of scope.

---

## 1. Purpose and scope

The decision unit is a **configuration**, never a deployment mode. The engine
enumerates a small, **causally-separated** set of candidate configurations,
runs each in the lab, **excludes** non-viable ones via hard gates, **classifies**
the remaining problems (exclusion / penalty / advisory), then sorts survivors
into tiers and emits a recommended configuration plus conditional alternatives
and rejected options **with reasons**. This document defines the **logic only**;
the knowledge base and code come after approval.

---

## 2. Deployment Configuration vs Evaluation Context

A **Deployment Configuration** is what you would ship. An **Evaluation Context**
is the environment you assess it in. The network is **not** part of the
configuration.

**Deployment Configuration**
| Dimension | MVP values |
|-----------|------------|
| Key Exchange (KEX) | `X25519` · `X25519+ML-KEM-768` (hybrid) · `ML-KEM-768` (PQ-only) |
| Authentication | `Classical cert = RSA-2048` · `PQ cert = ML-DSA-65` (one pinned algorithm per column; ML-DSA-44/87 = separate Authentication Profiles / stress variants, not part of CFG-B/D/F) |
| Certificate-chain profile | `fixed / default` (chain depth not varied in MVP) |
| Resumption policy | `enabled` / `disabled` (evaluated as a variant — see §2.1) |
| Transport | `TCP` only |

**Evaluation Context**
| Dimension | MVP values |
|-----------|------------|
| MTU | 1500 / 1280 |
| RTT | 0 / 20 / 100 / 300 ms |
| Packet loss | 0 / 1 / 5 % |
| Connection state | `full` / `resumed` |

### 2.1 Session resumption is a Connection Variant, not a configuration
Resumption needs a prior full handshake, applies only to a **returning**
connection, may be unavailable (no ticket), and never helps the first connection.
So it is **not** a separate configuration. Each base configuration is evaluated
under a connection state:

```json
{ "configuration": "CFG-C", "connection_state": "resumed" }
```

The engine evaluates `full` for every config and `resumed` only where available;
resumption then appears as a **conditional mitigation**, not as a different
config that is "always better".

---

## 3. Candidate configurations (causally separated)

KEX and Authentication are varied **independently** so the engine can attribute
any observed effect to the right cause.

| ID | KEX | Authentication | Purpose |
|----|-----|----------------|---------|
| **CFG-A** | X25519 | Classical | Classical baseline |
| **CFG-B** | X25519 | ML-DSA | Isolate PQ **authentication** effect |
| **CFG-C** | X25519+ML-KEM-768 | Classical | Isolate **hybrid KEX** effect |
| **CFG-D** | X25519+ML-KEM-768 | ML-DSA | Full hybrid |
| **CFG-E** | ML-KEM-768 | Classical | Isolate **PQ-only KEX** without C4 |
| **CFG-F** | ML-KEM-768 | ML-DSA | Full PQ-only |

Pinned algorithms (deterministic): `Classical = RSA-2048`, `ML-DSA = ML-DSA-65`
(Category 3, pairs with ML-KEM-768). ML-DSA-44/87 are stress variants evaluated
separately, not silently inside CFG-B/D/F.

Causal comparisons this enables:

- A vs B → effect of ML-DSA authentication only
- A vs C → effect of hybrid KEX only
- C vs D → effect of ML-DSA inside hybrid
- E vs F → effect of ML-DSA inside PQ-only
- C vs E → hybrid hedge vs PQ-only

If a config is unsupported in the lab, **G1 (Capability)** excludes it — and
because the config exists in the model, the exclusion is visibly a *capability*
reason, not a hidden design choice.

---

## 4. Hard exclusion gates (applied before any ranking)

Each candidate passes **in order**; failing a gate stops evaluation and records
the reason. Gate outputs are **findings** with confidence and candidate causes
(`CORE_PROBLEMS.md §2.3`).

| Gate | Question | Failure → |
|------|----------|-----------|
| **G1 — Capability** | Does the lab stack support this KEX + auth? | `Rejected (unsupported)` |
| **G2 — Execution** | Did the TLS 1.3 handshake complete? *(Generic — a failure does **not** by itself imply C1; cause unknown.)* | `Rejected (handshake failed)` |
| **G3 — Compatibility** | Did a **reproducible** ClientHello/cert failure occur? Candidate causes **C2 / C13**; **C14** is *contributing exposure*, **not** a confirmed cause. | `rejected_for_current_context` + `next_action: monitor_and_retest` |
| **G4 — Policy / Security** | Does the config violate an **explicit** Balanced-policy constraint (§4.1)? | `Rejected` or `Conditional` |

### 4.1 Balanced policy — explicit constraints (G4 is not a black box)
- A **Tier 1** recommendation **must** provide PQ key establishment.
- PQ-only is **not** rejected solely because **C11** exists.
- Inherent advisories (**C9–C12**) **cannot** reject a configuration on their own.
- A **measured compatibility failure** (G3) is a **hard** rejection.
- Classical remains **fallback / baseline**, not preferred while a viable PQ
  configuration exists.

### 4.2 Balanced policy — preference ordering (why a viable config wins)
Explicit ordering, **no numeric score** — this is what makes the recommendation
an engine output, not a hand-written example:
1. Prefer a viable configuration that provides **PQ key establishment**.
2. When both are viable, prefer **hybrid KEX over PQ-only KEX** (preserves the
   classical hedge during transition).
3. When PQ authentication is **not** a policy requirement, prefer **classical auth
   over ML-DSA** if ML-DSA activates measured **C4**.
4. Advisory problems may lower a configuration to **Conditional**, but cannot reject it.
5. PQ-only may become **Recommended** only when all hybrid configurations are
   unsupported, fail an explicit gate, or are incompatible with the evaluated context.

Worked through CFG-A–F this yields **CFG-C (Hybrid KEX + Classical Auth)** as the
preferred config: it provides PQ key establishment (rule 1), is hybrid over
PQ-only (rule 2, beats CFG-E), and uses classical auth avoiding measured C4
(rule 3, beats CFG-D).

---

## 5. Problem classification (NOT every problem is a gate)

The safeguard against "exclude Hybrid just because the ClientHello became two
segments."

### 5.1 Exclusion problems — *may* remove a configuration
- **C2** — Large/Unknown Key-Share Rejection (via G3, on handshake failure)
- **C13** — ClientHello Size Threshold Failure (via G3, on handshake failure)
- **C14** — **contributing exposure** to a G3 failure (logged as `observed_exposure`),
  **never** asserted as the confirmed cause without an experiment isolating
  segmentation from size/content; otherwise it is a penalty
- **Capability Gate** (not a core problem) — via G1

### 5.2 Penalty / mitigation problems — do **not** auto-exclude; need a mitigation
- **C4** — PQ Authentication Flight Inflation
- **C5** — Round-Trip-Dominated Latency
- **C7** — Packet-Loss Latency Amplification
- **C8** — PQ Handshake Computation Cost
- **C14** — when segments increase **without** failure
- **C3** — Certificate Chain & Ancillary Expansion

### 5.3 Advisory problems — inherent warnings, never a technical failure
- **C10** — Hybrid Security-Composition Uncertainty
- **C11** — PQ-Only No Classical Security Hedge
- **C12** — PQ Ecosystem & Operational Maturity

### 5.4 Inactive in MVP (modelled, not evaluated)
- **C1** — Structural Middlebox Ossification → **Future / inactive exclusion
  candidate**; needs a TLS-1.2-vs-1.3 comparison that the MVP does not run. G2
  stays a generic execution gate.
- **C6** — QUIC Pre-Validation Budget Pressure → **future-scope penalty,
  inactive**; does not enter gates, ranking, or the current recommendation.
- **C9** — 0-RTT Replay → only if 0-RTT early data is enabled (not in MVP).

---

## 6. Configuration → Core-Problem applicability matrix

**Applicability ≠ occurrence.** This shows which problems are *relevant*; whether
they fire (and at what severity) is decided by the gates + Evaluation Context at
runtime. Connection state (full/resumed) is an Evaluation Context, so it is **not**
a column here.

| Problem (class) | A | B | C | D | E | F |
|-----------------|:-:|:-:|:-:|:-:|:-:|:-:|
| C1 ossification (inactive) | N/E | N/E | N/E | N/E | N/E | N/E |
| C2 key-share rej. (excl) | — | — | ✓ | ✓ | ✓ | ✓ |
| C13 CH threshold (excl) | · | · | ✓ | ✓ | ✓ | ✓ |
| C14 CH expansion (excl/pen) | · | · | ✓ | ✓ | ✓ | ✓ |
| C3 cert chain (pen) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| **C4 PQ auth flight (pen)** | — | ✓ | — | ✓ | — | ✓ |
| C5 RTT latency (pen) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C6 QUIC budget (inactive) | N/E | N/E | N/E | N/E | N/E | N/E |
| C7 packet loss (pen) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| **C8 PQ compute (pen)** | — | — | ✓ | ✓ | ✓ | ✓ |
| C9 0-RTT replay (inactive) | N/E | N/E | N/E | N/E | N/E | N/E |
| **C10 hybrid comp. (adv)** | — | — | ✓ | ✓ | — | — |
| **C11 no hedge (adv)** | — | — | — | — | ✓ | ✓ |
| C12 ecosystem (adv) | — | ✓ | ✓ | ✓ | ✓ | ✓ |

Legend: `✓` applies · `—` not applicable · `·` minimal/negligible · `N/E` not
evaluated in MVP. Note the clean causal mapping: **C4 ↔ ML-DSA auth (B, D, F)**;
**C8/C2/C14 ↔ PQ/hybrid KEX (C–F)**; **C10 ↔ hybrid KEX (C, D)**; **C11 ↔
PQ-only KEX (E, F)**.

---

## 7. Mitigation applicability matrix

Tags per `CORE_PROBLEMS.md §2.4`.

| Mitigation | Relationship → Problem | Serves |
|-----------|------------------------|--------|
| Single standardized hybrid group | `mitigates` C14 (additional inflation) | C, D |
| Avoid multiple speculative key shares | `mitigates` C14 | C, D, E, F |
| Path MTU Discovery / MSS tuning | `reduces_impact` C14 | C–F |
| Maintain classical cert during transition | `mitigates` (avoidance) C4 | keeps A, C, E classical |
| TLS Certificate Compression | `mitigates` C3 · `conditionally_mitigates` C4 | C3: all · C4: B, D, F (low benefit) |
| TLS Cached Information Extension | `conditionally_mitigates` C3, C4 | repeat connections |
| Session resumption (PSK) | conditional mitigation for C5; C7 only weakly (§10.3) | any config, **resumed** context |
| Tuned TCP IW10 | `reduces_impact` C7 | all |
| Optimized ML-KEM libs / CPU accel | `mitigates` / `reduces_impact` C8 | C–F |
| GREASE | `detects` / `prevents_future_occurrence` — C2 **unknown-group sub-cause only** (not the size threshold) | C–F (path health) |
| IETF hybrid combiner / named groups | `mitigates` / `provides_assurance` C10 | C, D |
| Use hybrid during transition | `mitigates` C11 (restores hedge) | steers E/F → C/D |
| Staged internal deployment | `reduces_impact` C12 | B–F |

OCSP stapling is **not** a size mitigation — it `worsens` C3 (mitigates a
non-tracked revocation-latency problem).

---

## 8. Tier selection logic (no composite numeric score)

Survivors of the gates are sorted by **ordered reasoning**.

**Tier 1 — Recommended**
- passed all gates, **and**
- provides PQ key establishment, **and**
- activates no critical problem that lacks an applicable mitigation, **and**
- **every active claim used to justify the recommendation has an identified
  evidence basis** (direct / indirect / controlled-lab / standards-literature),
  **and**
- its penalty problems have applicable mitigations.

**Tier 2 — Conditional**
- works, but requires a mitigation or an explicit, stated tradeoff
  (e.g. Hybrid + ML-DSA on a low-MTU path → accept the larger auth flight).

**Tier 3 — Baseline / Transitional**
- classical config that passes gates but does **not** achieve PQ migration (CFG-A).

**Rejected — only on an explicit, testable condition**
- handshake failed (G2), or unsupported (G1), or a measured compatibility failure
  (G3), or an **explicit approved threshold** exceeded, or a **written Hard Policy**
  violated (§4.1). Penalty and advisory problems **never** reject on their own.

---

## 9. Engine flow

```
1. Generate the six base configurations
2. Apply Capability Gate (G1)
3. Run FULL handshake for every supported config
4. Apply Execution (G2) and Compatibility (G3) gates
5. Attach penalty and advisory problems to survivors
6. Evaluate the RESUMED variant only where available
7. Apply Policy gate (G4) and rank viable base configurations into tiers
8. Attach mitigations (e.g. resumption for returning clients)
9. Output: recommended / conditional / baseline / rejected — each with reasons
```

The recommendation is a **base configuration plus conditional mitigations**, not
a config whose identity bakes in resumption.

---

## 10. Worked example decisions (using current experiments)

### 10.1 Normal lab profile — MTU 1500, RTT low, loss 0 %
- All configs pass G1/G2/G3.
- **Recommended base: CFG-C** — Hybrid KEX + classical auth. PQ key establishment;
  classical cert keeps **C4 N/A**. *Mitigation:* enable session resumption for
  returning clients.
- **Conditional: CFG-D** — Hybrid + ML-DSA. Activates **C4** (measured: ML-DSA-65
  ≈ 5520 B vs RSA-2048 791 B); accept the larger authentication flight.
- **Baseline: CFG-A** — classical; passes gates, no PQ migration.
- **Conditional: CFG-E** — PQ-only KEX + **classical** auth: **C4 not applicable**;
  carries **C11** (no hedge) + **C12** (maturity) advisories.
- **Conditional: CFG-F** — PQ-only KEX + ML-DSA: adds **C4** on top of C11/C12.
- **Analysis-only: CFG-B** — classical KEX + ML-DSA: pays **C4** without PQ key
  protection → not preferred under Balanced (kept for causal isolation).

### 10.2 Constrained profile — MTU 1280, loss present
- Hybrid/PQ ClientHellos span 2 segments (**C14**, measured) — penalty, **not**
  exclusion (the handshake still completes).
- **CFG-C** stays **Recommended** (classical cert → no C4; C14 mitigated by single
  hybrid group).
- **CFG-D / CFG-F → Conditional** (not Rejected — no gate failed): ML-DSA flight
  (**C4**) + loss (**C7**) + constrained path compound; recommend only if the path
  budget permits.
- **CFG-E → Conditional**: PQ-only with **C4 not applicable** (classical auth);
  the reason is C11/C12 advisories + possible C14/C7 transport pressure — **not** C4.
- A move to **Rejected** here requires an explicit approved threshold or a gate
  failure, not penalty/advisory pressure alone.

### 10.3 Fault-injection profile — large-ClientHello drop threshold *(PLANNED — expected validation scenario, not yet executed)*
- *Expected once the fault runs:* G3 fails for the large-ClientHello configs
  (**C, D, E, F**) → finding `{candidate_causes: [C2, C13], confidence: medium}`;
  ground truth would validate **C13** (C13 is currently a `future_hypothesis`).
- **CFG-C–F →** `rejected_for_current_context` (reason: `compatibility_gate_failed`),
  with `next_action: monitor_and_retest_after_remediation`. Rejection is the
  **decision**; monitor-and-wait is the **follow-up action**, not an alternative tier.
- **CFG-A** (and CFG-B — small X25519 ClientHello) pass G3; **CFG-A → Tier 3
  baseline** as the safe transitional choice until the path is remediated.

Chain demonstrated: **Experiment → Finding → Gate → Classification → Tier.**

### Resumption claim — careful wording
Session resumption *may* reduce repeat-handshake work and is a literature-backed
mitigation for returning connections. **The current lab did not establish a
robust improvement under every loss profile** (noise), so it is **not** stated as
an experimentally proven `mitigates C7`.

---

## 11. Unsupported & future cases

- **C1** — structural ossification: future diagnostic (needs TLS-1.2-vs-1.3 probe).
- **C6 / QUIC** — anti-amplification budget pressure: future-scope, not evaluated.
- **C9 / 0-RTT** — only once 0-RTT early data is a dimension.
- **HRR deferred key share** — future candidate KEX behaviour (`worsens` C5).
- **Real-target Capability Gate** — server/library discovery replaces the lab
  Capability Gate; needs confidence-aware inference.
- **Multi-policy** — Compatibility-First / Quantum-First / Performance-First /
  Controlled-Internal change G4 and tier ordering; MVP ships Balanced only.

The engine must **log** anything it does not evaluate rather than silently omit it.

---

## 12. Sign-off checklist

- [ ] Six causally-separated configs (CFG-A–F) — KEX × Auth — approved?
- [ ] Resumption as Connection Variant (not a config) — approved?
- [ ] Configuration vs Evaluation Context split — approved?
- [ ] C1 / C6 / C9 marked inactive (N/E) in MVP — approved?
- [ ] Explicit Balanced-policy constraints (§4.1) — approved?
- [ ] Rejection only on explicit/testable conditions — approved?
