# CORE-005 implementation handoff and PR text

**PR title:** Finalize CORE-005 checkout, account and migration contracts

**PR description:** Accept the shared checkout and Administration contracts so Marketplace,
Merchant and Administration can implement their providers against one interface. Reserve V7 and
conditional V8, define the checkout intent and replay responses, and document the shared transaction,
ownership and lifecycle rules. Check in the accepted camera and versioned recommendation wire contracts and prototype retention policy for later activation.
Preserve existing deployed browse and account payloads. Refs #47,
#34, #35, #39, #40 and #41.

Source `docs/core-CORE-005-adm-coordination`, base `main`. Merge/CI acceptance is owned by the
human lead. [Compare the branches](https://github.com/Moayed8728/Platera/compare/main...docs/core-CORE-005-adm-coordination?expand=1).

## Acceptance recorded from the project lead

On 25 December 2026, Moayed Mohamed confirmed that Omar Qaid, Garrah Thabit and Omar Elnamla
reviewed and approved all applicable decisions D01–D23 in the [decision revision `481b45a`](https://github.com/Moayed8728/Platera/blob/481b45a/docs/handovers/PHASE3-CORE005-DECISIONS.md)
and the Administration/commerce packet at `0c036ed`. Qaid accepted Marketplace/client and
transaction semantics. Garrah accepted catalog, inventory and the six CNN mappings. Elnamla
accepted Administration, security/privacy and the CNN split proposal at [review revision `481b45a`](https://github.com/Moayed8728/Platera/blob/481b45a/docs/handovers/PHASE3-CNN-LOCAL-REVIEW.md).
This is Moayed's reported owner acceptance, with no separately recorded PR reviews claimed.
It does not certify completion of human annotations. The published decisions govern all accepted
scope, including later-phase policies. Phase 4 implementation is outside this delivery.

## Implementation starts here

| Owner | Contract/source | Resume and implement | Remaining dependency |
|---|---|---|---|
| Omar Qaid | [Business OpenAPI](../contracts/business-draft.openapi.yaml), [commerce contract](../contracts/COMMERCE.md), existing `CartDraft`, `BasketReceiver` and `ReservationOperations` | #34 and #41: persistent cart revisions, intent creation, checkout transaction, order/history and replay. Use the Merchant port in tests now. | Allocate the cart/order schema once the FK/receipt migration packet is ready. Live checkout waits for Garrah's persisted port. |
| Garrah Thabit | [Commerce contract](../contracts/COMMERCE.md), `MerchantCatalog` and `ReservationOperations` | #35 and #38: server-derived product owner, owned catalog edits, persisted stock and pickup reserve/release/collect, fulfillment. Build against the accepted lock/lifecycle contract now. | Later commerce allocation after SQL ordering and shared FK design. #41 proves atomicity jointly with Qaid. |
| Omar Elnamla | [Business OpenAPI](../contracts/business-draft.openapi.yaml), [ledger](../DATABASE.md), `AdminUserController`, `AuthController` and the token converter | #39 follow-up: V7 account audit/session revocation, then V8 nullable `displayName` and profile PATCH. Existing account reads and dashboard reconciliation remain available. | V7 is effective when the ledger merges. V8 field agreement is recorded and V8 follows V7. An independent human reviews migration and security implementation. |

## Review checklist

- Verify V7/V8 are the only allocated versions in this delivery and existing V1–V6 are immutable.
- Verify recorded owner acceptance and published OpenAPI for profile, status, checkout intent and checkout replay.
- Verify stable actor/resource lock order, durable consumed-intent uniqueness, role ownership and failure rollback in the contract. Provider race/security checks belong to #34/#35/#39/#41 after implementation.
- Require an independent human review and green Backend, Cognitive and OpenAPI, Mobile and Compose integration on the synchronized head. The lead opens/accepts the PR.

Local verification on main baseline `fa458de`: `python -m pytest -q` from `ai-service`
with the locked runtime environment passed **106 tests**, including existing OpenAPI/basket
and new checkout/profile/status validation cases. `git diff --check` passed. Isolated Compose build,
Java/Python readiness, PostgreSQL migrations/seed, Python outage/recovery and live browse/OpenAPI,
identity, authorization and CORS checks passed. New write endpoints are contract-only, so real
PostgreSQL mutation scenarios and the four final-head PR jobs remain separate acceptance steps.

#47 stays open. Coordination decisions and immediate Phase 3 implementation interfaces are
accepted. Camera and versioned recommendation schemas are checked in. Later-phase plan/feedback wire schemas, remaining persistence
fixtures, deployed provider-consumer checks and independent final-head CI are still outstanding.
No SQL or production endpoint is activated by this PR. Revert the contract changes before provider
activation if needed, or coordinate a compatible rollout after activation.
