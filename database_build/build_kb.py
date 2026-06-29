#!/usr/bin/env python3
"""
StarShield Knowledge Base builder & validator.

  python build_kb.py --mode partial            # current state (subset migrated)
  python build_kb.py --mode strict             # full KB (14 problems, 6 configs, ...)

Pipeline: read knowledge/*.yaml -> structural validate -> build SQLite (temp,
PRAGMA foreign_keys=ON, one transaction) -> semantic validate -> atomic replace.

The rule-evaluation helpers read rows back from SQLite so tests evaluate the SAME
data the engine will, without re-implementing the logic.
"""
import argparse, os, sqlite3, sys, glob, itertools, tempfile
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)        # repo root; knowledge/ and database/ live here
KDIR = os.path.join(ROOT, "knowledge")
SCHEMA = os.path.join(ROOT, "database", "schema.sql")
EMPIRICAL = {"direct", "fault_injection", "indirect"}

INSERT_ORDER = [
    "problem_families", "source_records", "core_problems", "core_problem_sources",
    "problem_claims", "mitigations", "problem_mitigation_relations",
    "problem_problem_relations", "references", "reference_claim_links",
    "evidence", "evidence_claim_links",
    "kex_profiles", "auth_profiles", "certificate_profiles", "transport_profiles",
    "configurations",
    "signals", "condition_rules", "rule_groups", "rule_conditions",
    "detection_rule_actions", "detection_rule_confidence_bases",
    "detection_rule_candidate_causes",
    "gates", "gate_rules", "policies", "policy_rules", "policy_preference_rules",
    "tier_rules",
    # remaining closed-schema tables (Batch 5/6 + runtime)
    "capabilities", "mitigation_capability_requirements",
    "mitigation_transport_requirements", "mitigation_connection_state_requirements",
    "mitigation_mitigation_requirements", "mitigation_applicability_rules",
    "problem_handling_rules", "configuration_problem_applicability",
    "reference_mitigation_links", "reference_policy_rule_links", "evidence_mitigation_links",
    "experiments", "experimental_variants", "evaluation_contexts", "experiment_runs",
    "measurement_definitions", "measurements", "evidence_run_links", "evidence_measurement_links",
    "assessment_runs", "configuration_trials",
    "findings", "finding_observations", "finding_confidence_bases", "finding_candidate_causes",
    "gate_results", "gate_result_findings", "evidence_finding_links",
    "decision_results", "decision_reasons",
    "decision_reason_problem_links", "decision_reason_evidence_links",
    "decision_reason_policy_rule_links", "decision_reason_finding_links",
]


def load_knowledge():
    data, enums = {}, {}
    for path in sorted(glob.glob(os.path.join(KDIR, "*.yaml"))):
        doc = yaml.safe_load(open(path, encoding="utf-8")) or {}
        name = os.path.basename(path)
        if doc.get("schema_version") != 1 or doc.get("data_version") != 1:
            raise SystemExit(f"{name}: missing/0 schema_version/data_version")
        if name == "enums.yaml":
            enums = {k: v for k, v in doc.items() if k not in ("schema_version", "data_version")}
            continue
        for key, val in doc.items():
            if key in ("schema_version", "data_version"):
                continue
            data.setdefault(key, []).extend(val)
    return data, enums


def schema_columns():
    mem = sqlite3.connect(":memory:")
    mem.executescript(open(SCHEMA, encoding="utf-8").read())
    cols = {}
    for (t,) in mem.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        cols[t] = {c[1] for c in mem.execute(f'PRAGMA table_info("{t}")')}
    mem.close()
    return cols


