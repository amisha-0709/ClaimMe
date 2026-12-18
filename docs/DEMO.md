# Demo script (about 6 minutes)

Prerequisite: a funded LLM account and `CLAIMGUARD_LIVE=1`. Without it, steps 3–5 show the labelled offline path, and the Arena and repair buttons return an explanatory 409.

1. **Campaign** → *Load sample (synthetic)* → *Create*. Point out the fictional product, synthetic evidence and per-market prices.
2. **Pipeline** → *Run checks*. Show stages, the event log and spans underlined in the copy. Open a FAIL and show its rule, section, source link, evidence ids and `curated` state.
3. **Atlas** → shared findings ("#1", "2x faster" in all markets) vs local (`$` price in UK/IN).
4. **Arena** → *Run panel*. Avatars move only as real responses complete; failed ones stay in *failed*. Click an avatar to see its profile, answer and cited fragment. Say plainly that this is a hypothesis, not sentiment.
5. **Versions** → *Propose repair* → run checks on the new version → *Localise prices* → run each branch → diff with resolved/new/persistent checks → approve the UK branch.
6. Add "Recommended by 9 out of 10 teachers." → *Save* → *Run* → the gate closes; the earlier approval is superseded.
7. Close on limitations: no expert review, no benchmark yet, Arena lift untested (docs/LIMITATIONS.md).
