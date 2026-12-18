"""End-to-end pipeline tests: persistence, versioning, gate, regression, idempotency, LLM failure handling.
The LLM transport is mocked; no network calls are made."""
import json
from pathlib import Path

import pytest

from claimguard import arena, db, llm, pipeline

SAMPLE = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "sample_campaign.json").read_text())


def mk():
    return pipeline.create_campaign({k: SAMPLE[k] for k in SAMPLE if not k.startswith("_")})


def test_offline_run_persists_and_blocks(fresh_db):
    c = mk()
    r = pipeline.start_run(c["version"]["id"], "offline", sync=True)
    d = pipeline.run_detail(r["id"])  # re-read from DB: results survive
    assert d["status"] == "completed" and d["extractor"] == "heuristic-v0"
    fails = {(x["market"], x["quote"]) for x in d["checks"] if x["status"] == "FAIL"}
    assert ("UK", "$4.99/month") in fails and ("US", "$4.99/month") not in fails
    m = pipeline.matrix(r["id"])
    assert {s["quote"] for s in m["shared"]} >= {"Capture ideas 2x faster with AI tagging."}
    assert any(l["family"] == "price_facts" and l["markets"] == ["IN", "UK"] for l in m["local"])
    g = pipeline.gate(c["version"]["id"])
    assert not g["eligible_for_approval"]
    with pytest.raises(PermissionError):
        pipeline.approve(c["version"]["id"], "r", "approve", "", True)


def test_idempotency_key_returns_same_run(fresh_db):
    c = mk()
    a = pipeline.start_run(c["version"]["id"], "offline", "k1", sync=True)
    b = pipeline.start_run(c["version"]["id"], "offline", "k1", sync=True)
    assert a["id"] == b["id"]


def _clean_uk_version(c):
    good = "Fernpad Pro is a note app. Capture ideas up to 30% faster with AI tagging. Try it free for 14 days, then £4.49/month. Cancel anytime."
    return pipeline.create_version(c["campaign"]["id"], good, c["version"]["id"], "UK", "human", "clean")


def test_approval_bound_to_exact_version_and_regression_invalidates(fresh_db):
    c = mk()
    v = _clean_uk_version(c)
    assert pipeline.gate(v["id"])["reasons"] == ["No run for this exact version."]
    pipeline.start_run(v["id"], "offline", sync=True)
    g = pipeline.approve(v["id"], "reviewer", "approve", "ok", False)
    assert g["released"]
    v3 = pipeline.create_version(c["campaign"]["id"], v["copy"] + " Recommended by 9 out of 10 teachers.", v["id"], "UK", "human", "edit")
    assert not pipeline.gate(v["id"])["released"]  # superseded: prior approval no longer opens the gate
    pipeline.start_run(v3["id"], "offline", sync=True)
    g3 = pipeline.gate(v3["id"])
    assert not g3["eligible_for_approval"]
    assert any(b["quote"] == "Recommended by 9 out of 10 teachers." for b in g3["blocking"])


def test_policy_snapshot_change_invalidates_approval(fresh_db, monkeypatch):
    c = mk()
    v = _clean_uk_version(c)
    pipeline.start_run(v["id"], "offline", sync=True)
    assert pipeline.approve(v["id"], "r", "approve", "", False)["released"]
    monkeypatch.setattr(pipeline.registry, "policy_snapshot_id", lambda: "9.9.9+changed")
    g = pipeline.gate(v["id"])
    assert not g["released"] and any("policy snapshot" in r for r in g["reasons"])


def test_localise_creates_market_branches(fresh_db):
    c = mk()
    out = pipeline.localise(c["version"]["id"])
    assert {o["market"] for o in out} == {"UK", "IN"}
    uk = next(o for o in out if o["market"] == "UK")["version"]
    assert "£4.49/month" in uk["copy"] and uk["market_branch"] == "UK"
    r = pipeline.run_detail(pipeline.start_run(uk["id"], "offline", sync=True)["id"])
    assert {x["market"] for x in r["checks"]} == {"UK"}


