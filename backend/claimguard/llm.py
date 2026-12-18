"""Bounded LLM client (OpenRouter chat-completions API, stdlib HTTP).

- JSON-only responses validated against a Pydantic model; one repair retry on invalid output.
- Content-addressed cache: key = sha256(model, prompt_version, messages). Cached results are
  marked as cached in the returned metadata; they are never presented as fresh calls.
- Hard per-process budget cap (CLAIMGUARD_MAX_USD) using the cost the provider reports.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from . import db
from .util import now, sha256

T = TypeVar("T", bound=BaseModel)

API_URL = os.environ.get("CLAIMGUARD_LLM_URL", "https://openrouter.ai/api/v1/chat/completions")
DEFAULT_MODEL = os.environ.get("CLAIMGUARD_MODEL", "anthropic/claude-haiku-4.5")
MAX_USD = float(os.environ.get("CLAIMGUARD_MAX_USD", "2.0"))
TIMEOUT_S = float(os.environ.get("CLAIMGUARD_LLM_TIMEOUT", "60"))

_spent = 0.0
_spent_lock = threading.Lock()


class LLMError(RuntimeError):
    pass


class BudgetExceeded(LLMError):
    pass


class ProviderRefused(LLMError):
    """401/402/403 from the provider: not retryable. Trips a process-wide breaker."""


_breaker: str | None = None


def live_available() -> bool:
    """Live mode requires an explicit opt-in. In this cloud session the proxy injects the
    OpenRouter credential, so OPENROUTER_API_KEY may be a placeholder; CLAIMGUARD_LIVE=1 is the switch."""
    return os.environ.get("CLAIMGUARD_LIVE") == "1"


def spent_usd() -> float:
    return _spent


def breaker_state() -> str | None:
    return _breaker


def _post(payload: dict) -> dict:
    headers = {"Content-Type": "application/json"}
    key = os.environ.get("OPENROUTER_API_KEY")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(API_URL, data=json.dumps(payload).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        return json.loads(r.read().decode())


def complete_json(messages: list[dict], schema: type[T], prompt_version: str, *,
                  model: str | None = None, max_tokens: int = 1200, use_cache: bool = True) -> tuple[T, dict]:
    """Return (validated object, meta). meta = {model, cached, cost_usd, latency_ms, attempts}."""
    global _spent
    model = model or DEFAULT_MODEL
    key = sha256({"m": model, "p": prompt_version, "msg": messages, "schema": schema.__name__})
    if use_cache:
        hit = db.one("SELECT response FROM llm_cache WHERE key=?", (key,))
        if hit:
            return schema.model_validate_json(hit["response"]), {
                "model": model, "cached": True, "cost_usd": 0.0, "latency_ms": 0, "attempts": 0}

    msgs = list(messages)
    total_cost, attempts, t0 = 0.0, 0, time.time()
    last_err = None
    for attempt in range(3):  # 1 call + up to 2 retries (network or validation)
        if _breaker:
            raise ProviderRefused(f"provider refused earlier in this process ({_breaker}); restart after fixing account/credentials")
        with _spent_lock:
            if _spent >= MAX_USD:
                raise BudgetExceeded(f"budget cap {MAX_USD} USD reached (spent {_spent:.4f})")
        attempts += 1
        try:
            resp = _post({"model": model, "messages": msgs, "max_tokens": max_tokens, "temperature": 0,
                          "response_format": {"type": "json_object"}, "usage": {"include": True}})
        except urllib.error.HTTPError as e:
            if e.code in (401, 402, 403):
                globals()["_breaker"] = f"HTTP {e.code}"
                raise ProviderRefused(f"provider refused request: HTTP {e.code} (check account credits/credentials)") from e
            last_err = f"transport: HTTP {e.code}"
            time.sleep(1.5 * (attempt + 1))
            continue
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last_err = f"transport: {e}"
            time.sleep(1.5 * (attempt + 1))
            continue
        cost = float((resp.get("usage") or {}).get("cost") or 0.0)
        total_cost += cost
        with _spent_lock:
            _spent += cost
        if "choices" not in resp:
            last_err = f"provider error: {str(resp.get('error'))[:300]}"
            time.sleep(1.5 * (attempt + 1))
            continue
        text = resp["choices"][0]["message"].get("content") or ""
        text = text.strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text[text.find("{"):]
        try:
            obj = schema.model_validate_json(text)
        except ValidationError as e:
            last_err = f"schema validation: {str(e)[:300]}"
            msgs = msgs + [{"role": "assistant", "content": text[:4000]},
                           {"role": "user", "content": "That did not match the required JSON schema: "
                            f"{str(e)[:500]}. Reply with corrected JSON only."}]
            continue
        db.execute("INSERT OR REPLACE INTO llm_cache(key, model, response, cost_usd, created_at) VALUES (?,?,?,?,?)",
                   (key, model, obj.model_dump_json(), total_cost, now()))
        return obj, {"model": resp.get("model", model), "cached": False, "cost_usd": total_cost,
                     "latency_ms": int((time.time() - t0) * 1000), "attempts": attempts}
    raise LLMError(last_err or "unknown LLM failure")
