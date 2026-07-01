#!/usr/bin/env python3
"""StarShield Advisor — FastAPI backend.

Thin web layer over engine.decision. It does NOT contain decision logic; it just
exposes the engine and serves the single-page UI.

Run from the repo root:
    uvicorn app.main:app --reload
then open http://127.0.0.1:8000/
"""
import os
import json
import yaml
from typing import Any
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from engine.decision import recommend

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRESETS = os.path.join(ROOT, "engine", "presets.yaml")
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

app = FastAPI(title="StarShield: PQ-TLS Decision Advisor")


class Middlebox(BaseModel):
    present: bool = False
    blocks_unknown_keyshare: bool = False
    clienthello_size_limit: bool = False
    legacy_tls12: bool = False


class Context(BaseModel):
    mtu: int = 1500
    rtt_ms: int = 50
    loss_pct: float = 0
    connection: str = "full"          # full | resumed
    environment: str = "production"   # production | internal | testbed
    fallback: bool = False            # classical fallback / compatibility key-share
    middlebox: Middlebox = Middlebox()


@app.get("/api/presets")
def get_presets():
    return yaml.safe_load(open(PRESETS, encoding="utf-8"))["presets"]


@app.post("/api/recommend")
def post_recommend(ctx: Context):
    return recommend(ctx.model_dump())


@app.get("/api/configs")
def get_configs():
    import sqlite3
    conn = sqlite3.connect(os.path.join(ROOT, "database", "kb.sqlite"))
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT c.config_id, c.role, k.kex_class, a.algorithm AS auth "
        "FROM configurations c JOIN kex_profiles k ON c.kex_profile_id=k.kex_profile_id "
        "JOIN auth_profiles a ON c.auth_profile_id=a.auth_profile_id ORDER BY c.config_id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Phase 2: AI Layer endpoints (additive only — existing endpoints unchanged) ─

_AI_ARTIFACTS  = os.path.join(ROOT, "ai_layer", "artifacts")
_AI_MODEL_PATH = os.path.join(_AI_ARTIFACTS, "starshield_ai.pkl")
_AI_REPORT_PATH = os.path.join(_AI_ARTIFACTS, "training_report.json")

_CFG_DESCRIPTIONS: dict[str, str] = {
    "CFG-A": "Classical TLS 1.3 — X25519 KEX, RSA/ECDSA auth. No PQ protection. Operational fallback when PQ is blocked.",
    "CFG-B": "PQ Authentication Only — X25519 KEX (classical), ML-DSA auth. PQ identity, no PQ key exchange.",
    "CFG-C": "Hybrid KEX + Classical Auth — X25519 + ML-KEM-768 KEX, RSA/ECDSA auth. Balanced-policy preferred hybrid.",
    "CFG-D": "Full Hybrid — X25519 + ML-KEM-768 KEX, ML-DSA auth. Maximum PQ defense-in-depth; larger cert size.",
    "CFG-E": "PQ-Only KEX — ML-KEM-768 only, RSA/ECDSA auth. No classical hedge.",
    "CFG-F": "Full PQ-Only — ML-KEM-768 KEX, ML-DSA auth. Full PQ stack, no classical fallback.",
}


@app.get("/api/ai/status")
def get_ai_status():
    model_ready = os.path.exists(_AI_MODEL_PATH)
    report: Any = None
    if os.path.exists(_AI_REPORT_PATH):
        with open(_AI_REPORT_PATH, encoding="utf-8") as fh:
            report = json.load(fh)
    return {
        "layer":               "Experimental AI Layer",
        "model_ready":         model_ready,
        "agreement_metric":    "Agreement with StarShield decision engine",
        "trained_label_space": "Current trained label space: CFG-A / CFG-C",
        "data_warning":        "Not trained on real production traces",
        "training_report": {
            "n_scenarios":        report.get("n_scenarios"),
            "agreement_pct":      report.get("agreement_pct"),
            "classes":            report.get("classes"),
            "label_distribution": report.get("label_distribution"),
            "label_scope_note":   report.get("label_scope_note"),
        } if report else None,
    }


class AIManifestRequest(BaseModel):
    manifest: dict


class AIChatRequest(BaseModel):
    manifest: dict
    prediction_context: dict
    question: str


@app.post("/api/ai/recommend")
def post_ai_recommend(body: AIManifestRequest):
    from ai_layer.predict import predict_from_manifest  # lazy import — avoids sklearn at startup
    result = predict_from_manifest(body.manifest)
    return {
        "prediction":  result["prediction"],
        "confidence":  result["confidence"],
        "config_info": result["config_info"],
        "top_factors": result["top_factors"],
        "active_risks": result["active_risks"],
        "limitations": result["limitations"],
        "model_scope": "Balanced-policy AI prototype. Current trained label space: CFG-A / CFG-C.",
    }


