# Merchant and inventory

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

Phase 2 is accepted, but live writers still require the affected CORE-005 #47 packet, Qaid's transaction approval and Moayed's migration allocation. MER-003 #38 screen work waits for UI-002 #22 and the relevant live Merchant contracts. See [the partial MER-002 handover](../handovers/MER-002-DOMAIN.md) for audit, checks, remaining criteria and local setup.
