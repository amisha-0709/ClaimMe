# Prerequisites, assumptions and open questions

Status: ✅ resolved · ⚠️ partially · ❌ missing (blocks the named capability) · Owner is a role from the brief.

| # | Prerequisite | Status | What is known / missing | Blocks |
|---|---|---|---|---|
| P1 | Official competition brief, rules, deadline, submission format, allowed tools | ❌ | Only the build plan was supplied. Deadline unknown. | Scope freeze, demo format |
| P2 | Repository / runtime | ✅ | `amisha-0709/ClaimMe` cloned (it was empty). Python 3.13, Node 22. **This session has read-only access**: pushing needs the owner to grant access. | Push / PR |
| P3 | Verified policy text (exact sections, effective dates, use rights) | ❌ | Official hosts blocked here. Rules are curated paraphrases (docs/VALIDATION.md). | Moving any rule to `reviewed` |
| P4 | Expert/legal review of ≥1 policy plus a positive/negative case pair | ❌ | Brief's Phase 0 gate. No reviewer available. Implemented anyway, labelled. | Claims of legal accuracy |
| P5 | LLM access with budget | ⚠️ | OpenRouter works; account `total_credits: 0`, HTTP 402 after $0.0655. **Add credits** and set `CLAIMGUARD_MAX_USD`. | Live extraction, repair, Arena at scale |
| P6 | Evidence data with provenance | ⚠️ | Sample uses explicitly SYNTHETIC evidence for a fictional product. Real customer evidence needs data-rights terms. | Real-world demo |
| P7 | Human interpretation data (consented) | ❌ | None. Recruiting, consent and privacy plan required. | Arena validation, benchmark arm D |
| P8 | Labelled benchmark (100 cases target) | ❌ | Design only (evaluations/README.md). No labels, no results. | Any accuracy claim |
| P9 | Customer discovery (8–12 interviews) | ❌ | Not conducted. Problem evidence is secondary only. | ICP claims |
| P10 | Design assets | ✅ | Original geometric SVG avatars, system fonts, no third-party assets. | — |
| P11 | Hosting / auth decision | ❌ | Local single-user MVP only; no authentication. | Any shared deployment |

## Unresolved assumptions (hypotheses, not findings)
1. Agencies running 3+ markets feel recurring local-review/revision pain (ICP). **Untested.**
2. Substantiation requirements are materially *similar* across UK/US/IN. Our evaluator treats them as one family. The real **local differences** we could encode are price/currency (an internal rule) and India's influencer label rule. Whether deeper legal differences exist for this claim set needs expert input.
3. An interpretation panel surfaces ambiguities a policy engine misses. **Untested.** First live data shows near-identical answers across personas (see LIMITATIONS.md), which weakens this.
4. "Upfront" = within 100 characters; "buried" = more than 2 hashtags before the label. These are **engineering thresholds**, not source text.
