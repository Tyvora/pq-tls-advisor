# StarShield — Knowledge Base Schema (Data Design)

> **Status:** **CLOSED** — **revision 4** (relational hardening + gate_rules).
> Depends on `design/CORE_PROBLEMS.md` (CLOSED) and
> `design/CONFIGURATION_MATRIX.md` (CLOSED). **Design only — no SQLite, no code.**
>
> Pipeline: **Versioned YAML → validation/compile → SQLite runtime → engine → API/UI.**

---

## 1. Purpose

A normalized relational model of the two closed documents. No composite data in a
column, no polymorphic FKs, no decision/ordering hard-coded in the engine, and
classification + ranking driven by **authored rule rows**, not code.

---

## 2. Four layers + dependency invariant

```
Knowledge ─────┐
               ├──→ Inference ──→ Decision (runtime)
Observation ───┘
```
**Invariant:** runtime entities reference authored ones; no entity references a
runtime entity in a higher layer. `findings → configuration_trials` (Observation),
never a Decision-runtime entity.

| Layer | Tables (R = runtime) |
|-------|----------------------|
| **Knowledge** | problems/claims/mitigations + `mitigation_requirements`; the **generic rule engine** (`signals`, `condition_rules`, `rule_groups`, `rule_conditions`) + its **usages** (`detection_rule_actions`, `detection_rule_candidate_causes`, `problem_handling_rules`, `mitigation_applicability_rules`, `tier_rules`); typed profiles + `configurations`; `gates`, `policies`, `policy_rules`, `policy_preference_rules`; `references` |
| **Observation** | experiments · experimental_variants · evaluation_contexts · experiment_runs · measurement_definitions · measurements · evidence (+ run/measurement links) · **(R)** assessment_runs · **(R)** configuration_trials |
| **Inference (R)** | findings · finding_observations · finding_confidence_bases · finding_candidate_causes |
| **Decision (R)** | gate_results · gate_result_findings · decision_results · decision_reasons · decision_reason_{problem,evidence,policy_rule,finding}_links |

**Typed-value triple** (used everywhere a value is stored): `numeric_value` /
`text_value` / `bool_value` with `CHECK (exactly one non-null)`. No JSON columns.

---

## 3. Provenance

| Provenance | Tables |
|------------|--------|
| **Authored** (YAML) | all Knowledge tables |
| **Imported** (lab JSON) | experiments, experimental_variants, evaluation_contexts, experiment_runs, measurement_definitions, measurements, evidence (+ links) |
| **Runtime** | assessment_runs, configuration_trials, all Inference + Decision |

> Standards/literature support → `references` + `*_reference_links`, **never** the
> `evidence` table. `evidence.kind ∈ {direct, fault_injection, indirect}`.

---

## 4. Knowledge Layer

### 4.1 Problems, claims, mitigations
| Entity | PK | Key fields | FK |
|--------|----|-----------|-----|
| `problem_families` | `family_id` | name, description | — |
| `source_records` | `source_id` | original_title, deployment_mode, citation | — |
| `core_problems` | `problem_id` | title, root_cause, tls_location, display_summary | `family_id` |
| `core_problem_sources` | (`problem_id`,`source_id`) | — | M:N |
| `problem_claims` | `claim_id` | claim_text, **claim_status** (`supported`/`unsupported`/`future_hypothesis`), detectability, evidence_level | `problem_id` |
| `mitigations` | `mitigation_id` | name, status, citation | — |
| `problem_mitigation_relations` | `pmr_id` | **relation_type** (§7.1) | `mitigation_id`,`problem_id` — **M:N, reads "mitigation _type_ problem"** |
| `capabilities` | `capability_id` | name, capability_type, description | — |
| `mitigation_capability_requirements` | (`mitigation_id`,`capability_id`) | — | M:N |
| `mitigation_transport_requirements` | (`mitigation_id`,`transport_profile_id`) | — | M:N |
| `mitigation_connection_state_requirements` | (`mitigation_id`,`connection_state`) | — | — |
| `mitigation_mitigation_requirements` | (`mitigation_id`,`required_mitigation_id`) | — | M:N self |
| `problem_problem_relations` | `ppr_id` | relation_type (`worsens`/`precondition`/`conflicts_with`), note | `from_problem_id`,`to_problem_id` |
| `references` | `ref_id` | kind, citation, url | — |