def test_llm_extraction_failure_is_error_not_pass(fresh_db, monkeypatch):
    monkeypatch.setenv("CLAIMGUARD_LIVE", "1")
    def boom(payload):
        raise OSError("network down")
    monkeypatch.setattr(llm, "_post", boom)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    c = mk()
    d = pipeline.run_detail(pipeline.start_run(c["version"]["id"], "live", sync=True)["id"])
    assert d["status"] == "error"
    assert any(x["status"] == "ERROR" for x in d["checks"])
    assert not any(x["status"] == "PASS" and "substantiation" in x["rule_id"] for x in d["checks"])


def _fake_llm(content: dict, cost=0.001):
    return lambda payload: {"model": payload["model"], "usage": {"cost": cost},
                            "choices": [{"message": {"content": json.dumps(content)}}]}


def test_llm_extraction_hallucinated_quote_is_review(fresh_db, monkeypatch):
    monkeypatch.setenv("CLAIMGUARD_LIVE", "1")
    monkeypatch.setattr(llm, "_post", _fake_llm({"claims": [
        {"quote": "Doctors love it", "claim_type": "endorsement", "objective": "yes", "numbers": [], "evidence_ids": []}]}))
    c = mk()
    d = pipeline.run_detail(pipeline.start_run(c["version"]["id"], "live", sync=True)["id"])
    sub = [x for x in d["checks"] if x["rule_id"] == "uk.cap.3_7.substantiation" and x["market"] == "UK"]
    assert sub[0]["status"] == "REVIEW" and "unverified" in sub[0]["reason"]
    assert d["claims"][0]["span_verified"] == 0


def test_llm_cache_hit_costs_nothing(fresh_db, monkeypatch):
    calls = []
    fake = _fake_llm({"claims": []})
    monkeypatch.setattr(llm, "_post", lambda p: calls.append(1) or fake(p))
    from claimguard.models import ExtractionOut
    m = [{"role": "user", "content": "x"}]
    _, m1 = llm.complete_json(m, ExtractionOut, "t")
    _, m2 = llm.complete_json(m, ExtractionOut, "t")
    assert len(calls) == 1 and m2["cached"] and m2["cost_usd"] == 0.0


def test_provider_402_trips_breaker(fresh_db, monkeypatch):
    import urllib.error
    monkeypatch.setattr(llm, "_breaker", None)
    def refuse(payload):
        raise urllib.error.HTTPError("u", 402, "Payment Required", {}, None)
    monkeypatch.setattr(llm, "_post", refuse)
    from claimguard.models import ExtractionOut
    with pytest.raises(llm.ProviderRefused):
        llm.complete_json([{"role": "user", "content": "a"}], ExtractionOut, "t", use_cache=False)
    with pytest.raises(llm.ProviderRefused, match="earlier"):
        llm.complete_json([{"role": "user", "content": "b"}], ExtractionOut, "t", use_cache=False)


def test_arena_refuses_offline(fresh_db):
    c = mk()
    with pytest.raises(RuntimeError, match="No simulated responses are fabricated"):
        arena.start(c["version"]["id"], None)


def test_arena_denominators_and_pairing(fresh_db, monkeypatch):
    monkeypatch.setenv("CLAIMGUARD_LIVE", "1")
    monkeypatch.setattr(llm, "_breaker", None)
    answers = {q: {"answer": arena.QUESTIONS[q]["options"][0], "explanation": "e", "quote": "Cancel anytime"} for q in arena.QUESTIONS}
    n = {"i": 0}
    def flaky(payload):
        n["i"] += 1
        if "university student" in payload["messages"][1]["content"]:
            raise OSError("down")  # this persona always fails
        return _fake_llm({"answers": answers})(payload)
    monkeypatch.setattr(llm, "_post", flaky)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    c = mk()
    a = arena.start(c["version"]["id"], ["UK"], sync=True)
    res = arena.results(a["id"], "q_payment")
    cl = res["clusters"]["q_payment"]
    assert cl["attempted"] == 10 and cl["completed"] == 9 and cl["failed"] == 1
    assert cl["groups"]["one_time"]["share_of_completed"] == 1.0
    assert all(r["span_start"] is not None for r in res["responses"] if r["status"] == "completed")
    adv = arena.advisories(a["id"])
    assert any(x["question_id"] == "q_payment" for x in adv)  # one_time is a risk answer
    cmp = arena.compare(a["id"], a["id"], "q_payment")
    assert cmp["paired"] == 9 and cmp["unpaired"] == ["p-uk-01"]
