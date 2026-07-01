"""KB-derived feature extraction for the StarShield AI layer.

Converts a normalized manifest context into a flat feature vector
suitable for sklearn RandomForestClassifier.

Features are grouped:
  - raw inputs (numeric)
  - environment-derived (binary)
  - capability-derived (binary)
  - risk-derived (binary, one per relevant challenge)
  - provenance-derived (counts from KB)
"""
import os
import sqlite3
import warnings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "database", "kb.sqlite")


def _kb_provenance_counts(conn=None) -> dict:
    """Static provenance counts per evidence level across all problems."""
    close = conn is None
    if conn is None:
        conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT evidence_level, COUNT(*) FROM problem_claims GROUP BY evidence_level"
    ).fetchall()
    if close:
        conn.close()
    counts = {r[0]: r[1] for r in rows}
    return {
        "measured_risk_count": counts.get("direct", 0) + counts.get("fault_injection", 0),
        "standard_risk_count": counts.get("standards", 0),
        "literature_risk_count": counts.get("literature", 0),
        "inherent_risk_count": counts.get("advisory", 0) + counts.get("inherent", 0),
    }


_PROVENANCE_COUNTS = None


def _get_provenance_counts() -> dict:
    global _PROVENANCE_COUNTS
    if _PROVENANCE_COUNTS is None:
        try:
            _PROVENANCE_COUNTS = _kb_provenance_counts()
        except Exception as e:
            warnings.warn(f"Could not load KB provenance counts: {e}; using zeros.")
            _PROVENANCE_COUNTS = {
                "measured_risk_count": 0,
                "standard_risk_count": 0,
                "literature_risk_count": 0,
                "inherent_risk_count": 0,
            }
    return _PROVENANCE_COUNTS


def extract_features(context: dict) -> dict:
    """Extract flat feature dict from a StarShield engine context.

    Args:
        context: dict with keys mtu, rtt_ms, loss_pct, connection,
                 environment, fallback, middlebox (optional).

    Returns:
        Ordered dict of feature_name -> numeric value (0/1 or float).
    """
    mtu = float(context.get("mtu", 1500))
    rtt = float(context.get("rtt_ms", 50))
    loss = float(context.get("loss_pct", 0.0))
    conn_state = str(context.get("connection", "full"))
    env = str(context.get("environment", "production"))
    fallback = bool(context.get("fallback", False))
    mb = context.get("middlebox", {}) or {}
    mb_present = bool(mb.get("present", False))
    mb_block = bool(mb.get("blocks_unknown_keyshare", False))
    mb_size = bool(mb.get("clienthello_size_limit", False))
    mb_legacy = bool(mb.get("legacy_tls12", False))

    # ── raw inputs ──────────────────────────────────────────────────────────
    features = {
        "mtu": mtu,
        "rtt_ms": rtt,
        "loss_pct": loss,

        # ── environment-derived ─────────────────────────────────────────────
        "mtu_constrained":          int(mtu < 1500),
        "mtu_very_constrained":     int(mtu <= 1280),
        "high_rtt":                 int(rtt >= 100),
        "severe_rtt":               int(rtt >= 200),
        "packet_loss_present":      int(loss > 0),
        "severe_loss":              int(loss >= 3),
        "middlebox_present":        int(mb_present),
        "middlebox_hard_block":     int(mb_block),
        "size_limit_present":       int(mb_size),
        "middlebox_legacy_tls12":   int(mb_legacy),
        "fallback_available":       int(fallback),
        "production_environment":   int(env == "production"),
        "testbed_environment":      int(env == "testbed"),
        "internal_environment":     int(env == "internal"),
        "session_resumed":          int(conn_state == "resumed"),

        # ── capability-derived ──────────────────────────────────────────────
        # hybrid is available unless hard-blocked with no fallback
        "hybrid_available":             int(not (mb_block and not fallback)),
        "pq_auth_available":            1,
        "pq_only_available":            int(not mb_block or fallback),
        "session_resumption_available": 1,
        "cert_compression_available":   1,

        # ── risk-derived (one per relevant KB challenge) ────────────────────
        # C4: PQ auth cert bloat → worse under loss or constrained MTU
        "risk_c4_pq_auth_bloat":            int(loss > 0 or mtu < 1500),
        # C14: ClientHello inflation → matters when non-classical + constrained
        "risk_c14_clienthello_size":        int(mtu < 1500 or loss > 0),
        # C7: packet loss amplification
        "risk_c7_loss_amplification":       int(loss > 0),
        # C5: high RTT latency impact
        "risk_c5_high_rtt":                 int(rtt >= 100),
        # C2: unknown key-share blocked by middlebox
        "risk_c2_unknown_keyshare_middlebox": int(mb_block),
        # C13: ClientHello size limited by middlebox
        "risk_c13_clienthello_size_limit":  int(mb_size),
        # C11: PQ-only has no classical hedge
        "risk_c11_pq_only_no_hedge":        int(mb_block and not fallback),
        # C12: PQ algorithm maturity concern
        "risk_c12_pq_maturity":             int(env == "production"),
    }

    # ── provenance-derived (from KB) ────────────────────────────────────────
    features.update(_get_provenance_counts())

    return features


def feature_names() -> list:
    """Return the canonical ordered list of feature names."""
    sample = extract_features({})
    return list(sample.keys())