`requires` is **removed** from the relation enum → modelled as **four typed
requirement tables** (no polymorphic `target_ref`): `mitigation_capability_requirements`,
`mitigation_transport_requirements`, `mitigation_connection_state_requirements`,
`mitigation_mitigation_requirements`. Capabilities are first-class rows in
`capabilities` (e.g. `SUPPORTS_MLKEM768`, `SUPPORTS_MLDSA65`,
`SUPPORTS_CERTIFICATE_COMPRESSION`, `SUPPORTS_SESSION_TICKETS`,
`SUPPORTS_QUIC_RETRY`) with a `capability_type`, so a requirement is never free text.

**Claim integrity (validator-enforced):**
- `unsupported` → `evidence_level = none`, no positive detectability used.
- `supported` → must have an `evidence_claim_link` **or** `reference_claim_link`.
- `future_hypothesis` → may **not** be cited as a basis for a Gate or Tier decision.

### 4.2 Generic rule engine (NOT everything is a detection rule)
| Entity | PK | Key fields | FK |
|--------|----|-----------|-----|
| `signals` | `signal_id` (`large_handshake_success`, `kex.is_hybrid`) | name, value_type, description | — |
| `condition_rules` | `rule_id` | **rule_scope** (`detection`/`applicability`/`handling`/`tier`/`policy_pref`/`gate`), enabled | — |
| `rule_groups` | `group_id` | logic (`AND`/`OR`) | `rule_id`,`parent_group_id` (nullable self) |
| `rule_conditions` | `condition_id` | **operator** (`eq`/`ne`/`gt`/`gte`/`lt`/`lte`/`exists`), typed-value triple, `comparison_signal_id` (nullable, signal-vs-signal) | `group_id`,`signal_id` |

A rule like `kex.is_hybrid == true` is a `condition_rules` row with
`rule_scope=applicability` — it produces **no** finding.

### 4.3 Rule usages (all point at `condition_rules`, not at each other)
| Entity | PK | Key fields | FK |
|--------|----|-----------|-----|
| `detection_rule_actions` | `rule_id` | finding_type, default_confidence | `rule_id`→condition_rules (`scope=detection`) |
| `detection_rule_confidence_bases` | (`rule_id`,`basis_type`) | — | → condition_rules |
| `detection_rule_candidate_causes` | `drcc_id` | role (`candidate`) | `rule_id`→condition_rules, `problem_id` — M:N |
| `problem_handling_rules` | `handling_rule_id` | **effect** (`exclude`/`penalize`/`advise`/`ignore`), priority, reason_template | `problem_id`,`policy_id`,`condition_rule_id`→condition_rules |
| `mitigation_applicability_rules` | `mar_id` | — | `mitigation_id`,`condition_rule_id`→condition_rules (`scope=applicability`) |
| `tier_rules` | `tier_rule_id` | tier, order_index | `policy_id`,`condition_rule_id`→condition_rules |
| `gate_rules` | `gate_rule_id` | **on_true_status** / **on_false_status** (gate_status), **eligibility_effect** (`reject`), rejection_reason_code, next_action | `gate_id`→gates, `condition_rule_id`→condition_rules (`scope=gate`) |

