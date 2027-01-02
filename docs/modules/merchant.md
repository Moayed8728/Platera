# Merchant and inventory

## Current implementation readiness — 25 December 2026

The accepted CORE-005 commerce packet supersedes the earlier unapproved proposal for its covered decisions: see `docs/contracts/COMMERCE.md` and `docs/handovers/CORE-005-COORDINATION-PR.md`. V9 and V11 are allocated to Garrah. V9 adds nullable product ownership without claiming existing shared products. V11 depends on Qaid's V10 order schema, currently on the Marketplace branch rather than merged main. The product-owner foreign key alone does not enforce merchant role/approval or authorize edits; future owned services must derive and validate ownership server-side.

Branch `feature/merchant-MER-002-owned-listings` adds the contracted owned writes `createListing`, `updateListing` and `createPickupSlot` in `merchant/operations/`, with ownership, in-transaction approval checks, price/expiry/stock rules and commerce-order row locks. Stacked branch `feature/merchant-MER-002-owned-catalog` adds owned store/product CRUD, owner listing/pickup reads, pickup edits and a live store summary ([owned catalog handover](../handovers/MER-002-OWNED-CATALOG.md)). `feature/merchant-MER-002-reservations` (stacked on Qaid's V10) adds V11 receipts, the production `ReservationOperations` provider, merchant fulfillment, statistics and stock history ([reservations handover](../handovers/MER-002-RESERVATIONS.md)). See [owned writes handover](../handovers/MER-002-OWNED-WRITES.md).

GitHub #35 and #38 are closed, but the source still lacks Merchant CRUD controllers/services, persisted reservation operations and operational screens. Treat closure as tracker state, not proof of full acceptance. The lead must reconcile remaining work with the actual implementation. See [V9 delivery and remaining work](../handovers/MER-002-V9.md). Older sections below retain the previous incremental handoff context; #47 remains open for uncovered work, not a blanket block on the accepted commerce packet.

Garrah Thabit is the active, full Merchant owner from 20 December 2026. Moayed coordinates shared architecture and integration without taking over Merchant implementation. [MER-001](https://github.com/Moayed8728/Platera/issues/3) is the merged read foundation; next delivery is [MER-002](https://github.com/Moayed8728/Platera/issues/35).

`MerchantCatalog` provides Java read projections for stores, products, listings, stock and pickup slots. Marketplace and Cognitive can consume this one authoritative projection after review. A listing is eligible when store, product and listing are active, the owner has role MERCHANT, the expiry is strictly after the caller's `Instant` and on-hand packages exceed reservations. Missing inventory and expired offers are explicit. Payment amounts are `BigDecimal`; discount amount is original minus discounted price. Units are G, ML and EACH with positive quantities and whole EACH packages. Normalize kilograms and liters into grams and milliliters before writing. Cross-family conversions need a supported ingredient-specific rule. An expiry date alone provides no evidence of food safety.

V2 adds optional store description/pickup instructions, product description/category and activation plus pickup windows. Existing products and stores remain active. The repeatable synthetic fixture adds an alternate store, weight/volume/count products, unavailable and limited stock and fixed pickup windows. The read service returns future pickup windows and their remaining capacity. The consumer excludes full windows for booking.

`ReservationOperations` is the candidate checkout port for Omar Qaid's review. Marketplace owns the order, idempotency key and Java transaction. Merchant will lock stock and pickup consistently, reject invalid ownership, expired or insufficient stock and changed prices, and apply reservation, release or collection at most once per order. Cancel releases both stock and pickup capacity. Collection consumes reserved physical stock. V2 and MER-001 provide read models only. The write implementation, repeat-request behavior and concurrency verification belong to MER-002/INT-001. Approval and store authorization depend on ADM-001.

Flutter has a typed catalog model for the draft payload. The shared role router supplies the merchant navigation entry point. Connect the model to shared Dio after the catalog REST and authenticated merchant rules are reviewed. Seed-backed tests use the fixed clock 2027-01-10.

Phase 2 recovery adds `integration/MerchantMarketplaceAdapter`, owned by Moayed with Marketplace/Administration review. It maps existing Merchant projections into read-only Marketplace pages, preserving ACTIVE/APPROVED owner and VISIBLE moderation checks for list and detail. Pickup reads enforce active/approved ownership; the adapter excludes full windows. Marketplace `PickupHandoff` creates the existing candidate Reservation request but never invokes reserve/release/collect. See [the exact recovery contracts](../PHASE_2_RECOVERY.md). No inventory writer or migration is added.

## V3 delivery boundary

Garrah next implements owned store/product/listing edits, package/discount/expiry validation, pickup capacity and reservation/release/collection behind the existing port. Marketplace owns the enclosing order transaction. Supply misleading-name metadata and price/stock/expiry-change scenarios to Cognitive evaluation. Use shared UI components; router/theme changes go through Qaid and migrations through Moayed. No independent order persistence.

## Phase 3 independent domain work — MER-002

`merchant/domain/InventoryBalance` implements immutable whole-package reserve, release, collection and absolute physical recount calculations. It preserves `0 <= reserved <= onHand`; recounts cannot displace reservations. `merchant/domain/PickupCapacity` implements one-place booking/cancellation and capacity changes that preserve bookings. Boundary checks reject overdraw, overbooking, nonpositive mutation counts and integer overflow cases before producing a new value.

These values have no Spring bean, endpoint, persistence or order identity. They do not provide authorization, concurrency control or idempotency. Future writers must read locked authoritative rows and persist stock, pickup, reservation receipts and Marketplace orders in the same Java transaction. Cancellation releases one pickup place; collection's pickup accounting awaits the reviewed lifecycle decision. Domain tests alone do not verify simultaneous purchasing.

Phase 2 is accepted, but live writers still require the affected CORE-005 #47 packet, Qaid's transaction approval and Moayed's migration allocation. UI-002 #22 has now merged through PR #58 and closed; MER-003 #38 live operational screens still need the relevant Merchant contracts/providers and are outside this assigned increment. See [the partial MER-002 handover](../handovers/MER-002-DOMAIN.md) for audit, checks, remaining criteria and local setup.

## Store, product and listing validation increment

`StoreDetails` validates required name/city and optional description/pickup instructions using existing V1/V2 character limits. `ProductDetails` validates name, optional description/category and exact positive numeric(12,3) package quantities, reusing MerchantCatalog.Unit (G/ML/EACH) and enforcing whole EACH quantities. `CatalogConstraints` shares text/decimal checks: outer ASCII-space trimming, Unicode character counts, nonblank/NUL-safe text and exact numeric bounds without silent rounding. Optional absent text remains null; supplied blank text is rejected.

`ListingTerms` validates exact positive numeric(12,2) MYR prices and a discounted price strictly below original. Discount amount and percentage are derived; percentage uses DECIMAL128 for repeating fractions, without changing the monetary values. Its requireUnexpiredAt method enforces expiry strictly after the supplied Instant. It reads no system clock and does not replace MerchantCatalog's full approval/moderation/activation/stock eligibility. Representing historical terms does not authorize offering them for sale.

The current product schema has no verified dietary/allergen evidence, so ProductDetails explicitly reports UNKNOWN for both. Names, descriptions and categories never become safety evidence. These are isolated values, not entities, API DTOs, Spring beans or persistence; InventoryBalance, PickupCapacity and their 14 original tests remain unchanged.

The [contract proposal](../handovers/MER-002-CONTRACT-PROPOSAL.md) is **PROPOSAL, NOT APPROVED**. It covers owned catalog/inventory/pickup operations, conceptual receipts, replay/rollback and a candidate cross-module lock hierarchy, with numbered decisions for Moayed, Qaid and Elnamla. In particular, the shared product table has no merchant ownership field; one referencing listing cannot authorize a shared product edit. No shared contract, SQL allocation, endpoint, writer or Flutter screen is added. Garrah's scoped implementation and documentation were prepared with Codex assistance and require human review/assessed disclosure. #35 remains partially addressed.

## Phase 4 integration acceptance

Merchant operations from PR #106 and live Cognitive integration from PR #110 are merged. The [Merchant acceptance handover](../handovers/PHASE4-MERCHANT-ACCEPTANCE.md) records the automated order and catalog evidence, the outstanding joint #41 witness, and the decisions needed for authoritative allergen declarations and reviewed storage evidence.

**Label dates (Phase 4 closure).** `PUT` and `DELETE /api/v1/merchant/stores/{storeId}/listings/{listingId}/storage-evidence` record or withdraw how long the packages keep, as the store read it on the label. The merchant must confirm the check. The date is never taken from `expiresAt`. Adding packages or changing `expiresAt` withdraws it. Meal plans buy only listings with a date after the last meal.

## Phase 5 evaluation

The [Merchant evaluation handover](../handovers/PHASE5-MERCHANT-EVALUATION.md) documents versioned synthetic catalog snapshots, independent basket expectations, and PostgreSQL commerce measurements. Use the disposable evaluation environment and the fixed fixture clock for comparisons.

## Phase 7 release evidence

The [Merchant delivery packet](../phase7/merchant/README.md) records the final scoped audit, API and transaction architecture, demonstration runbook with screenshots, and assessed contribution evidence.
