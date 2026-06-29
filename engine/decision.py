#!/usr/bin/env python3
"""StarShield Decision Engine.

recommend(context) reads the validated knowledge base (database/kb.sqlite) and,
for the declared network/middlebox environment, evaluates every candidate
configuration (CFG-A..F) under the Balanced policy:

  eligibility (handling 'exclude')  ->  tier  ->  penalties  ->  ranking
  + applicable problems (with handling effect + provenance badge)
  + recommended mitigations, bucketed and requirement-filtered for the context
  + honest provenance: measured-by-us vs standard vs practice vs inherent

It REUSES the rule-evaluation primitives from engine.rules (which re-exports
build_kb), so the engine evaluates the SAME logic the validator/tests check.
Nothing here is a measurement; live scanning is future work. Measured numbers
(ClientHello bytes) are read from the lab summary, not hardcoded.
"""
import os, json, sqlite3, functools
import engine.rules as R

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "database", "kb.sqlite")
CH_SUMMARY = os.path.join(ROOT, "lab", "results", "summary",
                          "clienthello_and_mtu", "single_hybrid_group.json")
TCP_OVERHEAD = 40  # IP(20)+TCP(20); MSS ~= MTU - overhead

POSITIVE = {"mitigates", "conditionally_mitigates", "reduces_impact",
            "detects", "provides_assurance", "prevents_future_occurrence"}
STRENGTH = {"mitigates": 3, "reduces_impact": 2, "conditionally_mitigates": 1,
            "provides_assurance": 0, "detects": 0, "prevents_future_occurrence": 0}
TIER_RANK = {"recommended": 0, "conditional": 1, "baseline": 2, None: 3}


# ---- measured ClientHello bytes by kex_class (from the lab, not hardcoded) ----
def _measured_ch_bytes():
    s = json.load(open(CH_SUMMARY, encoding="utf-8"))["summary"]
    return {"classical": s["classical"]["clienthello_bytes"],
            "pq_only": s["pq_only"]["clienthello_bytes"],
            "hybrid": s["hybrid_single"]["clienthello_bytes"]}


def _badge_for_problem(conn, problem_id):
    # Returns (provenance_kind, plain-text label). The UI maps kind -> an icon.
    levels = {r[0] for r in conn.execute(
        "SELECT evidence_level FROM problem_claims WHERE problem_id=?", (problem_id,))}
    if levels & {"direct", "fault_injection"}:
        return ("measured", "measured by us")
    if "standards" in levels:
        return ("standard", "standards")
    if "literature" in levels:
        return ("literature", "literature")
    return ("inherent", "inherent / advisory")


def _badge_for_mitigation(status):
    return {"rfc": ("standard", "standard"),
            "ietf_draft": ("standard", "IETF draft"),
            "industry_practice": ("practice", "industry practice"),
            "research_draft": ("research", "research / future"),
            "research_industry_practice": ("research", "research / future"),
            "research_proposal": ("research", "research / future")}.get(
        status, ("practice", "practice"))


def _context_capabilities(conn, context):
    allcaps = [r[0] for r in conn.execute("SELECT capability_id FROM capabilities")]
    if context.get("environment") == "testbed":
        return set(allcaps)                       # testbed has everything incl. CAP-TESTBED-ENV
    return {c for c in allcaps if c != "CAP-TESTBED-ENV"}