# ---------------------------------------------------------------- structural validation
def validate_structural(data, enums, cols, mode):
    errs = []
    known = set(cols)
    insertable = set(INSERT_ORDER)
    # every table key is a real, insertable table; every field is a real column
    for table, rows in data.items():
        if table not in known:
            errs.append(f"unknown table '{table}' (not in schema)"); continue
        if table not in insertable:
            errs.append(f"table '{table}' has data but is not in INSERT_ORDER")
        for r in rows:
            for k in r:
                if k not in cols[table]:
                    errs.append(f"{table}: unknown field '{k}' (no such column)")

    pkset = lambda t, k: {r[k] for r in data.get(t, [])}
    problems = pkset("core_problems", "problem_id")
    claims = {c["claim_id"]: c for c in data.get("problem_claims", [])}
    ev = {e["evidence_id"]: e for e in data.get("evidence", [])}

    enum_checks = [
        ("problem_claims", "claim_status", "claim_status"),
        ("problem_claims", "detectability", "detectability"),
        ("problem_claims", "evidence_level", "evidence_level"),
        ("mitigations", "status", "mitigation_status"),
        ("problem_mitigation_relations", "relation_type", "problem_mitigation_relation_type"),
        ("condition_rules", "rule_scope", "rule_scope"),
        ("rule_conditions", "operator", "rule_operator"),
        ("rule_groups", "logic", "rule_group_logic"),
        ("tier_rules", "tier", "tier"),
        ("detection_rule_actions", "default_confidence", "confidence_level"),
        ("gate_rules", "eligibility_effect", "eligibility_effect"),
        ("kex_profiles", "kex_class", "kex_class"),
        ("core_problem_sources", "source_aspect", "source_aspect"),
        ("problem_problem_relations", "relation_type", "problem_problem_relation_type"),
        ("references", "kind", "reference_kind"),
        ("problem_handling_rules", "effect", "handling_effect"),
    ]
    for t, f, e in enum_checks:
        for r in data.get(t, []):
            if r.get(f) is not None and r[f] not in enums.get(e, []):
                errs.append(f"enum: {t}.{f}='{r[f]}' not in {e}")

    # typed-value triple on rule_conditions
    for c in data.get("rule_conditions", []):
        srcs = sum(c.get(k) is not None for k in ("numeric_value", "text_value", "bool_value", "comparison_signal_id"))
        if c["operator"] == "exists" and srcs != 0:
            errs.append(f"rule_condition {c['condition_id']}: exists must have no value")
        if c["operator"] != "exists" and srcs != 1:
            errs.append(f"rule_condition {c['condition_id']}: must have exactly one comparison source")

    # claim integrity
    ev_for, ref_for = {}, {}
    for l in data.get("evidence_claim_links", []):
        ev_for.setdefault(l["claim_id"], []).append(l["evidence_id"])
    for l in data.get("reference_claim_links", []):
        ref_for.setdefault(l["claim_id"], []).append(l["ref_id"])
    for cid, c in claims.items():
        st = c["claim_status"]
        if st == "supported" and cid not in ev_for and cid not in ref_for:
            errs.append(f"claim {cid}: supported but no evidence/reference link")
        if st in ("unsupported", "future_hypothesis") and c.get("evidence_level") != "none":
            errs.append(f"claim {cid}: {st} must have evidence_level=none")
        if st == "supported" and c.get("evidence_level") in EMPIRICAL:
            for eid in ev_for.get(cid, []):
                e = ev.get(eid)
                if not e:
                    errs.append(f"claim {cid}: missing evidence {eid}"); continue
                if "status" in e:
                    errs.append(f"evidence {eid}: pending/status flag not allowed")
                if not os.path.isfile(os.path.join(ROOT, e["source_path"])):
                    errs.append(f"evidence {eid}: source_path file missing ({e['source_path']})")

    # detection candidate causes for R-LARGE-CH
    cc = [(d["problem_id"], d["role"]) for d in data.get("detection_rule_candidate_causes", []) if d["rule_id"] == "R-LARGE-CH"]
    if sorted(p for p, _ in cc) != ["C13", "C2"]:
        errs.append(f"R-LARGE-CH candidate causes must be C2,C13 -> {cc}")
    if any(r != "candidate" for _, r in cc):
        errs.append("R-LARGE-CH: only role=candidate may be authored")
    for cid in [c for c, v in claims.items() if v["problem_id"] == "C13"]:
        if cid in ev_for:
            errs.append(f"C13 claim {cid} must not have empirical evidence before the fault runs")

    # no CFG ids in preference/tier rule VALUES; 'rejected' not a tier
    import re
    cfg = re.compile(r"^CFG-[A-F]$")
    for r in data.get("policy_preference_rules", []):
        if any(isinstance(r.get(f), str) and cfg.match(r[f]) for f in ("dimension", "preferred_value", "less_preferred_value", "condition_rule_id")):
            errs.append(f"CFG id in preference rule {r['preference_rule_id']}")
    for r in data.get("tier_rules", []):
        if any(isinstance(r.get(f), str) and cfg.match(r[f]) for f in ("tier", "condition_rule_id")):
            errs.append(f"CFG id in tier rule {r['tier_rule_id']}")
    if "rejected" in [t["tier"] for t in data.get("tier_rules", [])]:
        errs.append("'rejected' must not be a tier")

    # rule-usage scope checks: each usage points at a condition of the right scope
    scope = {r["rule_id"]: r["rule_scope"] for r in data.get("condition_rules", [])}
    for g in data.get("gate_rules", []):
        if scope.get(g["condition_rule_id"]) != "gate":
            errs.append(f"gate_rule {g['gate_rule_id']}: condition not scope=gate")
    for h in data.get("problem_handling_rules", []):
        if scope.get(h["condition_rule_id"]) != "handling":
            errs.append(f"problem_handling_rule {h['handling_rule_id']}: condition not scope=handling")
    for m in data.get("mitigation_applicability_rules", []):
        if scope.get(m["condition_rule_id"]) != "applicability":
            errs.append(f"mitigation_applicability_rule {m['mar_id']}: condition not scope=applicability")

    # rule-structure + type guards
    errs += validate_rule_structure(data)

    # FK: forward_reference rows on problem_problem_relations allowed in partial
    fwd = []
    for r in data.get("problem_problem_relations", []):
        if r["to_problem_id"] not in problems:
            if r.get("status") == "forward_reference":
                fwd.append(r["ppr_id"])
            else:
                errs.append(f"broken FK: {r['ppr_id']} -> {r['to_problem_id']} (unmarked)")

    if mode == "strict":
        expect_prob = {f"C{i}" for i in range(1, 15)}
        if problems != expect_prob:
            errs.append(f"strict: core problems must be exactly C1..C14 "
                        f"(missing {sorted(expect_prob - problems)}, extra {sorted(problems - expect_prob)})")
        expect_cfg = {f"CFG-{x}" for x in "ABCDEF"}
        cfgids = pkset("configurations", "config_id")
        if cfgids != expect_cfg:
            errs.append(f"strict: configurations must be exactly CFG-A..F (got {sorted(cfgids)})")
        # source manifest: the 22 original records, exactly (PQ-03 is reclassified, unmapped)
        expect_src = {f"CLS-{i:02d}" for i in range(1, 7)} | {f"HYB-{i:02d}" for i in range(1, 9)} | {f"PQ-{i:02d}" for i in range(1, 9)}
        srcids = pkset("source_records", "source_id")
        if srcids != expect_src:
            errs.append(f"strict: source records must be exactly the 22 originals "
                        f"(missing {sorted(expect_src - srcids)}, extra {sorted(srcids - expect_src)})")
        # every source maps to a core problem OR is explicitly reclassified
        mapped = {r["source_id"] for r in data.get("core_problem_sources", [])}
        RECLASSIFIED = {"PQ-03"}
        unmapped = srcids - mapped - RECLASSIFIED
        if unmapped:
            errs.append(f"strict: sources neither mapped nor reclassified: {sorted(unmapped)}")
        cells = {(r["config_id"], r["problem_id"]) for r in data.get("configuration_problem_applicability", [])}
        required = {(c, p) for c in expect_cfg for p in expect_prob}
        if cells != required:
            errs.append(f"strict: applicability must be the full CFG x C cartesian "
                        f"(missing {len(required - cells)}, extra {len(cells - required)})")
        # mitigation manifest guard. Count is derived from the CLOSED CORE_PROBLEMS.md
        # §3 (35 unique causal mitigations), NOT from the deprecated problems_matrix.json
        # raw 61 (= 22 records x 3 modes, mode-specific duplication the design collapsed).
        # A mitigation serving N problems is ONE row with N many-to-many relations.
        # See design/BATCH6B_MITIGATION_MANIFEST.md.
        EXPECT_MITIGATIONS = 35
        mits = pkset("mitigations", "mitigation_id")
        nmit = len(mits)
        if nmit != EXPECT_MITIGATIONS:
            errs.append(f"strict: expected {EXPECT_MITIGATIONS} mitigations (per "
                        f"BATCH6B_MITIGATION_MANIFEST.md), got {nmit}")
        # completeness: every migrated mitigation must serve at least one problem
        # (no orphan mitigation rows) — strict PASS means "complete & honest", not a count.
        related = {r["mitigation_id"] for r in data.get("problem_mitigation_relations", [])}
        orphans = mits - related
        if orphans:
            errs.append(f"strict: mitigations with no problem relation: {sorted(orphans)}")
        if fwd:
            errs.append(f"strict: unresolved forward references {fwd}")
    return errs, fwd


