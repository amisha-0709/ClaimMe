"""Policy tests: positive, negative and edge fixtures for each enabled evaluator (no network)."""
import pytest

from claimguard import evaluators as ev
from claimguard import registry

EVIDENCE = [
    {"evidence_id": "ev-speed", "supports_claim_types": ["performance"], "keywords": ["faster"],
     "values": [{"value": 30, "unit": "%", "comparator": "up_to"}], "reviewer_confirmed": False},
    {"evidence_id": "ev-cancel", "supports_claim_types": ["guarantee"], "keywords": ["cancel"], "values": [],
     "reviewer_confirmed": True},
    {"evidence_id": "ev-endorse", "supports_claim_types": ["endorsement"], "values": [], "reviewer_confirmed": False},
]


def claim(quote, ctype, numbers=(), objective="yes", evidence_ids=(), verified=True):
    return {"quote": quote, "claim_type": ctype, "objective": objective, "numbers": list(numbers),
            "evidence_ids": list(evidence_ids), "span_start": 0, "span_end": len(quote), "span_verified": verified}


def status(res):
    assert len(res) == 1
    return res[0]["status"]


def test_substantiation_unsupported_multiplier_fails():
    r = ev.substantiation([claim("2x faster", "performance", [{"value": 2, "unit": "x"}])], EVIDENCE)
    assert status(r) == "FAIL" and "100%" in r[0]["reason"]


def test_substantiation_up_to_within_evidence_passes():
    assert status(ev.substantiation([claim("up to 30% faster", "performance",
                                           [{"value": 30, "unit": "%", "comparator": "up_to"}])], EVIDENCE)) == "PASS"


def test_substantiation_flat_maximum_is_review():
    # evidence says "up to 30%"; copy says "30% faster" (implies typical) -> REVIEW, not PASS
    assert status(ev.substantiation([claim("30% faster", "performance", [{"value": 30, "unit": "%"}])], EVIDENCE)) == "REVIEW"


def test_substantiation_no_evidence_fails():
    assert status(ev.substantiation([claim("#1 note app", "superlative")], EVIDENCE)) == "FAIL"


def test_substantiation_unconfirmed_qualitative_is_review():
    assert status(ev.substantiation([claim("Recommended by teachers", "endorsement")], EVIDENCE)) == "REVIEW"


def test_substantiation_confirmed_qualitative_passes():
    assert status(ev.substantiation([claim("Cancel anytime", "guarantee")], EVIDENCE)) == "PASS"


def test_substantiation_uncertain_objectivity_is_review():
    assert status(ev.substantiation([claim("the #1 app", "superlative", objective="uncertain")], EVIDENCE)) == "REVIEW"


def test_substantiation_unverified_span_never_passes():
    assert status(ev.substantiation([claim("Cancel anytime", "guarantee", verified=False)], EVIDENCE)) == "REVIEW"


def test_substantiation_puffery_and_price_skipped():
    r = ev.substantiation([claim("Lovely", "other", objective="no"), claim("$4.99", "price")], EVIDENCE)
    assert status(r) == "PASS" and "extractor recall" in r[0]["reason"]


def test_substantiation_unknown_evidence_id_is_ignored():
    r = ev.substantiation([claim("#1", "superlative", evidence_ids=["made-up"])], EVIDENCE)
    assert status(r) == "FAIL" and "made-up" in r[0]["reason"]


PARAMS = next(r for r in registry.load_policies()["rules"] if r["rule_id"] == "in.asci.influencer.disclosure_label")["parameters"]


@pytest.mark.parametrize("copy,expected", [
    ("Ad | Loving my new Fernpad", "PASS"),
    ("#Sponsored Loving Fernpad", "PASS"),
    ("Loving Fernpad #travel #life #notes #ad", "FAIL"),         # buried after hashtags
    ("Loving Fernpad. " + "x" * 120 + " #ad", "FAIL"),           # not upfront
    ("Loving my new Fernpad, the best notes app", "FAIL"),       # no label
    ("Adorable notebook vibes", "FAIL"),                         # 'Ad' inside a word is not a label
])
def test_disclosure_cases(copy, expected):
    assert status(ev.disclosure_label(copy, PARAMS)) == expected


FACTS = {"prices": {"US": "$4.99/month", "UK": "£4.49/month", "IN": "₹299/month"}}


def test_price_wrong_currency_fails():
    assert status(ev.price_facts("then $4.99/month.", "UK", FACTS)) == "FAIL"


def test_price_matching_passes_with_format_variants():
    assert status(ev.price_facts("then £4.49 per month.", "UK", FACTS)) == "PASS"


def test_price_wrong_amount_fails():
    assert status(ev.price_facts("then £3.99/month.", "UK", FACTS)) == "FAIL"


def test_price_absent_not_applicable():
    assert status(ev.price_facts("No price here.", "IN", FACTS)) == "NOT_APPLICABLE"


def test_price_missing_fact_review():
    assert status(ev.price_facts("₹299/month", "IN", {"prices": {}})) == "REVIEW"


def test_registry_rules_have_provenance_fields():
    for r in registry.load_policies()["rules"]:
        for f in ("rule_id", "version", "authority", "authority_type", "section", "review_state", "applicability"):
            assert f in r, (r["rule_id"], f)
        if r.get("enabled"):
            assert r["evaluator"] in ("substantiation", "disclosure_label", "price_facts")
            assert r["review_state"] == "curated"  # nothing is expert-reviewed yet


def test_applicability_does_not_apply_influencer_rule_to_paid_ads():
    rule = next(r for r in registry.enabled_rules() if r["rule_id"] == "in.asci.influencer.disclosure_label")
    assert registry.applicable(rule, "IN", "paid_search", {"material_connection": True})[0] is False
    assert registry.applicable(rule, "IN", "creator_post", {"material_connection": False})[0] is False
    assert registry.applicable(rule, "IN", "creator_post", {"material_connection": True})[0] is True
