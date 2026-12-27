# Phase 5: independent evaluation

For Moayed Mohamed (lead), for the consolidated Phase 5 report. 27 December 2026. Evaluated on `main` `1bb8c88`. Refs #24, #25, #40, #42.

**Result: the protected tests have not been run, so there is no final score for the ANN, DNN or CNN.** Nobody has signed the test protocol, and two of the matching inputs are only on your computer. Everything that could be done without them is done and recorded here. All three models stay switched off.

Prepared for Omar Elnamla with AI assistance (Claude Code). **This is not a human approval**, and no signature was filled in.

## What is needed to run the tests

| # | Who | Action |
|---|---|---|
| 1 | Moayed | Put the frozen v0.3 release in `artifacts/evaluation/matching-v0.3` and the refit models in `artifacts/evaluation/matching-v0.3-neural`. Git ignores both folders. Give Omar Elnamla a private copy |
| 2 | Moayed | Send the three split hashes from the release's `splits.json`. Confirm that **all three** equal `splitSha256` in the refit's `report.json`. Only train and validation were compared so far, and the gate stays closed if the test hash differs |
| 3 | Moayed | Run the photo check [below](#commands) on the known photos. It loads no model |
| 4 | Moayed | Confirm that `cog-006-ood-gate-v3` is the final CNN version |
| 5 | Omar Elnamla | Enter the split hashes, then confirm in person the six-class split and the onion and chilli pool |
| 6 | Both | Read the [protocol](../evaluation/FINAL_TEST_PROTOCOL.md) and each accept its two checksums, with a date and a link |
| 7 | Moayed | Authorise the run. Omar Elnamla then runs each test once |
| 8 | A person other than Omar Elnamla | Review this branch |

The image test does not depend on steps 1 and 2, so it can go first. The checksums today are `3e270b5f…` (matching) and `37627aa8…` (image). **The matching checksum will change** when the split hashes are entered, so do not sign it before that.

## Problems found

1. **The matching test is not blind for the ANN and DNN.** You train these models and also decided the 40 disputed labels, and three test labels changed. The v0.2 test labels are public in Git too. No sign of tuning on them was found: the refit used the existing fixed settings. The protocol now discloses this. A fully independent result would need new names, written and labelled by people who do not work on the models.
2. **Each name is compared with only a few ingredients, not all 48.** The set contains the right answer or its look-alikes, plus two or three others. Accuracy in the app would probably be lower. Every method sees the same pairs, so the comparison is fair.
3. **The committed ANN and DNN are the older v0.2 versions.** The reviewed refit (manifest `16032c0a…`) is only on your computer, so its reported validation F1 (ANN 0.537, DNN 0.566) was not checked here.
4. **The label record is inconsistent.** Garrah completed sheet A on Omar Elnamla's laptop, under Omar Elnamla's annotator name. Your handover corrects this, but the frozen release should name Garrah. Please check it.
5. **The Phase 4 record is not closed in Git.** [PHASE4-CLOSURE.md](PHASE4-CLOSURE.md) still says "blocked", and there is no `phase-4-complete` tag, although PR #117 is merged.

### Fixed in the scoring scripts before anyone signed

| Problem | Now |
|---|---|
| The scoring code could change after the protocol was accepted | The protocol lists the hash of every scoring file, and a change closes the gate |
| One unreadable photo would have stopped the only allowed image run | It counts as "unknown", stays in the total and is reported |
| The image result file was created after scoring, so a wrong path would have lost the result | It is created first. An interrupted run leaves it behind and cannot be repeated unnoticed |
| The matching result had no interval, although it is the protocol's main result | Added, with false-positive and false-negative rates, uncertain names, and right, wrong and asked for the neural models |
| The full commands had never been run from start to end | Both were rehearsed on invented data |

## Data checks

| Check | Result |
|---|---|
| Matching v0.1 and v0.2: rebuild, split separation, near-duplicate names | Passed |
| Saved models and reports against their recorded hashes | 24 of 24 |
| Protected data unscored, models withheld, no photo route | 42 of 42 |
| 200 unknown photos: hashes, scenes, format and size limits | All 200 correct; the model can read every one |
| v0.3 labels, agreement figures (202 of 212, kappa 0.949) and split hashes | **Not checked:** not on this computer |
| 5,938 known photos, and look-alikes between known and unknown photos | **Not checked:** the photos are on your computer. Step 3 does this |
| Whether photos from one session are in different splits | **Cannot be checked:** the source does not record sessions |

## ANN and DNN: validation only

Dataset v0.2, committed models, 209 pairs and 43 names. These data also chose the thresholds, so the figures are optimistic. They match the earlier record exactly. **They are not final results.**

| Method | Threshold | Accuracy | Precision | Recall | F1 | TP / FP / FN / TN | Names correct (95% interval) |
|---|---|---|---|---|---|---|---|
| Exact | 1.00 | 0.885 | 1.000 | 0.250 | 0.400 | 8 / 0 / 24 / 177 | 19 of 43 (30–59%) |
| Keyword | 0.66 | 0.885 | 0.750 | 0.375 | 0.500 | 12 / 4 / 20 / 173 | 21 of 43 (35–63%) |
| RapidFuzz | 0.63 | 0.904 | 0.773 | 0.531 | 0.630 | 17 / 5 / 15 / 172 | 27 of 43 (48–76%) |
| Logistic regression | 0.59 | 0.900 | 0.720 | 0.562 | 0.632 | 18 / 7 / 14 / 170 | 27 of 43 (48–76%) |
| ANN | 0.81 | 0.909 | 0.882 | 0.469 | 0.612 | 15 / 2 / 17 / 175 | 25 of 43 (43–72%) |
| DNN | 0.66 | 0.890 | 0.696 | 0.500 | 0.582 | 16 / 7 / 16 / 170 | 25 of 43 (43–72%) |

- **No neural advantage is shown.** All the intervals overlap.
- **Every method is below the 80% target.** On 43 names, 80% means at least 35 correct.
- **Malay names: 0 of 8 for every method.**
- **Misleading and look-alike product names** (8): exact and RapidFuzz rejected 8 and 7, the ANN and DNN 7 each.
- With its rule to ask when unsure, the ANN proposed 15 right and 1 wrong and asked 27 times. The DNN proposed 15 right and 2 wrong and asked 26 times.
- **Times are not reported.** Other work was running on the computer. The final run needs an idle one.

## CNN version 3: generated images only

None of these images contains a vegetable, so each accepted one is an error.

| Images | Version 1 | Version 2 | Version 3 |
|---|---|---|---|
| Original 600, seed 20261225 | 275 | 6 | **6** (equals your figure) |
| Same kinds, new seed | 266 of 600 | 2 of 600 | **3 of 600** |
| Kinds the gate was not fitted on | 312 of 500 | 5 of 500 | **5 of 500** |

Version 3 used a different new seed (512270391) from versions 1 and 2, so compare those rows only roughly. **This says little about real photos of other foods or objects**, which is what the 200 unknown photos test.

Your validation figures were not recomputed: 497 of 1,190 known photos accepted, all named correctly, and 66 of 1,333 onion and chilli groups accepted. The threshold was chosen on those groups. **Ginger is accepted in only 11 of 198 photos**, so the feature would rarely work for ginger even if it passes.

## Model decisions

| | ANN | DNN | CNN version 3 |
|---|---|---|---|
| Frozen file | Refit, manifest `16032c0a…` | Same manifest | `cnn-ood-gate-v3`, manifest `cec1f10a…` |
| Data | Matching v0.3 (private) | Same | Six-class split `481b45a`; unknown photos `ood-v3` |
| Threshold | In the refit export; not seen here | Same | Confidence 0.99940, plus the fixed gate |
| Existing criterion | 80% of names correct (proposal); 85% (team target) | Same | At most 5% of unknown scenes accepted: 10 of 200 |
| Protected result | **Not measured** | **Not measured** | **Not measured** |
| Recommendation | **Keep off** | **Keep off** | **Keep off** |
| Approval needed | Moayed, after an independent review of the result | Same | Same |

There is no approved rule that a neural model must beat the simple methods, and no minimum share of known photos the CNN must accept. **Moayed should decide both before the tests**, because they cannot fairly be chosen afterwards.

## Algorithms

Checked against separate calculations that share no code with the algorithm. Two of the three seeds were new. All cases are invented and small.

| Part | Result over three seeds | Limit |
|---|---|---|
| Search: branch and bound, A*, exhaustive | Lowest price in 450 of 450 each | A* uses no heuristic, so it is a uniform-cost search |
| Search: greedy | 403 of 450; up to RM7.60 dearer; found nothing 3 times when a basket existed | A baseline only |
| Two and three-day plans | 72 of 72; always the lowest price; food amounts always add up | At most two shops, three ingredients, two recipes |
| Plan repair | 72 of 72; always the fewest package changes | One change at a time |
| What-if budget | 78 of 78; always the smallest extra budget; allergies never relaxed | The same small shops |
| Rules | 27 of 27 | Expected answers drafted with AI help |
| Request reading | 38 of 38 and 28 of 28 | The developer has seen these requests |
| Learning | Liked meal first in 95–98% of rounds, against 30–38% without learning | One simulated customer per seed, not people |
| Fuzzy ranking | 2 of 2 | No suitability labels from people |

**Still missing for #42:**

- **Request reading:** at least 40 requests written and labelled by someone who has not seen the parser. Until then the 80% extraction target cannot be judged.
- **Meal suitability:** ratings from people. Until then the 80% suitability target cannot be judged.
- **The proposal's baseline:** no comparison with a basic keyword recipe search was found in the repository.
- **Learning:** a reward and simulated customers fixed in advance, with different tastes.

## Security and responsible AI

Java suite with PostgreSQL 17.10 and the Python service: **343 of 343 passed.** 22 tests first failed because the test copy lacked the contract example files. They passed once those files were added; no code changed.

| Area | Result | Main tests |
|---|---|---|
| Invalid, expired or altered sign-in | Refused | `AccessTokenServiceTest`, `AuthenticationIntegrationTest` |
| Revoked tokens, disabled accounts | Refused on every cognitive route | `AccountStatusIntegrationTest`, `ContractAccessIntegrationTest` |
| Wrong role | Refused on every declared route | `ContractAccessIntegrationTest` |
| Another customer's pantry, plans, preferences or quotes | Cannot be read, changed or detected | `CognitiveAcceptanceIntegrationTest`, `CognitiveStorageIsolationIntegrationTest` |
| Consent, withdrawal and reset | Withdrawing or resetting erases what was learned | `PersonalizationConsentTest`, `PreferenceStorePostgresTest` |
| Request limits | Enforced per customer and minute | `RequestLimitsTest` |
| Pantry deletion and 90-day removal | Copies are removed too | `PantryStorePostgresTest` |
| Substitution consent | Needed, saved, and dropped when the rule changes | `CognitiveAcceptanceIntegrationTest` |
| Private text in logs or answers | None found | `LogPrivacyIntegrationTest` |
| Photo while recognition is off | Never read | `RecommendationAccessIntegrationTest` |
| **Checks on uploaded photos in Java** | **Not measured: not built** | — |
| Photo copies on the phone | Reused: Phase 4 emulator run and Flutter tests; not repeated | [Closure report](PHASE4-CLOSURE.md) |

- **Allergies:** no unsafe basket was offered. In the live app every product's allergen facts are unknown, so a customer with an allergy is always refused. **That refusal is safe, but it shows missing data and not a working allergy check.** Blocking a known allergen is shown only in the rule tests.
- **Request limits** are counted in one server's memory and start again after a restart.

## Other checks

| Check | Result |
|---|---|
| `ai-service` tests | 318 passed |
| `scripts/tests` in the training environment, run by file | 86 passed, 1 skipped |
| `scripts/tests` in the CI environment | 89 passed, 11 skipped (image and scikit-learn tests, which the row above covers) |
| Flutter, Docker Compose, GitHub CI | Not run: no app or service code changed, and CI starts with a pull request |

No evaluation dashboard was added, because the requirements do not ask for one. The aggregate record below has the run ID, versions, counts and hashes for your report.

## Commands

```sh
# What is still open, and the checksums to accept
uv run --no-project --python 3.12 python scripts/final_test_gate.py
# Step 3: photo check on Moayed's computer. Prints counts only
uv --directory ai-service/training run --locked python ../../scripts/cnn_final_evaluation.py --check-inputs --known-manifest <split folder> --known-images <image folder> --ood <ood-v3 folder>
# Data and model records
uv run --no-project --python 3.12 python scripts/protected_data_check.py
uv run --no-project --python 3.12 python scripts/verify_model_evidence.py
# Validation comparison, version 3 probe, algorithms
uv run --locked --script scripts/matching_baselines.py --neural ai-service --out <new file>.json
uv --directory ai-service/training run --locked python ../../scripts/cnn_rejection_probe.py --photo-gate --seed 512270391 --out <new file>.json
uv --directory ai-service run --locked python ../scripts/evaluation_smoke.py --seed 512270391
uv --directory ai-service run --locked python ../scripts/responsible_ai_scenarios.py --seed 512270391
```

The other new seed is 512270392. The final commands are in the [protocol](../evaluation/FINAL_TEST_PROTOCOL.md).

Records: [aggregate results and checksums](../evaluation/phase5/development-evidence-2026-12-27.json); version 3 probes [original](../evaluation/images/cnn-mendeley-known-v1/gate-v3-probe-original.json), [new seed](../evaluation/images/cnn-mendeley-known-v1/gate-v3-probe-new-seed.json) and [unfamiliar](../evaluation/images/cnn-mendeley-known-v1/gate-v3-probe-unfamiliar.json); [validation answers per name](../evaluation/matching/v0.2/results/neural-validation-2026-12-25.json).