def validate_rule_structure(data):
    """Reject malformed rule graphs (empty/orphan/cyclic groups, type mismatches)."""
    errs = []
    groups = data.get("rule_groups", [])
    gid = {g["group_id"]: g for g in groups}
    conds_by = {}
    for c in data.get("rule_conditions", []):
        conds_by.setdefault(c["group_id"], []).append(c)
    children = {}
    for g in groups:
        children.setdefault(g.get("parent_group_id"), []).append(g["group_id"])
    roots = {}
    for g in groups:
        if g.get("parent_group_id") is None:
            roots.setdefault(g["rule_id"], []).append(g["group_id"])
    for r in data.get("condition_rules", []):
        if not roots.get(r["rule_id"]):
            errs.append(f"rule {r['rule_id']}: has no root group")
    for g in groups:
        gidv = g["group_id"]
        if not conds_by.get(gidv) and not children.get(gidv):
            errs.append(f"group {gidv}: empty (no conditions, no child groups)")
        p = g.get("parent_group_id")
        if p is not None:
            if p not in gid:
                errs.append(f"group {gidv}: parent {p} does not exist")
            elif gid[p]["rule_id"] != g["rule_id"]:
                errs.append(f"group {gidv}: parent belongs to a different rule")
        # cycle / reachability to a root of the same rule
        seen, cur = set(), gidv
        while cur is not None:
            if cur in seen:
                errs.append(f"group {gidv}: cycle in parent_group_id"); break
            seen.add(cur)
            cur = gid.get(cur, {}).get("parent_group_id")
    # literal/signal type matching
    sig_type = {s["signal_id"]: s["value_type"] for s in data.get("signals", [])}
    for c in data.get("rule_conditions", []):
        sid = c["signal_id"]
        if sid not in sig_type:
            errs.append(f"condition {c['condition_id']}: unknown signal {sid}"); continue
        if c["operator"] == "exists":
            continue
        vt = sig_type[sid]
        cs = c.get("comparison_signal_id")
        ordering = c["operator"] in ("gt", "gte", "lt", "lte")
        if ordering and vt != "numeric":
            errs.append(f"condition {c['condition_id']}: operator {c['operator']} needs a numeric signal, got {vt}")
        if cs is not None:
            if cs not in sig_type:
                errs.append(f"condition {c['condition_id']}: unknown comparison signal {cs}")
            else:
                if sig_type[cs] != vt:
                    errs.append(f"condition {c['condition_id']}: comparison type {sig_type[cs]} != signal type {vt}")
                if ordering and sig_type[cs] != "numeric":
                    errs.append(f"condition {c['condition_id']}: ordering operator needs numeric comparison signal")
        else:
            lit = ("boolean" if c.get("bool_value") is not None else
                   "text" if c.get("text_value") is not None else
                   "numeric" if c.get("numeric_value") is not None else None)
            if lit and lit != vt:
                errs.append(f"condition {c['condition_id']}: literal type {lit} != signal type {vt}")
    return errs


