# CORE-005 coordination PR for human review

**Title:** Reserve Administration migrations and reconcile current account and dashboard contracts

**Source:** `docs/core-CORE-005-adm-coordination` → `main`. Related #47, #39, #40 and
commerce dependencies #34/#35. Moayed is the migration allocator and contract coordinator.
The PR contains the database ledger, existing Administration OpenAPI reconciliation, preliminary
dataset decision history and the contract checks. The commerce terms below are concrete proposals
for their owners' next contract PR. The ledger can be reviewed independently of that later PR.

| Priority | Who decides | Review choice and resulting work |
|---|---|---|
| 1 · D01 | Moayed allocates. Elnamla and independent schema/security reviewer accept the implementation scope. | Reserve V7 for account-status audit actions and `token_version`. The reservation takes effect when the ledger lands. Elnamla can then author the migration. |
| 2 · D04–D05 | Moayed reserves V8. Elnamla, Qaid and Garrah must agree on the field and consumer semantics. | V8 follows V7 and adds nullable `displayName` only. PATCH omission retains, null clears and blank fails. Keep email, role and account state server-controlled. |
| 3 · D18 | Garrah and Elnamla accept ownership, Qaid accepts consumption, Moayed allocates after scope review. | Use existing merchant-to-store ownership. New merchant-owned products get an explicit server-derived owner. Existing shared products remain readable, with edits restricted to authorized owners. Referencing a product through a listing confers no editing rights. |
| 4 · D19–D20 | Qaid and Garrah accept the transaction and locks. Elnamla accepts authorization and suspension behavior. Moayed coordinates the shared schema. | Marketplace owns one PostgreSQL transaction and invokes Merchant's stock/pickup port. Lock order: actor intent/order, account, store, product, listing, inventory, pickup, with stable IDs in each resource set. Recheck eligibility and price under lock. Cancel releases stock and one slot once. Collection consumes stock once and retains that window's booking. Seller suspension cannot strand a customer's cancelable reservation. |
| 5 · D21 | Qaid, Garrah, Elnamla and Moayed accept replay semantics. A different human reviews concurrency. | Bind a 24-hour intent to actor and cart version. Scope the idempotency key by actor and operation. An identical request returns the prior outcome and current order, while a changed payload gives 409. Keep success fingerprints for 30 days. Retain the unique consumed-intent link with its order so receipt expiry cannot create another order. A failed transaction leaves no committed receipt. |
| 6 · D02–D03, D06 | Elnamla reviews auth behavior, Qaid/Garrah review consumers, separate human reviews security. | Agree monotonic session revocation and atomic audited status changes. Reject self-disable and last-admin disable under serialized mutation. Reconcile currently deployed account-directory, password and dashboard schemas. |

The commerce contract should cover same-key/different-payload, same-intent/different-key,
simultaneous final stock or pickup place, fault after reservation, expiry before checkout, cancellation
after suspension, retried collection and foreign ownership. Verify rollback and races against PostgreSQL.
The approval record for these decisions is pending. V7 and conditional V8 are the only allocations
in this packet. The lead allocates later commerce versions after the owners approve the schema scope.

Suggested reviewer: an independent human for Moayed's branch, with Elnamla for Administration
contract and migration semantics, Qaid for consumer compatibility, and Garrah for the dashboard
counts. Required final-head checks: Backend, Cognitive and OpenAPI, Mobile, Compose integration.
Repository policy assigns PR creation, reviewer requests and acceptance to the human lead.

#47 remains open. Further wire schemas, the commerce persistence packet, privacy decisions and
provider-consumer evidence are still required. This is a documentation/contract change with no SQL.