def _bucket_mitigations(conn, problem_ids, context, caps):
    """Bucket the mitigations addressing the applicable problems for this context."""
    if not problem_ids:
        return {}
    q = ",".join("?" * len(problem_ids))
    rows = conn.execute(
        f"SELECT r.mitigation_id, r.relation_type, m.name, m.status "
        f"FROM problem_mitigation_relations r JOIN mitigations m USING(mitigation_id) "
        f"WHERE r.problem_id IN ({q})", problem_ids).fetchall()
    mit = {}
    for mid, rel, name, status in rows:
        if rel not in POSITIVE:
            continue
        d = mit.setdefault(mid, {"name": name, "status": status, "rels": set()})
        d["rels"].add(rel)

    def reqs(mid, table, col):
        return [x[0] for x in conn.execute(f"SELECT {col} FROM {table} WHERE mitigation_id=?", (mid,))]

    buckets = {k: [] for k in ("Active", "Conditional", "Out-of-context",
                               "Future / research", "Knowledge / assurance", "Testbed-only")}
    for mid, d in mit.items():
        cap = reqs(mid, "mitigation_capability_requirements", "capability_id")
        tr = reqs(mid, "mitigation_transport_requirements", "transport_profile_id")
        cs = reqs(mid, "mitigation_connection_state_requirements", "connection_state")
        best = max(STRENGTH[r] for r in d["rels"])
        kind, badge = _badge_for_mitigation(d["status"])
        item = {"id": mid, "name": d["name"], "relations": sorted(d["rels"]),
                "provenance": kind, "badge": badge}
        unmet_env = [c for c in cap if c not in caps and conn.execute(
            "SELECT capability_type FROM capabilities WHERE capability_id=?", (c,)).fetchone()[0] == "environment"]
        unmet_cap = [c for c in cap if c not in caps and c not in unmet_env]
        if unmet_env:
            buckets["Testbed-only"].append(item)
        elif d["status"] in ("research_draft", "research_industry_practice", "research_proposal"):
            buckets["Future / research"].append(item)
        elif (tr and "TCP" not in tr) or (cs and context.get("connection", "full") not in cs):
            item["reason"] = f"needs transport {tr}" if tr and "TCP" not in tr else f"needs connection {cs}"
            buckets["Out-of-context"].append(item)
        elif unmet_cap:
            item["reason"] = f"needs capability {unmet_cap}"
            buckets["Out-of-context"].append(item)
        elif best == 0:
            buckets["Knowledge / assurance"].append(item)
        elif best == 1:
            buckets["Conditional"].append(item)
        else:
            buckets["Active"].append(item)
    return {k: v for k, v in buckets.items() if v}


def _c14_effect(kex_class, ch_bytes, mtu, loss):
    """C14 severity is graded by the EVALUATION CONTEXT (design: low MTU / high loss
    increase severity), NOT binary. Multi-segment at a standard, lossless path caused
    no measured failure -> advisory; it becomes a real penalty only under constraint."""
    if kex_class == "classical":
        return None, None
    if ch_bytes <= (mtu - TCP_OVERHEAD):
        return None, None                       # fits one segment
    if mtu <= 1280 or loss >= 3:
        return "penalize", "strong"
    if mtu < 1500 or loss > 0:
        return "penalize", "light"
    return "advise", None                       # multi-segment but benign at standard MTU


def _influence(pid, effect):
    """How this evidence influenced the decision:
       ranking            -> changed which config wins (hits some configs more)
       severity           -> environment-wide; raises urgency, not the config choice
       explanation_only   -> shown for transparency."""
    if pid in ("C5", "C7"):
        return "severity"                       # RTT/loss are mode-agnostic (measured near-identical)
    if pid == "C14":
        return "ranking" if effect == "penalize" else "severity"
    if pid == "C1":
        return "severity"                       # structural; affects all configs equally
    if effect in ("exclude", "penalize"):
        return "ranking"                        # C2/C13/C4/C11 differentiate configs
    return "explanation_only"


