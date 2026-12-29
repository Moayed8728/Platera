# Cognitive conversational memory implementation handover

Refs #43. Codex assisted implementation, synthetic tests and documentation.
Main baseline is `5d135e4`, including Qaid's PR #146 (`703c0e5`). The project lead
confirms architectural approval by all three owners in this assignment. Elnamla's
decision text comes from `cca2790`; its pending signature table is preserved and
the lead's confirmation is attributed in ADR 0006. No signature was generated.

## Ready work

- V16 is reserved in the ledger at `4c5e3db`, PR #147. Elnamla authors
  `V16__administration_conversation_memory.sql` after reservation merge.
- `ConversationController` implements setting, create/list/read/delete, turns and
  confirmation operations against the public `ConversationStorage` interface.
  Customer identity is derived from the authenticated principal. No request has
  an owner field. Bodies use the existing strict bounded JSON reader. Read/list
  responses are not cached. Delete and switch-off bypass the recommendation limiter.
- `ConversationPolicyClient` sends only the message, typed facts and authoritative
  ingredient vocabulary to the private Python proposal operation. No identity or
  conversation ID is sent. Private replies use the existing bounded strict reader.
- `app/conversation.py` uses the existing separately frozen V5 parser without
  changing its source. Scoped follow-up prefixes permit budget corrections in
  English/Malay. Typed proposals retain unaffected budgets, servings, preferences,
  exclusions, diet and allergy codes. Exact fixed-code allergy clauses are parsed
  independently of purchasable ingredient names. Unknown foods/medical statements
  require clarification. Conflicting allergy statements change no confirmed facts.
- Proposed restrictions remain open until confirmed in Java. Additions accumulate
  hard restrictions. Explicit `no allergies` produces a safety-relaxing proposal,
  leaving the existing facts intact. Java storage independently derives safety
  changes and requires the separate confirmation, ignoring Python's safety flag.
- Recommendation version 3 resolves the explicitly selected conversation/revision
  before existing Java admission and recommendation validation. It uses fresh
  vocabulary and authoritative marketplace facts, existing pantry validation,
  personalization consent generation and quote issuance. Storage is checked again
  after processing and before quoting. Declared allergies/diets, multi-day requests
  and unsupported fields require the existing planner/clarification flow.
  Required, excluded or preferred IDs are never silently dropped from a search.
- Contextual changes are before/after proposals. Qaid's existing planner transfer
  requires explicit confirmation of allergies/diets and warns about unsupported
  fields before using existing planning/repair/what-if operations. This branch does
  not add an alternative planning API or change saved plans/orders automatically.

## Administration integration contract

`ConversationStorage` is the implementable Java port, with public typed records
and public rejection reasons. Elnamla supplies a Spring bean implementing it.
`WorkflowProblems` maps its errors without leaking context facts.

- `setting/choose` enforce independent opt-in and expected switch version.
  Withdrawal deletes all contexts/proposals transactionally.
- `replayCreate/create` enforce replay identity, consent generation, revision zero,
  no inheritance, at most three active contexts and no automatic eviction.
  A content-blind create replay returns the original conversation, per Elnamla's
  privacy decision. No text hash is persisted. The same key in another operation
  conflicts. This qualifies the customer's earlier same-body replay description.
- `beginTurn` atomically gates searches **before** Python, so failed/undelivered
  messages cannot leave the old state searchable. It must serialize competing
  turns through a revision or operation token and keep the gate through failure.
  The returned revision/generation must identify the precise pending operation.
  Python is called after the transaction/locks have ended.
- `saveProposal` rechecks owner, expiry, consent and the pending operation identity,
  persists only typed data, replaces the earlier proposal and independently
  computes changes and safety relaxation. It must not allow an older response to
  clear a newer message's gate. Clarification keeps the relevant open kinds.
- `confirm` enforces expected revision, proposal ownership/expiry and one-time
  replay. `dropOpenRestriction` requires explicit safety confirmation and drops
  only unanswered questions, retaining all confirmed allergy/diet/exclusion facts.
- `loadForSearch/checkBeforeAnswer` enforce consent, revision and expiry and reject
  any open restriction. Missing, expired or foreign contexts all return 404.
- `read/list/delete` enforce owner scope and expiry, with no lifetime extension on
  reads. Expiry is min(last permitted use + 30 minutes, created + two hours).
  Cleanup, disabled-account checks, retention and race tests remain Elnamla's work.

The controller/search beans require
`platera.cognitive.conversation-memory-enabled=true`. The default is off. There is
no fallback store. With no storage bean the enabled API fails with 503. Existing
security configuration still denies the new public routes until Elnamla's reviewed
customer routing/CORS changes land. Feature activation requires integrated tests
and review. No live cross-request persistence is claimed by these test doubles.

## Planner correction and measured evidence

The accepted schedule comparison already reports 302/302 feasible cases, zero
violations. That receipt is reused. A second issue affected infeasibility reporting:
the primary affordable search could exhaust every schedule, proving no affordable
plan exists, while the later unbounded-price diagnostic consumed its remaining
budget. Previously the diagnostic failure replaced the primary proof with
`INCOMPLETE`. The new code preserves `INFEASIBLE` only when the primary search was
complete and no safety uncertainty remained, returning `MINIMUM_UNPROVEN` without
an exact minimum. A capped primary search still returns `INCOMPLETE/SEARCH_LIMIT`.

`scripts/phase6_budget_proofs.py` compares main's planner with the correction on
18 newly generated low-budget kitchens of 3/5/8 recipes, against exhaustive cost
enumeration. Baseline proves 3/18 infeasible and leaves 15 incomplete; current
proves 18/18 infeasible. All outcomes agree with the reference and no basket is
returned. The [receipt](../evaluation/phase6/parser-safety-v2/budget-proof-results.json)
contains per-case timings and exact reference minimums. These are disclosed
synthetic development results. Model training and protected studies were not run.

## Verification and remaining work

Local focused checks passed 39 Python context/planning tests and 47 Java
controller/admission tests. A full Python run passed 428 tests before two further
regressions were added. Final Foundation results belong to the synchronized PR
head. OpenAPI includes the new private operation and generated typed schemas.

Moayed reviews Elnamla's implementation independently. Elnamla reviews the
Cognitive controller and security boundaries. Qaid reviews customer compatibility.
Actual expiry, concurrent creates/confirms/deletes, withdrawal races and cross-user
PostgreSQL evidence require Elnamla's storage implementation. Keep the feature off
unless those gates pass before the proposed 10 January release cutoff.
