# Phase 5: Scientific evaluation

**Dates:** 27–28 December 2026 (planned: 8–12 January 2027) · **State:** all tests run; human records still missing · Previous: [Phase 4](phase-4-live-ai-integration.md) · [Index](MASTER-INDEX.md) · Next: [Phase 6](phase-6-quality-and-refinement.md)

**Main result: the ANN, DNN and CNN all failed their final tests and stay switched off.** Do not run these tests again. A second run on the same data would prove nothing.

## 1. Objectives

Measure honestly how well each AI part works, compare it with simpler methods, and publish failures too.

## 2. Implemented features

Almost no app change; this phase built evaluation tools:

- One-time test gate, signed protocol and scoring scripts.
- Component comparisons, invented customer profiles and an ablation study.
- 165 scripted customer journeys through the real services.
- Merchant test data with known right answers.
- One app fix: invalid cart requests now carry the required error code (PR [#120](https://github.com/Moayed8728/Platera/pull/120)).

## 3. Technologies and concepts introduced

[Held-out test](CONCEPTS.md#train-validation-and-test-data), [confidence interval](CONCEPTS.md#confidence-interval), [ablation](CONCEPTS.md#ablation), [oracle](CONCEPTS.md#oracle), [frozen protocol and hash](CONCEPTS.md#frozen-protocol-and-hash), sensitivity analysis.

## 4. Algorithms and architectural decisions

- **Pass rules were fixed before the test:** at least 80% of names, and at most 10 of 200 unknown photos accepted.
- **A model that fails stays off,** even when another number looks good.
- **Every method sees the same cases.**
- **A correct refusal counts as a success,** in its own row.
- The 40 human-written requests were skipped by agreement between Elnamla and Moayed on WhatsApp, as Elnamla recorded it. Generated cases replaced them, with only 8 sentence patterns.

## 5. Relevant source files

- Final tests: [final_test_gate.py](../../scripts/final_test_gate.py), [cnn_final_evaluation.py](../../scripts/cnn_final_evaluation.py), [matching_baselines.py](../../scripts/matching_baselines.py)
- Components: [phase5_components.py](../../scripts/phase5_components.py), [phase5_profiles.py](../../scripts/phase5_profiles.py), [phase5_completion_studies.py](../../scripts/phase5_completion_studies.py), [phase5_completion_verify.py](../../scripts/phase5_completion_verify.py)
- Journeys: [customer_journeys.py](../../scripts/customer_journeys.py)

The final-test scripts are listed for reading only.

## 6. Dataset and model development

No training. The tests used the frozen v0.3 names (43 in the test part), the 1,189 known test photos and the 200 unknown photos. See [Models and data](MODELS-AND-DATA.md).

## 7. Training and evaluation results

**Final test: ingredient names** (43 names, minimum 35)

| Method | Correct | 95% interval | Decision |
|---|---|---|---|
| RapidFuzz | 28 (65.1%) | 50–78% | Comparison |
| Logistic regression | 28 (65.1%) | 50–78% | Comparison |
| ANN | 26 (60.5%) | 46–74% | **Failed** |
| DNN | 25 (58.1%) | 43–72% | **Failed** |
| Keyword | 23 (53.5%) | 39–67% | Comparison |
| Exact | 22 (51.2%) | 37–65% | Comparison |

The intervals overlap, so no method is clearly better than another.

**Final test: photos**

| Measure | Result |
|---|---|
| Unknown photos accepted | **19 of 200; limit 10. Failed** |
| Known photos right, without rejection | 1,167 of 1,189 (98.15%) |
| Known photos answered, with rejection | 533 of 1,189 (44.8%), 532 of them right |

**Other studies** (invented data)

| Study | Result |
|---|---|
| Basket search, 27 solvable shops | Exact methods cheapest in 27; greedy in 18, and it missed one basket |
| Basket search, 14 other solvable cases | Greedy and branch-and-bound equal |
| Rules on or off, 512 cases | Without rules: 168 forbidden and 120 unproven matches accepted. With rules: 0 |
| Ranking sensitivity, 780 trials | The winner changed in at most 3 of 60 menus |
| Fuzzy against weighted ranking | Same winner in 40 of 40 and 56 of 60 menus |
| Learning, 480 rounds | Liked meal first in 480 with learning, 165 without |
| Customer journeys | 68 of 68 baskets right, 52 of 52 possible checkouts, 58 of 60 possible journeys, 65 of 67 refusals |
| Shared test sentences through the public assistant | **2 of 37** as expected |
| Merchant stock and pickup contests | 3 winners for 3 packages, 2 winners for 2 places |

Sources: [scientific report](../evaluation/phase5/REPORT.md), [customer journeys](../evaluation/customer-journeys/REPORT.md), [merchant](../handovers/PHASE5-MERCHANT-EVALUATION.md), [ablation study](../evaluation/phase5/completion-study-v1/README.md).

## 8. Problems and solutions

| Problem | Solution |
|---|---|
| One unreadable photo would have ended the only allowed run | It now counts as "unknown" and is reported |
| Scoring code could change after approval | Its hash is part of the signed protocol |
| Accented letters broke the review tool on Windows | Fixed in PR [#125](https://github.com/Moayed8728/Platera/pull/125) |
| Charts in the wrong folder failed the data check in CI | Moved to the evidence folder |
| Invalid cart requests had no error code | PR [#120](https://github.com/Moayed8728/Platera/pull/120) |

## 9. Failed approaches

| Approach | What happened | Likely reason |
|---|---|---|
| ANN and DNN for names | Below 80%, and no better than simple methods | They compare spelling, not meaning. All methods got 0 of 8 local names. Training data was small |
| CNN with rejection gate v3 | Accepted 19 of 200 unknown photos | The gate learned from onions, chillies and generated images, not from the wide range of real photos |
| First comparison runs, v1 to v6 | Replaced by v7 | Errors in the evaluation scripts. All attempts are kept, and no model or threshold changed |
| First objective pilots, v1 to v3 | Replaced by v4 | Sold-out offers left in, a wrong label field, and repeated sentences |

The "likely reason" column combines the reports' error analysis with interpretation. It was not tested separately.

## 10. Commits, pull requests and issues

PRs [#118](https://github.com/Moayed8728/Platera/pull/118)–[#131](https://github.com/Moayed8728/Platera/pull/131). Issues [#42](https://github.com/Moayed8728/Platera/issues/42) (evaluation), with [#24](https://github.com/Moayed8728/Platera/issues/24), [#25](https://github.com/Moayed8728/Platera/issues/25) and [#40](https://github.com/Moayed8728/Platera/issues/40). [Full list](COMMITS-AND-PULL-REQUESTS.md#phase-5).

## 11. Team contributions

| Person | Work | Commits |
|---|---|---|
| Omar Elnamla | Protocol, data checks, both final tests | 15 |
| Moayed Mohamed | Component studies, ablation, consolidated report | 7 |
| Omar Qaid | Customer journeys, search comparison, error-code fix, report corrections | 6 |
| Garrah Thabit | Merchant test data and contests | 3 |

## 12. Testing and acceptance evidence

- Both final tests ran once ([summary](../evaluation/phase5/final-results.json)).
- A second script checked all 512 and 780 study rows.
- Tests at closure: 318 Python and 162 script tests passed. Merchant's full Java run passed 344.
- One review on GitHub, on PR [#123](https://github.com/Moayed8728/Platera/pull/123), after the merge.

**Contradiction in the records.** GitHub closed [#42](https://github.com/Moayed8728/Platera/issues/42) on 27 December, but the [closure record](../handovers/PHASE5-CLOSURE.md) says Phase 5 is blocked until people supply the records below.

## 13. Outstanding limitations at the end of the phase

- **The matching test departed from its protocol.** It ran before the label statements were confirmed. Elnamla reports a spoken exception from Moayed; no written one was found.
- **Missing personal statements:** Garrah (sheet A), Qaid (sheet B) and Moayed (the 40 settled labels) ([list](../evaluation/phase5/MISSING-CONFIRMATIONS.md)).
- **The name test was not fully blind.** Older test labels were public in Git, and the models' developer settled the disputed ones.
- The 38 meal judgments and any human rating of ranking or explanations do not exist.
- The journeys use one main recipe and invented data. They are not a user study.
- Android was not run again.
