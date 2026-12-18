"""Deterministic evaluators. Given extracted claims (from any extractor) and campaign context,
these produce check results. No LLM calls here: the same input always gives the same output.
"""
from __future__ import annotations

import re

CURRENCY = {"UK": "£", "US": "$", "IN": "₹"}
PRICE_RE = re.compile(r"([£$₹€])\s?(\d+(?:[.,]\d{1,2})?)(\s?(?:/|per\s)(?:month|mo|year|yr))?", re.I)


def _check(status, reason, claim=None, evidence_ids=(), repair_hint=None, span=None, quote=None):
    s, e = span if span else ((claim or {}).get("span_start"), (claim or {}).get("span_end"))
    return {"status": status, "reason": reason, "claim": claim, "evidence_ids": list(evidence_ids),
            "repair_hint": repair_hint, "span_start": s, "span_end": e,
            "quote": quote if quote is not None else (claim or {}).get("quote")}


def _norm_number(n: dict) -> tuple[dict, str | None]:
    if n["unit"].lower() in ("x", "times", "×"):
        pct = (float(n["value"]) - 1.0) * 100.0
        return ({"value": pct, "unit": "%", "comparator": n.get("comparator", "eq")},
                f"'{n['value']:g}x' normalised to {pct:g}% improvement")
    return ({**n, "unit": "%" if n["unit"] in ("%", "percent") else n["unit"].lower().rstrip("s")}, None)


def _value_support(claim_n: dict, ev_v: dict) -> str:
    """Return 'supported' | 'overstated' | 'unsupported' for one number vs one evidence value."""
    if claim_n["unit"] != ev_v["unit"].lower().rstrip("s") and not (claim_n["unit"] == "%" and ev_v["unit"] == "%"):
        return "unsupported"
    cv, cc = float(claim_n["value"]), claim_n.get("comparator", "eq")
    ev, ec = float(ev_v["value"]), ev_v.get("comparator", "eq")
    if cv > ev + 1e-9:
        return "unsupported"
    if ec == "up_to" and cc == "eq" and abs(cv - ev) < 1e-9:
        # evidence is a maximum; a flat claim of the maximum implies it is typical
        return "overstated"
    if ec == "eq" and cc == "eq" and abs(cv - ev) > 1e-9:
        return "overstated"
    return "supported"


def substantiation(claims: list[dict], evidence: list[dict]) -> list[dict]:
    ev_by_id = {e["evidence_id"]: e for e in evidence}
    results = []
    for c in claims:
        if c["claim_type"] == "price":
            continue  # prices are evaluated by org.price_matches_market_facts against product facts
        if c["objective"] == "no":
            continue
        if not c.get("span_verified", True):
            results.append(_check("REVIEW", "Extractor quote is not a verbatim substring of the copy; span unverified.", c))
            continue
        if c["objective"] == "uncertain":
            results.append(_check("REVIEW", "Unclear whether consumers would read this as an objective claim.", c,
                                  repair_hint="Decide objective vs. puffery; if objective, attach evidence."))
            continue
        unknown = [i for i in c.get("evidence_ids", []) if i not in ev_by_id]
        linked = [ev_by_id[i] for i in c.get("evidence_ids", []) if i in ev_by_id]
        typed = [e for e in evidence if c["claim_type"] in e.get("supports_claim_types", []) and e not in linked]
        candidates = linked + typed
        note = f" Ignored unknown evidence ids {unknown}." if unknown else ""
        if not candidates:
            results.append(_check("FAIL", f"Objective {c['claim_type']} claim with no evidence on file.{note}", c,
                                  repair_hint="Remove the claim, or attach evidence that supports it."))
            continue
        if c.get("numbers"):
            verdicts, notes, used = [], [], set()
            for n in c["numbers"]:
                nn, nnote = _norm_number(n)
                if nnote:
                    notes.append(nnote)
                best = "unsupported"
                for e in candidates:
                    for v in e.get("values", []):
                        r = _value_support(nn, v)
                        if r == "supported" or (r == "overstated" and best == "unsupported"):
                            best = r
                            used.add(e["evidence_id"])
                verdicts.append(best)
            ids = sorted(used) or [e["evidence_id"] for e in candidates]
            extra = (" " + "; ".join(notes) + ".") if notes else ""
            if all(v == "supported" for v in verdicts):
                results.append(_check("PASS", f"All stated figures are within the evidence on file.{extra}{note}", c, ids))
            elif "unsupported" in verdicts:
                results.append(_check("FAIL", f"Stated figure exceeds or does not match evidence on file.{extra}{note}", c, ids,
                                      repair_hint="Use only the figure, comparator ('up to') and qualifier the evidence supports."))
            else:
                results.append(_check("REVIEW", f"Figure matches an evidence maximum but is stated as typical.{extra}{note}", c, ids,
                                      repair_hint="Add the 'up to' qualifier the evidence uses."))
            continue
        confirmed = [e for e in candidates if e.get("reviewer_confirmed")]
        if confirmed:
            results.append(_check("PASS", f"Qualitative claim matches reviewer-confirmed evidence.{note}", c,
                                  [e["evidence_id"] for e in confirmed]))
        else:
            results.append(_check("REVIEW", f"Evidence of the right type exists but is not reviewer-confirmed for this claim.{note}", c,
                                  [e["evidence_id"] for e in candidates],
                                  repair_hint="A reviewer must confirm the evidence supports this wording."))
    if not results:
        results.append(_check("PASS", "No objective non-price claims extracted (result depends on extractor recall)."))
    return results


