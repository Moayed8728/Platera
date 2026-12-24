# EVAL-002 handover

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). Owner: Omar Elnamla (Administration/security/evaluation support), GitHub login `OmarElnamla` from local git config (not re-verified: `gh` is not authenticated on this machine). Branch `docs/EVAL-002`, rebased on `origin/main` `4220a5b` on 24 December 2026. Prepared with AI assistance (Claude Code) under the lecturer permission recorded in AGENTS.md. The human owner reviews before handoff.

## Commits on the branch

| Commit | Scope |
|---|---|
| `freeze draft grouped matching splits and audits` | Matching v0.1 dataset, grouped splits, audits, blind annotation and agreement tooling (21 December) |
| `v0.2 matching set with decoys and uncertainty notes` | 35 null-labelled decoys (flavoured, misleading-name, category-difference, unsupported-claim), 2 ambiguous mentions, 6 uncertainty notes, `misleading` negative pairs, decoy audits; v0.1 still reproduces byte-for-byte |
| `exact, keyword, RapidFuzz and logistic matching baselines` | `scripts/matching_baselines.py` with its own pinned lock, validation-only selection, `--final` gate, tests |
| `results, contracts, image tooling, responsible AI` | Final baseline run and [results](../evaluation/matching/v0.2/results/RESULTS.md), [annotation guidelines](../evaluation/matching/ANNOTATION_GUIDELINES.md), [data contract proposal](../evaluation/DATA_CONTRACTS.md), `scripts/image_data.py` and `scripts/image_baselines.py` with locks and tests, [responsible AI and privacy scenarios](../evaluation/RESPONSIBLE_AI.md), status lines in `EVALUATION_PLAN.md` and `tasks/V3.md` |

No API, contract, schema, migration, routing, `ai-service` dependency or production-service change. New Python dependencies (numpy, scikit-learn, Pillow) live only in per-script `scripts/*.py.lock` files run with `uv run --locked --script`; `ai-service/uv.lock` is unchanged. Rollback is reverting the branch.

## Checks (24 December 2026, Windows 11, AMD64 CPU, no GPU, Python 3.12.15 via `uv` 0.13.3)

| Command | Result |
|---|---|
| `uv --directory ai-service run --locked python ../scripts/evaluation_data.py check` | exit 0; one expected lexical-overlap warning |
| `uv --directory ai-service run --locked python ../scripts/evaluation_data.py --dir ../docs/evaluation/matching/v0.1 check` | exit 0 (v0.1 unchanged) |
| `uv --directory ai-service run --locked pytest ../scripts/tests -q` | 20 passed, 2 skipped (image and scikit-learn tests need the script environments) |
| Same suite with the exported pinned script requirements (numpy 2.5.5, scikit-learn 1.10.0, Pillow 12.3.0, rapidfuzz 3.14.5) | **25 passed** |
| `uv run --locked --script scripts/matching_baselines.py` | Validation F1: exact 0.400, keyword 0.500, RapidFuzz 0.630, logistic 0.632 |
| `uv run --locked --script scripts/matching_baselines.py --final --out …/baselines-2026-12-24.json` at clean commit `235fdd9` | Test F1: exact 0.455, keyword 0.478, RapidFuzz 0.610, logistic 0.585; mention accuracy 0.442 / 0.465 / 0.581 / 0.581 (n = 43) |
| `uv --directory ai-service run --locked pytest -q` (unchanged service) | 57 passed (on main, 24 December) |

Not run: Backend, Mobile and Compose jobs on this branch (no files in those areas changed). CI has not run on this branch.

## Acceptance status for #40

| Criterion | Status |
|---|---|
| No near-duplicate, session or augmentation leakage | Matching: enforced and tested. Images: enforced by `image_data.py check` (session split, perceptual-hash near-duplicates, augmented rows rejected), tested on generated images only |
| Test labels kept out of tuning | Yes: selection on validation only; test scored once at a recorded clean commit |
| Synthetic assumptions, classes, unknowns and rights recorded | Matching: yes (datasheet). Images: classes, unknown policy and rights rules proposed; no images collected |
| No private images or personal data | Yes |
| Independent annotations and adjudication | **Not done.** Annotator A labels are AI-assisted drafts pending Omar's review; annotator B not nominated |
| Reproducible baseline replay | Yes for matching. Image baselines are implemented but have no real data |
| Independent held-out CNN results | Blocked: no images and no CNN yet |

Issue coverage: **#40 partially covered. Do not close it.**

## Decisions and coordination needed

- **Moayed:** approve or amend [DATA_CONTRACTS.md](../evaluation/DATA_CONTRACTS.md): label definition, feature rule, family-versus-phrasing split, the 8 CNN classes and unknown policy, image storage, and file ownership. Nominate annotator B. Decide whether `scripts/tests` joins the Cognitive CI job (a shared workflow edit) or stays a documented local check.
- **Garrah:** confirm or replace the 43 non-fixture ingredients with catalog facts.
- **Team:** photograph the 8 classes and the unknown pool under the rights rules in the contract (no people, homes or documents in frame).

## Next actions

1. Omar reviews the annotator A labels and decoys in `matching/v0.2/dataset.json` and records the review in the datasheet.
2. After Moayed's approval and blind annotation by B, adjudicate, publish v0.3 if labels change, and rerun the baselines under a new protocol name.
3. Collect images, then `image_data.py build`, freeze, run `image_baselines.py`, and only then score `--final`.
4. When COG-005 predictions exist, add them to the results table using the same rules.

## Follow-up: neural check and responsible AI run (25 December 2026)

Branch `docs/EVAL-002-scenarios`, from `main` `2354565`. Prepared with AI assistance (Claude Code); the human owner reviews it. No application, model, label, contract or dependency file is changed.

- [Responsible AI results](../evaluation/responsible-ai/RESULTS.md), the runner `scripts/responsible_ai_scenarios.py` and a draft [request set](../evaluation/requests/v0.1/requests.json) (38 cases, development only)
- [Neural comparison on validation](../evaluation/matching/v0.2/results/RESULTS.md#comparison-with-neural-models-validation-only) through `scripts/matching_baselines.py --neural`
- Script tests: 27 passed with numpy 2.5.5, scikit-learn 1.10.0 and Pillow 12.3.0. Remote CI has not been checked

**For Moayed, in order**
1. Fix the parser so that "peanut allergy" is not read as wanting peanuts. The code is on `main` but not live.
2. Decide where the budget shortfall is reported.
3. Malay matching needs curated aliases or different features, not a larger network.

**Issue #40 remains partially covered.** Still open: Omar's label review, a second annotator and adjudication, catalog facts from Garrah, images, and the held-out neural test after label review. The search benchmark is generated from a seed. A held-out request set still has to be written by someone who has not seen these results.
