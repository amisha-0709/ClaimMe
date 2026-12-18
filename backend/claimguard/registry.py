"""Policy and persona registries loaded from version-controlled YAML."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from .util import sha256

ROOT = Path(__file__).resolve().parents[2]
POLICY_FILE = ROOT / "policies" / "registry.yaml"
PERSONA_FILE = ROOT / "personas" / "panel_v1.yaml"


@lru_cache(maxsize=1)
def load_policies() -> dict:
    raw = POLICY_FILE.read_bytes()
    data = yaml.safe_load(raw)
    data["snapshot_hash"] = sha256(raw)[:16]
    return data


def policy_snapshot_id() -> str:
    p = load_policies()
    return f"{p['snapshot_version']}+{p['snapshot_hash']}"


def enabled_rules() -> list[dict]:
    return [r for r in load_policies()["rules"] if r.get("enabled")]


def applicable(rule: dict, market: str, channel: str, sponsorship: dict) -> tuple[bool, str]:
    a = rule.get("applicability", {})
    if market not in a.get("markets", []):
        return False, f"rule scoped to markets {a.get('markets')}"
    if channel not in a.get("channels", []):
        return False, f"rule scoped to channels {a.get('channels')}"
    if a.get("requires_material_connection") and not sponsorship.get("material_connection"):
        return False, "no material connection declared"
    return True, "applicable"


@lru_cache(maxsize=1)
def load_personas() -> dict:
    raw = PERSONA_FILE.read_bytes()
    data = yaml.safe_load(raw)
    data["snapshot_hash"] = sha256(raw)[:16]
    return data