def _environment(context):
    """Environment-wide notes + which mitigations to prioritise. These raise
    severity / mitigation priority; they do NOT re-rank configs (RTT/loss hit all
    modes equally — our measurement showed near-identical handshake times)."""
    mtu, rtt, loss = context.get("mtu", 1500), context.get("rtt_ms", 50), context.get("loss_pct", 0)
    banners, prio = [], []
    if rtt >= 200:
        banners.append({"kind": "latency", "basis": "measured",
                        "text": f"بيئة عالية التأخّر (RTT {rtt}ms): التأخّر محكوم بالشبكة لكل الأنماط — الأولوية لاستئناف الجلسة وإنهاء الحافة (Edge)."})
        prio += ["M-SESSION-RESUMPTION", "M-0RTT-EARLY-DATA", "M-EDGE-TERMINATION"]
    if loss >= 3:
        banners.append({"kind": "loss", "basis": "measured",
                        "text": f"بيئة عالية الفقدان ({loss}%): الأولوية لضغط الشهادة وضبط IW10 والاستئناف."})
        prio += ["M-CERTIFICATE-COMPRESSION", "M-TCP-IW10", "M-SESSION-RESUMPTION"]
    if mtu < 1500:
        banners.append({"kind": "mtu", "basis": "measured",
                        "text": f"MTU مقيّد ({mtu}): الأولوية لتقليل حجم ClientHello (مجموعة هجينة موحّدة، ضبط MSS، ضغط الشهادة)."})
        prio += ["M-SINGLE-HYBRID-GROUP", "M-PMTUD-MSS", "M-AVOID-MULTIPLE-KEYSHARES", "M-CERTIFICATE-COMPRESSION"]
    return {"banners": banners, "priority_mitigations": list(dict.fromkeys(prio))}


def _build_state(kex_class, mb, fallback_enabled):
    mb = mb or {}
    return {
        "config_kex_class": kex_class,
        "provides_pq_key_establishment": kex_class != "classical",
        "problem_applicable": True,
        "middlebox_blocks_unknown_keyshare": bool(mb.get("blocks_unknown_keyshare")),
        "middlebox_clienthello_size_limited": bool(mb.get("clienthello_size_limit")),
        "middlebox_legacy_tls12": bool(mb.get("legacy_tls12")),
        "classical_fallback_enabled": bool(fallback_enabled),
    }


def assess_config(conn, cfg, context, ch_map, caps):
    kex_class = conn.execute(
        "SELECT k.kex_class FROM configurations c JOIN kex_profiles k "
        "ON c.kex_profile_id=k.kex_profile_id WHERE c.config_id=?", (cfg["config_id"],)).fetchone()[0]
    ch_bytes = ch_map.get(kex_class, ch_map["classical"])
    mtu, loss, rtt = context.get("mtu", 1500), context.get("loss_pct", 0), context.get("rtt_ms", 50)
    mb = context.get("middlebox") if context.get("middlebox", {}).get("present") else {}
    state = _build_state(kex_class, mb, context.get("fallback"))

    probs = conn.execute(
        "SELECT a.problem_id, p.title FROM configuration_problem_applicability a "
        "JOIN core_problems p USING(problem_id) WHERE a.config_id=? "
        "AND a.applicability IN ('applies','minimal') ORDER BY a.problem_id", (cfg["config_id"],)).fetchall()

    problems, excluded, penalties, advisories, weight = [], False, [], [], 0
    for pid, title in probs:
        if pid == "C14":                                   # size x MTU: graded by evaluation context
            effect, sev = _c14_effect(kex_class, ch_bytes, mtu, loss)
        elif pid == "C5":                                  # RTT latency: environment-wide severity, not ranking
            effect, sev = ("advise", "high") if rtt >= 200 else (None, None)
        elif pid == "C7":                                  # packet loss: environment-wide severity
            effect, sev = (("advise", "high" if loss >= 3 else "med")) if loss > 0 else (None, None)
        else:
            effect, sev = R.handling_effect(conn, pid, "balanced", state), None
        kind, badge = _badge_for_problem(conn, pid)
        problems.append({"id": pid, "title": title, "effect": effect, "severity": sev,
                         "provenance": kind, "badge": badge, "influence": _influence(pid, effect)})
        if effect == "exclude":
            excluded = True
        elif effect == "penalize":
            penalties.append(pid); weight += 2 if sev == "strong" else 1
        elif effect == "advise":
            advisories.append(pid)

    viable = not excluded
    state["configuration_viable"] = viable
    state["requires_explicit_tradeoff"] = bool(penalties)
    tier = R.tier_of(conn, "balanced", state) if viable else None

    mitig = _bucket_mitigations(conn, [p[0] for p in probs], context, caps)
    return {"config_id": cfg["config_id"], "role": cfg["role"], "kex_class": kex_class,
            "viable": viable, "excluded": excluded, "tier": tier,
            "ch_bytes": ch_bytes, "ch_multisegment": ch_bytes > (mtu - TCP_OVERHEAD),
            "penalties": penalties, "advisories": advisories, "penalty_weight": weight,
            "problems": problems, "mitigations": mitig}