### 4.4 Typed configuration profiles (no EAV)
| Entity | PK | Key fields |
|--------|----|-----------|
| `kex_profiles` | `kex_profile_id` | name, is_pq, is_hybrid, **kex_class** (`classical`/`hybrid`/`pq_only`) |
| `auth_profiles` | `auth_profile_id` | name, is_pq, algorithm, role (`baseline`/`stress_variant`) |
| `certificate_profiles` | `certificate_profile_id` | name, chain_depth |
| `transport_profiles` | `transport_profile_id` | name |
| `configurations` | `config_id` | role, resumption_policy + 4 profile FKs |
| `configuration_problem_applicability` | `cpa_id` | applicability | `config_id`,`problem_id` — M:N |

### 4.5 Gates, policies, executable preferences
| Entity | PK | Key fields | FK |
|--------|----|-----------|-----|
| `gates` | `gate_id` | name, question, order_index | — |
| `policies` | `policy_id` | name, description | — |
| `policy_rules` | `policy_rule_id` | kind (`constraint`), rule_text *(display)*, order_index | `policy_id`,`condition_rule_id` (nullable, executable) |
| `policy_preference_rules` | `preference_rule_id` | **dimension**, **preferred_value**, **less_preferred_value**, priority | `policy_id`,`condition_rule_id` (nullable) |

`policy_preference_rules` is the **executable** source of ordering (e.g.
`dimension=kex_class, preferred=hybrid, less_preferred=pq_only`); `rule_text` is
display only and never the source of truth.

---

## 5. Observation Layer

| Entity | PK | Key fields | FK |
|--------|----|-----------|-----|
| `experiments` | `experiment_id` | name, description | — |
| `experimental_variants` | `variant_id` | description | 4 typed **nullable** profile FKs |
| `evaluation_contexts` | `context_id` | mtu, rtt_ms, packet_loss_pct · **UNIQUE(mtu,rtt_ms,packet_loss_pct)** | — |
| `experiment_runs` | `run_id` | timestamp, docker_image, iterations | `experiment_id`,`variant_id`,`context_id` |
| `measurement_definitions` | `metric_id` | name, value_type, canonical_unit, description | — |
| `measurements` | `measurement_id` | typed-value triple | `run_id`,`metric_id` |
| `evidence` | `evidence_id` | kind, headline, source_path | — |
| `evidence_run_links` | (`evidence_id`,`run_id`) | — | M:N |
| `evidence_measurement_links` | (`evidence_id`,`measurement_id`) | — | M:N |
| **(R)** `assessment_runs` | `assessment_run_id` | **started_at, completed_at, engine_version, lab_version, status** | `context_id` |
| **(R)** `configuration_trials` | `trial_id` | connection_state (`full`/`resumed`) | `assessment_run_id`,`config_id` |

`evidence` now links to **many** runs/measurements (e.g. C7 evidence spans the
0/1/5 % loss runs), not a single `run_id`. `assessment_runs` has explicit columns,
not a `metadata` blob.

---

## 6. Inference & Decision (runtime)

### 6.1 Inference
| Entity | PK | Key fields | FK |
|--------|----|-----------|-----|
| `findings` | `finding_id` | finding_type, confidence | `trial_id`,`rule_id` |
| `finding_observations` | `obs_id` | typed-value triple | `finding_id`,`signal_id` |
| `finding_confidence_bases` | (`finding_id`,`basis_type`) | — | — |
| `finding_candidate_causes` | `fcc_id` | role, validation_confidence | `finding_id`,`problem_id` — M:N |

### 6.2 Decision
| Entity | PK | Key fields | FK |
|--------|----|-----------|-----|
| `gate_results` | `gate_result_id` | **status** (`passed`/`failed`/`not_run`/`not_applicable`/`error`), reason | `trial_id`,`gate_id` |
| `gate_result_findings` | (`gate_result_id`,`finding_id`) | — | M:N |
| `decision_results` | `decision_id` | **eligibility_status** (`viable`/`rejected`), **tier** (`recommended`/`conditional`/`baseline`/NULL), rejection_reason_code | `trial_id`,`policy_id` |
| `decision_reasons` | `reason_id` | reason_text | `decision_id` |
| `decision_reason_{problem,evidence,policy_rule,finding}_links` | composite | — | M:N each |

