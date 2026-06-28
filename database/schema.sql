-- StarShield Knowledge Base — SQLite schema (authored tables).
-- Built from knowledge/*.yaml by build_kb.py. Enforces PKs, FKs, and the
-- typed-value CHECK on rule_conditions. Enable PRAGMA foreign_keys = ON.

-- ---------- Knowledge: problems / claims / mitigations ----------
CREATE TABLE problem_families (
  family_id   TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  description TEXT
);

CREATE TABLE source_records (
  source_id       TEXT PRIMARY KEY,
  original_title  TEXT NOT NULL,
  deployment_mode TEXT NOT NULL,
  citation        TEXT
);

CREATE TABLE core_problems (
  problem_id      TEXT PRIMARY KEY,
  title           TEXT NOT NULL,
  family_id       TEXT NOT NULL REFERENCES problem_families(family_id),
  tls_location    TEXT,
  root_cause      TEXT,
  display_summary TEXT
);

CREATE TABLE core_problem_sources (
  problem_id    TEXT NOT NULL REFERENCES core_problems(problem_id),
  source_id     TEXT NOT NULL REFERENCES source_records(source_id),
  source_aspect TEXT NOT NULL,   -- which aspect of the source maps here (split sources)
  mapping_note  TEXT,
  PRIMARY KEY (problem_id, source_id)
);

CREATE TABLE problem_claims (
  claim_id       TEXT PRIMARY KEY,
  problem_id     TEXT NOT NULL REFERENCES core_problems(problem_id),
  claim_status   TEXT NOT NULL CHECK (claim_status IN ('supported','unsupported','future_hypothesis')),
  detectability  TEXT,
  evidence_level TEXT,
  claim_text     TEXT NOT NULL
);

CREATE TABLE mitigations (
  mitigation_id TEXT PRIMARY KEY,
  name          TEXT NOT NULL,
  status        TEXT NOT NULL,
  citation      TEXT
);

CREATE TABLE problem_mitigation_relations (
  pmr_id         TEXT PRIMARY KEY,
  mitigation_id  TEXT NOT NULL REFERENCES mitigations(mitigation_id),
  problem_id     TEXT NOT NULL REFERENCES core_problems(problem_id),
  relation_type  TEXT NOT NULL,
  condition_note TEXT
);

CREATE TABLE problem_problem_relations (
  ppr_id          TEXT PRIMARY KEY,
  from_problem_id TEXT NOT NULL REFERENCES core_problems(problem_id),
  to_problem_id   TEXT NOT NULL REFERENCES core_problems(problem_id),
  relation_type   TEXT NOT NULL,
  status          TEXT,
  note            TEXT
);

CREATE TABLE "references" (
  ref_id   TEXT PRIMARY KEY,
  kind     TEXT NOT NULL,
  citation TEXT NOT NULL,
  url      TEXT
);

CREATE TABLE reference_claim_links (
  ref_id   TEXT NOT NULL REFERENCES "references"(ref_id),
  claim_id TEXT NOT NULL REFERENCES problem_claims(claim_id),
  PRIMARY KEY (ref_id, claim_id)
);

-- ---------- Observation: evidence ----------
CREATE TABLE evidence (
  evidence_id TEXT PRIMARY KEY,
  kind        TEXT NOT NULL CHECK (kind IN ('direct','fault_injection','indirect')),
  headline    TEXT NOT NULL,
  source_path TEXT NOT NULL
);

CREATE TABLE evidence_claim_links (
  evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
  claim_id    TEXT NOT NULL REFERENCES problem_claims(claim_id),
  PRIMARY KEY (evidence_id, claim_id)
);

-- ---------- Decision (static): profiles + configurations ----------
CREATE TABLE kex_profiles (
  kex_profile_id TEXT PRIMARY KEY,
  name           TEXT NOT NULL,
  is_pq          INTEGER NOT NULL,
  is_hybrid      INTEGER NOT NULL,
  kex_class      TEXT NOT NULL CHECK (kex_class IN ('classical','hybrid','pq_only'))
);

CREATE TABLE auth_profiles (
  auth_profile_id TEXT PRIMARY KEY,
  name            TEXT NOT NULL,
  is_pq           INTEGER NOT NULL,
  algorithm       TEXT NOT NULL,
  role            TEXT NOT NULL CHECK (role IN ('baseline','stress_variant'))
);

CREATE TABLE certificate_profiles (
  certificate_profile_id TEXT PRIMARY KEY,
  name                   TEXT NOT NULL,
  chain_depth            INTEGER NOT NULL
);

CREATE TABLE transport_profiles (
  transport_profile_id TEXT PRIMARY KEY,
  name                 TEXT NOT NULL
);

CREATE TABLE configurations (
  config_id              TEXT PRIMARY KEY,
  role                   TEXT,
  resumption_policy      TEXT NOT NULL,
  kex_profile_id         TEXT NOT NULL REFERENCES kex_profiles(kex_profile_id),
  auth_profile_id        TEXT NOT NULL REFERENCES auth_profiles(auth_profile_id),
  certificate_profile_id TEXT NOT NULL REFERENCES certificate_profiles(certificate_profile_id),
  transport_profile_id   TEXT NOT NULL REFERENCES transport_profiles(transport_profile_id)
);

-- ---------- Knowledge: generic rule engine ----------
CREATE TABLE signals (
  signal_id   TEXT PRIMARY KEY,
  value_type  TEXT NOT NULL CHECK (value_type IN ('numeric','text','boolean')),
  description TEXT
);

CREATE TABLE condition_rules (
  rule_id    TEXT PRIMARY KEY,
  rule_scope TEXT NOT NULL CHECK (rule_scope IN ('detection','applicability','handling','tier','policy_pref','gate')),
  enabled    INTEGER NOT NULL
);

CREATE TABLE rule_groups (
  group_id        TEXT PRIMARY KEY,
  rule_id         TEXT NOT NULL REFERENCES condition_rules(rule_id),
  logic           TEXT NOT NULL CHECK (logic IN ('AND','OR')),
  parent_group_id TEXT REFERENCES rule_groups(group_id)
);

CREATE TABLE rule_conditions (
  condition_id        TEXT PRIMARY KEY,
  group_id            TEXT NOT NULL REFERENCES rule_groups(group_id),
  signal_id           TEXT NOT NULL REFERENCES signals(signal_id),
  operator            TEXT NOT NULL CHECK (operator IN ('eq','ne','gt','gte','lt','lte','exists')),
  numeric_value       REAL,
  text_value          TEXT,
  bool_value          INTEGER,
  comparison_signal_id TEXT REFERENCES signals(signal_id),
  -- exactly one comparison source, OR none when operator = exists
  CHECK (
    (operator = 'exists'
       AND numeric_value IS NULL AND text_value IS NULL AND bool_value IS NULL AND comparison_signal_id IS NULL)
    OR
    (operator <> 'exists'
       AND ((numeric_value IS NOT NULL) + (text_value IS NOT NULL) + (bool_value IS NOT NULL) + (comparison_signal_id IS NOT NULL) = 1))
  )
);

CREATE TABLE detection_rule_actions (
  rule_id            TEXT PRIMARY KEY REFERENCES condition_rules(rule_id),
  finding_type       TEXT NOT NULL,
  default_confidence TEXT NOT NULL CHECK (default_confidence IN ('high','medium','low'))
);

CREATE TABLE detection_rule_confidence_bases (
  rule_id    TEXT NOT NULL REFERENCES condition_rules(rule_id),
  basis_type TEXT NOT NULL,
  PRIMARY KEY (rule_id, basis_type)
);

CREATE TABLE detection_rule_candidate_causes (
  drcc_id    TEXT,
  rule_id    TEXT NOT NULL REFERENCES condition_rules(rule_id),
  problem_id TEXT NOT NULL REFERENCES core_problems(problem_id),
  role       TEXT NOT NULL CHECK (role IN ('candidate','ground_truth_validated')),
  PRIMARY KEY (rule_id, problem_id, role)
);

-- ---------- Decision (static): gates, policy, tiers ----------
CREATE TABLE gates (
  gate_id     TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  question    TEXT NOT NULL,
  order_index INTEGER NOT NULL
);

CREATE TABLE gate_rules (
  gate_rule_id          TEXT PRIMARY KEY,
  gate_id               TEXT NOT NULL REFERENCES gates(gate_id),
  condition_rule_id     TEXT NOT NULL REFERENCES condition_rules(rule_id),
  on_true_status        TEXT NOT NULL CHECK (on_true_status IN ('passed','failed','not_run','not_applicable','error')),
  on_false_status       TEXT NOT NULL CHECK (on_false_status IN ('passed','failed','not_run','not_applicable','error')),
  eligibility_effect    TEXT NOT NULL CHECK (eligibility_effect IN ('reject')),
  rejection_reason_code TEXT NOT NULL,
  next_action           TEXT NOT NULL
);

CREATE TABLE policies (
  policy_id   TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  description TEXT
);

CREATE TABLE policy_rules (
  policy_rule_id    TEXT PRIMARY KEY,
  policy_id         TEXT NOT NULL REFERENCES policies(policy_id),
  kind              TEXT NOT NULL CHECK (kind IN ('constraint')),
  rule_text         TEXT NOT NULL,
  order_index       INTEGER NOT NULL,
  condition_rule_id TEXT REFERENCES condition_rules(rule_id)
);

CREATE TABLE policy_preference_rules (
  preference_rule_id  TEXT PRIMARY KEY,
  policy_id           TEXT NOT NULL REFERENCES policies(policy_id),
  dimension           TEXT NOT NULL,
  preferred_value     TEXT NOT NULL,
  less_preferred_value TEXT NOT NULL,
  priority            INTEGER NOT NULL,
  condition_rule_id   TEXT REFERENCES condition_rules(rule_id)
);

CREATE TABLE tier_rules (
  tier_rule_id      TEXT PRIMARY KEY,
  policy_id         TEXT NOT NULL REFERENCES policies(policy_id),
  tier              TEXT NOT NULL CHECK (tier IN ('recommended','conditional','baseline')),
  condition_rule_id TEXT NOT NULL REFERENCES condition_rules(rule_id),
  order_index       INTEGER NOT NULL
);

-- ========================================================================
-- Remaining closed-schema tables (receive Batch 5/6 + runtime data).
-- ========================================================================

-- ---------- Knowledge: capabilities & mitigation requirements ----------
CREATE TABLE capabilities (
  capability_id   TEXT PRIMARY KEY,
  name            TEXT NOT NULL,
  capability_type TEXT NOT NULL,
  description     TEXT
);
CREATE TABLE mitigation_capability_requirements (
  mitigation_id TEXT NOT NULL REFERENCES mitigations(mitigation_id),
  capability_id TEXT NOT NULL REFERENCES capabilities(capability_id),
  PRIMARY KEY (mitigation_id, capability_id)
);
CREATE TABLE mitigation_transport_requirements (
  mitigation_id        TEXT NOT NULL REFERENCES mitigations(mitigation_id),
  transport_profile_id TEXT NOT NULL REFERENCES transport_profiles(transport_profile_id),
  PRIMARY KEY (mitigation_id, transport_profile_id)
);
CREATE TABLE mitigation_connection_state_requirements (
  mitigation_id    TEXT NOT NULL REFERENCES mitigations(mitigation_id),
  connection_state TEXT NOT NULL CHECK (connection_state IN ('full','resumed')),
  PRIMARY KEY (mitigation_id, connection_state)
);
CREATE TABLE mitigation_mitigation_requirements (
  mitigation_id          TEXT NOT NULL REFERENCES mitigations(mitigation_id),
  required_mitigation_id TEXT NOT NULL REFERENCES mitigations(mitigation_id),
  PRIMARY KEY (mitigation_id, required_mitigation_id)
);
CREATE TABLE mitigation_applicability_rules (
  mar_id            TEXT PRIMARY KEY,
  mitigation_id     TEXT NOT NULL REFERENCES mitigations(mitigation_id),
  condition_rule_id TEXT NOT NULL REFERENCES condition_rules(rule_id)
);

-- ---------- Knowledge: conditional problem handling ----------
CREATE TABLE problem_handling_rules (
  handling_rule_id  TEXT PRIMARY KEY,
  problem_id        TEXT NOT NULL REFERENCES core_problems(problem_id),
  policy_id         TEXT NOT NULL REFERENCES policies(policy_id),
  condition_rule_id TEXT NOT NULL REFERENCES condition_rules(rule_id),
  effect            TEXT NOT NULL CHECK (effect IN ('exclude','penalize','advise','ignore')),
  priority          INTEGER NOT NULL,
  reason_template   TEXT
);

-- ---------- Decision (static): config x problem applicability ----------
CREATE TABLE configuration_problem_applicability (
  cpa_id        TEXT PRIMARY KEY,
  config_id     TEXT NOT NULL REFERENCES configurations(config_id),
  problem_id    TEXT NOT NULL REFERENCES core_problems(problem_id),
  applicability TEXT NOT NULL CHECK (applicability IN ('applies','minimal','na','not_evaluated')),
  UNIQUE (config_id, problem_id)
);

-- ---------- reference / evidence links (mitigation / policy_rule) ----------
CREATE TABLE reference_mitigation_links (
  ref_id        TEXT NOT NULL REFERENCES "references"(ref_id),
  mitigation_id TEXT NOT NULL REFERENCES mitigations(mitigation_id),
  PRIMARY KEY (ref_id, mitigation_id)
);
CREATE TABLE reference_policy_rule_links (
  ref_id         TEXT NOT NULL REFERENCES "references"(ref_id),
  policy_rule_id TEXT NOT NULL REFERENCES policy_rules(policy_rule_id),
  PRIMARY KEY (ref_id, policy_rule_id)
);
CREATE TABLE evidence_mitigation_links (
  evidence_id   TEXT NOT NULL REFERENCES evidence(evidence_id),
  mitigation_id TEXT NOT NULL REFERENCES mitigations(mitigation_id),
  PRIMARY KEY (evidence_id, mitigation_id)
);

-- ---------- Observation: experiments / variants / measurements ----------
CREATE TABLE experiments (
  experiment_id TEXT PRIMARY KEY,
  name          TEXT NOT NULL,
  description   TEXT
);
CREATE TABLE experimental_variants (
  variant_id             TEXT PRIMARY KEY,
  description            TEXT,
  kex_profile_id         TEXT REFERENCES kex_profiles(kex_profile_id),
  auth_profile_id        TEXT REFERENCES auth_profiles(auth_profile_id),
  certificate_profile_id TEXT REFERENCES certificate_profiles(certificate_profile_id),
  transport_profile_id   TEXT REFERENCES transport_profiles(transport_profile_id),
  CHECK (kex_profile_id IS NOT NULL OR auth_profile_id IS NOT NULL
         OR certificate_profile_id IS NOT NULL OR transport_profile_id IS NOT NULL)
);
CREATE TABLE evaluation_contexts (
  context_id      TEXT PRIMARY KEY,
  mtu             INTEGER,
  rtt_ms          INTEGER,
  packet_loss_pct REAL,
  UNIQUE (mtu, rtt_ms, packet_loss_pct)
);
CREATE TABLE experiment_runs (
  run_id        TEXT PRIMARY KEY,
  experiment_id TEXT NOT NULL REFERENCES experiments(experiment_id),
  variant_id    TEXT REFERENCES experimental_variants(variant_id),
  context_id    TEXT REFERENCES evaluation_contexts(context_id),
  timestamp     TEXT,
  docker_image  TEXT,
  iterations    INTEGER
);
CREATE TABLE measurement_definitions (
  metric_id      TEXT PRIMARY KEY,
  name           TEXT NOT NULL,
  value_type     TEXT NOT NULL CHECK (value_type IN ('numeric','text','boolean')),
  canonical_unit TEXT,
  description    TEXT
);
CREATE TABLE measurements (
  measurement_id TEXT PRIMARY KEY,
  run_id         TEXT NOT NULL REFERENCES experiment_runs(run_id),
  metric_id      TEXT NOT NULL REFERENCES measurement_definitions(metric_id),
  numeric_value  REAL,
  text_value     TEXT,
  bool_value     INTEGER,
  CHECK ((numeric_value IS NOT NULL) + (text_value IS NOT NULL) + (bool_value IS NOT NULL) = 1)
);
CREATE TABLE evidence_run_links (
  evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
  run_id      TEXT NOT NULL REFERENCES experiment_runs(run_id),
  PRIMARY KEY (evidence_id, run_id)
);
CREATE TABLE evidence_measurement_links (
  evidence_id    TEXT NOT NULL REFERENCES evidence(evidence_id),
  measurement_id TEXT NOT NULL REFERENCES measurements(measurement_id),
  PRIMARY KEY (evidence_id, measurement_id)
);

-- ---------- Observation (runtime): assessment runs & trials ----------
CREATE TABLE assessment_runs (
  assessment_run_id TEXT PRIMARY KEY,
  context_id        TEXT REFERENCES evaluation_contexts(context_id),
  started_at        TEXT,
  completed_at      TEXT,
  engine_version    TEXT,
  lab_version       TEXT,
  status            TEXT CHECK (status IN ('pending','running','completed','failed'))
);
CREATE TABLE configuration_trials (
  trial_id          TEXT PRIMARY KEY,
  assessment_run_id TEXT NOT NULL REFERENCES assessment_runs(assessment_run_id),
  config_id         TEXT NOT NULL REFERENCES configurations(config_id),
  connection_state  TEXT NOT NULL CHECK (connection_state IN ('full','resumed'))
);

-- ---------- Inference (runtime) ----------
CREATE TABLE findings (
  finding_id   TEXT PRIMARY KEY,
  trial_id     TEXT NOT NULL REFERENCES configuration_trials(trial_id),
  rule_id      TEXT NOT NULL REFERENCES condition_rules(rule_id),
  finding_type TEXT NOT NULL,
  confidence   TEXT NOT NULL CHECK (confidence IN ('high','medium','low'))
);
CREATE TABLE finding_observations (
  obs_id        TEXT PRIMARY KEY,
  finding_id    TEXT NOT NULL REFERENCES findings(finding_id),
  signal_id     TEXT NOT NULL REFERENCES signals(signal_id),
  numeric_value REAL,
  text_value    TEXT,
  bool_value    INTEGER,
  CHECK ((numeric_value IS NOT NULL) + (text_value IS NOT NULL) + (bool_value IS NOT NULL) = 1)
);
CREATE TABLE finding_confidence_bases (
  finding_id TEXT NOT NULL REFERENCES findings(finding_id),
  basis_type TEXT NOT NULL,
  PRIMARY KEY (finding_id, basis_type)
);
CREATE TABLE finding_candidate_causes (
  fcc_id                TEXT PRIMARY KEY,
  finding_id            TEXT NOT NULL REFERENCES findings(finding_id),
  problem_id            TEXT NOT NULL REFERENCES core_problems(problem_id),
  role                  TEXT NOT NULL CHECK (role IN ('candidate','ground_truth_validated')),
  validation_confidence TEXT
);

-- ---------- Decision (runtime) ----------
CREATE TABLE gate_results (
  gate_result_id TEXT PRIMARY KEY,
  trial_id       TEXT NOT NULL REFERENCES configuration_trials(trial_id),
  gate_id        TEXT NOT NULL REFERENCES gates(gate_id),
  status         TEXT NOT NULL CHECK (status IN ('passed','failed','not_run','not_applicable','error')),
  reason         TEXT
);
CREATE TABLE gate_result_findings (
  gate_result_id TEXT NOT NULL REFERENCES gate_results(gate_result_id),
  finding_id     TEXT NOT NULL REFERENCES findings(finding_id),
  PRIMARY KEY (gate_result_id, finding_id)
);
CREATE TABLE evidence_finding_links (
  evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
  finding_id  TEXT NOT NULL REFERENCES findings(finding_id),
  PRIMARY KEY (evidence_id, finding_id)
);
CREATE TABLE decision_results (
  decision_id           TEXT PRIMARY KEY,
  trial_id              TEXT NOT NULL REFERENCES configuration_trials(trial_id),
  policy_id             TEXT NOT NULL REFERENCES policies(policy_id),
  eligibility_status    TEXT NOT NULL CHECK (eligibility_status IN ('viable','rejected')),
  tier                  TEXT CHECK (tier IN ('recommended','conditional','baseline')),
  rejection_reason_code TEXT,
  CHECK ((eligibility_status='rejected' AND tier IS NULL)
         OR (eligibility_status='viable' AND tier IS NOT NULL))
);
CREATE TABLE decision_reasons (
  reason_id   TEXT PRIMARY KEY,
  decision_id TEXT NOT NULL REFERENCES decision_results(decision_id),
  reason_text TEXT NOT NULL
);
CREATE TABLE decision_reason_problem_links (
  reason_id  TEXT NOT NULL REFERENCES decision_reasons(reason_id),
  problem_id TEXT NOT NULL REFERENCES core_problems(problem_id),
  PRIMARY KEY (reason_id, problem_id)
);
CREATE TABLE decision_reason_evidence_links (
  reason_id   TEXT NOT NULL REFERENCES decision_reasons(reason_id),
  evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
  PRIMARY KEY (reason_id, evidence_id)
);
CREATE TABLE decision_reason_policy_rule_links (
  reason_id      TEXT NOT NULL REFERENCES decision_reasons(reason_id),
  policy_rule_id TEXT NOT NULL REFERENCES policy_rules(policy_rule_id),
  PRIMARY KEY (reason_id, policy_rule_id)
);
CREATE TABLE decision_reason_finding_links (
  reason_id  TEXT NOT NULL REFERENCES decision_reasons(reason_id),
  finding_id TEXT NOT NULL REFERENCES findings(finding_id),
  PRIMARY KEY (reason_id, finding_id)
);
