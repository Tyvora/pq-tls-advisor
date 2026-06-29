#!/usr/bin/env python3
"""StarShield Decision Engine tests.

Verifies the engine is context-responsive and honest:
  - a viable config is recommended; CFG-C is preferred over CFG-D (Balanced)
  - a blocking middlebox EXCLUDES PQ-only configs (no classical fallback)
  - testbed environment makes OQS eligible; production buckets it as testbed-only
  - provenance badges are accurate (C14 measured-by-us; C2 standards)
  - the recommended config is always viable / never excluded

Run:  python engine_tests/test_decision.py   (also importable by pytest)
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.decision import recommend

CLEAN = {"mtu": 1500, "connection": "full", "environment": "production"}
MIDDLEBOX = {"mtu": 1400, "environment": "production",
             "middlebox": {"present": True, "blocks_unknown_keyshare": True}}
TESTBED = {"mtu": 1500, "connection": "full", "environment": "testbed"}


def _cfg(result, cid):
    return next(a for a in result["configurations"] if a["config_id"] == cid)


def _bucket_of(cfg, mid):
    for bucket, items in cfg["mitigations"].items():
        if any(it["id"] == mid for it in items):
            return bucket
    return None


def test_recommends_viable_and_prefers_c_over_d():
    r = recommend(CLEAN)
    assert r["recommended"] is not None
    rec = _cfg(r, r["recommended"])
    assert rec["viable"] and not rec["excluded"]
    # CFG-C (classical auth) ranks at/above CFG-D (ML-DSA auth) under Balanced
    order = [a["config_id"] for a in r["configurations"]]
    assert order.index("CFG-C") < order.index("CFG-D")
    print("PASS: recommends a viable config; CFG-C ranked above CFG-D")


def test_blocking_middlebox_excludes_pq_only():
    r = recommend(MIDDLEBOX)
    assert _cfg(r, "CFG-E")["excluded"] is True   # pq_only, no fallback
    assert _cfg(r, "CFG-F")["excluded"] is True
    assert _cfg(r, "CFG-C")["excluded"] is False  # hybrid keeps a classical fallback
    assert r["recommended"] not in ("CFG-E", "CFG-F")
    # C2 appears as a penalty on the surviving hybrid config
    assert "C2" in _cfg(r, "CFG-C")["penalties"]
    print("PASS: blocking middlebox excludes PQ-only; hybrid penalized not excluded")


def test_testbed_flips_oqs_eligibility():
    prod = recommend(CLEAN)
    test = recommend(TESTBED)
    assert _bucket_of(_cfg(prod, prod["recommended"]), "M-OQS-PROVIDER") == "Testbed-only"
    assert _bucket_of(_cfg(test, test["recommended"]), "M-OQS-PROVIDER") == "Active"
    print("PASS: OQS is testbed-only in production, Active in a testbed")


def test_provenance_badges_are_honest():
    r = recommend(CLEAN)
    rec = _cfg(r, r["recommended"])
    prov = {p["id"]: p["provenance"] for p in rec["problems"]}
    assert prov.get("C14") == "measured"     # we ran the ClientHello/MTU experiment
    assert prov.get("C2") == "standard"      # inferred/standards, not measured by us
    print("PASS: provenance honest (C14 measured-by-us, C2 standards)")


def test_recommended_is_never_excluded():
    for ctx in (CLEAN, MIDDLEBOX, TESTBED):
        r = recommend(ctx)
        if r["recommended"]:
            assert _cfg(r, r["recommended"])["excluded"] is False
    print("PASS: the recommended config is never an excluded one")


def main():
    for fn in (test_recommends_viable_and_prefers_c_over_d,
               test_blocking_middlebox_excludes_pq_only,
               test_testbed_flips_oqs_eligibility,
               test_provenance_badges_are_honest,
               test_recommended_is_never_excluded):
        fn()
    print("\nALL DECISION TESTS PASS")


if __name__ == "__main__":
    main()