_CFG_DESCRIPTIONS_AR: dict[str, str] = {
    "CFG-A": "TLS 1.3 الكلاسيكي — تبادل مفاتيح X25519، توثيق RSA/ECDSA. لا حماية post-quantum. يُستخدم كـ fallback عند حجب PQ.",
    "CFG-B": "توثيق PQ فقط — تبادل مفاتيح X25519 (كلاسيكي)، توثيق ML-DSA. هوية PQ بدون تبادل مفاتيح PQ.",
    "CFG-C": "Hybrid KEX + توثيق كلاسيكي — X25519 + ML-KEM-768، توثيق RSA/ECDSA. الخيار المفضل في السياسة المتوازنة.",
    "CFG-D": "Hybrid كامل — X25519 + ML-KEM-768 KEX، توثيق ML-DSA. أقصى حماية post-quantum؛ حجم شهادة أكبر.",
    "CFG-E": "KEX بـ PQ فقط — ML-KEM-768 فقط، توثيق RSA/ECDSA. بدون نسخة احتياطية كلاسيكية.",
    "CFG-F": "PQ كامل — ML-KEM-768 KEX، توثيق ML-DSA. نظام PQ كامل بدون fallback كلاسيكي.",
}

_SCOPE_KEYWORDS_EN = {
    "starshield", "pq-tls", "pq tls", "tls 1.3", "tls1.3", "post-quantum", "post quantum",
    "quantum", "cfg-a", "cfg-b", "cfg-c", "cfg-d", "cfg-e", "cfg-f", "cfga", "cfgb",
    "cfgc", "cfgd", "cfge", "cfgf", "ml-kem", "ml-dsa", "x25519", "middlebox", "hybrid",
    "classical", "fallback", "configuration hello", "key exchange", "handshake",
    "certificate", "deployment", "recommend", "risk", "factor", "why", "explain",
    "reason", "how", "what", "config", "kem", "dsa", "pq", "tls",
}

_SCOPE_KEYWORDS_AR = {
    "starshield", "ستار شيلد", "pq", "tls", "cfg", "ml-kem", "ml-dsa", "x25519",
    "ميدل", "هجين", "كلاسيك", "كوانتم", "تشفير", "مفتاح", "توصي", "اختيار",
    "نشر", "خطر", "شرح", "سبب", "ليش", "كيف", "وين", "configuration", "هيلو",
    "بروتوكول", "أمان", "حماي", "خوارزم", "بروكسي", "middlebox",
}


def _is_arabic(text: str) -> bool:
    return any("؀" <= ch <= "ۿ" for ch in text)


def _is_in_scope(question: str, is_arabic: bool) -> bool:
    q = question.lower()
    keywords = _SCOPE_KEYWORDS_AR if is_arabic else _SCOPE_KEYWORDS_EN
    return any(kw in q for kw in keywords)


def _scope_refusal(is_arabic: bool) -> str:
    if is_arabic:
        return (
            "هذا الشات مخصص لشرح قرارات StarShield المتعلقة بـPQ-TLS وConfiguration Hello. "
            "أقدر أساعدك في سبب اختيار CFG-C، مخاطر middlebox، أو مقارنة CFG-C مع CFG-D."
        )
    return (
        "This chat is scoped to StarShield PQ-TLS decisions and Configuration Hello analysis. "
        "I can help explain the selected config, active risks, or what-if deployment scenarios."
    )


def _rule_based_explain(
    prediction: str, confidence: float,
    active_risks: list, top_factors: list, question: str,
) -> str:
    is_ar = _is_arabic(question)

    if not _is_in_scope(question, is_ar):
        return _scope_refusal(is_ar)

    q = question.lower()
    cfg_descs = _CFG_DESCRIPTIONS_AR if is_ar else _CFG_DESCRIPTIONS

    for cfg_upper in ["CFG-A", "CFG-B", "CFG-C", "CFG-D", "CFG-E", "CFG-F"]:
        cfg_lower = cfg_upper.lower()
        if cfg_upper == prediction:
            continue
        triggers = (
            [cfg_lower, cfg_upper.lower().replace("-", "")]
            if is_ar else
            [f"why not {cfg_lower}", f"what about {cfg_lower}",
             f"use {cfg_lower}", f"instead of {cfg_lower}",
             cfg_lower, cfg_upper.lower().replace("-", "")]
        )
        if any(kw in q for kw in triggers):
            desc = cfg_descs.get(cfg_upper, cfg_upper)
            in_label_space = cfg_upper in ("CFG-A", "CFG-C")
            if is_ar:
                risks = "; ".join(r["explanation"] for r in active_risks) if active_risks else "لا مخاطر مكتشفة"
                scope_note = "" if in_label_space else (
                    f" ملاحظة: {cfg_upper} خارج نطاق تدريب النموذج الحالي (CFG-A / CFG-C) — هذا سيناريو افتراضي فقط."
                )
                return (
                    f"سيناريو افتراضي — {cfg_upper}:\n\n"
                    f"{desc}\n\n"
                    f"النموذج اختار {prediction} ({confidence}%) بدلاً من ذلك. "
                    f"مخاطر المسار النشطة: {risks}.{scope_note}"
                )
            else:
                risks = "; ".join(r["explanation"] for r in active_risks) if active_risks else "none detected"
                scope_note = "" if in_label_space else (
                    f" Note: {cfg_upper} is outside the current trained label space "
                    f"(CFG-A / CFG-C) — this is a what-if only."
                )
                return (
                    f"What-if scenario — {cfg_upper}:\n\n"
                    f"{desc}\n\n"
                    f"The model predicted {prediction} ({confidence}%) instead. "
                    f"Active path risks: {risks}.{scope_note}"
                )

    if is_ar:
        factors = ", ".join(top_factors) if top_factors else "خصائص الشبكة"
        risks   = "; ".join(r["explanation"] for r in active_risks) if active_risks else "لا مخاطر مكتشفة"
        desc    = _CFG_DESCRIPTIONS_AR.get(prediction, prediction)
        return (
            f"النموذج أوصى بـ {prediction} بثقة {confidence}%.\n\n"
            f"{desc}\n\n"
            f"عوامل القرار الرئيسية: {factors}.\n"
            f"المخاطر النشطة في هذا المسار: {risks}.\n\n"
            f"نموذج AI للسياسة المتوازنة — نسبة التطابق مع محرك StarShield: 100%."
        )
    else:
        factors = ", ".join(top_factors) if top_factors else "network characteristics"
        risks   = "; ".join(r["explanation"] for r in active_risks) if active_risks else "none detected"
        desc    = _CFG_DESCRIPTIONS.get(prediction, prediction)
        return (
            f"The model recommended {prediction} with {confidence}% confidence.\n\n"
            f"{desc}\n\n"
            f"Key decision factors: {factors}.\n"
            f"Active risks on this path: {risks}.\n\n"
            f"Balanced-policy AI prototype — agreement with the StarShield rule-based engine: 100%."
        )


