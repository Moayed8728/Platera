# Proposed Phase 6 improvement backlog

28 December 2026. Owner coordination: Moayed. Parent QA-001 #43; source EVAL-001
#42. **Planning only: no Phase 6 implementation, tuning or experiment is started.**
Phase 5 methodology/declaration/review requirements remain in
[closure](../../handovers/PHASE5-CLOSURE.md); this backlog does not waive them.

| Priority | Finding and next bounded task | Owner / reviewer | Acceptance evidence when authorized |
|---|---|---|---|
| P0 | Retain ANN/DNN/CNN disabled and verify deterministic recommendation/manual-camera fallbacks on Android; do not ship failed candidates | Moayed; Qaid screens, Elnamla gate/security review | No neural artifact loaded by live routes; failed gates cannot be bypassed; manual confirmation works |
| P0 | Obtain authoritative allergen/diet/date/storage metadata from permitted sources; UNKNOWN must continue to refuse incompatible or unverified requests | Garrah producer; Moayed consumer, Elnamla safety review | Explicit supported facts and provenance; absence never becomes allergen-free; mixed known/unknown rejection fixtures |
| P1 | Broaden Java public request admission to match already supported ingredient/exclusion/diet/time/day constraints and retain clarification for unsupported language | Moayed; Qaid customer integration | Paired Java/Python cases for the exact supported grammar, malformed input and hard constraints; no fabricated general-language claim |
| P1 | Restrict an alternative requested for day 2 to the approved day scope | Moayed; Qaid UI acceptance | Other days remain unchanged unless the user explicitly approves a broader change; fresh snapshots and plan version checks |
| P1 | Distinguish price, stock and expiry repair causes; explain minimum-change versus cheapest-plan objectives | Moayed; Garrah mutations, Qaid display | Correct cause codes for isolated changes; before/after totals, confirmation and conservation preserved |
| P1 | Final functional/security/performance/usability acceptance, including Android manual-camera/denial/offline states and cross-user isolation | Each module owner; independent teammate | QA-001 #43 evidence, actual device/emulator records, all Foundation jobs and real human usability acceptance |
| P2 | Resolve data representativeness: more independently sourced recipes, realistic language, local names and aliases; document source rights and blinded custody | Elnamla custodian; Garrah/Qaid independent contributors, Moayed method owner | A prospectively accepted new protocol, grouped splits and independent declarations; do not relabel/reuse the consumed test as a new blind set |
| P2 | Investigate future ANN/DNN and CNN improvements only if separately authorized after Phase 5 disposition | Moayed; Elnamla independent evaluation | New development data and genuinely fresh protected test data, frozen thresholds, one-time approved scoring and independent acceptance before activation |
| P2 | Compare licensed pretrained vision backbones/transfer learning with the frozen custom-CNN baseline, including unknown rejection and coverage | Moayed; Elnamla data/custody review, Qaid eventual client integration | Prospective protocol; train-only fitting/augmentation, validation-only calibration, source/session grouping and new independent unknown/known tests. Record pretrained source/licence/checksum and compute/latency; no assumption that pretraining solves OOD behavior |
| P2 | Compare frozen semantic text embeddings plus lexical retrieval and validated reranking against exact/alias/RapidFuzz/logistic/custom-network baselines | Moayed; Elnamla independent data/review | Licensed local encoder candidates documented before selection; larger realistic candidate pools and local-language/alias hard negatives; all neural/embedding proposals still pass authoritative mapping, diet/allergy, quantity and budget validation |
| P2 | Strengthen datasets and independent evaluation governance before any future model claims | Elnamla custodian; Qaid/Garrah independent contributors, Moayed method owner | More recipes/stores/realistic requests, documented rights and capture sessions, disjoint source/identity groups, genuine personal declarations, a separate adjudicator where required, frozen baselines and fresh one-time protected evaluation. Current consumed names/photos remain unusable as a fresh blind acceptance set |
| P2 | Evaluate more realistic consented adaptation and diverse ranking workloads if retained in approved scope | Moayed; Elnamla privacy/methodology, Qaid customer review | Distinguish simulation from real satisfaction; preserve consent/reset/isolation; no hard-constraint relaxation |

Evidence sources: [scientific report](REPORT.md),
[independent evaluation](../../handovers/PHASE5-INDEPENDENT-EVALUATION.md),
[customer journeys](../customer-journeys/REPORT.md),
[Merchant results](../../handovers/PHASE5-MERCHANT-EVALUATION.md).
Search complexity is not automatically beneficial: the component fixtures tied,
while Qaid's 27 solvable shops favored exact search over greedy. No new model,
dataset or UI redesign is promised by this list. The lead creates/assigns any
future tracker items under repository delivery policy.
