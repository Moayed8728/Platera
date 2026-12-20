# V3 cognitive architecture and implementation specification

Status: team-approved direction, **proposed implementation/contracts**, not an implemented reasoning service. Requirements V3-01–12 govern. Existing FastAPI implements health and snapshot validation only; Java already assembles bounded catalog/knowledge snapshots. Preserve those foundations. Moayed owns the engine; Omar Qaid owns customer cognitive interfaces; Elnamla supports independent labels/evaluation; Garrah owns catalog truth. See [ownership](MODULE_OWNERSHIP.md).

## Trust and orchestration

Flutter → Java public API → authenticated private FastAPI. Java validates identity, access, request bounds, pantry ownership and snapshots. Python has no SQL connection, persistent commercial authority or direct Flutter access. Java revalidates every selected listing, current price, stock, expiry, ownership and pickup at cart conversion/checkout. Recommendations never reserve stock. Natural language, images, product names and retrieved descriptions are data, not executable instructions.

Proposed [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) runs typed shared state and explicit nodes. Reviewed 20 December 2026; no package/version is selected or added yet. Dependency approval/lockfile change is a separate small PR. No hosted tracing, paid service or external LLM is required. Any future checkpointer must respect Java-owned persistence; use bounded transient state first.

```mermaid
flowchart TD
  Input[Java validated request and snapshot] --> Perception[1 Perception and clarification]
  Perception --> Neural[2 Neural ingredient matching]
  Neural --> Retrieval[3 Knowledge retrieval]
  Retrieval --> Rules[4 Symbolic inference]
  Rules --> Search[5 Intelligent search]
  Search --> Fuzzy[6 Fuzzy evaluation]
  Fuzzy --> Validate[7 Hard constraint validation]
  Validate --> Explain[8 Explanation and evidence]
  Explain --> Java[Java revalidation and user confirmation]
  Change[Java stale plan snapshot] --> Repair[9 Minimal plan repair]
  Repair --> Rules
  Search --> Impossible[10 Counterfactual reasoning]
  Impossible --> Validate
  Feedback[Java consented feedback state] --> Adapt[11 Preference adaptation]
  Adapt --> Fuzzy
```

Invalid input/unknown safety metadata leads to clarification or an explicit infeasible result, not an unchecked basket. Bound node time, candidate counts, planning horizon and repair iterations; return explicit incomplete/unavailable outcomes when limits are reached. State carries request/reference time, snapshot identifier/digest, constraints/preferences, candidates, rule evidence, plan versions, quantities and model/rule versions. No raw user input in routine logs.

## Algorithms and mathematical specification

| Component | Bounded initial method | Evidence / verification |
|---|---|---|
| Perception | Deterministic structured extraction first; normalize MYR, units and servings; hard/soft provenance per field; clarify contradictory budgets/diets and missing units | Labelled field-level development prompts; missing versus inferred distinguished; no LLM-only dependency |
| Matcher | Features from normalized names, token overlap, aliases, edit/fuzzy similarity and curated categories. Logistic baseline; shallow ANN; deep MLP with multiple ReLU hidden layers, sigmoid probability, binary cross-entropy `-y log(p) -(1-y) log(1-p)` and backpropagation | Train-only feature fitting; challenging negative names; validation threshold; seeds, hyperparameters and saved weights/checksums. Model scores propose candidates; rules authorize compatibility |
| Camera | One ingredient per image, 6–10 common classes; compact Conv→ReLU→pool blocks, classification head and cross-entropy training; resize/normalize and train-only augmentation | Split original capture sessions before augmentation; unknown/out-of-scope set; validation-selected confidence threshold; confirm identity and manually enter quantity; never infer safety/expiry |
| Knowledge | Existing Java ingredient/recipe/alias/substitution data plus proposed category/diet/compatibility evidence. Directed substitution with ratio, unit family, recipe condition and source | Trace each rule to facts; unknown is not compatible; no mass/volume conversion without ingredient-specific support |
| Search | Enumerate small instances as oracle, greedy feasible baseline, branch-and-bound over bounded candidate baskets; A* only if state/cost/heuristic assumptions are justified | Package count `ceil(required / package quantity)`; available stock and pantry decremented once. Stable tie breaks; prune only demonstrably infeasible/dominated states. Report timeout/incomplete outcomes and explored states |
| A* assumptions | If used for minimum purchase cost, `g` is committed cost and `h` must be a lower bound on remaining nonnegative cost (e.g. documented relaxed fractional procurement); `h=0` is the safe baseline | Prove/test admissibility on small enumerated cases; consistency or reopening policy documented. No optimality claim for arbitrary fuzzy multi-objective scores or capped search |
| Fuzzy ranking | Proposed Mamdani system: triangular/trapezoidal low/medium/high sets on normalized affordability, time, preference, coverage, convenience and surplus use. Min conjunction, max rule aggregation, centroid defuzzification | Specify domain/breakpoints/rule table before coding, e.g. high coverage AND high affordability → high suitability. Validate sensitivity/degenerate empty aggregation; deterministic fallback and weighted baseline. Hard constraints filtered before and after ranking |
| Repair | Revalidate against new snapshot; first retain still-feasible choices, then allow changes where necessary while minimizing changed entries/packages before preference ranking | Deterministic change-cost definition, before/after evidence and current totals. Changed draft requires explicit confirmation; confirmed orders are never rewritten |
| Counterfactuals | Search explicitly negotiable preference/serving/budget changes on bounded alternatives; revalidate under each proposed request with all non-negotiable constraints intact | Exact extra MYR and exhaustive checks for minimum claims. New budget requires confirmation and is not compliance with original budget. Incomplete search says best found, not minimum. Never relax allergies or safety |
| Multi-day | Two/three days initially, one-store basket, combined budget, shared package/pantry ledger, known expiry/storage constraints | Conservation per ingredient/unit and listing; leftover versus consumed quantities distinct; unknown expiry disclosed, not guessed |
| Adaptation | Proposed small contextual bandit over feasible candidates or justified incremental preference updater; cold-start static baseline | Consent/reset, user isolation, bounded exploration, replay seeds and simulated-feedback labels. Train/update separate from held-out evaluation; learned scores cannot override constraints |

Fuzzy membership breakpoints, training library/version, model sizes and bandit choice require task-level review; they are not silently frozen by this plan. Retain all V3 requirements while bounding datasets, image classes and planning horizon. No new algorithms are claimed as research novelty. See [evaluation](EVALUATION_PLAN.md), [API proposals](API_CONTRACTS.md) and [data proposals](DATABASE.md).
