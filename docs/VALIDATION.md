# Independent validation of the brief (2026-12-18)

Legend: **Verified** = read the primary source or ran it here. **Corroborated** = consistent secondary sources (search excerpts), primary not read. **Unverified** = not checked or contradicted. **Hypothesis** = brief's claim that needs evidence.

## Environment constraint that shaped everything
Official regulator and platform hosts were **blocked by this build environment's network policy**: `www.asa.org.uk`, `www.ftc.gov`, `www.ascionline.in`, `support.google.com` and `www.nature.com` all failed DNS. `github.com` loaded. So no rule text in this repo is a verified quotation. Every rule is `review_state: curated`, and its summary is labelled as a paraphrase.

## Regulatory sources

| Source in brief | Status | Finding |
|---|---|---|
| UK CAP Code rule 3.7, substantiation | Corroborated | Search excerpts from asa.org.uk: marketers must hold documentary evidence for objective claims before publication. One ASA page labels the wording "3.4.1"; others place it under 3.7. **Action:** confirm the number and wording against the live code. |
| FTC Advertising Substantiation Policy Statement | Corroborated | 1984 statement appended to *Thompson Medical*, 104 F.T.C. 648 (aff'd 791 F.2d 189, D.C. Cir. 1986): a "reasonable basis" is required before dissemination. Sources disagree on the exact date (1983 vs 23 Nov 1984). |
| ASCI Code: substantiation | **Unverified** | Clause "Chapter I, 1.1" is the build agent's recollection. It was not corroborated in this session. |
| ASCI influencer guide (2024 PDF linked in brief) | Corroborated, **possibly superseded** | Search found a newer `.../2025/04/ASCI-Influencer-Guidelines.pdf`. Permitted labels per the ASCI FAQ: Advertisement, Ad, Sponsored, Collaboration, Partnership, Employee, Free gift (plus the platform paid-partnership tool). "#collab"/"#partner" short forms are **not** confirmed. The label must be upfront and not buried in hashtags. |
| Google Ads misrepresentation and legal requirements | Unverified | Not fetched. Kept as a disabled `candidate` rule; platform policy is never treated as legal ground truth. |
| FTC influencer disclosures; CAP recognisability of ads (UK creator posts) | Unverified | Disabled candidates. **Consequence:** creator-post disclosure is currently checked for India only. UK/US creator posts show no disclosure rule at all, which is a coverage gap, not a PASS. |

## Research claims
| Claim | Status | Note |
|---|---|---|
| Nature Human Behaviour 2026 study: 67,201 respondents, 74 countries | Corroborated | Title (via secondary summaries): "Simulated responses from large language models are weak proxies for human economic preferences across 74 countries", DOI 10.1038/s41562-026-02611-4. Secondary summaries report a modest/weak alignment that is worse for cultural patterns. The paper itself was not read, so no further figures are cited here. |
| Kantar "94,000 assets with LINK AI in 2025"; Luthor's vendor claims | Not checked | Treat as the brief's claims. They are not needed for the build. |
| Competitors lack rule-level versioning or regulatory diffs | Hypothesis | Silence on a public site cannot show absence (the brief says the same). Not researched further. |

## Libraries and architecture
| Proposal | Decision | Evidence |
|---|---|---|
| Expected Parrot EDSL | **Not adopted for the slice** | GitHub README (fetched): MIT licence. Hosted inference uses an Expected Parrot key; own provider keys or a local server are alternatives. It adds a heavy dependency and a second account. The Arena needs about 150 lines of bounded async calls and Pydantic validation (see `arena.py`). Revisit if survey-design features are needed. |
| Next.js + TypeScript frontend | **Deferred** | A static HTML/JS/SVG UI served by FastAPI met every slice acceptance check with zero build tooling. Move to Next.js only if multi-user/auth/routing needs justify it. |
| FastAPI + Pydantic + SQLite | Adopted | Verified working on Python 3.13 (FastAPI 0.168.3, Pydantic 2.13.5). |
| SSE live events | **Replaced by polling** (`GET /runs/{id}/events?after=n`) | Simpler and robust behind proxies. SSE remains an option. |
| React Flow / PixiJS | Not adopted | 2D SVG is sufficient, as the brief itself suggests. |
| OPA for policy-as-code | Not adopted | YAML registry plus Python evaluators plus pytest policy tests give versioning and testing without a second language. |
| LLM provider | OpenRouter, `anthropic/claude-haiku-4.5` | **Verified working.** Gemini key rejected (`API_KEY_SERVICE_BLOCKED`). OpenRouter account shows `total_credits: 0` with a $50 key limit, and returned **HTTP 402** after $0.0655 spend. Funding is a prerequisite (see PREREQUISITES.md). |

## Datasets
- **World Values Survey:** not accessed (host not tried; licence requires registration). It is not used. Persona attributes are fictional and do not encode cultural values. Using WVS to *ground* personas would also risk the nationality-to-attitude mapping the brief forbids.
- **Human interpretation ground truth:** none exists. The benchmark cannot be scored until labels are collected (evaluations/README.md).
