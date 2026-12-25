# MER-002 reservation writer, fulfillment and stock history (V11)

Responsible human: Garrah Thabit (GitHub `GARRAH-10`). Related: MER-002 #35, MKT-002 #34, INT-001 #41, CORE-005 #47. Claude Code assisted; Garrah reviews and discloses.

## Branch and merge order

`feature/merchant-MER-002-reservations` starts from Qaid's `origin/feature/marketplace-MKT-002` (`25ee0d8`, V10) and merges `feature/merchant-MER-002-owned-catalog`. Merge in this order: owned listings → owned catalog → MKT-002 (V10) → this branch (V11). After the earlier ones merge, this branch's own diff is only the V11 work below.

Approval: on 25 December 2026 Garrah reported that the affected owners approved proceeding with V11, the reservation provider and the dependent test updates. Owner-reported, not a GitHub review.

## Delivered

- **V11** `V11__merchant_order_reservations_and_pickup_bookings.sql` (the ledger filename): `stock_reservation` (order, listing, packages, RESERVED/RELEASED/COLLECTED), `pickup_booking` (one per order, BOOKED/RELEASED/COLLECTED), and append-only `inventory_adjustment` (INITIAL/RECOUNT stock history). Settled rows carry `settled_at`; checks tie status and settlement together. Additive; existing rows untouched.
- **`JdbcReservationOperations`**, the production `ReservationOperations`. All methods are `Propagation.MANDATORY`, so they run inside Qaid's checkout/cancel transaction with no separate commit:
  - `reserve` rechecks under lock: same store, active and approved seller, active listing and product, VISIBLE moderation, expiry after the request time, exact expected price, available stock, and a future pickup slot of the same store with a free place. Then it increments `inventory.reserved` and `pickup_slot.reserved` and writes the receipts. A repeat for the same order returns `ALREADY_APPLIED` (identical lines) or `STATE_CONFLICT`.
  - `release` (customer cancel) returns reserved packages and the pickup place. `collect` consumes the packages from on-hand and keeps the slot's cumulative booking (CORE-005). Both consult receipts, not current eligibility, so cancelling works after the listing or store became inactive. Repeats return `ALREADY_APPLIED` and change nothing; release after collect (or the reverse) is `STATE_CONFLICT`.
- **Merchant fulfillment** on the contracted routes: `listMerchantOrders`, `fulfillOrder` (PLACED → READY_FOR_PICKUP → COLLECTED; collection calls `collect` in the same transaction; a repeat of the current state returns it unchanged), `getMerchantStatistics` (orders placed and collected). Orders remain Marketplace's V10 records; no new states. Merchant cancellation is not in the contract and is not added.
- **Inventory history**: listing creation and recounts append `inventory_adjustment` rows; `listInventoryHistory` (contract addition) returns them.
- Contract: the three order routes are marked implemented, plus `listInventoryHistory` and `InventoryAdjustment(Page)`.

## Concurrency strategy

The lock order follows the accepted commerce sequence. Qaid locks the intent, customer, receipt, order and cart. The provider then locks store (`FOR SHARE`), products (`FOR SHARE`, ascending UUID), listings (`FOR SHARE`, ascending), inventory and pickup slot (`FOR NO KEY UPDATE`).

The pickup lock was originally `FOR UPDATE`, and a 10-buyer test deadlocked. Every waiting checkout had already inserted its order, whose foreign key to `pickup_slot` holds a `KEY SHARE` lock on the slot. The buyer holding the inventory lock then waited on them for `FOR UPDATE`, while they waited on it for inventory. `FOR NO KEY UPDATE` is the lock PostgreSQL itself uses for a non-key update, and it does not conflict with `KEY SHARE`, so the cycle disappears. A merchant price edit locks the listing `FOR UPDATE` and serializes with checkout's `FOR SHARE` on the same row.

## Dependent test updates (owner-reported approval)

- `administration/auth/AuthenticationIntegrationTest`: the exact migration list adds `"10", "11"`.
- `marketplace/order/MarketplaceCheckoutIntegrationTest` (Qaid): the fail-closed test assumed no reservation writer and expected 503. It now checks out against the fixture's full pickup window, expects 409 `PICKUP_UNAVAILABLE`, and asserts no order and unchanged stock. Successful checkouts are tested on their own synthetic store so shared fixture stock is never consumed.

## Checks

From `backend/`, Java 21, embedded PostgreSQL:

- `./mvnw -B -ntp -Dtest=MerchantCheckoutIntegrationTest test`: **10 run, 0 failures**. Real HTTP checkout, cancel and fulfillment. Covers reserve and release once, collect once with the slot kept, another merchant concealed, release after deactivation, recount blocked below real reservations plus history, **10 buyers for 3 packages → exactly 3 orders**, **8 buyers for a 2-place window → exactly 2, losers fully rolled back**, **5 concurrent retries with one idempotency key → one order, one hold**, price change after intent → nothing reserved, port-level replay/mismatch/insufficient-stock rollback, and refusal outside a transaction.
- The three concurrency tests passed in 3 consecutive reruns after the lock fix.
- `./mvnw -B -ntp clean verify`: **BUILD SUCCESS, 204 run, 0 failures, 7 skipped** (the same external-service skips). The first full run had one failure, `AuthenticationIntegrationTest.unlistedRoutesStayClosedForSignedInUsers`: it probed `/api/v1/orders` as an unlisted route, but MKT-002 itself opens that route to customers, so it fails on MKT-002 alone too. Main has since fixed this probe itself (ADM-003 hardening, PR #72, now probing `/api/v1/not-a-route` and other closed routes). When main was merged into this branch, main's version was kept and this branch's interim probe was dropped. Qaid's MKT-002 branch still needs the same main sync.

## Remaining

- INT-001 #41 (Qaid) still owns the full cross-module acceptance list: expired pickup, suspension cases, fault injection at other points and the browser CORS preflight for checkout.
- Retention and purge of receipts need Elnamla's decision before any cleanup job.