`eligibility_status` (viable/rejected) is separate from `tier` (NULL when rejected).

---

## 7. Relationships

### 7.1 `relation_type` enum (mitigation → problem; direction fixed)
Each row reads **"mitigation _relation_type_ problem"**:
`mitigates` · `conditionally_mitigates` · `reduces_impact` · `detects` ·
`provides_assurance` · `prevents_future_occurrence` · `introduces` · `worsens` ·
`conflicts_with`
(`requires` removed → `mitigation_requirements`.)

Examples: `0-RTT introduces C9` · `Cert-Compression conditionally_mitigates C4` ·
`GREASE detects C2`.

### 7.2 Evidence/reference links — separate junctions (FK-enforceable)
`evidence_claim_links` (primary) · `evidence_finding_links` ·
`evidence_mitigation_links` · `reference_claim_links` ·
`reference_mitigation_links` · `reference_policy_rule_links` ·
`evidence_run_links` · `evidence_measurement_links`.

---

## 8. The decision is computed, never stored

No `is_recommended` flag, **and no hard-coded ordering**: tiering reads
`tier_rules` (gate viability) + `policy_preference_rules` (ranking). The same
config can be `viable/recommended` in one context and `rejected` in another.

---

## 9. Build pipeline & validations

```
knowledge/*.yaml  ──build_kb.py──▶  SQLite runtime
```
Validator enforces, among others:
- FK integrity (no polymorphic targets); `relation_type` ∈ enum.
- typed-value triple CHECK (exactly one of numeric/text/bool) on
  `measurements`, `rule_conditions`, `finding_observations`.
- **`rule_conditions`**: exactly one comparison source — a typed literal **XOR**
  `comparison_signal_id`; `operator = exists` → **neither**.
- **`experimental_variants`**: at least one profile FK non-null (no subjectless
  variant); discourage duplicate profile-FK sets (mind SQLite NULL semantics).
- **`decision_results`**: `eligibility_status = rejected` ⇒ `tier IS NULL`;
  `eligibility_status = viable` ⇒ `tier IS NOT NULL`.
- `condition_rules.rule_scope` matches its usage table.
- claim integrity rules (§4.1).
- `configuration_problem_applicability` = 14 × 6 cells.
- every `policy_preference_rules.dimension` resolves to a real config attribute.

---

## 10. Validation cases

### 10.1 C4 — two claims, different evidence levels
```yaml
problem_claims:
  - { claim_id: CL-C4-1, problem_id: C4, claim_status: supported, detectability: measured,            evidence_level: direct }
  - { claim_id: CL-C4-2, problem_id: C4, claim_status: supported, detectability: externally_verified, evidence_level: standards }
  - { claim_id: CL-C4-3, problem_id: C4, claim_status: unsupported, evidence_level: none }
evidence_claim_links:  [ { claim_id: CL-C4-1, evidence_id: EV-CERT } ]
reference_claim_links: [ { claim_id: CL-C4-2, ref_id: REF-FIPS204 } ]
```
EV-CERT supports CL-C4-1 only; CL-C4-2 rests on a standards reference; CL-C4-3 is
`unsupported / none`. Validator passes (supported claims each have a link). ✓

