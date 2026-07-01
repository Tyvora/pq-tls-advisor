# starshield-ai-layer

## Purpose
Build and operate the Experimental AI Decision Layer for StarShield.
This skill governs all ML work in this project — what is allowed and what is forbidden.

---

## Inviolable Rules

### 1. Never touch the frozen core
- `engine/` — READ ONLY. Never edit.
- `database/kb.sqlite` — READ ONLY. Never alter schema or data.
- `/api/recommend`, `/api/presets`, `/api/configs` — must keep working identically.

### 2. app/main.py — Protected, not fully read-only
`app/main.py` may be minimally edited ONLY in Phase 2 to add isolated AI endpoints:
- `GET /api/ai/status`
- `POST /api/ai/recommend`
- `POST /api/ai/chat`

Never modify, rename, remove, or break existing endpoints:
- `POST /api/recommend`
- `GET /api/presets`
- `GET /api/configs`

Any change to `app/main.py` must be additive, minimal, and tested.

### 3. Data generation
- Use `engine.decision.recommend()` as the teacher ONLY during training data generation.
- At prediction time, the trained model decides — never call the engine.
- Default: 5000 scenarios. Allow: `python ai_layer/generate_training_data.py --n 10000`

### 4. Model
- Use `sklearn.ensemble.RandomForestClassifier` only.
- Defaults: `n_estimators=300, random_state=42, class_weight="balanced", min_samples_leaf=2`
- Save artifacts to `ai_layer/artifacts/`.

### 5. Labels
Do not train only on `recommended` if richer labels are available.

During training data generation, save:
- `label_config` — the recommended config (CFG-A … CFG-F)
- `label_status` or `verdict` if available from engine output
- `label_combined = label_config + "__" + label_status`

Training rule:
- Prefer `label_combined` if class distribution is usable.
- If `label_combined` is too imbalanced, train on `label_config` and keep status/verdict for explanation.

### 6. Accuracy reporting
Always report: **"Agreement with StarShield decision engine"**

Never report:
- real-world accuracy
- production accuracy
- deployment accuracy

`training_report.json` must include this warning:
> "This measures agreement with the StarShield rule-based decision engine, not real-world deployment accuracy."

### 7. Prediction rule
At prediction time:
- Load `ai_layer/artifacts/starshield_ai.pkl`
- Load `feature_columns.json`
- Extract features from Configuration Hello + KB-derived features
- Predict using the model
- Do NOT call `engine.decision.recommend()`
- Generate explanation from KB and display dictionary only

### 8. LLM / Chat layer
The LLM/chat layer:
- Explains the model prediction. Never overrides or changes it.
- If user asks for another config, answer as a what-if scenario.
- If `ANTHROPIC_API_KEY` exists, Claude API may be used.
- If missing, use rule-based fallback.

Chat context must include:
- manifest, prediction, confidence, top_factors, risks, required_actions, limitations

### 9. Testing
Run all existing tests before and after every phase:
```
python -m pytest engine_tests database_tests -q
```
Zero regressions allowed.

### 10. Judge-safe language
**Allowed:**
- "Experimental AI Layer trained on StarShield-generated scenarios and KB-derived features."
- "Agreement with StarShield decision engine."
- "Proof-of-concept, not trained on real production traces."

**Forbidden:**
- "Real-world accuracy."
- "Production-ready AI."
- "Fully autonomous deployment engine."
- "Trained on real internet TLS traffic."

---

## Execution Phases

### Phase 1 — CLI first
Build `ai_layer/` only. No API. No UI.

Steps:
1. `manifest_schema.py` — Configuration Hello parser
2. `kb_features.py` — KB-derived feature extraction
3. `sample_manifests/` — sample Configuration Hello files
4. `generate_training_data.py` — call engine, write `artifacts/training_data.csv`
5. `train.py` — train RF, print progress, save artifacts
6. `predict.py` — CLI: input manifest → prediction + explanation
7. Run tests: `python -m pytest engine_tests database_tests -q`

### Phase 2 — API integration
Only after Phase 1 acceptance checklist passes.

Add to `app/main.py` (additive only):
- `GET /api/ai/status`
- `POST /api/ai/recommend`
- `POST /api/ai/chat`

Do not touch existing endpoints.
Run tests after every change.

### Phase 3 — UI integration
Only after Phase 1 and Phase 2 pass.

Add a separate "Experimental AI Layer" section in `app/static/`.
Do not replace the main Advisor UI.

---

## Sample Manifests

Create the directory `ai_layer/sample_manifests/` containing at minimum:

- `datacenter_clean.json` — clean datacenter, full PQ support, no middlebox
- `mobile_4g.json` — mobile network, moderate RTT, some packet loss
- `satellite_constrained.json` — high RTT, low MTU, packet loss, no PQ middlebox support
- `legacy_middlebox_no_fallback.json` — middlebox blocks unknown key shares, no fallback
- `legacy_middlebox_with_fallback.json` — middlebox blocks unknown key shares, fallback enabled

