# EVAL-002 handover

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). Owner: Omar Elnamla (Administration/security/evaluation support). Branch `docs/EVAL-002`, based on `origin/main` `b271aa9`. Dependencies CORE-003 #19 and CORE-004 #20 are accepted for Phase 2 ([V3 tasks](../tasks/V3.md)). Moayed's protocol and Garrah's catalog facts are still open inputs.

## PR 1 scope: draft matching manifest and split tooling

| File | Change |
|---|---|
| `docs/evaluation/matching/v0.1/dataset.json` | Original synthetic mentions: 48 canonical ingredients in 14 families, 166 in-scope and 9 out-of-scope mentions |
| `docs/evaluation/matching/v0.1/splits.json`, `pairs-{train,validation,test}.jsonl` | Generated and frozen grouped splits, hashes and pairs |
| `docs/evaluation/matching/v0.1/DATASHEET.md` | Provenance, rights, assumptions, counts, hashes, audits, annotation procedure, limitations |
| `scripts/evaluation_data.py` | Standard-library `build`, `check`, `export` (test withheld), `blind`, `labels`, `agreement` |
| `scripts/tests/test_evaluation_data.py` | Reproducibility, disjointness, injected-leakage/conflict detection, test withholding, blind sheet, kappa |
| `docs/EVALUATION_PLAN.md`, `docs/tasks/V3.md` | One link/status line each |

No API, contract, schema, migration, dependency, routing or production-service change. Rollback is reverting the PR.

## Decisions for review

- **Split unit: families of lexically confusable ingredients.** The held-out test therefore measures matching for unseen ingredients. An alternative is a per-ingredient phrasing split. Moayed decides which protocol COG-005 reports, and both can be built from the same source.
- **Candidates stay in their own split.** Ranking test mentions against the full vocabulary is a possible later protocol.
- **Shared-path coordination.** `scripts/tests/` is new and outside the Foundation CI jobs, which run `ai-service` pytest only. Ask Moayed whether to add this suite to the **Cognitive and OpenAPI** job, which would be a shared workflow edit, or keep it as a documented local check.
- **Labels.** Annotator A labels were drafted with AI assistance and still need Omar's human review. This is disclosed in the datasheet. No agreement figure is claimed.

## Verification (21 December 2026, Windows 11, Python 3.12.15 via `uv`)

- `uv --directory ai-service run --locked pytest ../scripts/tests -q -p no:cacheprovider`: **11 passed**.
- `uv --directory ai-service run --locked python ../scripts/evaluation_data.py check`: **exit 0**, no errors. Two expected lexical-overlap warnings (see datasheet).
- Not run: Backend, Mobile and Compose jobs (no files in those areas changed); the `ai-service` suite (unchanged). All four Foundation jobs are still required on the PR head.

## Next actions

1. Omar reviews annotator A labels in `dataset.json`, then requests protocol review from Moayed and agrees on annotator B.
2. Garrah confirms or replaces the added ingredient vocabulary with catalog facts.
3. PR 2: baseline configs and replay (keyword, exact/alias, RapidFuzz) over the validation split.
4. Later PRs: request-understanding and search manifests, and a licensed image manifest grouped by capture session before augmentation, with unknown images reserved.
