#!/usr/bin/env python3
"""
StarShield — Batch 4 end-to-end test: YAML -> validation -> SQLite -> rule
evaluation -> explainable decision. Cases read rows from SQLite and evaluate
them with build_kb's own helpers (no duplicated logic).

Run:  python database_tests/test_kb_build.py     (also importable by pytest)
"""
import os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import database_build.build_kb as kb


def _build_partial_db():
    data, enums = kb.load_knowledge()
    cols = kb.schema_columns()
    errs, fwd = kb.validate_structural(data, enums, cols, "partial")
    assert not errs, "structural errors:\n" + "\n".join(errs)
    db_path = os.path.join(tempfile.mkdtemp(), "kb_test.sqlite")
    conn, counts, tmp = kb.build_db(data, db_path, fwd)
    conn.execute("PRAGMA foreign_keys = ON;")
    serrs = kb.validate_semantic(conn)
    assert not serrs, "semantic errors:\n" + "\n".join(serrs)
    return conn


def test_case1_c4_evidence_separation():
    conn = _build_partial_db()
    rows = conn.execute("""SELECT e.kind FROM evidence_claim_links l
        JOIN evidence e ON e.evidence_id=l.evidence_id WHERE l.claim_id='CL-C4-DER-INFLATION'""").fetchall()
    assert rows and all(r[0] == "direct" for r in rows)
    refs = conn.execute("SELECT COUNT(*) FROM reference_claim_links WHERE claim_id='CL-C4-CERTVERIFY-SIZE'").fetchone()[0]
    ev = conn.execute("SELECT COUNT(*) FROM evidence_claim_links WHERE claim_id='CL-C4-CERTVERIFY-SIZE'").fetchone()[0]
    assert refs == 1 and ev == 0
    print("PASS case1: C4 DER=direct-evidence, CertVerify=reference-only")


def test_case2_finding_rule_executes():
    conn = _build_partial_db()
    ft = conn.execute("SELECT finding_type FROM detection_rule_actions WHERE rule_id='R-LARGE-CH'").fetchone()[0]
    assert ft == "suspected_large_clienthello_interference"
    cc = conn.execute("SELECT problem_id,role FROM detection_rule_candidate_causes WHERE rule_id='R-LARGE-CH' ORDER BY problem_id").fetchall()
    assert cc == [("C13", "candidate"), ("C2", "candidate")]
    # actually EXECUTE the rule from SQLite — positive and negatives
    assert kb.eval_rule(conn, "R-LARGE-CH", {"classical_handshake_success": True,  "large_handshake_success": False}) is True
    assert kb.eval_rule(conn, "R-LARGE-CH", {"classical_handshake_success": True,  "large_handshake_success": True})  is False
    assert kb.eval_rule(conn, "R-LARGE-CH", {"classical_handshake_success": False, "large_handshake_success": False}) is False
    # a missing signal must RAISE, never be silently treated as False
    try:
        kb.eval_rule(conn, "R-LARGE-CH", {"classical_handshake_success": True})
        raised = False
    except KeyError:
        raised = True
    assert raised, "missing signal must raise"
    print("PASS case2: R-LARGE-CH executes; missing signal raises; candidates C2,C13")


