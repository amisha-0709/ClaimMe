# ClaimGuard (prototype)

Pre-publication compliance testing for international ad copy. Marketing content is treated like versioned software:

- **CI:** jurisdiction-aware rule checks with source citations, exact text spans and evidence.
- **Atlas:** shared vs market-specific findings across UK / US / India, plus deterministic price localisation.
- **Arena:** independent synthetic interpretation probes from 30 fictional personas. These are exploratory hypotheses, not sentiment.
- **Versions and gate:** immutable revisions, diffs, retests, and human approval bound to the exact version.

> **Not legal advice.** PASS means a configured, *unreviewed* check passed. Every rule is a curated paraphrase pending expert review (docs/VALIDATION.md). Arena respondents are fictional simulations.

## Quick start
```bash
python3 -m pip install -r requirements.txt
```
```bash
python3 -m pytest -q
```
```bash
python3 -m uvicorn claimguard.main:app --app-dir backend --port 8000
```
Open http://localhost:8000 → *Load sample* → *Create campaign* → *Run checks*.

Live LLM mode (claim extraction, repair, Arena) uses the OpenRouter chat-completions API:
```bash
CLAIMGUARD_LIVE=1 OPENROUTER_API_KEY=... CLAIMGUARD_MAX_USD=2 python3 -m uvicorn claimguard.main:app --app-dir backend --port 8000
```
See `sample.env` for all settings (secret names only). Without `CLAIMGUARD_LIVE=1` the app runs **offline**: a labelled heuristic extractor is used, and Arena/repair return 409 rather than fabricating output.

Regenerate the persona panel: `python3 personas/generate.py`.

## Layout
```
backend/claimguard/   FastAPI app: pipeline.py (runs, gate, repair, localise), evaluators.py (deterministic rules),
                      extract.py (LLM + heuristic extraction), arena.py, llm.py (bounded client, cache, budget), db.py
policies/registry.yaml  versioned rule registry with provenance and applicability
personas/              fictional panel + generator
fixtures/              synthetic sample campaign
frontend/              static HTML/JS/SVG UI
tests/                 policy and pipeline tests (no network)
evaluations/           benchmark design (no results yet)
docs/                  VALIDATION, PREREQUISITES, DECISIONS, RISKS, CHECKLIST, LIMITATIONS, DEMO
```

## API
`POST /api/campaigns` · `POST /api/campaigns/{id}/versions` · `POST /api/runs` (idempotency_key) · `GET /api/runs/{id}` · `GET /api/runs/{id}/events?after=` · `GET /api/runs/{id}/matrix` · `POST /api/versions/{id}/repair` · `POST /api/versions/{id}/localise` · `GET /api/diff?a=&b=` · `GET /api/versions/{id}/gate` · `POST /api/versions/{id}/approve` · `POST /api/arena/runs` · `GET /api/arena/runs/{id}` · `GET /api/arena/compare` · `GET /api/policies` · `GET /api/personas` · `GET /api/health`

## Status
See docs/CHECKLIST.md for per-phase acceptance status and docs/LIMITATIONS.md for measured results from live runs.
