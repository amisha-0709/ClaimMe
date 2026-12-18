"""SQLite persistence. Stdlib only; one connection per call (thread-safe enough for the local MVP)."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

_DB_PATH = Path(os.environ.get("CLAIMGUARD_DB", Path(__file__).resolve().parents[2] / "data" / "claimguard.db"))
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS campaigns (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, product_category TEXT NOT NULL,
  markets TEXT NOT NULL, channel TEXT NOT NULL, audience TEXT, sponsorship TEXT NOT NULL,
  product_facts TEXT NOT NULL, evidence TEXT NOT NULL, context_hash TEXT NOT NULL,
  data_label TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS versions (
  id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL REFERENCES campaigns(id),
  parent_id TEXT REFERENCES versions(id), seq INTEGER NOT NULL, market_branch TEXT NOT NULL,
  copy TEXT NOT NULL, content_hash TEXT NOT NULL, author TEXT NOT NULL, note TEXT,
  change_log TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY, version_id TEXT NOT NULL REFERENCES versions(id),
  idempotency_key TEXT UNIQUE, status TEXT NOT NULL, mode TEXT NOT NULL,
  policy_snapshot TEXT NOT NULL, context_hash TEXT NOT NULL, content_hash TEXT NOT NULL,
  extractor TEXT, model TEXT, prompt_version TEXT, cost_usd REAL, error TEXT,
  started_at TEXT NOT NULL, finished_at TEXT
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, ts TEXT NOT NULL,
  stage TEXT NOT NULL, market TEXT, level TEXT NOT NULL, message TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
  id TEXT PRIMARY KEY, run_id TEXT NOT NULL, quote TEXT NOT NULL, span_start INTEGER,
  span_end INTEGER, span_verified INTEGER NOT NULL, claim_type TEXT NOT NULL,
  objective TEXT NOT NULL, numbers TEXT NOT NULL, evidence_ids TEXT NOT NULL, extractor TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS checks (
  id TEXT PRIMARY KEY, run_id TEXT NOT NULL, rule_id TEXT NOT NULL, rule_version INTEGER NOT NULL,
  market TEXT NOT NULL, status TEXT NOT NULL, severity TEXT, gate TEXT, claim_id TEXT,
  span_start INTEGER, span_end INTEGER, quote TEXT, reason TEXT NOT NULL,
  evidence_ids TEXT NOT NULL, repair_hint TEXT, source_url TEXT, section TEXT, review_state TEXT
);
CREATE TABLE IF NOT EXISTS arena_runs (
  id TEXT PRIMARY KEY, version_id TEXT NOT NULL, status TEXT NOT NULL, mode TEXT NOT NULL,
  panel_version TEXT NOT NULL, market_filter TEXT, model TEXT, prompt_version TEXT,
  attempted INTEGER DEFAULT 0, completed INTEGER DEFAULT 0, failed INTEGER DEFAULT 0,
  cost_usd REAL, started_at TEXT NOT NULL, finished_at TEXT
);
CREATE TABLE IF NOT EXISTS responses (
  id TEXT PRIMARY KEY, arena_run_id TEXT NOT NULL, persona_id TEXT NOT NULL, market TEXT NOT NULL,
  question_id TEXT NOT NULL, answer TEXT, explanation TEXT, quote TEXT, span_start INTEGER,
  span_end INTEGER, status TEXT NOT NULL, error TEXT, model TEXT, prompt_version TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS approvals (
  id TEXT PRIMARY KEY, version_id TEXT NOT NULL, run_id TEXT NOT NULL, reviewer TEXT NOT NULL,
  decision TEXT NOT NULL, comment TEXT, content_hash TEXT NOT NULL, policy_snapshot TEXT NOT NULL,
  context_hash TEXT NOT NULL, acknowledged_advisories INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS llm_cache (
  key TEXT PRIMARY KEY, model TEXT NOT NULL, response TEXT NOT NULL, cost_usd REAL, created_at TEXT NOT NULL
);
"""


def db_path() -> Path:
    return Path(os.environ.get("CLAIMGUARD_DB", str(_DB_PATH)))


def init_db() -> None:
    p = db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with connect() as c:
        c.executescript(SCHEMA)


@contextmanager
def connect():
    conn = sqlite3.connect(db_path(), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        with _lock:
            yield conn
            conn.commit()
    finally:
        conn.close()


def rows(sql: str, params=()) -> list[dict]:
    with connect() as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]


def one(sql: str, params=()) -> dict | None:
    r = rows(sql, params)
    return r[0] if r else None


def execute(sql: str, params=()) -> None:
    with connect() as c:
        c.execute(sql, params)


def j(v) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=True)
