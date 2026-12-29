# ADR 0006 — Typed conversational context: proposal for review

Status: **ARCHITECTURE AGREED BY OWNER REPORT; IMPLEMENTATION IN PROGRESS, DISABLED**. 28 December 2026. Moayed Mohamed,
with Codex assistance. This is a concrete coordination proposal under #43, not a
record of Qaid/Elnamla approval. Existing ADR 0005 and the current API do not
authorize storing conversational context or using transcripts as learning data.

The new `en-ms-grammar-v3-dev1` parser resolves explicit corrections **inside one
supplied request only**. It stores no history. This proposal concerns a future
cross-request feature; none of its endpoints, tables, consent or background jobs
is created by this branch.

## Architecture and proposed contract

- Java owns context identity, authenticated customer ownership, consent, revision,
  expiry and persistence. Flutter calls Java only. Python receives a validated
  current structured snapshot and returns a proposal; it never reads PostgreSQL.
- Qaid must review customer confirmation, expiry/reset messaging and request DTOs.
  Elnamla must review separate opt-in, sensitive-data minimization, ownership,
  deletion, retention and negative security tests. Moayed coordinates the schema,
  migration reservation and independently checked correction rules.
- Proposed operations, not routes currently implemented: create/get/delete own
  context and propose/confirm a typed context revision. Context IDs are explicit;
  never choose the most recent conversation implicitly. No unbounded chat history.
- Retain only canonical structured facts: budget, servings, hard ingredient and
  dietary restrictions (including UNKNOWN/UNRESOLVED state), soft preferences,
  planning horizon and optional saved-plan/pantry **references and versions**.
  No transcript, quoted utterance, raw photo, embedding, free-text allergy notes,
  merchant fact copy, password/token or model-generated safety fact is stored.
- Allergy codes can still reveal sensitive information. Separate, revocable
  contextual-storage consent is required. Existing learning consent is not reused
  as permission to retain conversations; memory does not itself permit learning.
- Proposed lifetime: 30 minutes idle, maximum 2 hours from creation, at most 3 active
  contexts per customer. Persist expiry, enforce it on every read/write, and delete
  expired records with the existing scheduled retention infrastructure. Retention
  values are proposals requiring Elnamla's decision, not new policy already accepted.

## Correction and confirmation rules

1. Every proposal includes explicit context ID, expected revision and context
   consent generation. Derive owner from authenticated identity, never a body field.
2. Typed, explicit scalar correction may supersede only the named field. Preserve
   every unaffected allergy/exclusion/diet. Missing fields mean unchanged, not clear.
   Unknown or conflicting corrections ask back. Never use the last number by default.
3. Clearing a safety restriction requires a separate explicit customer confirmation
   of the exact field and previous value. A generated utterance or neural inference
   cannot silently relax it. Confirming language does not certify product safety.
4. Produce a before/after proposal with changed fields and remaining ambiguities.
   Confirmation uses a fresh idempotency key, expected revision and proposal digest.
   Confirmed context still cannot mutate a cart, plan or order.
5. Re-fetch authoritative Merchant, pantry, consent and saved-plan versions at use.
   Expiry, prices, stock, storage and safety facts are never trusted from old context.
   Reuse the existing quote/cart/checkout confirmation and validation boundaries.

## Proposed failure and privacy semantics

| Case | Proposed behavior |
|---|---|
| Foreign context ID | 404, no existence disclosure |
| Missing context ID for a follow-up | Clarification; no guessing another context |
| Expired context | 404, identical to missing/foreign; never resurrect it |
| Stale context/consent/pantry/plan revision | 409; reacquire and show a new proposal |
| Identical confirmation replay | Return original result without another update |
| Same replay key, different payload | 409 |
| Memory consent withdrawn or context deleted | Transactionally erase context/proposals; in-flight results fail generation check |
| Personalization withdrawn/reset | Existing ADR 0005 deletion still applies; memory and learning choices remain separate and clear in UI |
| Admin/Merchant requests customer context | Refused; no admin browsing or raw-text audit entry |
| Logs, analytics, development/evaluation exports | No raw/context facts or customer identifiers; no research reuse without separate lawful, reviewed permission |

## Approval and migration dependency

29 December final rule decision from the project lead. Unresolved safety questions
block recommendations until explicitly resolved or safely dismissed. A later
clear scalar correction cannot remove them. Dismissal requires its own confirmation
and leaves confirmed restrictions intact. This supersedes the earlier “next clear
message” wording. No additional approval of the same lead decision is requested.

29 December implementation update, recorded with Codex assistance. The project
lead explicitly reports all three owners approved the main design and authorizes
implementation. Qaid's decision and Flutter DTOs are merged in PR #146 (`703c0e5`).
Elnamla's conditions are on `feature/admin-phase6-conversation-decisions`; its
personal-signature table remains stale. This records the lead's confirmation,
without manufacturing a personal signature or treating that draft table as one.
The current accepted shapes supersede historical pending choices below:
normalized fixed allergy/diet codes, separate consent, maximum three contexts,
30-minute idle and two-hour absolute expiry, 404 for expired/missing/foreign,
revision zero at create, `items` for list, `openRestrictions` as a list of ALLERGY,
DIET and EXCLUSION, and explicit `dropOpenRestriction` with safety confirmation.
Dropping an unanswered restriction never removes a confirmed restriction.
The stale switch code is `CONVERSATION_MEMORY_VERSION_CHANGED`; a fourth create
returns `CONVERSATION_LIMIT` and requires explicit customer deletion.

V16 is reserved for Elnamla in PR #147, with SQL waiting for reservation merge.
Moayed owns the Cognitive controller, stateless Python processing and reasoning.
Elnamla owns persistence/authorization/retention/security and reviews the controller.
Moayed independently reviews his persistence/security implementation; Qaid reviews
customer compatibility. The runtime stays disabled until final integration and
security checks pass. Historical approval rows below describe the earlier proposal.

| Owner | Concrete review requested | Recorded approval |
|---|---|---|
| Qaid | Typed request/response shapes, explicit confirmation, expiry/withdrawal UX | **Pending** |
| Elnamla | Consent purpose/generation, sensitive codes, retention, ownership, deletion/races and threat tests | **Pending** |
| Moayed | Exact normalized allergy codes, separate consent, 30-minute idle / two-hour absolute expiry, maximum three contexts, preserved hard restrictions, reset/deletion and Java safety validation | **Lead decision recorded in the project conversation on 29 December 2026. Revised Qaid/Elnamla review and migration allocation remain pending.** |

V16 is reserved in PR #147. SQL waits for the reservation merge and is owned by Elnamla.
The human lead handles reviewer coordination under AGENTS.md. Review scenarios are
in `docs/contracts/fixtures/phase6-context-review.json`; they are expected outcomes
for a proposed contract, **not executed acceptance tests**. Broader memory remains
blocked on these specific reviews, rather than being implemented under an assumed
approval or hidden in a client cache.