def recommend(context=None):
    context = context or {}
    conn = sqlite3.connect(DB); conn.row_factory = sqlite3.Row
    ch_map = _measured_ch_bytes()
    caps = _context_capabilities(conn, context)
    configs = conn.execute("SELECT config_id, role FROM configurations ORDER BY config_id").fetchall()
    assessed = [assess_config(conn, c, context, ch_map, caps) for c in configs]

    # ranking: prefer viable, better tier, fewer penalties, then Balanced preference wins
    pq_auth_required = bool(context.get("policy_pq_auth_required"))
    def pref_wins(cid):
        return sum(1 for o in configs if o["config_id"] != cid and
                   R.rank_pair(conn, "balanced", cid, o["config_id"], pq_auth_required) == cid)
    for a in assessed:
        a["_pref"] = pref_wins(a["config_id"])
    assessed.sort(key=lambda a: (not a["viable"], TIER_RANK[a["tier"]],
                                 a["penalty_weight"], -a["_pref"]))
    for a in assessed:
        a.pop("_pref", None)
    recommended = next((a for a in assessed if a["viable"]), None)
    any_excluded = any(a["excluded"] for a in assessed)
    conn.close()

    # verdict label: distinguishes a true green light from "best viable PQ option"
    # and from a classical "operational fallback" forced by incompatibility.
    if not recommended:
        verdict = "none"
    elif recommended["tier"] == "recommended":
        verdict = "recommended"
    elif recommended["tier"] == "conditional":
        verdict = "best_viable_pq"
    elif recommended["kex_class"] == "classical" and any_excluded:
        verdict = "operational_fallback"
    else:
        verdict = "baseline"

    # per-config deployability status (presentation), and the three fixed perspectives
    rid = recommended["config_id"] if recommended else None
    for a in assessed:
        if a["excluded"]:
            a["status"] = "not_suitable"
        elif a["config_id"] == rid and verdict == "operational_fallback":
            a["status"] = "operational_fallback"
        elif a["tier"] == "conditional":
            a["status"] = "conditional"
        else:
            a["status"] = "deployable"          # recommended/baseline that works as-is
    perspectives = {"most_secure": "CFG-D",      # hybrid KEX + ML-DSA = max defense-in-depth
                    "most_compatible": "CFG-A",  # classical = fewest compatibility problems
                    "recommended": rid}

    return {
        "policy": "balanced",
        "context": context,
        "recommended": rid,
        "verdict": verdict,
        "perspectives": perspectives,
        "environment": _environment(context),
        "configurations": assessed,
        "assumptions": [
            "Advisor reasons over our knowledge base; it does NOT live-scan (future work).",
            "Measured ClientHello sizes come from our lab (classical 379B, PQ/hybrid ~1525-1557B).",
            "Middlebox effects are based on your declaration + standards, not our measurement.",
            "Only C4/C5/C7/C14 are experimentally validated; the rest are standards/inherent.",
        ],
    }


if __name__ == "__main__":
    import pprint
    pprint.pp(recommend({"mtu": 1500, "connection": "full", "environment": "production"})["recommended"])
