# Batch 6B — Mitigation Manifest (documented count, pre-execution)

> **Purpose:** Derive the *authoritative* set of unique mitigations **from the
> closed `CORE_PROBLEMS.md` §3**, not from the deprecated `problems_matrix.json`
> (whose 61 = 22 records × 3 modes includes the mode-specific duplication the
> design explicitly collapsed). The `strict` validator's `nmit == 61` guard is a
> stale artifact of that raw count; this manifest replaces it with a count
> **derived from the closed document**.
>
> **This is a validator-completeness correction, NOT a schema change and NOT a
> relaxation of strict.** No schema edits, no new core problems, no duplication.
>
> Every row below is traceable to a `CORE_PROBLEMS.md` §3.x "Mitigations" bullet.
> A mitigation serving N problems is **one** row with N `problem_mitigation_relations`
> (many-to-many), never N mitigation rows.

## Legend

- **relation_type** (per problem) — from `CORE_PROBLEMS.md` §2.4 taxonomy:
  `mitigates · conditionally_mitigates · reduces_impact · detects ·
  provides_assurance · prevents_future_occurrence · introduces · worsens · conflicts_with`
- **lifecycle** (proposed tag, needs confirmation):
  - `active` — concrete mitigation that avoids/reduces the problem within MVP scope
  - `conditional` — only helps under specific conditions (returning/repeat connections, etc.)
  - `future_scope` — out of MVP (QUIC, satellite, research-stage)
  - `knowledge_only` — advisory/assurance/detection that does **not** repair the fault

---

## A. Already migrated (10) — verify relations only

| # | mitigation_id | name | problems served (relation) | status | source | lifecycle |
|--|---------------|------|----------------------------|--------|--------|-----------|
| 1 | M-SINGLE-HYBRID-GROUP | Single standardized hybrid group (X25519MLKEM768) | C14: mitigates | ietf_draft | draft-ietf-tls-mlkem | active |
| 2 | M-AVOID-MULTIPLE-KEYSHARES | Avoid multiple speculative key shares | C14: mitigates | industry_practice | Cloudflare/AWS guidance | active |
| 3 | M-PMTUD-MSS | Path MTU Discovery + TCP MSS tuning | C14: reduces_impact | industry_practice | Operational practice | active |
| 4 | M-GREASE | GREASE for unknown extension values | C2: detects, prevents_future_occurrence; C1: detects, prevents_future_occurrence | rfc | RFC 8701 | knowledge_only |
| 5 | M-STAGED-ROLLOUT | Staged rollout w/ telemetry failure detection | C2: detects, reduces_impact; C1: detects, reduces_impact; **C12: reduces_impact** (DP1 merge) | industry_practice | Industry practice | active |
| 6 | M-CONTROLLED-FALLBACK | Controlled fallback policy (no silent downgrade) | C2: reduces_impact | industry_practice | Industry practice | active |
| 7 | M-CLIENTHELLO-PADDING | ClientHello Padding Extension | C13: conditionally_mitigates | rfc | RFC 7685 | conditional |
| 8 | M-CLASSICAL-CERT-TRANSITION | Maintain classical (RSA/ECDSA) cert in transition | C4: mitigates (avoidance) | industry_practice | Industry practice | active |
| 9 | M-CERTIFICATE-COMPRESSION | TLS Certificate Compression | C3: mitigates; C4: conditionally_mitigates; C6: conditionally_mitigates; C7: reduces_impact | rfc | RFC 8879 | conditional |
| 10 | M-CACHED-INFORMATION | TLS Cached Information Extension | C3: conditionally_mitigates; C4: conditionally_mitigates | rfc | RFC 7924 | conditional |

## B. To add in 6B (26 new)

