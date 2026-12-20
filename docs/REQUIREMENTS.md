# Requirements and academic traceability

The [course brief](references/README.md) governs academic claims. [prompt.md](../prompt.md) gives the team's technical direction. A local proposal and charter were found in `ERROR-503.docx`. On 20 December 2026 Moayed confirmed lecturer approval of the Flutter/Spring Boot/V3 scope and permitted AI assistance, with no additional restrictions reported. This approval status is recorded from the responsible project lead; original correspondence is not published here. Preserve assessed AI-use disclosures and verify any later lecturer direction. See [proposal alignment](references/PROPOSAL_ALIGNMENT.md).

| ID | Confirmed course requirement | Evidence and planned tasks |
|---|---|---|
| AC-01 | Working end-to-end prototype with a usable interface and meaningful cognitive output (§4, §7 prototype 4.0) | COG-001 to COG-003, INT-001, QA-001 |
| AC-02 | At least one course cognitive topic with justified method, documented data/knowledge and provenance (§2–4, §7 design 2.5) | COG-001, COG-002, EVAL-001 |
| AC-03 | Architecture, interfaces, data flow and reproducible deployment (§4–5, §7 design 3.0 and prototype engineering 2.0) | CORE-001, ADM-001, MER-001, setup and CI |
| AC-04 | Baseline or target, explicit metrics, test data, actual results and failure analysis (§4–5, §7 evaluation 2.0) | EVAL-001, QA-001 |
| AC-05 | Safety, security, explainability, privacy, fairness, human oversight and limitations (§8, §7 design 2.0 and prototype responsible AI 2.0) | ADM-001, COG-003, INT-001, EVAL-001, QA-001 |
| AC-06 | Team charter, role and contribution evidence, accessible PDF design, tagged prototype and live demo with four speakers (§3, §5–9) | CORE-001, QA-001 and team contribution log |

**Team scope.** Flutter Android-first with iOS scaffolding, Java and Python services, simulated Johor Bahru stores, three user roles, product discovery, natural-language and reverse recipe discovery, fuzzy matching, substitutions, package and budget reasoning, explanation, cart and single-store pickup, merchant inventory and fulfillment, admin oversight and evaluation.

**Proposed enhancements.** Merchant statistics, sustainability reporting and a demo backup recording. The roadmap prioritises the cognitive and pickup workflow. Numerical evaluation targets are proposals recorded in [EVALUATION_PLAN.md](EVALUATION_PLAN.md).

**Assumptions.** MYR only, synthetic development data, deterministic baselines retained alongside planned neural methods, one storefront per basket and no live commerce dependencies. The course brief allows a mobile UI. The older proposal specifies Vue/Tailwind and Laravel; the project lead confirmed approval of Flutter/Spring Boot/V3 on 20 December. Demonstration/submission format still follows official course instructions.

**Pending.** Retain the confirmed scope/AI-use approval and required disclosures, obtain owner review of remaining draft and V3 contracts, review production provisioning and future onboarding/moderation changes beyond the merged Administration foundation, verify evaluation targets and establish deployment/release decisions.

**Excluded from initial MVP.** Live payments, delivery, real merchant onboarding, supermarket integrations, mandatory paid AI/cloud services, blockchain and Kubernetes.


## V3 team-approved requirements — 20 December 2026

**PLATERA — Adaptive Neuro-Symbolic Cognitive Intelligence for Surplus Food Rescue.** The project lead's supplied Phase 2/V3 brief is the current team direction. It strengthens the marketplace rather than replacing any existing feature. All items below are planned requirements, not claims of implementation or research novelty. Lecturer approval and permitted AI use were confirmed by the project lead on 20 December; no independent transcript of lecturer correspondence is claimed. The separately mentioned Team Development Handbook V3.0 was not supplied/found; reconcile it when available. The [architecture](ARCHITECTURE.md), [AI specification](AI_ARCHITECTURE_V3.md), [evaluation](EVALUATION_PLAN.md), [design system](UI_UX_DESIGN_SYSTEM.md) and [task index](tasks/README.md) operationalize this scope. Historical prompt.md is background where consistent with these current requirements.