def test_case3_g3_gate_then_eligibility():
    conn = _build_partial_db()
    # gate_decision returns the GATE result only (not viability)
    gr = kb.gate_decision(conn, "GR-G3-COMPAT", {
        "large_clienthello_interference_finding_present": True, "compatibility_failure_reproduced": True})
    assert gr["gate_status"] == "failed" and gr["eligibility_effect"] == "reject"
    elig = kb.evaluate_eligibility([gr])
    assert elig["eligibility_status"] == "rejected" and elig["tier"] is None
    assert elig["rejection_reason_code"] == "compatibility_gate_failed"
    assert elig["next_action"] == "monitor_and_retest_after_remediation"
    # passing G3 alone yields a no_change gate result, NOT a viability declaration
    grp = kb.gate_decision(conn, "GR-G3-COMPAT", {
        "large_clienthello_interference_finding_present": False, "compatibility_failure_reproduced": True})
    assert grp["gate_status"] == "passed" and grp["eligibility_effect"] == "no_change"
    # a failing gate anywhere in the set rejects, even mixed with passes
    assert kb.evaluate_eligibility([grp, gr])["eligibility_status"] == "rejected"
    # an unrun gate -> undecided (not viable)
    assert kb.evaluate_eligibility([grp, {"gate_status": "not_run"}])["eligibility_status"] == "undecided"
    # FULL viable path: G1..G4 all passed -> viable
    all_pass = [{"gate_status": "passed", "eligibility_effect": "no_change"} for _ in range(4)]
    assert kb.evaluate_eligibility(all_pass)["eligibility_status"] == "viable"
    print("PASS case3: gate result separate from eligibility; reject/undecided/viable(G1-G4) correct")


def test_case4_balanced_ranking():
    conn = _build_partial_db()
    assert kb.rank_pair(conn, "balanced", "CFG-C", "CFG-E", pq_auth_required=False) == "CFG-C"
    assert kb.rank_pair(conn, "balanced", "CFG-C", "CFG-D", pq_auth_required=False) == "CFG-C"
    assert kb.rank_pair(conn, "balanced", "CFG-D", "CFG-E", pq_auth_required=False) == "CFG-D"   # KEX(20) before auth(30)
    assert kb.rank_pair(conn, "balanced", "CFG-C", "CFG-D", pq_auth_required=True) is None        # auth tie-break suppressed
    assert kb.tier_of(conn, "balanced", {"configuration_viable": True, "provides_pq_key_establishment": True, "requires_explicit_tradeoff": False}) == "recommended"
    assert kb.tier_of(conn, "balanced", {"configuration_viable": True, "provides_pq_key_establishment": True, "requires_explicit_tradeoff": True}) == "conditional"
    assert kb.tier_of(conn, "balanced", {"configuration_viable": True, "provides_pq_key_establishment": False, "requires_explicit_tradeoff": False}) == "baseline"
    assert kb.tier_of(conn, "balanced", {"configuration_viable": False, "provides_pq_key_establishment": True, "requires_explicit_tradeoff": False}) is None
    print("PASS case4: Balanced ranks C>E, C>D, D>E (priority); tiers map correctly")


def test_case5_handling_advisory_and_penalty():
    conn = _build_partial_db()
    # C11 (no hedge) -> light PENALTY (conditional, ranks below hybrid), NEVER exclude
    # (BAL-C5): PQ-only is penalized but not rejected for C11 alone.
    assert kb.handling_effect(conn, "C11", "balanced", {"problem_applicable": True}) == "penalize"
    for adv in ("C9", "C10", "C12"):
        assert kb.handling_effect(conn, adv, "balanced", {"problem_applicable": True}) == "advise"
    # none of the advisories may be 'exclude'
    for adv in ("C9", "C10", "C11", "C12"):
        assert kb.handling_effect(conn, adv, "balanced", {"problem_applicable": True}) != "exclude"
    # C14: success ALONE is not enough; needs observed multi-segment exposure
    assert kb.handling_effect(conn, "C14", "balanced", {
        "problem_applicable": True, "clienthello_multisegment_observed": False, "large_handshake_success": True}) is None
    # observed multi-segment + successful handshake -> penalize (needs a mitigation), not reject
    assert kb.handling_effect(conn, "C14", "balanced", {
        "problem_applicable": True, "clienthello_multisegment_observed": True, "large_handshake_success": True}) == "penalize"
    print("PASS case5: advisories advise (C11 != exclude); C14 penalizes only on observed multi-segment, not on success alone")


def main():
    for fn in (test_case1_c4_evidence_separation, test_case2_finding_rule_executes,
               test_case3_g3_gate_then_eligibility, test_case4_balanced_ranking,
               test_case5_handling_advisory_and_penalty):
        fn()
    print("\nALL CASES PASS")


if __name__ == "__main__":
    main()
