"""FastAPI app. Run: uvicorn claimguard.main:app --app-dir backend --port 8000"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from . import arena, db, llm, pipeline, registry
from .models import ApprovalIn, ArenaRunIn, CampaignIn, RunIn, VersionIn

ROOT = Path(__file__).resolve().parents[2]
app = FastAPI(title="ClaimGuard", version="0.1.0")
db.init_db()


def _404(x, what="not found"):
    if x is None:
        raise HTTPException(404, what)
    return x


@app.get("/api/health")
def health():
    return {"ok": True, "live_llm": llm.live_available(), "model": llm.DEFAULT_MODEL if llm.live_available() else None,
            "policy_snapshot": registry.policy_snapshot_id(), "budget_usd": llm.MAX_USD, "provider_breaker": llm.breaker_state(), "spent_usd": round(llm.spent_usd(), 5)}


@app.get("/api/fixtures/sample")
def sample():
    return json.loads((ROOT / "fixtures" / "sample_campaign.json").read_text())


@app.post("/api/campaigns")
def create_campaign(body: CampaignIn):
    return pipeline.create_campaign(body.model_dump())


@app.get("/api/campaigns")
def list_campaigns():
    return db.rows("SELECT id, name, markets, channel, data_label, created_at FROM campaigns ORDER BY created_at DESC")


@app.get("/api/campaigns/{cid}")
def get_campaign(cid: str):
    c = _404(pipeline.get_campaign(cid))
    c["versions"] = db.rows("SELECT id, parent_id, seq, market_branch, content_hash, author, note, created_at FROM versions"
                            " WHERE campaign_id=? ORDER BY seq", (cid,))
    for v in c["versions"]:
        g = pipeline.gate(v["id"])
        v["gate"] = {"eligible": g["eligible_for_approval"], "released": g["released"], "latest_run_id": g["latest_run_id"]}
    return c


@app.post("/api/campaigns/{cid}/versions")
def create_version(cid: str, body: VersionIn):
    _404(pipeline.get_campaign(cid))
    try:
        return pipeline.create_version(cid, body.copy, body.parent_id, body.market_branch, body.author, body.note,
                                       [{"type": "manual_edit"}])
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/versions/{vid}")
def get_version(vid: str):
    v = _404(pipeline.get_version(vid))
    v["runs"] = db.rows("SELECT id, status, mode, started_at, finished_at FROM runs WHERE version_id=? ORDER BY started_at DESC", (vid,))
    v["arena_runs"] = db.rows("SELECT id, status, completed, failed, attempted FROM arena_runs WHERE version_id=? ORDER BY started_at DESC", (vid,))
    return v


@app.get("/api/diff")
def version_diff(a: str, b: str):
    va, vb = _404(pipeline.get_version(a)), _404(pipeline.get_version(b))
    ra = db.one("SELECT id FROM runs WHERE version_id=? AND status='completed' ORDER BY started_at DESC LIMIT 1", (a,))
    rb = db.one("SELECT id FROM runs WHERE version_id=? AND status='completed' ORDER BY started_at DESC LIMIT 1", (b,))
    outcome = None
    if ra and rb:
        def keyed(rid):
            return {(c["rule_id"], c["market"], c["quote"] or ""): c["status"]
                    for c in db.rows("SELECT * FROM checks WHERE run_id=? AND status IN ('FAIL','REVIEW','ERROR')", (rid,))}
        ka, kb = keyed(ra["id"]), keyed(rb["id"])
        outcome = {"resolved": [list(k) + [ka[k]] for k in ka.keys() - kb.keys()],
                   "new": [list(k) + [kb[k]] for k in kb.keys() - ka.keys()],
                   "persistent": [list(k) + [kb[k]] for k in ka.keys() & kb.keys()]}
    return {"a": va, "b": vb, "diff": pipeline.diff(va["copy"], vb["copy"]), "check_outcome": outcome}


@app.post("/api/runs")
def start_run(body: RunIn):
    try:
        return pipeline.start_run(body.version_id, body.mode, body.idempotency_key)
    except KeyError as e:
        raise HTTPException(404, str(e))
    except RuntimeError as e:
        raise HTTPException(409, str(e))


@app.get("/api/runs/{rid}")
def get_run(rid: str):
    return _404(pipeline.run_detail(rid))


@app.get("/api/runs/{rid}/events")
def run_events(rid: str, after: int = 0):
    return db.rows("SELECT * FROM events WHERE run_id=? AND id>? ORDER BY id", (rid, after))


@app.get("/api/runs/{rid}/matrix")
def run_matrix(rid: str):
    _404(db.one("SELECT id FROM runs WHERE id=?", (rid,)))
    return pipeline.matrix(rid)


@app.post("/api/versions/{vid}/repair")
def repair(vid: str):
    _404(pipeline.get_version(vid))
    try:
        return pipeline.propose_repair(vid)
    except (RuntimeError, llm.LLMError) as e:
        raise HTTPException(409, str(e))


@app.post("/api/versions/{vid}/localise")
def localise(vid: str):
    _404(pipeline.get_version(vid))
    return pipeline.localise(vid)


@app.get("/api/versions/{vid}/gate")
def gate(vid: str):
    _404(pipeline.get_version(vid))
    return pipeline.gate(vid)


@app.post("/api/versions/{vid}/approve")
def approve(vid: str, body: ApprovalIn):
    _404(pipeline.get_version(vid))
    try:
        return pipeline.approve(vid, body.reviewer, body.decision, body.comment, body.acknowledge_advisories)
    except PermissionError as e:
        raise HTTPException(409, str(e))


@app.post("/api/arena/runs")
def arena_start(body: ArenaRunIn):
    try:
        return arena.start(body.version_id, body.markets)
    except KeyError as e:
        raise HTTPException(404, str(e))
    except RuntimeError as e:
        raise HTTPException(409, str(e))


@app.get("/api/arena/runs/{aid}")
def arena_results(aid: str, question_id: str | None = None, markets: str | None = None):
    return _404(arena.results(aid, question_id, markets.split(",") if markets else None))


@app.get("/api/arena/compare")
def arena_compare(a: str, b: str, question_id: str):
    return arena.compare(a, b, question_id)


@app.get("/api/arena/questions")
def arena_questions():
    return arena.QUESTIONS


@app.get("/api/policies")
def policies():
    p = registry.load_policies()
    return {"snapshot": registry.policy_snapshot_id(), "retrieved_note": p.get("retrieved_note"), "rules": p["rules"]}


@app.get("/api/personas")
def personas():
    return registry.load_personas()


app.mount("/static", StaticFiles(directory=ROOT / "frontend"), name="static")


@app.get("/")
def index():
    return FileResponse(ROOT / "frontend" / "index.html")
