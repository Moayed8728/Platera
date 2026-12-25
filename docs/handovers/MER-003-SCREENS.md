# MER-003 Merchant Flutter screens

Responsible human: Garrah Thabit (GitHub `GARRAH-10`). Related: MER-003 #38, MER-002 #35. Claude Code assisted; Garrah reviews and discloses.

## Branch and merge order

`feature/merchant-MER-003-screens` builds on `feature/merchant-MER-002-reservations`. Merge order: owned listings → owned catalog → MKT-002 (V10) → reservations (V11) → this branch. After the earlier ones merge, this branch's own diff is only the Flutter work below.

Approval: on 25 December 2026 Garrah reported that the affected owners approved the Merchant route entry in the shared router (Qaid coordinates routing). Owner-reported, not a GitHub review.

## Delivered

- **`features/merchant/data/merchant_api.dart`**: typed models and a Dio client for the implemented merchant routes. Covers owned stores (list, create, update, summary, statistics), listings (list, create, update, inventory history), pickup windows (list, create, update), owned products (list, create, update), orders (list, fulfill). Problem codes map to `MerchantFailure`. The client only calls Java.
- **Shared router** (`core/routing/app_router.dart`): the merchant role home now builds `MerchantHome`. No new routes, theme or navigation changes. Pending and rejected merchants still see the existing `RoleHome` approval notice, because `MerchantHome` checks the approval before loading anything.
- **Workspace** (`presentation/`): a store selector plus five sections, with a NavigationBar on narrow screens and a NavigationRail on wide ones.
  - **Dashboard**: tiles for figures the server computes, never computed or invented on the device. They show active listings, packages in stock, reserved, available, low stock, expiring within 24 hours, orders placed and collected. A notice appears when the store is closed. Pull to refresh.
  - **Listings**: shows stock, reserved and buyable packages, plus eligibility (expired, hidden, inactive). New-listing form: product, original and sale price, expiry, stock. Edit sheet: prices, expiry, recount (never below reserved), open or close, and stock history. Only changed fields are sent.
  - **Pickup**: windows with booked and capacity counts. Create and edit, with capacity never below booked.
  - **Orders**: incoming orders with lines and pickup time. Buttons for "Mark ready" and "Confirm collected" follow Marketplace's order states. There is no merchant cancellation, because the contract has none.
  - **Products**: create and edit, with package size and unit. Identity fields lock once a product is listed (the server returns `PRODUCT_IN_USE`). Dietary and allergen information is shown as unknown, never guessed.
  - **Store options**: name, city, description, pickup instructions, open or closed.
- Every screen has loading, empty, error-with-retry, validation and success states, built from the shared `LoadingState`, `EmptyState`, `ErrorState`, `PrimaryActionButton`, `DiscountPrice` and `AppSpacing` widgets. Times are shown and entered in Asia/Kuala_Lumpur (UTC+8, no daylight saving) and sent as UTC. Money uses two decimal places in MYR.
- Existing `catalog_listing.dart` and `merchant_catalog_view.dart` are kept unchanged, and their `PackageUnit` type is reused.

## Checks

From `mobile/`, Flutter 3.47.9:

- `flutter analyze`: **No issues found**.
- `flutter test`: **85 passed, 0 failed**. These include 10 new tests in `test/features/merchant/merchant_home_test.dart`, using a fake `MerchantApi` and synthetic data:
  - A pending merchant keeps the approval notice.
  - Creating a store validates required fields, then shows server summary tiles.
  - A failed store load can be retried.
  - Listings show real counts, block a recount below reserved locally and send only changed fields.
  - Server conflicts are explained.
  - Orders move from placed to ready to collected.
  - Listed products lock their identity fields.
  - Money, Kuala Lumpur time and contract parsing are unit tested.
- The widget tests first caught two layout overflows (dashboard tiles, the unit dropdown) and a `setState` callback that returned a Future. All three are fixed.
- Not run: the app on a device or emulator against a live backend, or remote CI. No screenshots were taken.

## Remaining

- The product form can't edit the canonical ingredient ID yet, because no accepted route lists canonical ingredients. The smallest contract choice is in [MER-003-INGREDIENT-SOURCE](MER-003-INGREDIENT-SOURCE.md) for Moayed.
- Merchant cancellation, and retry keys or edit versions on merchant writes, are not in the contract.
- Statistics are limited to what the contract returns (orders placed and collected). Revenue and waste reports need a contract addition.

## Follow-up: customer journey fixes

Branch `feature/merchant-MER-003-journey-fixes`. Defects found by running the customer checkout journey against the live backend:

- Listings, pickup windows and products beyond the first 50 were never shown, so older orders lost their item names and pickup times. Every page is now read, and Orders has "Show older orders".
- Listing cards showed "RM RM 6.50" and hid the original price.
- "Confirm collected" appeared exactly where "Mark ready" had been, so a double tap completed the order. Collection now asks for confirmation, because it can't be undone.
- A failed product load was reported as "Add an active product first". The real error is now shown.
- Listing and order cards overflowed at 320 px with 2x text.
- An unknown ingredient is now stated in the product list and form.

`flutter analyze`: no issues. `flutter test`: 93 passed, 0 failed.

Live check on 25 December 2026, Docker backend built from `a24a685` (no later backend changes in Merchant or Marketplace), synthetic data on localhost: product and listing creation, price edit, stock adjustment with history, activation, pickup window, incoming order, ready, collected. Stock went 6 → 4 and pickup bookings rose by one, once, even when collection was repeated. A recount below reserved stock and collection before ready were both refused. Evidence: [listings](../evidence/mer003-live-listings.jpg), [orders](../evidence/mer003-live-orders.jpg).
