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

## Follow-up: human review workflow and model evidence (25 December 2026)

Branch `docs/EVAL-002-human-review`, from `main` `af10dee`. Prepared with AI assistance (Claude Code); the human owner reviews it.

- [Human review instructions](../evaluation/matching/HUMAN_REVIEW.md) and `scripts/annotation_review.py`: progress, agreement, adjudication sheet, attestation and the v0.3 release. Tested with simulated sheets only. **No human label exists yet.**
- [CNN evidence review](../evaluation/images/cnn-mendeley-known-v1/REVIEW.md), `scripts/verify_model_evidence.py` and `scripts/cnn_rejection_probe.py`.
- [Scenario rerun](../evaluation/responsible-ai/RESULTS.md#rerun-on-main-after-the-fixes) on `main`, with new phrasings.
- `scripts/evaluation_data.py`: a dataset may carry a fixed `assignment` of families to splits. v0.1 and v0.2 still reproduce byte for byte.

No model, threshold, production code, frozen dataset, contract, dependency or workflow is changed. The held-out matching test, the known-class image test and OOD data were not scored.

### Findings

1. **CNN rejection fails on images unlike its calibration set:** 275 of 600 generated images without a vegetable were accepted. The candidate must stay off.
2. **33 of the 212 matching items are named in the annotation guidelines**, so agreement is also reported without them.
3. Moayed's parser and shortfall fixes work, including on 24 new restriction phrasings.
4. The ANN and DNN validation counts on `main` were reproduced exactly (F1 0.612 and 0.582; logistic regression 0.632).

### Checks (Windows 11, Python 3.12.15, CPU)

| Check | Result |
|---|---|
| `pytest scripts/tests` with numpy 2.5.5, scikit-learn 1.10.0, Pillow 12.3.0 and rapidfuzz 3.14.5 | 44 passed |
| `uv run --locked pytest ../scripts/tests -q` in `ai-service` | 39 passed, 2 skipped (they need the packages above) |
| `uv run --locked pytest -q` in `ai-service` | 250 passed |
| `evaluation_data.py check` for v0.1 and v0.2 | Both pass |
| `verify_model_evidence.py` | 24 of 24 |
| `cnn_rejection_probe.py`, run three times | Identical output |

Not run: remote CI, which does not include `scripts/tests` (open question for Moayed), and the backend and mobile suites (no files changed there).

### Still needed

| Who | Action |
|---|---|
| Omar Elnamla | Label 212 items in `C:/Platera-review/annotator-A`. Confirm or correct the two image approvals recorded in his name |
| Omar Qaid | Accept or decline annotator B; if accepted, label the blank package |
| Garrah Thabit | Confirm or replace the 43 non-catalog ingredients |
| Moayed Mohamed | Adjudicate; accept or amend protocol EVAL-1; decide on the CNN rejection finding; provide an OOD set from another source; decide whether `scripts/tests` joins CI |
| A person who has not seen the cases | Write a held-out request set |

**Issue #40 remains partially covered.** Its independent annotation and held-out CNN criteria are not met.

## Follow-up: final test protocol and usable labelling sheets (25 December 2026)

Branch `feature/evaluation-EVAL-002-final-protocol`, from `main` `2a22a9f`. Prepared with AI assistance (Claude Code). It supersedes the "Still needed" table above.

- **Browser labelling pages can now be checked and converted** with `annotation_review.py status` and `import`. Before this, a finished download could not be used by any tool.
- [Final test protocol](../evaluation/FINAL_TEST_PROTOCOL.md), its frozen values and `scripts/final_test_gate.py`. The scorers refuse to open a held-out set while a condition is open.
- [Photo instructions](../evaluation/images/OOD_COLLECTION.md) and `scripts/ood_data.py` for the unknown-image set.
- `scripts/cnn_final_evaluation.py`, the one-time CNN scorer. `matching_baselines.py` can now score ANN and DNN on the test, but only through the gate.
- `cnn_rejection_probe.py` accepts a revised model and a new seed.

No held-out set was scored. No model, threshold, frozen dataset, contract, dependency or workflow changed. No label, acceptance or approval was filled in for anyone.

### Checks

| Check | Result |
|---|---|
| `pytest scripts/tests` with numpy 2.5.5, scikit-learn 1.10.0, Pillow 12.3.0 and rapidfuzz 3.14.5 | 52 passed |
| `uv run --locked pytest ../scripts/tests -q` in `ai-service` | 44 passed, 5 skipped (they need the packages above) |
| `uv run --locked pytest -q` in `ai-service` | 250 passed |
| Annotator B's page in Edge, on a scratch copy with dummy answers | It loads, and its download has the format that `import` reads |
| Final CNN scorer with the real model and generated stand-in images | Runs; its numbers mean nothing and were not kept |
| `cnn_rejection_probe.py` with default options | Identical to the committed evidence |
| `final_test_gate.py` | Both studies closed |

Not run: remote CI, which does not include `scripts/tests`; the backend and mobile suites (no files changed there); the final scorer in the locked training environment on Moayed's computer.

### Still needed

| Who | Action |
|---|---|
| Omar Elnamla | Label 212 names (sheet A). Confirm or correct the two image approvals. Accept the final test protocol. Help take the unknown photos |
| Omar Qaid | Label 212 names (sheet B). Help take the unknown photos |
| Garrah Thabit | Help take the unknown photos |
| Moayed Mohamed | Decide the disagreements. Push a revised CNN rejection. Answer the protocol's questions and accept it. Authorise the Phase 5 run |
| A person who has not seen the cases | Write a held-out request set |

**Issue #40 remains partially covered.**

## Follow-up: revision 2 review and Phase 3 sign-off evidence (25 December 2026)

Branch `feature/evaluation-EVAL-002-ood-gate-review`, from `main` `569d04f`. Prepared with AI assistance (Claude Code).

- [Review of CNN rejection revision 2](../evaluation/images/cnn-mendeley-known-v1/OOD-GATE-V2-REVIEW.md), with five probe records. `cnn_rejection_probe.py` gained `--review-gate` and `--unfamiliar`; its default output is unchanged.
- [CORE-005 privacy review](CORE-005-PRIVACY-REVIEW.md) and [ticket evidence](PHASE3-TICKET-ACCEPTANCE.md) for the project lead.
- The limitations text and the final test protocol now mention revision 2. The protocol's frozen values did not change.

| Check | Result |
|---|---|
| `pytest scripts/tests` with numpy, scikit-learn, Pillow, rapidfuzz and torch 2.11.0 (CPU) | 55 passed |
| `uv run --locked pytest tests ../scripts/tests -q` in `ai-service` | 309 passed, 7 skipped (they need the packages above) |
| First candidate, original seed | Identical to the committed evidence |
| `python -m experiments.benchmark_search` | Same results as `search-v0.2.json`, apart from timings and the recorded hash of `search.py` |
| CI on `main` at `569d04f` | All four jobs passed |

Not run: backend and mobile suites locally (no files changed there), and the known, onion and chilli photos, which are on Moayed's computer. No protected test was scored and no approval was filled in. The labels are still 0 of 212 on both sheets, and no unknown-photo set exists.

**Next:** Moayed runs revision 2 on the onion and chilli pool. The other open actions in the table above are unchanged.

## Follow-up: unknown-photo set frozen (26 December 2026)

Branch `feature/evaluation-EVAL-002-unknown-photos`, from `3ec47bf`. Prepared with AI assistance (Claude Code).

- [Unknown-photo record](../evaluation/images/ood-v1.json): 200 web photos. [Where they come from, what was replaced and what is still open](../evaluation/images/OOD_COLLECTION.md).
- `ood_data.py freeze --sources` records third-party photos truthfully. Before this, every set was marked as taken by the team.

| Check | Result |
|---|---|
| `pytest scripts/tests` with numpy, scikit-learn, Pillow and rapidfuzz | 53 passed, 2 skipped (torch is needed) |
| `ood_data.py freeze` | 200 photos, 25 scenes per category, no look-alike warnings |

Not run: backend, mobile and `ai-service` suites (no files changed there). No model was run on the photos and no test was scored. The final protocol's values and acceptances are still empty.

**Still needed:** Omar Elnamla looks through all 200 photos. Moayed confirms the use of web photos and decides on onion and chilli in the mixed scenes. **Issue #40 remains partially covered.**

## Follow-up: final unknown-photo set (26 December 2026)

Branch `feature/evaluation-EVAL-002-unknown-photos-v3`, from `main` `53a1129`. Prepared with AI assistance (Claude Code).

- [ood-v3.json](../evaluation/images/ood-v3.json) replaces `ood-v1.json`, which stays as history. [What changed, who inspected it and the limits](../evaluation/images/OOD_COLLECTION.md).
- The onion and chilli scenes are replaced and Omar Elnamla reported inspecting the photos, so both open points of the previous follow-up are answered.

| Check | Result |
|---|---|
| `ood_data.py freeze` | 200 photos, 25 scenes per category, no look-alike warnings |
| Separate check of every file | All hashes match; no duplicates, unreadable files or metadata |
| `pytest scripts/tests` with numpy, scikit-learn, Pillow and rapidfuzz | 53 passed, 2 skipped (torch is needed) |

Not run: backend, mobile and `ai-service` suites (no files changed there). No model was run on the photos and no held-out test was scored.

**Still needed:** Moayed accepts the manifest. The values and acceptances in the final protocol are still empty. **Issue #40 remains partially covered.**
