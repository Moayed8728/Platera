# Conversational context contract — review packet

**Draft, not approved, not routed, no tables or migration.** See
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

Review decisions needed: separate context-consent UX, whether retaining any sensitive
codes is acceptable, idle/absolute retention limits (30 minutes/2 hours proposed),
active-context bound (3 proposed), exact explicit safety-retraction confirmation,
retry semantics and deletion races. These are **pending**, not approvals implied
by merging unrelated Phase 4/5 work. Expected scenarios in
[phase6-context-review.json](fixtures/phase6-context-review.json) are review fixtures,
not implemented tests or evidence of acceptance.