| # | mitigation_id | name | problems served (relation) | status | source | lifecycle |
|--|---------------|------|----------------------------|--------|--------|-----------|
| 11 | M-RESTRICT-PQONLY-INTERNAL | Restrict PQ-only to internal/controlled envs | C2: mitigates (avoidance, PQ-only) | industry_practice | Industry practice | active |
| 12 | M-HYBRID-FALLBACK-POLICY | Hybrid fallback server policy (advertise both groups) | C2: reduces_impact (PQ-only) | ietf_draft | IETF hybrid KEX | active |
| 13 | M-HYBRID-MODE-TRANSITION | Use hybrid mode during transition (restore classical hedge) | C11: mitigates | ietf_draft | IETF hybrid KEX rationale | active |
| 14 | M-NIST-ACVP | NIST ACVP validation testing | C11: provides_assurance | industry_practice | NIST ACVP | knowledge_only |
| 15 | M-MIDDLEBOX-COMPAT-MODE | Middlebox Compatibility Mode (fake session_id + CCS) | C1: mitigates | rfc | RFC 8446 App. D.4 | active |
| 16 | M-CERT-CHAIN-MINIMIZATION | Certificate Chain Minimization | C3: mitigates | industry_practice | Industry practice | active |
| 17 | M-MERKLE-TREE-CERTS | Merkle Tree Certificates | C4: reduces_impact | research_draft | Research / Draft | future_scope |
| 18 | M-SHORT-LIVED-CERTS | Short-lived certificates (no OCSP) | C4: reduces_impact | industry_practice | Industry practice | active |
| 19 | M-SESSION-RESUMPTION | Session Resumption (PSK) | C5: conditionally_mitigates; C7: conditionally_mitigates | rfc | RFC 8446 §2.2 | conditional |
| 20 | M-0RTT-EARLY-DATA | 0-RTT Early Data | C5: reduces_impact; **C9: introduces** | rfc | RFC 8446 §2.3 | conditional |
| 21 | M-EDGE-TERMINATION | CDN / Edge Termination | C5: reduces_impact; C7: reduces_impact | industry_practice | Industry practice | active |
| 22 | M-QUIC-TRANSPORT | QUIC transport | C5: conditionally_mitigates; C7: conditionally_mitigates | rfc | RFC 9000 | future_scope |
| 23 | M-SATELLITE-EDGE | Satellite-local Edge Termination (edge subtype) | C5: reduces_impact | research_draft | Research / Industry | future_scope |
| 24 | M-QUIC-RETRY-TOKEN | QUIC Retry / Address Validation Token | C6: mitigates; **C5: worsens** (adds RTT) | rfc | RFC 9000 §8 | future_scope |
| 25 | M-PADDED-QUIC-INITIAL | Client sends padded QUIC Initial | C6: reduces_impact | industry_practice | Industry practice | future_scope |
| 26 | M-TCP-IW10 | Tuned TCP Initial Congestion Window (IW10) | C7: reduces_impact | rfc | RFC 6928 | active |
| 27 | M-OPTIMIZED-MLKEM-LIBS | Optimized ML-KEM libraries (compute) | C8: mitigates | industry_practice | OpenSSL 3.5 / s2n-tls / OQS | active |
| 28 | M-CPU-ACCEL | CPU instruction-set acceleration (AVX2, NEON, SHA-ext) | C8: reduces_impact | industry_practice | Industry practice | active |
| 29 | M-ANTIREPLAY-TICKETS | Server-side anti-replay (single-use tickets) | C9: mitigates | rfc | RFC 8446 §8 | active |
| 30 | M-APP-IDEMPOTENCY | Application-layer idempotency enforcement | C9: mitigates, prevents_future_occurrence | industry_practice | Industry practice | active |
| 31 | M-IETF-HYBRID-COMBINER | IETF Hybrid KEX construction (concatenation combiner) | C10: mitigates | ietf_draft | IETF hybrid KEX | active |
| 32 | M-IANA-HYBRID-GROUPS | IANA-assigned named hybrid groups | C10: provides_assurance | ietf_draft | IANA TLS registry | knowledge_only |
| 33 | M-OPENSSL35-BASELINE | OpenSSL 3.5 LTS production PQ baseline | C12: reduces_impact, provides_assurance | industry_practice | OpenSSL 3.5 docs | active |
| 34 | M-S2N-TLS | AWS s2n-tls with ML-KEM production support | C12: reduces_impact | industry_practice | s2n-tls docs | active |
| 35 | M-OQS-PROVIDER | OQS-Provider + OpenSSL (testbeds) | C12: reduces_impact (testbed) | industry_practice | OQS docs | knowledge_only |
| ~~36~~ | ~~M-STAGED-INTERNAL-DEPLOY~~ | **DP1: MERGED into M-STAGED-ROLLOUT** (added C12: reduces_impact to row 5) — not a separate mitigation | — | — | — |