| ID | Required V3 behavior | Implementation owner / customer interface |
|---|---|---|
| V3-01 | Extract budget, servings, desired meals, preferred/excluded ingredients, diet, allergies, cooking time, confirmed pantry and planning days. Distinguish hard constraints/preferences; clarify ambiguous or contradictory input. | Moayed / Qaid |
| V3-02 | Custom supervised ingredient/product matcher: labelled positives/negatives, misleading names, reproducible features, logistic regression, shallow ANN and deep MLP; retain keyword, exact/alias and RapidFuzz baselines. | Moayed; Elnamla independent labels/baseline support |
| V3-03 | Custom CNN camera: one ingredient per image, 6–10 initial classes, independent splits, augmentation, calibrated confidence/unknown handling and user confirmation. No visual safety/freshness inference. | Moayed / Qaid; Elnamla independent test support |
| V3-04 | Explicit recipe/ingredient/product/alias/category/substitution/quantity/unit/diet compatibility knowledge, traversal, inference rules and evidence. Validate neural candidates against knowledge and hard constraints. | Moayed; Garrah supplies authoritative catalog metadata |
| V3-05 | Compare exhaustive small-instance oracle, greedy and justified heuristic/constrained search (A* where suitable, branch-and-bound). Prune safely; enforce whole packages, one store, budget, stock and ingredient reuse; document optimality assumptions. | Moayed; Qaid assigned benchmarking |
| V3-06 | Fuzzy ranking over affordability, preparation time, preferences, coverage, convenience and surplus use; membership/rules, inference, aggregation and defuzzification. Weighted scores remain baseline. Hard constraints are never fuzzy. | Moayed |
| V3-07 | Repair stale plans after price/stock/expiry/requirements changes, preserve feasible original choices and explain meaningful changes. Never silently alter confirmed purchases. | Moayed / Qaid; Garrah catalog-change scenarios |
| V3-08 | Evidence-supported what-if alternatives: justified budget increase, substitutions, servings, recipes or confirmed pantry. Never relax allergies or non-negotiable constraints. | Moayed / Qaid |
| V3-09 | Initial two/three-day planner with combined budget, whole packages, stock/pantry conservation, ingredient reuse, leftovers and known expiry/storage limits. | Moayed / Qaid |
| V3-10 | Java-owned persistent user pantry: confirmed identity/quantity/unit, optional expiry, manual correction, CNN-assisted confirmation and explicit consumption confirmation. | Moayed Java cognitive boundary / Qaid UI; Elnamla privacy review |
| V3-11 | Lightweight per-user adaptation (contextual bandit or justified incremental method), accepts/rejects/corrections/preferences, cold start, consent/reset; compare static preferences. Label simulated feedback explicitly. | Moayed / Qaid; Elnamla privacy/evaluation |
| V3-12 | Proposed LangGraph workflow of perception, neural matching, retrieval, symbolic inference, search, fuzzy evaluation, validation, explanation, repair, counterfactuals and adaptation. Algorithms remain explicit implementations. | Moayed |
| V3-13 | One Barakah-inspired original Flutter design system/navigation specification before parallel screens; retain working signup/login/role routing/browse. Integrate camera, pantry, planner, explanation, substitutions, repair, what-if, basket and feedback into shopping. | Qaid shared UI/customer; Garrah Merchant; Elnamla ADM |
| V3-14 | Preserve all marketplace/auth/admin/merchant features: discounted listings, reverse recipes, substitutions, budget baskets, cart/checkout, pickup and fulfillment. Java owns commercial transactions; Flutter calls Java only; Python has no DB access. | All four within ownership boundaries |

## Syllabus traceability

| Chapter | Planned evidence | Measurable outcome |
|---|---|---|
| 1 Computer and Intelligence | Task/environment definition, keyword baseline, bounded intelligent behavior | Baseline comparison, failures and limitations |
| 2 Knowledge, Reasoning and Decision Making | Typed knowledge, explicit rules, exhaustive/greedy/A*/branch-and-bound assumptions | Rule validity, feasibility, explored states and oracle gap |
| 3 Machine Learning | Labelled pairs, features, logistic regression and adaptive learning | Independent precision/recall/F1, static/adaptive comparison |
| 4 Cognitive Computing | Perception-to-action workflow, explanations, repair and counterfactuals | Recovery/minimal-change correctness, human explanation rubric |
| 5 Artificial Neural Networks | Single hidden layer, sigmoid output, backpropagation/BCE | Reproducible weights, loss curves and held-out matching |
| 6 Deep Learning | Multilayer ReLU MLP and symbolic validation ablation | Validation/test performance and leakage controls |
| 7 Convolutional Neural Networks | Conv/pooling image classifier, preprocessing/augmentation, unknown threshold | Confusion matrix, macro-F1, rejection and latency |

These are planned demonstrations of course topics. Scope/stack/AI-use approval is confirmed by the project lead; retain disclosure and contribution evidence and record any later lecturer restrictions. Do not replace official dates or claim completed academic achievements from planning documents.