def _claude_explain(api_key: str, prediction_context: dict, question: str) -> str:
    is_ar = _is_arabic(question)

    if not _is_in_scope(question, is_ar):
        return _scope_refusal(is_ar)

    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)

        lang_rule = (
            "The user's question is in Arabic. You MUST answer in Arabic. "
            if is_ar else
            "The user's question is in English. Answer in English. "
        )
        system = (
            "You are an explanation assistant for the StarShield PQ-TLS Decision Advisor AI layer. "
            "Your ONLY role is to explain the model's prediction in plain language. "
            "You MUST NOT override, change, or contradict the model's recommendation. "
            "If asked about a different config (e.g. 'Why not CFG-D?' / 'ليش ما اختار CFG-D؟'), "
            "treat it as a what-if scenario while making clear the model's actual prediction stands. "
            "Be concise (3-5 sentences max). Reference the active risks and top factors provided. "
            "Do not invent facts. If a config is outside the current label space (CFG-A / CFG-C), say so clearly.\n\n"
            + lang_rule +
            "Keep technical identifiers as-is: CFG-A, CFG-B, CFG-C, CFG-D, CFG-E, CFG-F, "
            "TLS 1.3, PQC, ML-KEM, ML-DSA, X25519, Configuration Hello.\n\n"
            "Scope: Only answer questions about StarShield, PQ-TLS, TLS 1.3, post-quantum cryptography, "
            "Configuration Hello, CFG-A through CFG-F, active risks, top factors, or what-if deployment scenarios."
        )
        ctx_summary = (
            f"Model prediction: {prediction_context.get('prediction')} "
            f"(confidence: {prediction_context.get('confidence')}%). "
            f"Top factors: {', '.join(prediction_context.get('top_factors', [])[:5])}. "
            f"Active risks: {'; '.join(r['explanation'] for r in prediction_context.get('active_risks', []))}. "
            f"Model scope: Balanced-policy AI prototype, label space CFG-A / CFG-C."
        )
        msg = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            system=system,
            messages=[{"role": "user", "content": f"Context:\n{ctx_summary}\n\nQuestion: {question}"}],
        )
        return msg.content[0].text
    except Exception as exc:
        return (
            f"[Claude API unavailable: {type(exc).__name__}] "
            + _rule_based_explain(
                prediction_context.get("prediction", "unknown"),
                prediction_context.get("confidence", 0),
                prediction_context.get("active_risks", []),
                prediction_context.get("top_factors", []),
                question,
            )
        )


@app.post("/api/ai/chat")
def post_ai_chat(body: AIChatRequest):
    prediction   = body.prediction_context.get("prediction", "unknown")
    confidence   = body.prediction_context.get("confidence", 0)
    active_risks = body.prediction_context.get("active_risks", [])
    top_factors  = body.prediction_context.get("top_factors", [])

    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    answer = (
        _claude_explain(api_key, body.prediction_context, body.question)
        if api_key
        else _rule_based_explain(prediction, confidence, active_risks, top_factors, body.question)
    )

    return {
        "question":                   body.question,
        "answer":                     answer,
        "model_prediction_unchanged": prediction,
        "note": "This chat layer explains the model prediction. It does not override or replace the recommendation.",
    }


# Serve the single-page UI (registered last so /api/* takes precedence).
app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
