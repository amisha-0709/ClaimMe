# Benchmark design (not yet executed — no results)

Targets from the brief: 100 cases = 25 real adjudicated (reconstructed only from legitimately available public rulings), 20 market-specific differences, 20 supported/unsupported claims, 20 revision pairs, 15 ambiguous/missing-context. **These counts are targets, not collected data.**

## Arms
| Arm | Setup |
|---|---|
| A | Generic LLM: same ad and metadata, no policies, asked for violations |
| B | Policy-grounded LLM: same rules and evidence injected as context, LLM gives verdicts |
| C | ClaimGuard CI: extraction + deterministic evaluators |
| D | C + Arena advisories |

## Protocol
1. Two independent labellers per case (rule applicability, expected status per rule/market, acceptable rewrites); record disagreements.
2. Freeze the held-out split by **case family** (not random), before any prompt tuning.
3. Metrics: rule-level precision/recall, false-PASS rate (primary), incorrect FAIL, applicability accuracy, citation accuracy, REVIEW and ERROR rates reported separately. Rewrites: issues resolved, new violations, facts preserved. Regression: detection rate and approval invalidation. Also cost, latency, repeat-run consistency (≥3 runs), panel size 10/30.
4. Label each case `real` or `synthetic`; report them separately.

## Layout (to be created when labels exist)
`evaluations/cases/*.json` · `evaluations/labels/*.json` · `evaluations/run.py` · `evaluations/results/<date>/` (raw outputs, never hand-edited).