# ---------------------------------------------------------------- build (atomic)
def build_db(data, db_path, fwd):
    fd, tmp = tempfile.mkstemp(suffix=".sqlite", dir=os.path.dirname(db_path)); os.close(fd); os.remove(tmp)
    conn = sqlite3.connect(tmp)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(open(SCHEMA, encoding="utf-8").read())
    counts = {}
    try:
        conn.execute("BEGIN")
        for table in INSERT_ORDER:
            rows = data.get(table, [])
            n = 0
            for r in rows:
                if table == "problem_problem_relations" and r.get("ppr_id") in fwd:
                    continue
                keys = list(r.keys())
                vals = [int(r[k]) if isinstance(r[k], bool) else r[k] for k in keys]
                conn.execute(f'INSERT INTO "{table}" ({",".join(keys)}) VALUES ({",".join("?"*len(keys))})', vals)
                n += 1
            expected = len(rows) - sum(1 for r in rows if table == "problem_problem_relations" and r.get("ppr_id") in fwd)
            if n != expected:
                raise RuntimeError(f"row-count mismatch on {table}: inserted {n}, expected {expected}")
            counts[table] = n
        conn.execute("COMMIT")
    except Exception as e:
        conn.close(); os.remove(tmp)
        raise SystemExit(f"INSERT failed, no DB written: {e}")
    return conn, counts, tmp


