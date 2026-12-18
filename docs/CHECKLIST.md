# Implementation checklist — dependencies and acceptance criteria

Status: ✅ done and tested · 🟡 partial · ⬜ not started · ⛔ blocked (prerequisite in PREREQUISITES.md)

## Phase 0 — Research
| Item | Depends on | Acceptance | Status |
|---|---|---|---|
| Source registry with provenance fields | — | Every rule has authority, type, URL, section, applicability, review_state | ✅ `policies/registry.yaml` + test |
| Primary-text verification | P3 | `retrieved_at` + snapshot hash for each enabled rule | ⛔ network policy |
| One expert-reviewed policy + case pair | P4 | Reviewer name/date recorded; `review_state: reviewed` | ⛔ |
| Vertical/channel chosen | — | Fictional consumer SaaS subscription, paid_social, UK/US/IN | ✅ |

## Phase 1 — Vertical slice
| Item | Depends on | Acceptance | Status |
|---|---|---|---|
| App shell, API, SQLite | — | New input persists; results survive reload | ✅ Playwright flow + `test_offline_run_persists_and_blocks` |
| Immutable versions + content hash | — | Edits create child versions; parent unchanged | ✅ |
| Run with events | — | Event log per stage; status completed/error | ✅ (polling) |

## Phase 2 — Compliance engine
| Item | Depends on | Acceptance | Status |
|---|---|---|---|
| Typed extraction with verified spans | P5 for live | Non-verbatim quote → REVIEW | ✅ live + mocked test |
| Applicability resolution | — | Influencer rule never applies to paid ads | ✅ test |
| Evidence matching, numeric normalisation | — | "2x" vs "up to 30%" → FAIL; flat max → REVIEW | ✅ tests |
| Rule unit tests across markets | — | Positive/negative/edge per evaluator | ✅ 25 evaluator tests |
| Expand to 8–12 working rules | P3, P4 | Each with source + tests | ⬜ (5 enabled now) |

## Phase 3 — Persona engine
| Item | Depends on | Acceptance | Status |
|---|---|---|---|
| 30-persona fictional panel, documented generator | — | No nationality-derived attitudes | ✅ |
| Independent bounded calls, validation, all outcomes stored | P5 | Failed/invalid/unanswered stored; denominators = completed | ✅ test + live (20/30 completed, 10 failed with 402) |
| 105-profile registry | — | Config-driven expansion | ⬜ (target recorded only) |

## Phase 4 — Arena UI
| Item | Depends on | Acceptance | Status |
|---|---|---|---|
| Avatars mapped 1:1 to stored responses; pending/failed visible | Phase 3 | No fictitious progress | ✅ |
| Filters, detail, cited fragment, accessible table, reduced motion | — | Keyboard focus shows detail | ✅ |
| Paired before/after transitions | two arena runs | Only paired completed responses | ✅ test; ⛔ live demo (v2 run got 402) |

## Phase 5 — Localise and regress
| Item | Depends on | Acceptance | Status |
|---|---|---|---|
| LLM minimal repair → new version | P5 | Exact-substring edits only; retest required | ✅ live |
| Market price localisation | — | Branch per failing market | ✅ |
| Approval gate on exact version | — | Changed version cannot inherit approval; policy change invalidates | ✅ tests |
| Regression detection | — | New unsupported claim → FAIL, gate closed | ✅ (offline heuristic; the live attempt hit 402 → ERROR, gate closed) |

## Phase 6 — Benchmark
| Item | Depends on | Acceptance | Status |
|---|---|---|---|
| Labelled cases, held-out split, arms A–D | P8 | Measured precision/recall/citation accuracy | ⛔ no labels |

## Phase 7 — Ship
| Item | Depends on | Acceptance | Status |
|---|---|---|---|
| README run/test commands, sample.env | — | Fresh install succeeds | ✅ |
| External CI | P2 push | Workflow runs pytest | 🟡 workflow written, not yet run on GitHub |
| Deploy | P11 | — | ⬜ |

## Next increments (recommended order)
1. Fund the LLM account (P5), re-run live: v2 Arena, paired comparison, live regression.
2. Retrieve and review primary rule text (P3/P4) → move ≥1 rule to `reviewed`.
3. Deterministic superlative pattern + dual-extractor disagreement → REVIEW.
4. Benchmark seed: 20 synthetic cases with independent labels, arms A/C first.
5. Add 3–7 rules (price/recurring-charge disclosure, comparative claims) only after step 2.
