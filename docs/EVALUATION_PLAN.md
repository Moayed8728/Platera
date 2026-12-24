# Cognitive evaluation

The course brief requires a baseline or target, annotated test data, results, failure analysis and evidence. The proposed team thresholds are 85% request-field extraction accuracy, 85% ingredient matching accuracy, 100% basket validity on 30 scripted scenarios and 80% recommendation suitability. The located proposal instead lists minimums of 80% extraction on 40 labelled prompts, 80% correct ingredient-to-product matches and full budget/stock compliance for accepted carts. It specifies comparison against basic keyword recipe search. Treat those as proposal targets, and report the original foundation numbers as stretch goals if retained. No model or cognitive business results have been measured. [Proposal alignment](references/PROPOSAL_ALIGNMENT.md)

Use [synthetic benchmark v0.1](evaluation/scenarios.json) with original fixture data and no personal information. The first 30 cases cross budget, servings and available/out-of-stock conditions. Explicit edge cases include misspelling, missing stock, expiry, contradictory diet preferences, package quantities, substitutions and service outage. One small recipe and repeated prompts support a reproducible smoke benchmark. Before assessed evaluation, add diverse independent recipes, synonyms, cuisines, dietary cases, language varieties and stores, and freeze a held-out set before tuning.

## Procedure

1. Freeze the dataset, clock, expected facts, code commit and run environment. Have two teammates independently review hard constraints and suitability labels and resolve disagreements. Retain rights and provenance for any added data. Use permitted synthetic data and record inclusion or exclusion rules.
2. Run a basic keyword recipe search as the proposal baseline. If useful, add exact-name matching with straightforward package rounding as an intermediate comparison. Compare methods on the same cases. Record predictions per case using the [example shape](evaluation/prediction-format.json) and do the same for a service-outage run through Java. The example is an input format illustration.
3. Run `py -3.12 scripts/score_evaluation.py docs/evaluation/scenarios.json <predictions.json>` from the root. Capture hardware, latency, commit, dataset version, confusion cases and follow-up changes in [results template](evaluation/RESULTS_TEMPLATE.md).
4. Separately audit that biological dietary/allergy compatibility evidence is documented before declaring a fit, that users can reject substitutions, and that unknowns are explained. Compare performance over input varieties and dietary requirements and publish the denominators. Check retention, access, compute dependency and handling of source rights.

| Metric | Definition |
|---|---|
| Extraction | Exact normalised predicted values divided by annotated fields. Missing values count as errors. |
| Matching | Correct canonical match divided by annotated mentions. Inspect false matches separately. |
| Basket validity | On the 30 scored basket cases, the expected outcome and exact package and price facts must agree. Valid empty results are required for infeasible cases. For the expanded benchmark, independently validate inventory, expiry, quantity, units, budget and permitted substitutions and allow equivalent feasible alternatives. |
| Suitability | Top recommendation in the acceptable recipe set, or correct empty outcome where none are suitable. |
| Substitution | Review recommended substitutions against curated ground truth and evidence. Report supported substitutions divided by emitted substitutions, with missed substitutions separately. |
| Explanation | Human score for specific evidence, accurate numerical totals, compatible substitutions and clear uncertainty. |
| Reliability and speed | Count invalid input, service failure, stock and expiry failures; report p50/p95 latency on one documented machine. |

Treat allergy constraints as hard and disclose uncertainty if the metadata is incomplete. Make no food-safety or medical assurances based on package names or fuzzy matching. Limit logs to redacted cases or IDs and restore the service after dependency tests.


## V3 training and experimental protocol

Moayed owns methods, training and integrated evaluation; Elnamla independently labels/finalizes test data and runs baseline/CNN support experiments; Qaid runs assigned search benchmarks; Garrah supplies authoritative catalog metadata and mutation scenarios. No measured V3 result exists. The current small scenario fixture is a smoke/development benchmark, not sufficient scientific evidence for the added requirements.