Every file must be a valid Configuration Hello JSON compatible with `manifest_schema.py`.

---

## Configuration Hello Support

### `ai_layer/manifest_schema.py`

Required functions:
- `parse_manifest(manifest: dict) -> normalized_manifest`
- `manifest_to_context(manifest: dict) -> dict`

Parser rules:
- Missing fields get safe defaults.
- Extra fields are ignored.
- Missing important fields produce warnings, not crashes.

Field mapping:
```
path.packet_loss_pct                    -> loss_pct
path.connection_state                   -> connection
deployment.environment                  -> environment
deployment.fallback_enabled             -> fallback
middleboxes[0].legacy_tls12_behavior    -> middlebox.legacy_tls12
middleboxes[0].blocks_unknown_keyshare  -> middlebox.blocks_unknown_keyshare
middleboxes[0].clienthello_size_limit   -> middlebox.clienthello_size_limit
middleboxes[0].present                  -> middlebox.present
```

---

## KB-Derived Features

### `ai_layer/kb_features.py`

**Environment-derived:**
```
mtu_constrained, high_rtt, severe_rtt, packet_loss_present, severe_loss,
middlebox_present, middlebox_hard_block, size_limit_present,
fallback_available, production_environment, testbed_environment
```

**Capability-derived:**
```
hybrid_available, pq_auth_available, pq_only_available,
session_resumption_available, cert_compression_available
```

**Risk-derived:**
```
risk_c4_pq_auth_bloat, risk_c14_clienthello_size, risk_c7_loss_amplification,
risk_c5_high_rtt, risk_c2_unknown_keyshare_middlebox,
risk_c13_clienthello_size_limit, risk_c11_pq_only_no_hedge, risk_c12_pq_maturity
```

**Provenance-derived:**
```
measured_risk_count, standard_risk_count, literature_risk_count, inherent_risk_count
```

If the database schema does not directly expose some values, use documented mappings or safe defaults with warnings. Do not fail.

---

## Artifact Paths

```
ai_layer/artifacts/
  training_data.csv
  starshield_ai.pkl
  label_encoder.pkl
  feature_columns.json
  training_report.json
```

Do not use:
- `ai_layer/starshield_rf.pkl`
- `ai_layer/label_encoder.pkl`
- `ai_layer/data.csv`

---

## File Map

```
ai_layer/
  manifest_schema.py          ← Configuration Hello parser
  kb_features.py              ← KB-derived feature extraction
  generate_training_data.py   ← calls engine, writes training_data.csv
  train.py                    ← trains RF, prints progress, saves artifacts/
  predict.py                  ← CLI: manifest JSON → prediction + explanation
  sample_manifests/           ← sample Configuration Hello files
    datacenter_clean.json
    mobile_4g.json
    satellite_constrained.json
    legacy_middlebox_no_fallback.json
    legacy_middlebox_with_fallback.json
  artifacts/                  ← generated files (not committed)
    training_data.csv
    starshield_ai.pkl
    label_encoder.pkl
    feature_columns.json
    training_report.json
```

---

## Acceptance Checklist

### Phase 1 → Phase 2
- [ ] `ai_layer/artifacts/training_data.csv` exists
- [ ] `ai_layer/artifacts/starshield_ai.pkl` exists
- [ ] `ai_layer/artifacts/feature_columns.json` exists
- [ ] `ai_layer/artifacts/training_report.json` exists
- [ ] `ai_layer/sample_manifests/satellite_constrained.json` exists
- [ ] `ai_layer/sample_manifests/datacenter_clean.json` exists
- [ ] `predict.py` works on at least `satellite_constrained.json`
- [ ] `predict.py` works on at least one clean datacenter sample
- [ ] Prediction does NOT call `engine.decision.recommend()`
- [ ] All engine_tests and database_tests pass
- [ ] `training_report.json` uses "Agreement with StarShield decision engine"

### Phase 2 → Phase 3
- [ ] `GET /api/ai/status` works
- [ ] `POST /api/ai/recommend` works
- [ ] `POST /api/ai/chat` works with fallback even without API key
- [ ] Existing `/api/recommend` still works

---

## What Judges See (Phase 1 output)

```
Generating 5000 training scenarios from StarShield engine...
  ✓ 5000/5000 scenarios generated  →  ai_layer/artifacts/training_data.csv

Training RandomForestClassifier (300 trees)...
  ✓ Agreement with StarShield decision engine: 96.3%
  ✓ Top signal: middlebox_blocks_pq (importance: 0.41)
  ✓ Warning: This measures agreement with the StarShield rule-based decision
             engine, not real-world deployment accuracy.

Artifacts saved → ai_layer/artifacts/
```
