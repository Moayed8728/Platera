# Cognitive AI and recommendation

The [Phase 6 language/context follow-up](../handovers/PHASE6-LANGUAGE-CONTEXT.md)
adds a separately versioned grammar and checked soft request preferences while
preserving frozen model/parser sources. Broader memory remains an unimplemented
contract/privacy proposal pending Qaid/Elnamla review.

Phase 6 development is documented in the [measured report](../evaluation/phase6/COGNITIVE-REPORT.md),
[engineering study guide](../development-history/phase-6-cognitive-engineering.md) and
[branch handover](../handovers/PHASE6-COGNITIVE-DEVELOPMENT.md). New pretrained candidates
are isolated from the live service; academic and fresh independent acceptance remain pending.

Moayed Mohamed owns recipe and ingredient knowledge, Java recommendation APIs and validation, Python reasoning, and AI contracts/evaluation. Omar Qaid owns the Flutter assistant and all customer cognitive screens, including existing `mobile/lib/features/cognitive/` DTOs/views; Moayed reviews semantics. [COG-004](https://github.com/Moayed8728/Platera/issues/4) establishes the Phase 2 boundary. COG-001 and COG-002 cover extraction and reasoning in Phase 3.

Java loads recipe ingredients, serving counts and preparation times from PostgreSQL. Flyway migration V3 adds canonical aliases and curated, directed substitution knowledge (distinct from the PLATERA V3 planning label). Apply it after Merchant migration V2. The one synthetic substitution has a recipe-specific condition and quantity ratio. It conveys no verified dietary or allergy compatibility. Those remain unknown unless supported by source data, and hard constraints must be checked before suggesting a substitute.

The private snapshot validation service exercises the same authenticated timeout-bound transport used for health. A successful response returns counts and a validation status. It performs schema, identifier, expiry, package and amount checks and never mutates data. Missing product ingredient mapping is explicit with a null ID. An HTTP 422 is a rejected snapshot, an unexpected receipt is an invalid response, and transport failures are unavailable. Requests and secrets are not echoed in error bodies.

The authored [snapshot fixture](../../ai-service/tests/fixtures/phase2_snapshot.json) supports integration development alongside [six annotated development requests](../../ai-service/tests/fixtures/phase2_development_cases.json), which are independent of the [held-out benchmark plan](../EVALUATION_PLAN.md). No benchmark outcomes are recorded here. The public recommendation contract remains under review. Flutter DTOs share the existing client and session boundary when the public endpoint is approved.

Phase 2 recovery establishes Marketplace's internal `BasketReceiver.Candidate(storeId, items, total)` and the matching Flutter BasketCandidate. Project only these fields from a recommendation; listing IDs and positive whole package counts are authoritative references to be checked again by Java. Java re-reads visibility/stock/expiry and current totals, rejects changed values and returns an immutable CartDraft without reservation or persistence. The [shared fixture](../contracts/fixtures/basket-candidate.json) is verified across Java, Flutter and schema tests. This supplies the receiving foundation; it does not activate recommendation generation or COG-001–003. [Recovery contracts](../PHASE_2_RECOVERY.md)

## Phase 3 request baseline — 25 December 2026

COG-001 #23 introduces the offline pure function `app.understanding.understand_request(text, ingredients)`.
It consumes the existing validated `Ingredient` knowledge and aliases; it does not load a new vocabulary,
call services, log text or persist anything. This is an internal algorithm representation, not an approved
wire DTO. Live Java/Python/Flutter consumers still require the relevant CORE-005 #47 contract packet.

The bounded English rules extract exact MYR budget, servings, meal types, preferences, exclusions,
diet requirements, ingredient allergies, preparation minutes, confirmed pantry quantities and planning
days. Observations include source character spans and HARD/SOFT labels. Budget, servings, exclusions,
allergies, diets, time, pantry facts and days are hard facts; meal types and ingredient preferences are soft.
Missing budget/servings require clarification. Other omitted fields remain unprovided; an empty allergy
list never certifies that a customer has no allergies. Pantry facts are customer statements awaiting Java
validation, not persisted lots or evidence of safe food.

`PARSED` means the supported syntax was extracted, not that a recipe is feasible or safe. Unknown words,
ambiguous aliases, incomplete quantities, conflicting scalar values and unsupported alternatives/negation
lead to explicit clarification reason codes. Contradictory observations remain in evidence and never
override one another. Diet plus ingredient preferences conservatively requires clarification because this
baseline has no authoritative diet compatibility metadata. It does not infer food safety from names.

Supported development bounds: 500 characters, positive budgets up to MYR 9,999,999,999.00 with at most
two decimal places, 1–100 servings, 1–3 planning days, integral preparation minutes up to 1440, and positive
pantry amounts up to 999,999,999 in G/ML/EACH with at most three normalized decimal places. KG/L normalize
to G/ML using exact decimals. Pantry quantities may be fractional; commerce package counts are separate.
These offline bounds require contract review before serving users. English number words zero–ten are
recognized for counts; money uses digits. Ranges, substitutions, unknown aliases, unsupported languages
and unrestricted prose deliberately need clarification. No trained model or LLM is used.

See [COG-001 handoff](../handovers/COG-001.md) for development results, limitations, reproduction and
pending independent evaluation/review. No ANN/DNN/CNN, search, fuzzy inference or Phase 4 workflow is
claimed by this implementation.

## V3 delivery boundary

The [current standalone delivery](../handovers/PHASE3-COGNITIVE-STANDALONE.md) supersedes
the initial parser's implementation limits above: ANN/DNN preliminary models, CNN pipeline,
symbolic knowledge/rules, constrained basket search, Mamdani ranking and bounded grammar
refinements are implemented on scoped review branches. Synthetic snapshots establish component
compatibility; they do not establish live Java/Flutter recommendation integration. The CNN has
only synthetic pipeline evidence pending real-image dataset/class approval. Final held-out and
independent human acceptance remain pending; Phase 4 has not started.

Standalone Phase 3 increments after COG-001 are documented in [COG-005](../handovers/COG-005.md)
(actual preliminary ANN/DNN training with loadable CPU exports) and
[COG-007](../handovers/COG-007.md) (knowledge traversal, reverse discovery, quantity and symbolic
constraint/substitution rules). These are independently reviewable branch deliveries; live APIs and
authoritative supplemental safety metadata remain gated. Neither neural scores nor missing metadata
can authorize dietary/allergen compatibility. No Phase 4 workflow is activated.

V3-01–12 are planned in [AI architecture](../AI_ARCHITECTURE_V3.md). Moayed implements the Python engine and Java cognitive boundary, including proposed Java-owned pantry/plans/history/feedback. No Flutter route/theme fork or direct Python database access. Phase 3 begins with dataset/feature baselines, neural training, rules/search/fuzzy components; later integration follows the roadmap.

## Phase 4 provider development

The [Phase 4 contract baseline](../contracts/PHASE4.md) records the approved interfaces and activation dependencies. Private recommendations compose deterministic text extraction, canonical knowledge, constrained package search and Mamdani ranking. Java can assemble a snapshot with current pickup eligibility and independently verify exact purchase-only candidates against trusted constraints. The [Phase 4 handover](../handovers/PHASE4-COGNITIVE-INTEGRATION.md) covers multi-day planning, repair, counterfactuals, the adaptive policy and the withheld camera gate.

The [public provider handover](../handovers/COG-003-PUBLIC.md) covers the authenticated purchase-only recommendation and disabled camera operations. The recommendation entry point begins with a bounded one-meal budget and servings grammar and revalidates the resulting quote against current Java catalog data.
