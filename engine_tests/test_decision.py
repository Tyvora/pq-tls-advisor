#!/usr/bin/env python3
"""StarShield Decision Engine tests — acceptance scenarios.

The recommendation must VARY clearly by environment (not always hybrid-conditional):
  - clean data center        -> CFG-C truly RECOMMENDED (green)
  - constrained satellite     -> CFG-C CONDITIONAL (best viable PQ, not green)
  - blocking middlebox, no fb -> all PQ/hybrid EXCLUDED -> CFG-A operational fallback
  - blocking middlebox, +fb   -> hybrid CONDITIONAL, PQ-only excluded
  - testbed flips OQS eligibility; provenance badges stay honest.

Run:  python engine_tests/test_decision.py   (also importable by pytest)
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.decision import recommend

CLEAN = {"mtu": 1500, "loss_pct": 0, "connection": "full", "environment": "production"}
SATELLITE = {"mtu": 1280, "loss_pct": 3, "rtt_ms": 600, "environment": "production"}
MBOX_NOFB = {"mtu": 1400, "environment": "production", "fallback": False,
             "middlebox": {"present": True, "blocks_unknown_keyshare": True}}
MBOX_FB = {"mtu": 1400, "environment": "production", "fallback": True,
           "middlebox": {"present": True, "blocks_unknown_keyshare": True}}
TESTBED = {"mtu": 1500, "environment": "testbed"}


def _cfg(r, cid):
    return next(a for a in r["configurations"] if a["config_id"] == cid)


def _bucket_of(cfg, mid):
    for bucket, items in cfg["mitigations"].items():
        if any(it["id"] == mid for it in items):
            return bucket
    return None


def test_clean_datacenter_is_truly_recommended():
    r = recommend(CLEAN)
    assert r["recommended"] == "CFG-C"
    assert r["verdict"] == "recommended"
    assert _cfg(r, "CFG-C")["tier"] == "recommended"   # green, no penalties at standard MTU
    assert _cfg(r, "CFG-D")["tier"] == "conditional"   # ML-DSA auth -> C4 size penalty
    print("PASS: clean data center -> CFG-C truly recommended; CFG-D conditional (C4)")


def test_satellite_is_conditional_not_green():
    r = recommend(SATELLITE)
    assert r["recommended"] == "CFG-C"
    assert r["verdict"] == "best_viable_pq"
    assert _cfg(r, "CFG-C")["tier"] == "conditional"   # constrained MTU/loss -> C14 strong penalty
    assert "C14" in _cfg(r, "CFG-C")["penalties"]
    print("PASS: satellite -> CFG-C conditional (best viable PQ), not a green light")


def test_blocking_middlebox_no_fallback_forces_classical():
    r = recommend(MBOX_NOFB)
    for cid in ("CFG-C", "CFG-D", "CFG-E", "CFG-F"):
        assert _cfg(r, cid)["excluded"] is True        # hybrid key-share also blocked, no fallback
    assert r["recommended"] in ("CFG-A", "CFG-B")
    assert r["verdict"] == "operational_fallback"
    print("PASS: blocking middlebox without fallback -> all PQ excluded -> classical fallback")


def test_blocking_middlebox_with_fallback_keeps_hybrid():
    r = recommend(MBOX_FB)
    assert _cfg(r, "CFG-C")["excluded"] is False
    assert _cfg(r, "CFG-C")["tier"] == "conditional"
    assert _cfg(r, "CFG-E")["excluded"] is True        # PQ-only can't fall back
    assert r["recommended"] == "CFG-C"
    print("PASS: blocking middlebox with fallback -> hybrid conditional, PQ-only excluded")


def test_testbed_flips_oqs_eligibility():
    assert _bucket_of(_cfg(recommend(CLEAN), "CFG-C"), "M-OQS-PROVIDER") == "Testbed-only"
    t = recommend(TESTBED)
    assert _bucket_of(_cfg(t, t["recommended"]), "M-OQS-PROVIDER") == "Active"
    print("PASS: OQS is testbed-only in production, Active in a testbed")


def test_provenance_badges_are_honest():
    rec = _cfg(recommend(SATELLITE), "CFG-C")
    prov = {p["id"]: p["provenance"] for p in rec["problems"]}
    assert prov.get("C14") == "measured"
    assert prov.get("C2") == "standard"
    print("PASS: provenance honest (C14 measured-by-us, C2 standards)")


def test_recommended_is_never_excluded():
    for ctx in (CLEAN, SATELLITE, MBOX_NOFB, MBOX_FB, TESTBED):
        r = recommend(ctx)
        if r["recommended"]:
            assert _cfg(r, r["recommended"])["excluded"] is False
    print("PASS: the recommended config is never an excluded one")


def main():
    for fn in (test_clean_datacenter_is_truly_recommended,
               test_satellite_is_conditional_not_green,
               test_blocking_middlebox_no_fallback_forces_classical,
               test_blocking_middlebox_with_fallback_keeps_hybrid,
               test_testbed_flips_oqs_eligibility,
               test_provenance_badges_are_honest,
               test_recommended_is_never_excluded):
        fn()
    print("\nALL DECISION TESTS PASS")


if __name__ == "__main__":
    main()
