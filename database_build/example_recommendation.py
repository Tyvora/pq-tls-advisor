#!/usr/bin/env python3
"""
StarShield — example recommendation reader over kb.sqlite.

NOTE: this is an ILLUSTRATIVE reader, not the Decision Engine (which is the next
roadmap layer; see KNOWLEDGE_BASE_SCHEMA.md's Knowledge/Observation/Inference/
Decision separation). Its only job is to prove the KB already carries every signal
the engine will need to bucket mitigations honestly — so nothing future_scope,
testbed-only, or knowledge-only ever shows up as a plain "recommended" item.

Bucketing is derived from data, NOT from a stored lifecycle column:
  - Testbed-only       : requires an `environment` capability the context lacks
  - Out-of-context     : transport/connection requirement unmet for THIS context
  - Future / research  : mitigation.status in research_*
  - Knowledge/assurance: only provides_assurance/detects/prevents relations
  - Conditional        : best relation = conditionally_mitigates
  - Active             : mitigates / reduces_impact, all requirements satisfied

Run:  python database_build/example_recommendation.py
"""
import os, sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "database", "kb.sqlite")

STRENGTH = {"mitigates": 3, "reduces_impact": 2, "conditionally_mitigates": 1,
            "provides_assurance": 0, "detects": 0, "prevents_future_occurrence": 0}
POSITIVE = set(STRENGTH)  # 'introduces' / 'worsens' are tradeoff edges, never recommendations


def recommend(conn, config_id, context):
    cfg = conn.execute("SELECT * FROM configurations WHERE config_id=?", (config_id,)).fetchone()
    probs = [r["problem_id"] for r in conn.execute(
        "SELECT problem_id FROM configuration_problem_applicability "
        "WHERE config_id=? AND applicability IN ('applies','minimal')", (config_id,))]
    qmarks = ",".join("?" * len(probs))
    rows = conn.execute(
        f"SELECT r.mitigation_id, r.problem_id, r.relation_type, m.name, m.status "
        f"FROM problem_mitigation_relations r JOIN mitigations m USING(mitigation_id) "
        f"WHERE r.problem_id IN ({qmarks})", probs).fetchall()

    # gather per mitigation
    mit = {}
    for r in rows:
        if r["relation_type"] not in POSITIVE:
            continue
        d = mit.setdefault(r["mitigation_id"], {"name": r["name"], "status": r["status"], "rels": []})
        d["rels"].append((r["problem_id"], r["relation_type"]))

    def reqs(mid, table, col):
        return [x[0] for x in conn.execute(f"SELECT {col} FROM {table} WHERE mitigation_id=?", (mid,))]

    buckets = {k: [] for k in
               ["Active", "Conditional", "Out-of-context", "Future / research",
                "Knowledge / assurance", "Testbed-only"]}

    for mid, d in mit.items():
        cap = reqs(mid, "mitigation_capability_requirements", "capability_id")
        tr = reqs(mid, "mitigation_transport_requirements", "transport_profile_id")
        cs = reqs(mid, "mitigation_connection_state_requirements", "connection_state")
        best = max(STRENGTH[rt] for _, rt in d["rels"])
        label = f"{d['name']}  [{', '.join(sorted({rt for _, rt in d['rels']}))}]"

        unmet_env = [c for c in cap if c not in context["capabilities"]
                     and conn.execute("SELECT capability_type FROM capabilities WHERE capability_id=?", (c,)).fetchone()[0] == "environment"]
        unmet_cap = [c for c in cap if c not in context["capabilities"] and c not in unmet_env]
        if unmet_env:
            buckets["Testbed-only"].append(label + f"  (needs {unmet_env})")
        elif d["status"] in ("research_draft", "research_industry_practice"):
            buckets["Future / research"].append(label + f"  (status={d['status']})")
        elif (tr and context["transport"] not in tr) or (cs and context["connection_state"] not in cs):
            why = f"needs transport {tr}" if (tr and context["transport"] not in tr) else f"needs connection {cs}"
            buckets["Out-of-context"].append(label + f"  ({why})")
        elif unmet_cap:
            buckets["Out-of-context"].append(label + f"  (needs capability {unmet_cap})")
        elif best == 0:
            buckets["Knowledge / assurance"].append(label)
        elif best == 1:
            buckets["Conditional"].append(label)
        else:
            buckets["Active"].append(label)
    return cfg, probs, buckets


def c4(conn, config_id):
    row = conn.execute("SELECT applicability FROM configuration_problem_applicability "
                       "WHERE config_id=? AND problem_id='C4'", (config_id,)).fetchone()
    return row["applicability"] if row else "na"


def main():
    conn = sqlite3.connect(DB); conn.row_factory = sqlite3.Row
    all_caps = [r["capability_id"] for r in conn.execute("SELECT capability_id FROM capabilities")]
    # Production MVP context: TLS-over-TCP, full handshake, modern stack supports every
    # TLS/KEX feature, but is NOT a testbed (CAP-TESTBED-ENV absent).
    context = {"transport": "TCP", "connection_state": "full",
               "capabilities": [c for c in all_caps if c != "CAP-TESTBED-ENV"]}

    for config_id, role in [("CFG-C", "RECOMMENDED base under Balanced (hybrid KEX + classical auth -> C4 N/A)"),
                            ("CFG-D", "CONDITIONAL under Balanced (hybrid KEX + ML-DSA auth -> activates C4)")]:
        cfg, probs, buckets = recommend(conn, config_id, context)
        print(f"\n{'='*78}\n{config_id} - {role}")
        print(f"  C4 (PQ auth flight): {c4(conn, config_id)}   |   context: TCP, full handshake, production")
        print(f"  applicable problems: {', '.join(probs)}")
        for name, items in buckets.items():
            if items:
                print(f"\n  -- {name} ({len(items)}) --")
                for it in sorted(items):
                    print(f"     {it}")
    conn.close()


if __name__ == "__main__":
    main()