### 10.2 Finding `large_clienthello_interference` — generic rule + authored candidates
```yaml
condition_rules:  [ { rule_id: R-LCH, rule_scope: detection, enabled: true } ]
rule_groups:      [ { group_id: G1, rule_id: R-LCH, logic: AND, parent_group_id: null } ]
rule_conditions:  [ { group_id: G1, signal_id: classical_handshake_success, operator: eq, bool_value: true },
                    { group_id: G1, signal_id: large_handshake_success,     operator: eq, bool_value: false } ]
detection_rule_actions:          [ { rule_id: R-LCH, finding_type: suspected_large_clienthello_interference, default_confidence: medium } ]
detection_rule_candidate_causes: [ { rule_id: R-LCH, problem_id: C2, role: candidate },
                                   { rule_id: R-LCH, problem_id: C13, role: candidate } ]
```
Runtime: `findings(F-001, rule_id=R-LCH, confidence=medium)`;
`finding_candidate_causes` C2(candidate), C13(candidate). ✓
*Expected after the planned fault experiment (NOT yet run):* an additional
`C13(ground_truth_validated)` row. Today C13 is a `future_hypothesis` with no
evidence — the KB does not assert it.

### 10.3 Rejected decision — eligibility=rejected, tier=NULL
```
gate_results:    { GR-1, trial_id: T-C, gate_id: G3, status: failed, reason: large_clienthello_failed }
gate_result_findings: { GR-1 → F-001 }
decision_results:{ D-C, trial_id: T-C, policy_id: balanced, eligibility_status: rejected, tier: NULL,
                   rejection_reason_code: compatibility_gate_failed }
```
✓ (rejected is a status, not a tier).

### 10.4 Balanced ranks CFG-C above CFG-E — rows only, no engine hard-coding
```yaml
policy_preference_rules:
  - { preference_rule_id: PP-1, policy_id: balanced, dimension: kex_class,
      preferred_value: hybrid, less_preferred_value: pq_only, priority: 20 }
  - { preference_rule_id: PP-2, policy_id: balanced, dimension: auth_profile,
      preferred_value: RSA_2048, less_preferred_value: MLDSA_65,
      condition_rule_id: CR-PQ-AUTH-NOT-REQUIRED, priority: 30 }
```
Engine reads each viable config's `kex_class` (from `kex_profiles`): **CFG-C =
hybrid**, **CFG-E = pq_only**. PP-1 (`hybrid` > `pq_only`) ranks **CFG-C above
CFG-E** — purely from `policy_preference_rules`, no condition in code. ✓

---

## 11. Sign-off resolution

| Q | Decision |
|---|----------|
| Q1 entities complete | **Yes**, after generic `condition_rules`, `policy_preference_rules`, `mitigation_requirements`, evidence multi-run links, typed values everywhere. |
| Q2 polymorphic evidence_links | **No** — separate junctions. |
| Q3 structured conditions | **Yes** — compiled into `rule_groups`/`rule_conditions` with typed values + operator enum. |
| Q4 authored/imported/runtime | **Adopted**; evidence (empirical) vs references (standards/literature) separated. |
| Component-based mitigation rules | **Yes** (`mitigation_applicability_rules` → `condition_rules`). |
| Shared `evaluation_contexts` | **Yes**, with `UNIQUE(mtu,rtt_ms,packet_loss_pct)`. |
| Standards/literature outside evidence | **Yes**. |

All fixes applied: generic `condition_rules`, executable `policy_preference_rules`,
multi-run evidence links, typed values + no `metadata` blob, fixed mitigation→problem
direction, and the final blocking fix — `mitigation_requirements.target_ref`
replaced by four typed requirement tables + first-class `capabilities`; plus the
three CHECK constraints (rule_conditions comparison source, experimental_variants
subject, decision_results eligibility↔tier).

**KNOWLEDGE_BASE_SCHEMA.md — CLOSED.**

```
CORE_PROBLEMS.md         CLOSED
CONFIGURATION_MATRIX.md  CLOSED
KNOWLEDGE_BASE_SCHEMA.md CLOSED
```

Next: write `knowledge/*.yaml` in **validation batches** (not 61 mitigations at
once): (1) enums + profiles + 6 configurations; (2) C4/C14/C2/C13 with claims +
evidence + references; (3) one detection rule + Balanced policy; (4) run validator
on the four cases; (5) remaining C1–C14; (6) all 61 mitigations + relations.
