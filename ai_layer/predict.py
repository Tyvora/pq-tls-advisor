"""StarShield AI — CLI prediction from Configuration Hello manifest.

At prediction time: loads the trained model, extracts features,
predicts WITHOUT calling engine.decision.recommend().
Explanation comes from the KB display dictionary only.

Usage:
    python ai_layer/predict.py ai_layer/sample_manifests/datacenter_clean.json
    python ai_layer/predict.py ai_layer/sample_manifests/satellite_constrained.json
"""
import sys, os, json

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

ARTIFACTS = os.path.join(ROOT, "ai_layer", "artifacts")

import joblib
import numpy as np
from ai_layer.manifest_schema import parse_manifest, manifest_to_context
from ai_layer.kb_features import extract_features

# ── KB display dictionary (no engine call) ──────────────────────────────────
CONFIG_INFO = {
    "CFG-A": {
        "name":    "Classical TLS 1.3",
        "kex":     "X25519 (classical)",
        "auth":    "RSA / ECDSA",
        "summary": "Maximum compatibility. No post-quantum protection.",
        "use_when": "Operational fallback for legacy paths that block PQ/hybrid key shares with no fallback.",
    },
    "CFG-B": {
        "name":    "PQ Authentication Only",
        "kex":     "X25519 (classical)",
        "auth":    "ML-DSA",
        "summary": "PQ-signed certificates; classical key exchange.",
        "use_when": "You want PQ identity assurance but the path is hostile to large ClientHellos.",
    },
    "CFG-C": {
        "name":    "Hybrid KEX + Classical Auth",
        "kex":     "X25519 + ML-KEM-768 (hybrid)",
        "auth":    "RSA / ECDSA",
        "summary": "Recommended default: harvest-now-decrypt-later protection with proven certificates.",
        "use_when": "Balanced-policy preferred hybrid option when hybrid deployment is viable or fallback exists.",
    },
    "CFG-D": {
        "name":    "Full Hybrid (KEX + Auth)",
        "kex":     "X25519 + ML-KEM-768 (hybrid)",
        "auth":    "ML-DSA",
        "summary": "Maximum post-quantum defense-in-depth.",
        "use_when": "Internal / controlled environments where PQ cert size is manageable.",
    },
    "CFG-E": {
        "name":    "PQ-Only KEX",
        "kex":     "ML-KEM-768 (PQ only)",
        "auth":    "RSA / ECDSA",
        "summary": "Pure PQ key exchange; no classical hedge.",
        "use_when": "Testbed or research. Not recommended where middleboxes may be present.",
    },
    "CFG-F": {
        "name":    "Full PQ-Only",
        "kex":     "ML-KEM-768 (PQ only)",
        "auth":    "ML-DSA",
        "summary": "Full post-quantum stack without classical fallback.",
        "use_when": "Controlled testbed environments only.",
    },
}

RISK_EXPLANATIONS = {
    "risk_c2_unknown_keyshare_middlebox": "Middlebox may block unknown PQ key shares → limits hybrid/PQ-only options.",
    "risk_c13_clienthello_size_limit":    "Middlebox enforces ClientHello size limit → large PQ ClientHellos may fail.",
    "risk_c14_clienthello_size":          "Constrained MTU or packet loss amplifies ClientHello fragmentation risk.",
    "risk_c4_pq_auth_bloat":             "PQ certificates (ML-DSA) are 5–9× larger than RSA; worse under loss/constrained MTU.",
    "risk_c7_loss_amplification":         "Packet loss present; larger PQ messages increase retransmission exposure.",
    "risk_c5_high_rtt":                   "High RTT: latency is network-dominated (measured equal across modes), but session resumption recommended.",
    "risk_c11_pq_only_no_hedge":          "PQ-only with blocking middlebox and no fallback: connection may fail entirely.",
    "risk_c12_pq_maturity":              "Production environment: PQ algorithm maturity and interoperability still maturing.",
}


