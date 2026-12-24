# MER-002 catalog and reservation contract proposal

**PROPOSAL, NOT APPROVED.** Prepared for [MER-002 #35](https://github.com/Moayed8728/Platera/issues/35), responsible human Garrah Thabit. This review document does not activate an endpoint, approve a wire schema, allocate a migration or implement a transaction. Moayed coordinates the affected CORE-005 [#47](https://github.com/Moayed8728/Platera/issues/47) packet. Existing browse/auth/admin/snapshot interfaces remain authoritative. Operational screens belong to MER-003 #38 and are outside this assigned increment. UI-002 #22 is now merged through PR #58 and closed; that shared-UI foundation does not approve the pending Merchant API/writer contracts.

AI assistance disclosure: Codex inspected the existing schema, projections, candidate reservation port and tests, implemented the isolated validation rules, and drafted this proposal for Garrah's review. No affected-owner approval is claimed. Record actual approval links and exact accepted revisions through the lead's workflow before implementation; permitted assistance also belongs in assessed disclosures, not Git authorship.

## Existing facts and compatibility boundaries

- Reuse `store`, `product`, `listing`, `inventory`, `pickup_slot` and canonical `ingredient` IDs. V1/V2 already define their constraints; V5/V6 add merchant approval and listing moderation. The migration ledger has no allocation after V6.
- `MerchantCatalog` owns current read eligibility: active store/product/listing, ACTIVE and APPROVED MERCHANT owner, VISIBLE moderation, expiry strictly after reference time and positive available packages. Its eligible `availablePackages` may be zero even when physical stock exists. Do not create a second catalog or modify Python's snapshot shape here.
- `product` currently has **no merchant/store owner column**, and existing listings can share a product across stores. A listing referencing a product is not permission to edit it. Product writer activation is blocked on decision M2 below.
- `ReservationOperations` remains the candidate Java-only port: `reserve(Reservation)`, `release(orderId)`, `collect(orderId)` and its existing `Result` enum. Marketplace owns order records, checkout idempotency and the enclosing transaction. This proposal adds no public reserve/release/collect API and no second order system.
- Existing business-draft paths already propose POST/PATCH merchant listings and POST pickup slots. Retain those paths. Owned GETs, store/product writes, pickup edits and inventory adjustment details below extend the **unimplemented draft**, subject to review. In particular, separating `ListingChange.onHand` into an adjustment command needs explicit compatibility approval; existing live browse payloads are unchanged.

## Common proposed API conventions

Use `/api/v1`, JSON, UUID IDs, UTC RFC 3339 timestamps and MYR. Display pickup times in `Asia/Kuala_Lumpur`; never accept an ambiguous local datetime. At the persistence boundary, agree timestamp precision and recheck expiry after conversion to PostgreSQL precision, so rounding cannot make a newly eligible deadline expire. Server time is supplied to domain validation; client timestamps are not authoritative.

Money is positive decimal text with two fractional places and maximum `9999999999.99`, using `BigDecimal`/`numeric(12,2)`. Discounted price is strictly below original price. Package quantity is positive decimal text, at most three effective fractional places and maximum `999999999.999`, using `numeric(12,3)`. Units reuse G, ML, EACH; EACH must be whole. Reject unrepresentable input instead of silently rounding. Unit-family conversions occur only through approved explicit factors; cross-family conversion needs ingredient-specific evidence.

Required text is nonblank. Store name/city limits are 120/100 characters; product name is 160; optional descriptions and pickup instructions are 500; optional category is 80. Count Unicode characters, trim outer ASCII spaces consistently with SQL `btrim`, reject NUL and whitespace-only values. Optional text accepts null for unknown/cleared, not blank text. Document this stricter whitespace validation in the reviewed wire schema.

Paged GETs return `{items, page, size, total}` with page >= 0, size 1–100 (default 20), filtered total preserved for empty/out-of-range pages and deterministic ordering: stores/products by case-insensitive name then UUID, listings by UUID, slots by startsAt then UUID. Own reads may include inactive/expired/full resources for operations; public eligibility filtering remains unchanged.

For writes, propose UUID `Idempotency-Key` on POST creation/adjustment commands and an integer `expectedVersion` on PATCH/adjustment commands. IDs, owner, approval, moderation, reserved totals, derived discounts and version are server-controlled. Version columns/receipts do not exist yet: these are schema decisions, not available behavior. Requests are closed objects: reject owner IDs, approval/moderation overrides, reserved quantities, supplied discount percentage and unknown fields.

The current development CORS policy allows Authorization/Content-Type, not Idempotency-Key. Browser activation of these proposed POSTs needs Elnamla's coordinated review of that header and any exposed Location header. This proposal does not edit security/CORS or assume that a successful native request proves browser interoperability.

PATCH is partial: at least one mutable field plus expectedVersion; omitted fields retain their values; explicit null clears only nullable text or ingredient reference. A complete merged value must pass validation. Immutable store/product associations cannot be reassigned through listing PATCH. Creation defaults active to false; enabling is a separate explicit edit after eligibility/approval checks. No hard-delete operation is proposed.

Historical reads and deactivation may retain an already expired deadline. Require a strictly future deadline for creation, an expiry change or activation/offering for sale; do not prevent turning an expired listing off merely because its unchanged expiry is past. ListingTerms deliberately validates time through the explicit requireUnexpiredAt method rather than reading a clock in its constructor. A supplied invalid new deadline is 400; loss of existing sale eligibility while a request is being processed is a 409 conflict mapped by the reviewed service contract.

## Authorization and ownership

Every owned endpoint below requires verified identity reloaded from Java: role MERCHANT, account ACTIVE, merchant approval APPROVED. Missing/invalid credentials return 401; denied role, disabled account or non-approved merchant returns 403 with a safe approved code. ADMIN does not gain a merchant capability through its role.

Resolve stores by both store ID and current merchant ID. Resolve listing/slot IDs through that owned store. Products require the separately approved product ownership mechanism. Unknown IDs, foreign IDs, wrong store/resource combinations and inaccessible product references all return the same concealed 404; do not reveal another merchant's account or stock. Requests cannot choose the actor. Recheck permissions in the authoritative transaction, not only in the JWT/router.

The internal reservation port is invoked by trusted Marketplace orchestration after customer/order ownership checks; it is not a merchant JWT endpoint. Customer cancellation must not strand stock merely because a merchant/store/product later became inactive or hidden. Release/collection consult the locked original receipt and the approved order lifecycle, not current sale eligibility. Approval restrictions on fulfillment and exceptional cancellation still need Elnamla/Qaid decisions.

## Proposed owned endpoints and payloads

The named shapes below are review notation, not implemented Java/Flutter DTOs. All endpoints share the authorization/error rules above and safe 503 dependency errors.

| Method and path | Request | Success response / additional rules |
|---|---|---|
| GET `/api/v1/merchant/stores` | page, size | 200 StorePage, owned stores only |
| POST `/api/v1/merchant/stores` | Idempotency-Key; StoreInput | 201 StoreView + Location. Java derives merchantId; only if multi-store creation is approved |
| GET `/api/v1/merchant/stores/{storeId}` | owned store UUID | 200 StoreView |
| PATCH `/api/v1/merchant/stores/{storeId}` | StorePatch + expectedVersion | 200 updated StoreView; active is merchant intent, not account approval |
| GET `/api/v1/merchant/products` | page, size | 200 ProductPage scoped through the approved product ownership model |
| POST `/api/v1/merchant/products` | Idempotency-Key; ProductInput | 201 ProductView + Location. Ownership association created atomically; cannot claim an existing shared product |
| GET `/api/v1/merchant/products/{productId}` | owned product UUID | 200 ProductView; public/shared references remain available through existing catalog reads |
| PATCH `/api/v1/merchant/products/{productId}` | ProductPatch + expectedVersion | 200 ProductView; only approved owned records; changes affecting existing offers require rules below |
| GET `/api/v1/merchant/stores/{storeId}/listings` | page, size | 200 ListingPage, including owned ineligible listings with explicit eligibility |
| POST `/api/v1/merchant/stores/{storeId}/listings` | Idempotency-Key; ListingInput | 201 ListingView + Location, initial inventory created in the same transaction |
| GET `/api/v1/merchant/stores/{storeId}/listings/{listingId}` | owned IDs | 200 ListingView |
| PATCH `/api/v1/merchant/stores/{storeId}/listings/{listingId}` | ListingPatch + expectedVersion | 200 ListingView; no direct stock/reserved mutation; moderation cannot be reset by merchant edits |
| GET `/api/v1/merchant/stores/{storeId}/listings/{listingId}/inventory` | owned IDs | 200 InventoryView |
| POST `/api/v1/merchant/stores/{storeId}/listings/{listingId}/inventory-adjustments` | Idempotency-Key; `{onHand, reason, expectedVersion}` | 201 AdjustmentReceipt + InventoryView; absolute physical count, never below reserved; no change to reservation counts |
| GET `/api/v1/merchant/stores/{storeId}/pickup-slots` | page, size | 200 PickupPage, including full/past owned windows for operations |
| POST `/api/v1/merchant/stores/{storeId}/pickup-slots` | Idempotency-Key; PickupInput | 201 PickupView + Location; retains the existing candidate path |
| GET `/api/v1/merchant/stores/{storeId}/pickup-slots/{slotId}` | owned IDs | 200 PickupView |
| PATCH `/api/v1/merchant/stores/{storeId}/pickup-slots/{slotId}` | PickupPatch + expectedVersion | 200 PickupView; capacity cannot displace existing bookings; booked times immutable pending Qaid's decision |

Proposed shapes:

| Shape | Fields and validation |
|---|---|
| StoreInput / StorePatch | name, city, nullable description, nullable pickupInstructions; PATCH also active. Location is the existing city field; coordinates, street address and operating-hours schema remain separate decisions, not invented fields |
| StoreView | id, name, city, description, pickupInstructions, active, version. Owner derived internally; no personal account data |
| ProductInput / ProductPatch | name, nullable description/category/ingredientId, packageQuantity, packageUnit; PATCH also active. Ingredient UUID must resolve to approved canonical knowledge; null is unknown, never inferred from name |
| ProductView | id, ingredientId, name, description, category, packageQuantity, packageUnit, active, version, dietaryEvidence=`UNKNOWN`, allergenEvidence=`UNKNOWN` until verified evidence/provenance contracts exist |
| ListingInput | productId, originalPrice, discountedPrice, expiresAt, onHand. Store comes from path. onHand is integer 0–2147483647; reserved starts at 0; active starts false. Product must be an allowed owned or approved read-only shared reference (M2) |
| ListingPatch | originalPrice, discountedPrice, expiresAt, active, expectedVersion. Revalidate the resulting price pair and deadline; no product/store reassignment or writable moderation, stock or derived percentage |
| ListingView | id, storeId, productId, current package/name projection, originalPrice, discountedPrice, derived discountAmount and discountPercentage, expiresAt, active, moderationStatus, eligibility, onHand, reserved, availablePackages, version. availablePackages retains MerchantCatalog's eligibility-sensitive meaning |
| InventoryView | listingId, onHand, reserved, unreservedPackages=`onHand-reserved`, purchasablePackages from catalog eligibility, eligibility, version. Physical packages and saleable packages are explicitly distinct |
| AdjustmentReceipt | id, listingId, previousOnHand, onHand, reserved, version, occurredAt, InventoryView. Reason is required nonblank text <=500; audit visibility/retention is an Elnamla/Moayed decision |
| PickupInput / PickupPatch | UTC startsAt/endsAt, integer capacity 1–2147483647; PATCH expectedVersion. startsAt > server reference time, endsAt > startsAt; store is immutable. Capacity >= reserved, no duplicate store/start/end window |
| PickupView | id, storeId, startsAt, endsAt, capacity, reserved, remaining=`capacity-reserved`, version |

Discount percentage is derived from `(originalPrice - discountedPrice) * 100 / originalPrice`; it is never independently supplied or stored as pricing authority. The isolated domain calculation uses DECIMAL128 (34 significant digits) for repeating fractions, without changing exact prices. Wire precision/presentation is decision M1; do not round a near-100% discount into a claim of free food.

For product package/unit/ingredient edits, propose rejecting changes while referenced by live reservations, and requiring controlled listing deactivation/revalidation for active listings. Orders retain immutable committed line snapshots. Shared product edits and propagation/moderation rules remain blocked on M2/E2; an owned listing is not permission to update a shared product.

## Proposed errors

Reuse `application/problem+json` with `{type, title, status, detail, code}`. Safe field errors are a schema extension only if Moayed approves; do not echo credentials, raw input or SQL. Codes below are proposals, not additions to the current shared error handler.

| HTTP | Proposed code | Meaning |
|---|---|---|
| 400 | VALIDATION_FAILED / MALFORMED_REQUEST | Reuse existing validation/unreadable-body conventions for missing/blank/oversized text, malformed UUID/time/decimal/JSON, invalid unit, fractional EACH, price/discount/expiry/quantity bounds, null nonnullable PATCH, forbidden/unknown field, paging or idempotency-header format |
| 401 | UNAUTHENTICATED | Preserve the current security entry point and WWW-Authenticate: Bearer for missing/invalid credentials |
| 403 | FORBIDDEN | Denied role/account/approval; precise safe approval-state code requires Elnamla review |
| 404 | STORE_NOT_FOUND / PRODUCT_NOT_FOUND / LISTING_NOT_FOUND / PICKUP_SLOT_NOT_FOUND | Same code/detail for missing and inaccessible IDs in each resource family |
| 409 | VERSION_CHANGED | Stale expectedVersion; fetch current state and ask the user rather than overwrite |
| 409 | IDEMPOTENCY_CONFLICT | Same scoped key with a different canonical mutation payload |
| 409 | DUPLICATE_LISTING / DUPLICATE_PICKUP_SLOT | Existing V1/V2 uniqueness rules |
| 409 | INVENTORY_BELOW_RESERVED / PICKUP_CAPACITY_BELOW_RESERVED | Requested physical count/capacity would invalidate outstanding reservations |
| 409 | PRODUCT_IN_USE / PICKUP_SLOT_IN_USE / LISTING_NOT_ELIGIBLE | A validly shaped edit conflicts with booked/active state; no silent displacement or moderation bypass |
| 503 | CATALOG_UNAVAILABLE | Reuse the catalog's safe unavailable convention for transient database/service failure; transaction rolled back |

Internal reservation failures reuse existing Result values: LISTING_UNAVAILABLE, PRICE_CHANGED, PICKUP_UNAVAILABLE, STORE_MISMATCH, STATE_CONFLICT, RESERVATION_NOT_FOUND. Marketplace owns mapping to customer-facing problems; returning one of these must not commit any earlier partial mutation.

## Proposed receipt and ownership persistence — no SQL or version allocated

Names and columns below are conceptual, subject to Moayed's allocator and Marketplace FK decisions. This document creates **no migration file and chooses no migration version**. Existing table IDs and immutable order references are preserved.

| Proposed table / change | Key, fields and constraints |
|---|---|
| merchant_reservation | order_id PK/FK to Marketplace's future authoritative order; store_id FK; pickup_slot_id FK; canonical request_fingerprint; phase RESERVED/RELEASED/COLLECTED (reservation phase, not a second order lifecycle); created_at, changed_at. One header and one pickup window per order. Immutable store/slot/fingerprint after success |
| merchant_reservation_line | (order_id, listing_id) PK/FKs; positive whole packages; committed unit_price numeric(12,2). Persist all lines atomically. Store membership verified under lock; no duplicate listing lines. Order-line prices remain Marketplace's authoritative purchase snapshot and must agree |
| merchant_reservation_command | (order_id, operation) unique for RESERVE/RELEASE/COLLECT; canonical fingerprint where needed, applied_at and immutable effect receipt. Refer to one header. Header phase gates terminal transitions; command uniqueness alone does not prevent release-after-collection |
| merchant_mutation_receipt | (merchant_id, HTTP method, canonical resource path, idempotency_key) unique; request fingerprint, successful resource/adjustment receipt reference, applied_at. Same transaction as the mutation; no raw credential/request logging. Inventory history may reference this receipt with before/after physical counts and actor |
| Product ownership mechanism (M2) | Candidate association keyed by product_id with merchant_id FK for exclusively editable merchant products; existing globally shared products remain read-only until an explicit classification/backfill policy is approved. Do not backfill ownership merely from one referencing listing. Alternatives and consumer impact must be reviewed before any product writer |
| Edit versions | Proposed monotonic versions on mutable store/product/listing/inventory/slot records; increment under lock. No columns added here. Moayed decides version scope and how existing readers remain compatible |

Prefer restrictive FKs/minimal tombstones over deleting active receipts. Do not auto-release because a receipt expires or an order's listing becomes ineligible. Receipt retention, replay window, deletion/minimization and rejection of out-of-window/recycled keys require exact approved rules (M4/E3). Without tombstones or an enforced replay cutoff, deleting successful receipts can enable double effects; do not activate a cleanup job with unspecified semantics.

## Candidate lock order and transaction boundary

This is a proposed cross-module order, not verified database behavior. All checkout/cancel/collect/adjust/edit writers must use a compatible hierarchy; Moayed/Qaid/Elnamla must check current and future implicit FK locks and Administration updates. No Python, remote calls or independent REQUIRES_NEW receipt transaction inside the commercial transaction.

1. Marketplace claims the customer-scoped checkout idempotency key and obtains/creates the authoritative order UUID. Conflicting requests resolve the same original order reference. Lock the order before applying its lifecycle transition.
2. Claim/lock the Merchant receipt header for that order. A uniqueness-backed insert-on-conflict/locked read can serialize identical concurrent attempts. Do not catch a unique violation and continue using an aborted PostgreSQL transaction. Scoped owned mutations claim their separate mutation receipt instead.
3. Lock relevant account rows in stable UUID order, then the store. For reservation eligibility reads, consider FOR SHARE so account/approval/store deactivation cannot race past the final check. Do not change identity authority or trust client owner fields.
4. Lock product rows in stable UUID order, then listing rows in stable UUID order; immutable listing associations determine the set, and membership is rechecked under locks. Use compatible read/write lock strengths for eligibility versus edits.
5. Lock inventory rows in stable listing UUID order, then the single pickup-slot row. Candidate mutation strength: FOR NO KEY UPDATE, with primary keys immutable, to avoid unnecessary conflict with FK key-share locks. Lock strengths and UUID ordering must be agreed across writers, not chosen independently per endpoint.
6. For a new reservation only, use fresh server time after locking to recheck approval, moderation, activation, product/store membership, exact current price, expiry, physical availability and future pickup capacity. One order uses one pickup place, irrespective of product package counts. Validate the entire request before applying its effects.
7. In the **same Marketplace Java transaction**, persist order/line snapshots, all stock increments to reserved, the pickup booking, receipt lines/phase and command outcome. If any validation or write fails, mark the transaction rollback-only/throw an agreed domain exception; **do not merely return an error Result after partial writes**. Commit only the complete success.

For cancel/collect, lock the same original receipt/order and immutable referenced resources in the compatible hierarchy. Use the original reserved quantities/prices, not a client's quantities or current recommendation. Release reduces reserved stock and releases one pickup booking once; collection reduces onHand and reserved once. Whether collection also frees the pickup place is **undecided (Q3)**. Do not reapply sale eligibility to an existing receipt and strand held stock when a product expires or is moderated.

Inventory recount uses existing InventoryBalance.recount on the locked authoritative row; slot resize uses PickupCapacity.resize. These pure classes alone provide no locking, authorization or replay protection. Product/store/listing edits must participate in compatible locking and preserve outstanding order snapshots and moderation decisions. Batch operations acquire sorted sets, never request-line order. Any bounded retry for a deadlock/serialization failure retries the entire transaction with the same key; retry policy is part of M3.

## Proposed replay and rollback behavior

Canonical reserve payload: original order UUID, store UUID, pickup-slot UUID and unique lines sorted by agreed UUID order, each with packages and exact two-place expected price. Equivalent decimal scales and line order produce the same fingerprint. Server retry time/requestedAt is not a changing business field in the fingerprint; untrusted caller time never sets expiry eligibility. Changed lines/store/slot/prices under the same order identity yield STATE_CONFLICT; changed scoped public mutation payload under the same Idempotency-Key yields 409 IDEMPOTENCY_CONFLICT.

| Operation | No receipt | RESERVED | RELEASED | COLLECTED |
|---|---|---|---|---|
| reserve, identical fingerprint | First validation + atomic apply | ALREADY_APPLIED | ALREADY_APPLIED, never reserve again | ALREADY_APPLIED, never reserve again |
| release, authorized lifecycle | RESERVATION_NOT_FOUND | APPLIED, release stock/place once | ALREADY_APPLIED | STATE_CONFLICT |
| collect, authorized lifecycle | RESERVATION_NOT_FOUND | APPLIED, consume stock once; pickup effect awaits Q3 | STATE_CONFLICT | ALREADY_APPLIED |

A reserve replay acknowledges its original effect; it is not a new promise of an active reservation after cancellation/collection. Marketplace must expose the authorized order's current lifecycle alongside the stable original order reference (Q1). For a matched replay, check immutable payload identity and committed command receipt before applying current stock/price/time validation: a retry after expiry must not become a second purchase or fail an already committed effect. Recheck authorization before disclosing any receipt.

Successful owned POST retries return the same created resource/adjustment reference and original mutation receipt without incrementing stock/version again. A replayed adjustment receipt is historical, not a claim about the latest inventory; current state is obtained from GET. Include expectedVersion in that command's fingerprint, but replay a matched success before treating its now-old version as stale. PATCH version conflicts never silently overwrite another actor's change.

Initial validation failure or any later write/constraint failure rolls back order, receipt/key claim, all inventory, pickup and version changes together; no partial reservation or successful receipt remains. A retry of a rolled-back attempt may validate against improved availability. A timeout after commit is handled by the stored success receipt; a timeout before commit leaves no success and can be retried. Failure caching, if desired, is a separate approved decision and cannot use a side transaction that commits a misleading success. Concurrent release/collect serialize on the receipt: exactly one terminal transition succeeds, and the competing operation conflicts. This matrix is a proposal, not a concurrency test result.

## Numbered decisions required before implementation

### Moayed — contracts, schema and migration coordination

1. **M1: wire packet.** Approve paths/shapes/errors, PATCH/null/normalization behavior, page order, server time/precision, discount-percentage precision and read compatibility. Resolve separating ListingChange.onHand from adjustments, operation bounds and whether creation of multiple stores is allowed. Move accepted details into the shared machine-readable contract through CORE-005; this document is not that approval.
2. **M2: product ownership.** Choose and approve an ownership model for new editable products and existing shared records. Review the association option, global read-only classification, ingredient metadata authority and safe backfill/consumer behavior. Current product FK usage alone cannot establish ownership.
3. **M3: transaction/schema design.** With Qaid/Elnamla approve order/receipt FK boundaries, lock hierarchy and strengths, command/result versus exception rollback contract, edit version scope and bounded retry strategy. Confirm support for product/listing edits while reservations exist. No production writer until these semantics are reviewed.
4. **M4: receipt lifetime.** With Elnamla approve exact replay duration, immutable receipt/tombstone retention, account deletion/minimization, failure caching and post-retention retry rejection. Do not use unspecified cleanup rules.
5. **M5: migration allocation.** After the accepted schema packet, scan main and pending work, reserve exact migration file/version through the ledger, and sequence schema/producers/consumers. This proposal requests no specific version and contains no SQL.

### Omar Qaid — Marketplace orders, cancellation and pickup

6. **Q1: lifecycle and replay.** Approve one authoritative order transaction, order/key ownership, receipt replay behavior and consumer mapping of candidate Result values. Retain PLACED -> READY_FOR_PICKUP -> COLLECTED and PLACED -> CANCELLED unless a separately reviewed change is made; no independent PREPARING order state. Define how retries return a stable original order ID with current state.
7. **Q2: cancellation.** Confirm which actors/states may cancel, how disabled merchants/expired listings are handled without stranding reservations, and how release failures roll back the order transition. Ready-order cancellation is not enabled by this proposal.
8. **Q3: pickup after collection.** Choose whether capacity means cumulative orders in a window (retain the booked place after collection) or simultaneous outstanding pickups (release once on collection). Review overbooking semantics, receipt accounting and resize behavior. No choice or collection capacity writer is implemented here.
9. **Q4: booked-window edits and snapshots.** Approve restrictions on changing booked start/end times and product package/ingredient metadata, notification/confirmation needs and immutable order-line price/package snapshots. Confirm single-store/one-window/one-place semantics and reservation integration tests.

### Omar Elnamla — approval, moderation and security/privacy

10. **E1: approved merchant capability.** Approve current account/approval checks for owned reads/writes, internal release versus merchant fulfillment permissions, concurrent suspension/approval behavior and safe 401/403/404 codes. Coordinate future CORS acceptance of Idempotency-Key and any response header exposure. ADMIN role alone must not become store-specific merchant authorization.
11. **E2: moderation after edits.** Decide which merchant edits trigger re-review, which stay VISIBLE and how HIDDEN listings remain hidden. Merchant active=true never overrides moderation; changes to shared product metadata must not bypass review through another listing. Coordinate account/store/product/listing locks with Moayed.
12. **E3: audit and safety evidence.** Approve audit actor/reason access and retention with M4, plus provenance and verification authority for any later dietary/allergen metadata. Until that evidence contract exists, explicit UNKNOWN is required even for persuasive names/categories/descriptions; no free-from claim is inferred.

## Acceptance evidence required later

After approval and allocated persistence: owned/foreign-ID and role/approval tests; SQL boundary/constraint tests; moderation and eligibility regressions; genuinely concurrent PostgreSQL stock/slot/duplicate-key tests; release/collect races; deliberately injected late-failure rollback; identical/different replay payloads; old/new DTO compatibility and Marketplace checkout integration. Pure domain unit tests do not establish these guarantees. Garrah implements only the approved Merchant slice; human lead owns PR/review/CI acceptance and issue closure. #35 remains partially addressed.
