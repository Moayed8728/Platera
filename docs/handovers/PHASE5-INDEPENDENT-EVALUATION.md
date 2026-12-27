# Phase 5: independent evaluation

For Moayed Mohamed (lead), for the consolidated Phase 5 report. Updated 28 December 2026 on `main` `b7dccee`, which contains your experiments (`ec8ee6b`), Qaid's and Garrah's results, and your acceptance preparation (PR #125). Refs #24, #25, #40, #42.

**Result: all three neural models failed their protected tests on 28 December and stay off.** The ANN named 26 of 43 correctly and the DNN 25 of 43, against a minimum of 80% ([result](#ann-and-dnn-final-test)). The CNN accepted 19 of 200 unknown scenes against a limit of 10 ([result](#cnn-final-test)). **The matching result rests on labels whose authors have not confirmed in writing how they were made.**

Prepared for Omar Elnamla with AI assistance (Claude Code). **This is not a human approval of the results.** The approvals of the image test are in the [protocol file](../evaluation/final-test-protocol.json), with where each was given.

## What each person must do

| Who | Action | Unblocks |
|---|---|---|
| Moayed | 1. **Done** on #42: confirm that `cog-006-ood-gate-v3` is the final CNN version | Image test |
| Moayed, Omar Elnamla | 2. **Done:** all 5,938 known and 200 unknown photos match their hashes and can be read. Two unknown photos were flagged as similar to a training photo, none to a validation or test photo. Omar Elnamla looked at both pairs: they are different photos | Image test |
| Moayed | 3. **Done:** the private copy arrived on 28 December, 5,962 files undamaged | Matching test |
| Moayed | 4. **Done in PR #125:** all three split hashes match the refit's report and are in the protocol ([record](../evaluation/phase5/acceptance-preflight/matching-metadata.json)) | Matching test |
| Omar Elnamla | 5. **Done:** the release hash `7c4349e5…`, the models hash `16032c0a…` and the three split hashes, recalculated from the data, all match | Matching test |
| Omar Elnamla | 6. **Done** on 28 December: confirm in person the six-class split and the onion and chilli pool | Image test |
| Both | 7. **Done; the [protocol file](../evaluation/final-test-protocol.json) says how each was given.** Read the [protocol](../evaluation/FINAL_TEST_PROTOCOL.md), then accept each checksum with a date and a link | Both tests |
| Moayed | 8. **Both run once. Matching ran without the declarations your comment asked for; Omar Elnamla reports that you approved this. Please confirm it on #42.** Authorise each run. Omar Elnamla then runs it once | Both tests |
| Moayed | 9. Answer the three questions in [HUMAN_JUDGMENTS.md](../evaluation/HUMAN_JUDGMENTS.md) | Language and suitability scores |
| Omar Elnamla | 10. **Skipped, agreed with you on 28 December:** the 40 new requests | Language and suitability scores |
| Qaid, Garrah | 11. Judge the 38 cases alone, unless these are skipped too. The 40 requests are skipped. A third person, not you, then decides the differences | Language and suitability scores |
| A person other than Omar Elnamla | 12. Review this branch | Acceptance |

**Both tests are finished and must not be repeated.** The label declarations are still needed as evidence ([problem 4](#problems-found)).

| Checksum to accept today | Value |
|---|---|
| Image | `2be93d3c8a7ec074db26bca177f2d90fe5ae7753ccf65bf6fdd369c5528b0fba`: accepted by both, used |
| Matching | `20911054317797490073d047d1a60c829dbab2f35ec675d68f25cb0876f5c093`. It replaces `4da47ff3…`, because the split hashes are filled in. Step 5 is finished |
| Requests and 38 cases | Do not sign yet: it changes when the answers are frozen |

These replace the checksums of 27 December. The existing pass rules are now inside the signed text; no threshold changed.

## Independent judgments

**Your packet is the one in use:** 40 requests and 38 cases, judged by Qaid and Garrah. An earlier version of this page (`2c1d96c`) assigned different work. Please ignore it.

- **What was missing is added.** Your tool ends after comparing the sheets. `scripts/human_judgments.py` collects the third person's decisions, freezes the answers and scores them once, after both of you accept the checksum.
- **The two tools were run together** on simulated answers, and both gave the same single disagreement. No real answer exists.
- **Your packet tool is fixed for Windows** in PR #125. Qaid's report was right: a correct packet was rejected here when a sentence contained `é` or a dash. `PYTHONUTF8=1` is no longer needed.
- **Qaid's five questions** have proposed answers in [HUMAN_JUDGMENTS.md](../evaluation/HUMAN_JUDGMENTS.md).
- **Your packet pages describe the older protocol file.** The model paths, model hashes and split hashes are now all filled in.

## Proposed change of method (PR #125)

Your [amendment](../evaluation/phase5/ACCEPTANCE-AMENDMENT.md) would replace the people's sheets with generated cases for request reading and basket feasibility. **28 December: Omar Elnamla asked you on WhatsApp to skip the 40 human-written requests, and you said yes.** They will not be written, so step 10 and the request part of step 11 stop. The message did not mention the 38 meal cases or the exact amendment text, so both are still open. No score for real customer language can be claimed: the report can only cite the generated tests and their 8 sentence patterns.

| Check, 28 December | Result |
|---|---|
| The pilot run again from the merged code | Same inputs and same summary: 105 of 105 given fields, 40 of 40 outcomes, 40 of 40 feasibility cases |
| Amendment file against its recorded hash `55c5df5d…` | Equal |
| Variety of the 40 generated requests | **Only 8 sentence patterns.** The 40 texts differ only in their numbers |

- **Feasibility:** the right answer is arithmetic, so generated cases can support this claim. They use two recipe quantity profiles.
- **Request reading:** 40 of 40 on 8 fixed patterns says little about how shoppers write. If you accept generated cases here, the report should say "8 patterns" next to the score.

## Check of your experiments

| Check | Result |
|---|---|
| Your 19 score records, recalculated from the raw runs | 19 of 19 equal |
| Your model and record hashes | 21 of 21 equal |
| Frozen inputs in the archive against the manifest | 7 of 7 equal |
| Names used by the ANN and DNN, also in the six earlier attempts | All are training names. No protected or validation name was used |

The figures are correctly labelled as development evidence. They do not change a model decision: 89 and 91 of 126 are training names. The recorded times, 11 ms (ANN) and 22 ms (DNN) at the median, are also from training names.

**The app has one recipe.** The 38 cases have the same single recipe, so they test whether a basket is possible and not which meal is better. A set of 40 invented customers with four meals each is ready as a **proposal** for you to approve or drop.

## Problems found

1. **The matching test is not blind for the ANN and DNN.** You train these models and also decided the 40 disputed labels, and three test labels changed. The v0.2 test labels are public in Git too. No sign of tuning on them was found: the refit used the existing fixed settings. The protocol now discloses this. A fully independent result would need new names, written and labelled by people who do not work on the models.
2. **Each name is compared with only a few ingredients, not all 48.** The set contains the right answer or its look-alikes, plus two or three others. Accuracy in the app would probably be lower. Every method sees the same pairs, so the comparison is fair.
3. **The committed ANN and DNN are the older v0.2 versions.** The reviewed refit (manifest `16032c0a…`) was checked from your private copy. Its validation F1 is as you reported: ANN 0.537, DNN 0.566. **Each answers 24 of 43 validation names correctly (56%), well below the 80% minimum**, so a pass on the protected test would be a surprise.
4. **The label declarations are not confirmed yet.** The matching test was run without them. The private `review.json` still says "declarations pending confirmation" and "final approval pending". An earlier version of this page called those comments out of date. That was an assumption, and your check in PR #126 found that the retained records still ask for confirmation. Both complete sheets arrived on 28 December (SHA-256 A `b26fa1b1…`, B `82a33831…`), without statements. Still needed: Garrah's own statement about sheet A, Qaid's about sheet B, and yours about the 40 adjudicated names.
5. **The Phase 4 record is not closed in Git.** [PHASE4-CLOSURE.md](PHASE4-CLOSURE.md) still says "blocked", and there is no `phase-4-complete` tag, although PR #117 is merged.

### Fixed in the scoring scripts before anyone signed

| Problem | Now |
|---|---|
| The scoring code could change after the protocol was accepted | The protocol lists the hash of every scoring file, and a change closes the gate |
| One unreadable photo would have stopped the only allowed image run | It counts as "unknown", stays in the total and is reported |
| The image result file was created after scoring, so a wrong path would have lost the result | It is created first. An interrupted run leaves it behind and cannot be repeated unnoticed |
| The matching result had no interval, although it is the protocol's main result | Added, with false-positive and false-negative rates, uncertain names, and right, wrong and asked for the neural models |
| The full commands had never been run from start to end | Both were rehearsed on invented data |

## Data checks, 27 December

| Check | Result |
|---|---|
| Matching v0.1 and v0.2: rebuild, split separation, near-duplicate names | Passed |
| Saved models and reports against their recorded hashes | 24 of 24 |
| Protected data unscored, models withheld, no photo route | 42 of 42 |
| 200 unknown photos: hashes, scenes, format and size limits | All 200 correct; the model can read every one |
| v0.3 split hashes, recalculated from the private copy | 3 of 3 match; pair files rebuilt identically; audit 0 errors, 1 warning |
| v0.3 agreement figures (202 of 212, kappa 0.949) | **Not recalculated:** the two original sheets are not in the copy |
| 5,938 known photos (3,559 train, 1,190 validation, 1,189 test) | All match the frozen split and can be read |
| Look-alikes between known and unknown photos | 2 unknown photos within the limit of 6 of 64 bits of a training photo (5 and 6 bits); 0 for validation and test. Omar Elnamla judged both pairs to be different photos |
| Whether photos from one session are in different splits | **Cannot be checked:** the source does not record sessions |

## ANN and DNN final test

Run once on 28 December 2026 on Omar Elnamla's computer, by Claude Code on their instruction, after the approvals were pushed in `a36f294`. 43 names, 225 pairs, frozen data, models and thresholds. [Summary](../evaluation/phase5/final-results.json), [record without names](../evaluation/matching/final-result.json).

| Method | Names correct (95% interval) | Accuracy | Precision | Recall | F1 | TP / FP / FN / TN | Median time per pair |
|---|---|---|---|---|---|---|---|
| Exact | 22 of 43 (37–65%) | 0.907 | 1.000 | 0.323 | 0.488 | 10 / 0 / 21 / 194 | 0.002 ms |
| Keyword | 23 of 43 (39–67%) | 0.907 | 0.917 | 0.355 | 0.512 | 11 / 1 / 20 / 193 | 0.003 ms |
| RapidFuzz | **28 of 43 (50–78%)** | 0.929 | 0.941 | 0.516 | 0.667 | 16 / 1 / 15 / 193 | 0.003 ms |
| Logistic regression | **28 of 43 (50–78%)** | 0.920 | 0.783 | 0.581 | 0.667 | 18 / 5 / 13 / 189 | 0.147 ms |
| ANN | 26 of 43 (46–74%): **failed** | 0.924 | 1.000 | 0.452 | 0.622 | 14 / 0 / 17 / 194 | 0.800 ms |
| DNN | 25 of 43 (43–72%): **failed** | 0.867 | 0.515 | 0.548 | 0.531 | 17 / 16 / 14 / 178 | 1.697 ms |

- **Decision:** the minimum is 80%, or 35 of 43 names. Both upper limits are below it. No method reached it.
- **No clear difference** between a neural model and any simple method on names correct: all intervals overlap.
- **Rejection:** with its margin rule the ANN proposed 14 right and 0 wrong matches and asked for the other 29 names. The DNN proposed 17 right and 5 wrong, and asked for 21.
- **Where they fail:** local names (0 of 8 for all six methods) and aliases (ANN 0 of 6, DNN 2 of 6). All 10 plain names were correct.

**Label provenance, to disclose with every use of these figures:**

- Garrah's sheet A and Qaid's sheet B are complete and agree on 202 of 212. Neither has a written statement of how it was made. Your authorisation asked for this first; Omar Elnamla reports that you approved running without it.
- An AI-made label file for the same names, dated 25 December, was on the computer that Garrah reportedly used. Sheet A equals it on 207 of 212 names and sheet B on 197. Sheet A equals the public AI-assisted v0.2 labels on 209, sheet B on 199. On all 10 names where the sheets differ, sheet A has the AI answer.
- **This does not show copying:** most names have one obvious answer, sheet A is not identical to either set, and none of its notes match those of the AI file. It does mean that "independent human labels" cannot be claimed until both people confirm.
- The failure does not depend on a few labels: the ANN is 9 names short of the minimum and the DNN 10.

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

## CNN final test

Run once on 28 December 2026 on Omar Elnamla's computer, by Claude Code on their instruction, after the approvals were pushed in `b14cadf`. Data, model, threshold and scoring code are the frozen ones. [Summary](../evaluation/phase5/final-results.json), [full record](../evaluation/images/final-result.json).

| Measure | Result | 95% interval |
|---|---|---|
| **Unknown scenes accepted (limit 10 of 200)** | **19 of 200, 9.5%: failed** | 6.2–14.4% |
| Known photos named correctly, without rejection | 1,167 of 1,189, 98.1%; macro F1 0.982 | 97.2–98.8% |
| Known photos accepted, with rejection | 533 of 1,189, 44.8% | 42.0–47.7% |
| Correct when accepted | 532 of 533, 99.8% | 99.0–100% |
| Time per photo, CPU with 2 threads | 2.7 ms median, 3.7 ms at the 95th percentile | |

| Vegetable | Precision | Recall | F1 | Accepted with rejection |
|---|---|---|---|---|
| Brinjal | 0.962 | 1.000 | 0.981 | 151 of 203 |
| Carrot | 0.990 | 0.985 | 0.987 | 89 of 195 |
| Garlic | 0.986 | 0.976 | 0.981 | 73 of 211 |
| Ginger | 0.964 | 0.955 | 0.959 | 21 of 198 |
| Potato | 0.990 | 0.984 | 0.987 | 90 of 192 |
| Tomato | 1.000 | 0.989 | 0.995 | 109 of 190 |

Precision, recall and F1 are without rejection. Baselines without rejection, macro F1: majority 0.050, gradient 0.722, colour 0.921. The CNN names known vegetables better than the best of them: 98.1% against 92.2% correct.

- **Why it fails:** it often takes other things for a vegetable, mostly ginger (8) and carrot (7). The errors are in seven of the eight kinds of scene; only empty surfaces had none. Even the lower end of the interval, 6.2%, is above the 5% limit.
- **It would also rarely help:** it answers for fewer than half of the vegetables it knows, and for ginger in 21 of 198.
- **Limits of this result:** the known photos come from one source and photo sessions are unverified, so 98.1% may be too high for real use. The unknown photos are web photos. The colour baseline again chose the last setting in its range, so a wider range might have helped it.
- **What happens next:** the 200 photos are now used. A changed CNN needs a new set of unknown photos and new approvals. Do not tune on these.

## CNN version 3: generated images only

None of these images contains a vegetable, so each accepted one is an error.

| Images | Version 1 | Version 2 | Version 3 |
|---|---|---|---|
| Original 600, seed 20261225 | 275 | 6 | **6** (equals your figure) |
| Same kinds, new seed | 266 of 600 | 2 of 600 | **3 of 600** |
| Kinds the gate was not fitted on | 312 of 500 | 5 of 500 | **5 of 500** |

Version 3 used a different new seed (512270391) from versions 1 and 2, so compare those rows only roughly. **This says little about real photos of other foods or objects**, which is what the 200 unknown photos test.

Your validation figures were not recomputed: 497 of 1,190 known photos accepted, all named correctly, and 66 of 1,333 onion and chilli groups accepted. The threshold was chosen on those groups. **Ginger is accepted in only 11 of 198 validation photos.**

## Model decisions

| | ANN | DNN | CNN version 3 |
|---|---|---|---|
| Frozen file | Refit, manifest `16032c0a…` | Same manifest | `cnn-ood-gate-v3`, manifest `cec1f10a…` |
| Data | Matching v0.3 (private) | Same | Six-class split `481b45a`; unknown photos `ood-v3` |
| Threshold | In the refit export; not seen here | Same | Confidence 0.99940, plus the fixed gate |
| Existing criterion | 80% of names correct (proposal); 85% is a team target | Same | At most 5% of unknown scenes accepted: 10 of 200 |
| Protected result | **26 of 43 names: failed** | **25 of 43 names: failed** | **19 of 200 accepted: failed** |
| Recommendation | **Keep off** | **Keep off** | **Keep off** |
| Approval needed | Moayed, after an independent review of the result | Same | Same |

**No model meets its criterion.** The figures are in the results [summary](../evaluation/phase5/final-results.json). The [earlier record](../evaluation/phase5/independent-acceptance-2026-12-28.json) shows the state before the runs.

There is no approved rule that a neural model must beat the simple methods, and no minimum share of known photos the CNN must accept. The signed text now says so. **To add such a rule, do it before signing.** On validation neither neural model beat RapidFuzz on correct names or F1, so passing 80% alone would be a weak reason to switch one on.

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

- **Request reading and meal suitability:** the people's work above. Until then neither 80% target can be judged.
- **The proposal's baseline:** a basic keyword recipe search is built into both sets. It has no result yet, and with one recipe it says little.
- **Learning:** a reward and simulated customers fixed in advance, with different tastes.

## Security and responsible AI, 27 December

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
| `ai-service` tests, 28 December | 318 passed |
| New judgment tool, 28 December | 17 passed, on simulated answers |
| 200 unknown photos, 28 December | All 200 equal their frozen hashes |
| Protected data, 28 December | 42 of 42; nothing scored |
| `scripts/tests` for images, models and the protocol in the training environment, 28 December | 35 passed |
| `scripts/tests` in the CI environment, 28 December | 112 passed, 11 skipped (image and scikit-learn tests, which the row above covers) |
| `scripts/tests` after PR #125, 28 December, with the `ai-service` environment | 121 passed, 11 skipped |
| The same image, model and protocol tests in the training environment, 28 December | 37 passed; 2 could not run there because a package of the AI service is missing. Both passed in the row above |
| `scripts/tests` with the new results summary, 28 December | 132 passed, 11 skipped |
| Practice run of both final tests on Omar Elnamla's computer, in a throwaway copy with stand-in data and simulated approvals | Both finished: 11 s (ANN and DNN), 28 s (CNN, with 300 validation photos and 200 generated images). A second run was refused. No protected name or photo was used, and the practice scores mean nothing |
| `protected_data_check.py` and `scripts/tests` after both runs, 28 December | 42 of 42; 133 passed, 11 skipped |
| Flutter, Docker Compose, GitHub CI | Not run: no app or service code changed, and CI starts with a pull request |

No evaluation dashboard was added, because the requirements do not ask for one. The aggregate record below has the run ID, versions, counts and hashes for your report.

## Commands

```sh
# What is still open, and the checksums to accept: models, then people's judgments
uv run --no-project --python 3.12 python scripts/final_test_gate.py
uv --directory ai-service run --locked python ../scripts/human_judgments.py gate
# Step 2 (done): photo check. Prints counts only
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

After the final runs, publish the summary and not the raw matching result, which lists the test names with their answers. The summary has the metrics and applies the signed pass rules:

```sh
uv run --no-project --python 3.12 python scripts/phase5_results.py --out docs/evaluation/phase5/final-results.json
```

The other new seed is 512270392. The final commands are in the [protocol](../evaluation/FINAL_TEST_PROTOCOL.md).

Records: [status, checksums and model decisions of 28 December](../evaluation/phase5/independent-acceptance-2026-12-28.json); [aggregate results and checksums](../evaluation/phase5/development-evidence-2026-12-27.json); version 3 probes [original](../evaluation/images/cnn-mendeley-known-v1/gate-v3-probe-original.json), [new seed](../evaluation/images/cnn-mendeley-known-v1/gate-v3-probe-new-seed.json) and [unfamiliar](../evaluation/images/cnn-mendeley-known-v1/gate-v3-probe-unfamiliar.json); [validation answers per name](../evaluation/matching/v0.2/results/neural-validation-2026-12-25.json).