def _load_model():
    model_path  = os.path.join(ARTIFACTS, "starshield_ai.pkl")
    le_path     = os.path.join(ARTIFACTS, "label_encoder.pkl")
    fcols_path  = os.path.join(ARTIFACTS, "feature_columns.json")
    for p in [model_path, le_path, fcols_path]:
        if not os.path.exists(p):
            print(f"ERROR: {p} not found. Run train.py first.", file=sys.stderr)
            sys.exit(1)
    clf  = joblib.load(model_path)
    le   = joblib.load(le_path)
    with open(fcols_path, encoding="utf-8") as f:
        feature_cols = json.load(f)
    return clf, le, feature_cols


def predict_from_manifest(manifest: dict) -> dict:
    """Predict best TLS config from a Configuration Hello manifest.

    Does NOT call engine.decision.recommend().
    """
    clf, le, feature_cols = _load_model()

    context  = manifest_to_context(manifest)
    features = extract_features(context)
    X = np.array([[features.get(c, 0) for c in feature_cols]])

    pred_idx    = clf.predict(X)[0]
    pred_label  = le.inverse_transform([pred_idx])[0]
    proba       = clf.predict_proba(X)[0]
    confidence  = float(proba[pred_idx])

    # Extract config_id from label (handles both "CFG-C" and "CFG-C__recommended")
    config_id = pred_label.split("__")[0]
    verdict   = pred_label.split("__")[1] if "__" in pred_label else None

    # Top contributing features
    importances = dict(zip(feature_cols, clf.feature_importances_))
    active = {k: v for k, v in features.items() if v and k in importances}
    top_factors = sorted(active, key=lambda k: -importances.get(k, 0))[:5]

    # Active risks
    active_risks = [
        {"risk": k, "explanation": RISK_EXPLANATIONS[k]}
        for k in RISK_EXPLANATIONS
        if features.get(k, 0)
    ]

    return {
        "prediction":   config_id,
        "verdict":      verdict,
        "confidence":   round(confidence * 100, 1),
        "config_info":  CONFIG_INFO.get(config_id, {}),
        "top_factors":  top_factors,
        "active_risks": active_risks,
        "context":      context,
        "limitations": [
            "Experimental AI layer — proof of concept.",
            "Trained on StarShield-generated scenarios, not real production traces.",
            "Agreement metric reflects the rule-based engine, not deployment outcomes.",
        ],
    }


def _print_result(result: dict, manifest_name: str = ""):
    cfg   = result["prediction"]
    info  = result["config_info"]
    conf  = result["confidence"]

    sep = "─" * 60
    print(f"\n{sep}")
    print(f"  StarShield AI — Experimental Decision Layer")
    if manifest_name:
        print(f"  Manifest: {manifest_name}")
    print(sep)
    print(f"\n  Recommended:  {cfg} — {info.get('name', '')}")
    print(f"  Confidence:   {conf}%")
    if result.get("verdict"):
        print(f"  Verdict:      {result['verdict']}")
    print(f"\n  KEX:   {info.get('kex', 'n/a')}")
    print(f"  Auth:  {info.get('auth', 'n/a')}")
    print(f"\n  Summary:   {info.get('summary', '')}")
    print(f"  Use when:  {info.get('use_when', '')}")

    if result["active_risks"]:
        print(f"\n  Active risks ({len(result['active_risks'])}):")
        for r in result["active_risks"]:
            print(f"    ⚠  {r['explanation']}")

    if result["top_factors"]:
        print(f"\n  Top decision factors:")
        for f in result["top_factors"]:
            print(f"    → {f}")

    print(f"\n  Model scope: Balanced-policy AI prototype. Current trained label space: CFG-A / CFG-C.")
    print(f"\n  ─ Limitations ─")
    for lim in result["limitations"]:
        print(f"    {lim}")
    print(sep)


def main():
    if len(sys.argv) < 2:
        print("Usage: python ai_layer/predict.py <manifest.json>", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]
    if not os.path.exists(path):
        print(f"ERROR: {path} not found.", file=sys.stderr)
        sys.exit(1)

    with open(path, encoding="utf-8") as f:
        manifest = json.load(f)

    result = predict_from_manifest(manifest)
    _print_result(result, manifest_name=os.path.basename(path))


if __name__ == "__main__":
    main()
