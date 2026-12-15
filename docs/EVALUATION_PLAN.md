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
