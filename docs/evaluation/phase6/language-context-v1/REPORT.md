# Phase 6 language and contextual refinement

28 December 2026. Moayed Mohamed, assisted by Codex. Refs #43. New deterministic
candidate **`en-ms-grammar-v3-dev1`**; no neural training or activation. It is separate
from the already frozen ANN/DNN, E5, vision and original NLP candidate sources.

## Actual development measurements

The [saved metrics](metrics.json) use the same public 48 patterns, seed 6, two
variants per pattern (94 unique requests). The old receipt is reused and hashed;
the frozen study is not rerun. Patterns were inspected during development, so
these are **development results, not independent accuracy or human acceptance**.
The patterns/Malay declarations remain AI-assisted and await native-speaker review.

| Measure | Existing saved receipt | New grammar |
|---|---:|---:|
| Entire request correct | 38/94 (40.43%) | **92/94 (97.87%)** |
| Stated fields correct | 225/257 (87.55%) | **257/257 (100%)** |
| Extra fields invented by the pattern check | 22 | **0** |
| Unsafe readings counted by the pattern check | 0/94 | **0/94** |

Whole requests by language: English 60/62, Malay 20/20, mixed 12/12. These are small,
templated samples; do not claim real-world multilingual generalization. The two
remaining whole-request disagreements are `not vegan`: the fixture expects fully
understood empty diet requirements, while the grammar retains a negated-diet
observation and asks for clarification. No evaluation threshold was weakened to
hide that conservative decision.

Measured parsing latency on these development requests: median **0.634 ms**,
95th percentile **1.179 ms**, maximum **20.601 ms**, including cold rule compilation.
This is not concurrent load testing or end-to-end request latency.

## Engineering changes

- `app/understanding_v3.py` reuses the preserved original extractor with a separate
  closed EN/MS normalization layer and original-character span mapping.
  Budget statements no longer imply pantry ownership; explicit no-allergy text
  does not negate the next ingredient clause. Postfix/list allergies, Malay family
  allergy statements, negation and common budget/serving forms are handled.
- Within **one supplied text**, one explicit `actually`/`sorry`/`sebenarnya`/
  `maksud saya` scalar correction may supersede that scalar. Superseded evidence is
  retained. Unmarked conflicting values and ambiguous correction chains ask back.
  Safety restrictions are never silently cleared. No past request is remembered.
- Extra controls caught false-positive allergy interpretation for `no broccoli
  allergy`, ambiguity around `not broccoli`, and list-postfix scope. The versioned
  parser now records unresolved negative statements instead of inventing positive
  allergies or tastes. These controls are synthetic regression cases, not human
  judgments or protected examples.
- Java `RecommendationIntentV2` independently derives budget, servings, time,
  required/excluded IDs and soft-preference IDs from its own authoritative snapshot.
  Python cannot invent a preference in a valid response. Java still refuses
  unverified allergy/diet requests, unknown ingredient groups, raw pantry claims,
  and unsupported text before admitting a purchase draft.
- The existing LangGraph recommendation workflow uses the versioned parser.
  Response `ruleVersion` identifies this change. Public JSON schemas remain the
  same; the shared contract description and internal Java validation are updated.

## Personalization and integration

Soft preferences in a request now influence that response's existing fuzzy ranking.
They are **not feedback, learning consent or persisted memory**. Consented saved
ingredient feedback continues through the existing Java-isolated preference state
and bounded policy. Explanations name the actual signal source and deterministic
fit, including neutral defaults. No satisfaction probability or new learned-model
performance is claimed. Learning math, retention, withdrawal/reset and idempotency
are unchanged; hard feasibility constraints still run before ranking.

No research-approved customer feedback dataset was supplied or inspected for this
task. We did not query personal records, fabricate users' behavior, label purchases
as satisfaction, export feedback or train a new recommender. A learned ranker or
cross-ingredient propagation needs suitable consented data, a reviewed purpose/
retention contract and independent validation. Functional tests use explicitly
synthetic controls and cannot establish customer-learning effectiveness.

The [new live evidence](live-integration.json) records **9/9** controls on an isolated
Java/PostgreSQL/FastAPI stack: soft preference, complex Malay, budget and servings
corrections, conflicts, allergy ambiguity, pantry confirmation, multi-day workflow
routing and unchanged learning state. No cart/order mutation or human-witness claim.
The existing PostgreSQL integration suite covers persisted feedback, owner isolation,
consent withdrawal/reset, pantry and saved-plan workflows; a new live-service test
adds a mixed complex request and checks that no feedback event is created.

## Memory, boundaries and remaining requirements

Broader conversational memory is **not implemented**. Existing ADR 0005 does not
approve it. [ADR 0006](../../../decisions/0006-conversational-context-proposal.md),
the [concrete contract review packet](../../../contracts/COGNITIVE_CONTEXT_PROPOSAL.md)
and synthetic expected scenarios are ready for Qaid/Elnamla review. They propose
separate consent, typed facts, explicit context identity/revision, bounded retention,
confirmation and authoritative revalidation. No table, migration, route or client
cache was introduced under assumed approval.

Frozen source hashes are regression-checked against `candidate-submission-v1.json`.
The [preservation receipt](freeze-preservation.json) also verifies all 69 files in
the original frozen handoff bundle without loading any model. The
[input manifest](inputs-manifest.json) records the exact public pattern/generator/
scorer hashes, and [new candidate descriptor](candidate.json) identifies only this
separate development grammar.
Old neural artifacts and protected evaluation inputs/receipts remain untouched.
The new parser is a separately versioned development candidate; Elnamla must
declare/approve it separately before adding it to any independent study. The old
prediction adapter continues to call the preserved old parser.

Remaining limits: arbitrary conversation/pronouns are unsupported, several language
forms deliberately clarify, the Java purchase grammar is narrower than offline
extraction, dietary parsing does not certify safety, and quantities still require
authenticated pantry confirmation. All neural models stay disabled pending fresh
independent acceptance and applicable academic permission. Issue #43 remains partial.
