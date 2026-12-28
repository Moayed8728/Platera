# Phase 6 follow-up: language, context and personalization

The later [v4 safety and planning study](../handovers/PHASE6-COGNITIVE-ACCEPTANCE.md)
traces the reviewed short-allergy and zero-exclusion defect to the parser's
default positive scope. It covers span-preserving normalization, the shared
candidate registry, the bounded budget diagnostic and the evidence carried
through Java and Flutter.

28 December 2026. Follow-up to merged PR #136 (`fa1c8fb`), based on main `7efb24d`.
Moayed Mohamed's work with disclosed Codex assistance. See the
[engineering results](../evaluation/phase6/language-context-v1/REPORT.md) and
[previous model study guide](phase-6-cognitive-engineering.md). This is development,
not independent scientific acceptance or a Phase 7 change.

## New concepts and implementation choices

**Versioning a grammar is as important as versioning weights.** Elnamla needs the
exact frozen candidate, so `understanding.py` and `request_language.py` were not
edited. `understanding_v3.py` adds the refinement separately; existing frozen model
source hashes are checked by regression. Old inference commands still select the
old parser. The new recommendation `ruleVersion` names the new implementation.

**Normalization must carry provenance.** Replacing Malay phrases or moving a
postfix allergy label changes character positions. The normalizer copies original
span mappings through every rewrite. Extracted values and superseded scalar
observations still point into the customer's actual supplied text, not an invented
English sentence. Values are parsed as bounded facts, never executable instructions.

**Correction differs from conflict.** Two unmarked budgets remain ambiguous. One
explicit correction can replace a budget/servings/time value inside that same text,
retaining the old observation as superseded. Multiple correction chains, invalid
replacement amounts and safety retractions remain unresolved. This feature has no
cross-request memory and cannot alter an already saved/confirmed cart or order.

**Negation has scope.** `no allergies, broccoli` must not turn broccoli into an
exclusion. `no broccoli allergy` must not assert a positive broccoli allergy.
`broccoli and cauliflower allergy` applies to the whole list. New regression controls
exercise those distinctions and unclear statements such as `not broccoli` or
`not vegan`, which still ask back. Allergy/diet extraction is not safety certification.

**Independent validation prevents semantic drift at the trust boundary.** Java's
`RecommendationIntentV2` parses admissible multi-clause requests independently of
Python. `RecommendationClient` requires the returned soft-preference IDs to equal
Java's set, alongside budget, servings, required/excluded items and preparation
checks. The old five-argument internal constraint constructor still defaults to
no soft preference, preserving existing callers. Public payload schemas do not change.

**A current preference is not learned behavior.** A customer can ask for broccoli
without consenting to learning. The request's soft preference affects the existing
fuzzy feature only for that response; it does not create feedback or consent. Saved
weights still require the existing authenticated, consented feedback path. Explanations
name neutral, request, saved-feedback or combined fit; a fit score is not a measured
probability of satisfaction. No neural ranking model was trained on fictitious clicks.

**Persistence needs an approved purpose.** Cross-request context could retain
sensitive allergy codes even without transcripts. ADR 0006 and the contract review
packet therefore separate memory consent, learning consent, ownership, revision,
retention, deletion and confirmation. These are proposals, not accepted policies.
No Flyway reservation, migration or hidden storage was added before their review.

## Source map and evidence

| Area | Source |
|---|---|
| Versioned EN/MS grammar and in-text corrections | `ai-service/app/understanding_v3.py` |
| Workflow and factual/personalization explanations | `ai-service/app/workflow.py`, `recommendation.py` |
| Independent Java admission | `RecommendationIntentV2.java`, `PublicRecommendations.java` |
| Checked preference and hard constraints | `RecommendationClient.java` |
| Public development benchmark / new blind-input adapter | `scripts/phase6_language_refinement.py` |
| Isolated live controls | `scripts/phase6_language_live_probe.py` |
| Memory/privacy review | ADR 0006, `COGNITIVE_CONTEXT_PROPOSAL.md`, `phase6-context-review.json` |
| New language, provenance and frozen-source regressions | `test_understanding_v3.py`, `test_phase6_language_integration.py`, Java V2/client/persistence tests |

On the inspected public development patterns: whole-request correctness **38/94 →
92/94**, stated fields **225/257 → 257/257**, extra fields **22 → 0**. These patterns
guided development and are not held-out evidence. Two negative-diet cases intentionally
still clarify. Median parser time was 0.634 ms; the live controls passed 9/9.

## Failures, limits and next review

Early refinement inspection found that the frozen extractor treated budget possession
as pantry possession, carried the `no` marker into a following food clause and
over-asserted negated/postfix allergy facts. Separate wrappers and negative controls
fixed the new candidate while preserving the frozen source. An initially missing
test helper blocked a Docker test compile; it was replaced with an authoritative
profile-ID read. Docker Desktop was stopped initially and was started for the
isolated live checks. These are development failures, not protected test results.

There is no arbitrary chat history or pronoun resolution, no new customer-feedback
training dataset and no evidence of real customer satisfaction improvement. Follow-up
requires actual Qaid/Elnamla contract/privacy decisions, native Malay review, suitable
consented feedback data if a new learning model is proposed, independent branch review
and separate acceptance of any new scientific candidate. Original ANN/DNN/E5/vision
artifacts remain frozen and all neural activation gates remain closed.
