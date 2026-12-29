# Conversational context contract — review packet

**Architecture agreed by owner report; gated implementation in progress.** See
[ADR 0006](../decisions/0006-conversational-context-proposal.md). Refs #43.
Qaid reviews the customer contract, Elnamla reviews privacy/ownership, and Moayed
coordinates the final architecture and migration reservation. AI assistance: Codex.

This is distinct from the implemented single-request grammar. The following
shapes are proposed so reviews can resolve a concrete design before implementation.

| Proposed operation | Request facts | Response facts |
|---|---|---|
| Create own context | context-consent generation, confirmed typed facts, idempotency key | ID, revision 1, expiry, typed facts and unresolved flags |
| Read own context | explicit context ID | current revision, expiry, facts; never a transcript |
| Propose revision | ID, expected revision/generation, typed field operation | immutable proposal ID/digest, before/after, changed fields, ambiguities, expiry |
| Confirm revision | context ID, proposal ID/digest, expected revision/generation, confirmation flags, idempotency key | next revision or the original result on exact replay |
| Delete own context | explicit context ID | delete context/proposals atomically; no effect on orders/plans/learning |

Owner is derived from the signed-in customer and is **never** a request field.
Roles cannot browse another user's context. Foreign identifiers return 404.
Unresolved facts must remain explicit and cannot be converted to empty restrictions.

Proposed fact types and bounds reuse current contracts: MYR decimal budget, 1–100
servings, 1–3 planning days, canonical ingredient UUID sets, fixed dietary codes,
and explicit source/verification state for hard restrictions. Pantry and saved-plan
references contain ID and expected version; amounts, expiry and Merchant metadata
must be fetched again before use. Free-form instructions or arbitrary JSON fields
are rejected. Any retained allergy code is sensitive under the proposed consent
and retention policy, even when no raw text is stored.

Example typed proposal, entirely synthetic:

```json
{
  "contextId": "76000000-0000-4000-8000-000000000001",
  "expectedRevision": 2,
  "contextConsentGeneration": 1,
  "change": {"field": "budget", "operation": "SET", "value": "30.00"}
}
```

The proposed response retains every unaffected hard restriction and identifies
only `budget` as changed. Confirmation does not authorize purchases. Another
explicit confirmation is still needed at each existing plan/cart/checkout boundary.

Proposed persistence requirements: owner-FK context table, context-consent generation,
optimistic revision, created/last-used/expiry timestamps; bounded proposal/replay
records referencing the context; transactional ownership/revision/generation checks;
expiry enforcement on reads and writes; scheduled deletion and deletion on withdrawal.
No context content enters admin audit, analytics, model caches or research exports.
No migration number is assumed. SQL waits for contract decisions and a merged
reservation in `docs/DATABASE.md`.

The lead selected normalized allergy codes, separate explicit consent, 30-minute
idle expiry, two-hour absolute expiry and at most three contexts on 29 December
2026. This decision preserves hard restrictions and independent Java safety
validation, with immediate reset/deletion and safe failure on ambiguous context.
The project lead now confirms all three owners approved the design. ADR 0006 records that attribution. Earlier review choices included
404 versus 410 for expired contexts, confirmation/replay DTOs, disablement,
backup retention, rate limits and controller/store allocation. V16 is reserved in PR #147, awaiting merge before SQL. See the revised customer contract for the decision packet. Fixtures
remain proposed outcomes, without executed memory acceptance evidence.

Current implementation is documented in [the Cognitive handover](../handovers/PHASE6-CONVERSATION-COGNITIVE.md). The approved expired-context response is 404. The runtime remains off pending Administration storage/security and independent integration review.