# ---------------------------------------------------------------- evaluators (read SQLite)
def _cmp(op, a, b):
    if op == "exists":
        return a is not None
    if op in ("gt", "gte", "lt", "lte"):
        if not isinstance(a, (int, float)) or not isinstance(b, (int, float)) or isinstance(a, bool) or isinstance(b, bool):
            raise TypeError(f"operator {op} needs numeric operands, got {a!r},{b!r}")
        return {"gt": a > b, "gte": a >= b, "lt": a < b, "lte": a <= b}[op]
    if op == "eq":
        return a == b
    if op == "ne":
        return a != b
    raise ValueError(op)

def _expected(nv, tv, bv, cs, state):
    if cs is not None:
        if cs not in state: raise KeyError(f"comparison signal not provided: {cs}")
        return state[cs]
    if bv is not None: return bool(bv)
    if tv is not None: return tv
    return nv

def evaluate_group(conn, group_id, state):
    logic = conn.execute("SELECT logic FROM rule_groups WHERE group_id=?", (group_id,)).fetchone()[0]
    results = []
    for sig, op, nv, tv, bv, cs in conn.execute(
            "SELECT signal_id,operator,numeric_value,text_value,bool_value,comparison_signal_id FROM rule_conditions WHERE group_id=?", (group_id,)):
        if sig not in state:
            raise KeyError(f"signal not provided: {sig}")   # never silently treat as False
        results.append(_cmp(op, state[sig], _expected(nv, tv, bv, cs, state)))
    for (child,) in conn.execute("SELECT group_id FROM rule_groups WHERE parent_group_id=?", (group_id,)):
        results.append(evaluate_group(conn, child, state))
    return all(results) if logic == "AND" else any(results)

def eval_rule(conn, rule_id, state):
    roots = [g for (g,) in conn.execute("SELECT group_id FROM rule_groups WHERE rule_id=? AND parent_group_id IS NULL", (rule_id,))]
    return all(evaluate_group(conn, g, state) for g in roots)

def tier_of(conn, policy_id, state):
    for tier, rid in conn.execute("SELECT tier,condition_rule_id FROM tier_rules WHERE policy_id=? ORDER BY order_index", (policy_id,)):
        if eval_rule(conn, rid, state):
            return tier
    return None

def config_dimension(conn, config_id, dimension):
    if dimension == "kex_class":
        return conn.execute("SELECT k.kex_class FROM configurations c JOIN kex_profiles k ON c.kex_profile_id=k.kex_profile_id WHERE c.config_id=?", (config_id,)).fetchone()[0]
    if dimension == "auth_profile_id":
        return conn.execute("SELECT auth_profile_id FROM configurations WHERE config_id=?", (config_id,)).fetchone()[0]
    raise ValueError(dimension)

def rank_pair(conn, policy_id, a, b, pq_auth_required):
    for _, dim, pref, less, cond in conn.execute(
            "SELECT preference_rule_id,dimension,preferred_value,less_preferred_value,condition_rule_id FROM policy_preference_rules WHERE policy_id=? ORDER BY priority", (policy_id,)):
        if cond and not eval_rule(conn, cond, {"policy_pq_auth_required": pq_auth_required}):
            continue
        va, vb = config_dimension(conn, a, dim), config_dimension(conn, b, dim)
        if va == pref and vb == less: return a
        if vb == pref and va == less: return b
    return None

