# Known limitations and measured results

## What was actually run (2026-12-18, model `anthropic/claude-haiku-4.5` via OpenRouter, temperature 0)
All figures below are from stored runs. None are benchmark metrics.

| Step | Result | Reported cost |
|---|---|---|
| Live extraction, sample v1 | 5 claims, all spans verbatim. "#1 note app" rated objective=`uncertain` → REVIEW. "2x faster" → FAIL (normalised to 100% vs evidence "up to 30%"). Trial and "cancel anytime" → PASS. `$4.99/month` → FAIL in UK and IN (currency). | $0.002691 |
| Live repair v1 → v2 | Removed "#1"; "2x faster" → "up to 30% faster" (citing ev-speed-01). Retest: substantiation clean; price still FAIL in UK/IN. | $0.001746 |
| Localise v2 → UK, IN branches | Deterministic. Both branches retested: eligible for approval. | $0 |
| Arena v1 (30 personas × 5 questions) | 150 attempted, **100 completed (20 personas), 50 failed (10 personas, HTTP 402)**, 29.9 s. Completed: payment monthly 20/20; after trial charged automatically 20/20; speed claim best case 15/20, unclear 5/20; "#1" based on company opinion 20/20; something unclear/misleading yes 20/20. All 100 quoted fragments were verbatim. | $0.0539 |
| Arena v2 | **0/30 completed — all HTTP 402.** No paired comparison exists. | $0 |
| Regression (UK branch + "Recommended by 9 out of 10 teachers.") | Live extraction failed with 402 → run `error`, check ERROR, gate closed. The **offline heuristic** retest flagged the endorsement as FAIL; gate closed; prior approval superseded. | $0 |
| Total account usage | $0.065523 | |

### Interpretation (hypothesis, not finding)
On 4 of 5 questions all 20 completed simulated respondents gave the same answer. With one model at temperature 0 and only reading-context differences, the panel shows very little diversity. This is consistent with the literature caution in the brief. Whether the Arena adds detection value over the policy engine is **untested**. The responses did independently flag "2x faster" as a best case or unclear, which matches the engine's FAIL, but n = 20 from one model is not evidence of lift.

## Limitations
- **No rule is verified or expert-reviewed.** PASS ≠ compliance.
- Coverage: 5 enabled rules. Creator-post disclosure is checked for India only. No platform policies, no comparative-advertising, recurring-charge or "free" rules.
- English only, text only, three markets.
- The heuristic extractor (offline) has lower recall; for example it would miss implied claims. Offline results are labelled `heuristic-v0`.
- Qualitative claims PASS only with `reviewer_confirmed` evidence. Evidence confirmation itself has no UI yet; it is set in the evidence JSON.
- Campaign context (facts, evidence, markets) is immutable after creation; a context change requires a new campaign.
- No authentication; single-process; background threads; budget counter resets on restart.
- Persona panel: 30 fictional profiles; the 105-profile registry is a target only.
- No benchmark results exist. Do not quote accuracy numbers.
- No customer discovery has been conducted.