Freeze independent train/validation/test manifests **before tuning**. Matching splits must group canonical products/ingredients and near-duplicate names to prevent identity leakage; document any unavoidable overlap. Include positive, ordinary negative and misleading-name hard negative pairs. Images split by original capture/source/session before augmentation; never put augmented variants across splits. Reserve unknown/out-of-scope images separately. Adaptation uses separate user/task simulation seeds and held-out episodes; distinguish actual consented feedback from simulation. Keep evaluation labels hidden from training/tuning, with independent reviewers resolving disagreements.

For each dataset record original/licensed source, licence/permission, collection/generation method, synthetic assumptions, class/label counts, exclusion rules, split hashes, annotator agreement and known biases. No private household photos, student personal details or scraped unlicensed image sets in Git. Record whether files are external artifacts and how to reconstruct them without paid services. The current draft manifest is [ingredient matching v0.2](evaluation/matching/v0.2/DATASHEET.md) (v0.1 kept for history), built and audited by `scripts/evaluation_data.py` (EVAL-002); it is pending independent annotation and protocol review. Conventional matching baselines measured on it are in [results](evaluation/matching/v0.2/results/RESULTS.md); proposed shared formats are in [data contracts](evaluation/DATA_CONTRACTS.md) and safety scenarios in [responsible AI](evaluation/RESPONSIBLE_AI.md).

Training artifacts include dataset/split/feature versions, seed(s), environment/lockfile, hardware, architecture, optimizer, learning rate/batch/epochs, class balance, preprocessing, stopping/threshold rule, checkpoint checksum and inference replay command. Train-only fitting/augmentation; use validation for tuning/thresholds and evaluate the frozen test once per declared experimental protocol. Save actual train/validation losses; never draw plausible curves in place of measurements. Report variability across feasible repeated seeds and limitations of small samples.

| Experiment | Controlled comparison | Metrics / correctness oracle |
|---|---|---|
| Ingredient matching | Keyword, exact/alias, RapidFuzz, logistic regression, shallow ANN, deep ReLU MLP with sigmoid/BCE/backprop | Accuracy, precision/recall/F1, class counts/confusion matrix, misleading-name false positives, loss and p50/p95 inference latency |
| Camera | Majority/simple feature or linear classifier versus custom CNN on same fixed image splits | Macro-F1, per-class recall/confusion, train/validation loss, unknown rejection/false acceptance, calibration and latency |
| Search | Exhaustive small oracle, greedy, justified A*/branch-and-bound under identical constraints/hardware | Feasibility, exact budget/stock/pantry compliance, runtime, explored states, pruning and gap to oracle; report timeouts and optimality assumptions |
| Ranking | Weighted-score baseline versus frozen fuzzy memberships/rules | Blinded preference/suitability rubric, coverage/convenience and hard-constraint compliance; sensitivity to membership breakpoints |
| Symbolic ablation | Same neural candidates with/without rule validation (offline only; unsafe arm never served) | Invalid/allergy-unknown/unsupported substitution rate, feasible recall, explanation evidence accuracy |
| Multi-day | Independent daily recommendations versus joint two/three-day planning | Combined cost, stock/pantry conservation, package/ingredient reuse and leftover quantity; waste proxy, not measured real food waste |
| Adaptation | Static scoring versus consent-aware incremental/bandit method on paired episodes | Preference satisfaction, regret only against a defined oracle/reward, cold start, reset and user isolation; label simulated rewards |
| Repair | Original plan under controlled price/stock/expiry/requirements mutations | Recovery success per feasible case, changed entries/packages, time and hard compliance; oracle minimum-change comparison on small instances |
| Counterfactuals | Declared feasible/infeasible requests and bounded allowed relaxations | Revalidated feasibility, exact MYR delta, minimal-change correctness against exhaustive oracle; never relax allergies/safety |

Ablate neural matching, rules, fuzzy ranking and adaptation individually where sample size permits. Use paired cases and identical clocks/catalog snapshots. Report denominators, uncertainty, failed/incomplete runs and hardware, not only averages. Separate prototype targets from observed results and lecturer-approved targets. Existing `score_evaluation.py` supports its current scenario format only; V3 metrics need reviewed extensions/versioned predictions rather than fabricated fields or results. No experimental baseline disables production hard constraints.