def disclosure_label(copy: str, params: dict) -> list[dict]:
    labels = sorted(params["permitted_labels"], key=len, reverse=True)
    pat = re.compile(r"(?<![\w])#?(" + "|".join(re.escape(l) for l in labels) + r")(?![\w])", re.I)
    m = pat.search(copy)
    if not m:
        return [_check("FAIL", "No permitted disclosure label found.", span=(None, None), quote="",
                       repair_hint="Add an upfront label such as 'Ad' or 'Sponsored' at the start of the post.")]
    hashtags_before = len(re.findall(r"#\w+", copy[: m.start()]))
    if m.start() > params["upfront_chars"]:
        return [_check("FAIL", f"Label '{m.group(0)}' appears at character {m.start()}, beyond the configured "
                       f"upfront threshold ({params['upfront_chars']}; engineering threshold, not source text).",
                       span=(m.start(), m.end()), quote=m.group(0),
                       repair_hint="Move the label to the start of the post.")]
    if hashtags_before > params["max_hashtags_before_label"]:
        return [_check("FAIL", f"Label preceded by {hashtags_before} hashtags; may be hidden in a hashtag group.",
                       span=(m.start(), m.end()), quote=m.group(0), repair_hint="Place the label before other hashtags.")]
    return [_check("PASS", f"Permitted label '{m.group(0)}' found upfront.", span=(m.start(), m.end()), quote=m.group(0))]


def _norm_price(s: str) -> str:
    s = s.lower().replace(" ", "")
    s = re.sub(r"(?:/|per)(?:month|mo)\b", "/month", s)
    s = re.sub(r"(?:/|per)(?:year|yr)\b", "/year", s)
    return s


def price_facts(copy: str, market: str, product_facts: dict) -> list[dict]:
    found = list(PRICE_RE.finditer(copy))
    if not found:
        return [_check("NOT_APPLICABLE", "No price stated in copy.", span=(None, None), quote="")]
    approved = (product_facts.get("prices") or {}).get(market)
    out = []
    for m in found:
        span, q = (m.start(), m.end()), m.group(0)
        if m.group(1) != CURRENCY[market]:
            out.append(_check("FAIL", f"Price uses '{m.group(1)}' but {market} copy must use '{CURRENCY[market]}'.",
                              span=span, quote=q, repair_hint=f"Use the approved {market} price: {approved or 'missing'}."))
        elif not approved:
            out.append(_check("REVIEW", f"No approved {market} price in product facts.", span=span, quote=q))
        elif _norm_price(q) != _norm_price(approved):
            out.append(_check("FAIL", f"Price '{q}' does not match approved {market} price '{approved}'.",
                              span=span, quote=q, repair_hint=f"Use '{approved}'."))
        else:
            out.append(_check("PASS", f"Price matches approved {market} price.", span=span, quote=q))
    return out