def gate_decision(conn, gate_rule_id, state):
    """Returns the GATE result only — never declares overall viability."""
    cond, on_t, on_f, effect, reason, nxt = conn.execute(
        "SELECT condition_rule_id,on_true_status,on_false_status,eligibility_effect,rejection_reason_code,next_action FROM gate_rules WHERE gate_rule_id=?", (gate_rule_id,)).fetchone()
    status = on_t if eval_rule(conn, cond, state) else on_f
    if status == "failed":
        return {"gate_status": status, "eligibility_effect": effect, "rejection_reason_code": reason, "next_action": nxt}
    return {"gate_status": status, "eligibility_effect": "no_change"}

def handling_effect(conn, problem_id, policy_id, state):
    """First matching problem_handling_rule's effect (exclude/penalize/advise/ignore)."""
    for effect, cond in conn.execute(
            "SELECT effect,condition_rule_id FROM problem_handling_rules WHERE problem_id=? AND policy_id=? ORDER BY priority",
            (problem_id, policy_id)):
        if eval_rule(conn, cond, state):
            return effect
    return None

def evaluate_eligibility(gate_results):
    """Aggregate gate results into overall eligibility (passing one gate != viable)."""
    for r in gate_results:
        if r.get("gate_status") == "failed" and r.get("eligibility_effect") == "reject":
            return {"eligibility_status": "rejected", "tier": None,
                    "rejection_reason_code": r.get("rejection_reason_code"), "next_action": r.get("next_action")}
    if any(r["gate_status"] in ("error", "not_run") for r in gate_results):
        return {"eligibility_status": "undecided"}
    if gate_results and all(r["gate_status"] in ("passed", "not_applicable") for r in gate_results):
        return {"eligibility_status": "viable"}
    return {"eligibility_status": "undecided"}


# ---------------------------------------------------------------- semantic validation (post-build)
def validate_semantic(conn):
    errs = []
    fk = conn.execute("PRAGMA foreign_key_check").fetchall()
    if fk:
        errs.append(f"foreign_key_check violations: {fk}")
    # tier exactly-one over all combos of the three tier signals
    sigs = ["configuration_viable", "provides_pq_key_establishment", "requires_explicit_tradeoff"]
    for combo in itertools.product([True, False], repeat=3):
        st = dict(zip(sigs, combo))
        matched = [t for (t,) in conn.execute("SELECT tier FROM tier_rules WHERE policy_id='balanced'")
                   if eval_rule(conn, conn.execute("SELECT condition_rule_id FROM tier_rules WHERE tier=? AND policy_id='balanced'", (t,)).fetchone()[0], st)]
        if st["configuration_viable"] and len(matched) != 1:
            errs.append(f"tier ambiguity at {st}: {matched}")
        if not st["configuration_viable"] and matched:
            errs.append(f"non-viable matched a tier at {st}: {matched}")
    return errs


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["partial", "strict"], default="partial")
    ap.add_argument("--db", default=os.path.join(ROOT, "database", "kb.sqlite"))
    args = ap.parse_args()

    data, enums = load_knowledge()
    cols = schema_columns()
    errs, fwd = validate_structural(data, enums, cols, args.mode)
    if errs:
        print(f"STRUCTURAL VALIDATION FAILED ({args.mode}):")
        for e in errs: print("  -", e)
        sys.exit(1)
    conn, counts, tmp = build_db(data, args.db, fwd)
    serrs = validate_semantic(conn)
    conn.close()
    if serrs:
        os.remove(tmp)
        print("SEMANTIC VALIDATION FAILED:")
        for e in serrs: print("  -", e)
        sys.exit(1)
    os.replace(tmp, args.db)        # atomic: last good DB survives a failed build
    print(f"OK [{args.mode}] -> {args.db}")
    print(f"   tables_with_rows={len([t for t,n in counts.items() if n])} rows={sum(counts.values())}")
    if fwd: print(f"   forward references (skipped in partial): {fwd}")


if __name__ == "__main__":
    main()