---

## C. Decision points — RESOLVED (approved 2026-06-29)

| DP | Question | Decision |
|----|----------|----------|
| **DP1** | `M-STAGED-INTERNAL-DEPLOY` (C12) vs `M-STAGED-ROLLOUT` (C1/C2): near-duplicate staging concept. | **MERGED** → one mitigation `M-STAGED-ROLLOUT` serving C1/C2 + **C12: reduces_impact**. Prevents a conceptual duplicate. |
| **DP2** | `M-SATELLITE-EDGE` (C5) vs `M-EDGE-TERMINATION` (C5/C7): satellite is "edge subtype". | **KEPT SEPARATE**, lifecycle=future_scope. Doc classifies it as Known Gap / Future Work, not plain CDN — keeping it shows satellite-context awareness without entering MVP as active. |
| **DP3** | `M-OPTIMIZED-MLKEM-LIBS` (C8) vs named libs (C12). | **KEPT BOTH**. C8 = compute cost; C12 = ecosystem/operational maturity. Same software names, different causal problem → not a duplicate. |
| **DP4** | OCSP Stapling (only "worsens C3" in §3.6). | **NOT CREATED** as a mitigation. OCSP stapling is not a size mitigation; it `worsens` C3 (added flight bytes). Stays a relationship/tradeoff note only. |

## D. Final count — LOCKED at 35

- **Unique mitigations: 35** (10 existing + 25 new), every one traceable to `CORE_PROBLEMS.md` §3.
  (36 enumerated − 1 DP1 merge = 35.)
- `strict` invariant corrected: `EXPECT_MITIGATIONS = 35`, replacing the `== 61`
  raw-matrix artifact. This is a **validator-completeness correction**, not a strict
  relaxation and not a schema change. A new guard also rejects any mitigation with
  zero problem relations, so `strict PASS` means "complete & honest", not "hit a number".

## F. Post-review refinements (2026-06-29)

Review caught that lifecycle filtering only worked for QUIC (transport) and
resumption/0-RTT (connection_state); `future_scope`/`testbed` items with an active
relation (`reduces_impact`) leaked into a flat "recommended" list in the first demo.
Resolved **in data, no schema change**:

- **OQS testbed-only** now modelled with capability `CAP-TESTBED-ENV`
  (`capability_type: environment`); `M-OQS-PROVIDER` requires it, so production
  contexts filter it out — no reliance on free-text `condition_note`.
- `future_scope` (Merkle, Satellite) is derivable from `status` (`research_*`);
  `knowledge_only` from `relation_type` (`provides_assurance`/`detects`/`prevents`).
- `database_build/example_recommendation.py` now buckets output:
  **Active / Conditional / Out-of-context / Future-research / Knowledge-assurance /
  Testbed-only** — and uses **CFG-C as the Recommended base, CFG-D as Conditional**
  (CFG-D activates C4). Nothing future/testbed/knowledge appears as plain "active".

## E. "Merged from old source records?" (traceability)

Mode-specific source records that collapsed into a single causal mitigation are
reflected by the **problems served** column (a mitigation serving C5+C7 absorbed
what the old matrix listed once per mode). No mitigation here is a renamed
duplicate of another; overlaps are flagged in §C.
