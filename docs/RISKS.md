# Implementation risks and recommendations

| Risk | Likelihood / impact | Current control | Recommendation |
|---|---|---|---|
| Rule text wrong or outdated | High / High | `curated` label, source URL, snapshot hash, "not legal clearance" banner | Retrieve primary text from an unrestricted network; record `retrieved_at` and a source snapshot hash; expert review of each rule. |
| Extractor misses a claim (false PASS) | Medium / High | REVIEW on ambiguity; the PASS reason states "depends on extractor recall" | Benchmark recall per claim type; run both extractors and REVIEW on disagreement (they *did* disagree on "#1" objectivity). |
| LLM judges "#1" as uncertain, not objective | Observed | REVIEW (blocks) | Add a deterministic superlative/ranking pattern that forces objective=yes. |
| Arena gives homogeneous answers (temperature 0, one model) | Observed | Counts and denominators shown; "hypothesis" labels | Run arm A vs D in the benchmark; try temperature > 0 with several samples per persona, and multiple models; drop the Arena from the gate if there is no lift. |
| Arena read as representative sentiment | Medium / High | Labels everywhere; advisories never block alone | Keep. Never show regional rankings. |
| Prompt injection via ad copy/evidence | Medium / Medium | System prompts treat input as data; outputs schema-validated; quotes must be verbatim substrings; verdicts are deterministic | Add adversarial fixtures to tests. |
| Cost runaway | Low / Medium | Per-process USD cap, provider-reported cost, cache, concurrency 6, breaker | Persist spend across restarts. |
| Approval drift | Low / High | Hash binding + supersession (D-10) + tests | — |
| No auth | High if deployed | Local only | Add auth before any hosted write endpoint (brief §7). |
| Single-process SQLite and background threads | Medium | Runs persist status; a crash marks the run as error | A job queue and Postgres for multi-user use. |
