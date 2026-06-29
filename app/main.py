#!/usr/bin/env python3
"""StarShield Advisor — FastAPI backend.

Thin web layer over engine.decision. It does NOT contain decision logic; it just
exposes the engine and serves the single-page UI.

Run from the repo root:
    uvicorn app.main:app --reload
then open http://127.0.0.1:8000/
"""
import os
import yaml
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


# Serve the single-page UI (registered last so /api/* takes precedence).
app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
