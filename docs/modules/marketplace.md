# Customer marketplace and ordering

Omar Qaid owns customer discovery, product details, cart, checkout, pickup and customer order history. Start with [MKT-001](../tasks/README.md#marketplace). Use Merchant's read-only catalog projection and transactional inventory service. Checkout and cancellation require authorization, idempotency, price revalidation and one-store consistency. Recommendation-to-cart uses the same cart rules.

## Phase 2 browse foundation

MKT-001 includes browsing and the cart/order models and pickup/basket receiving foundations required by issue #5. [Phase 2 recovery](../PHASE_2_RECOVERY.md) defines the project-lead scope decision, exact contracts and acceptance evidence. Marketplace does not persist or mutate catalog, price or stock data.

The production Merchant adapter supplies CatalogReadPort and PickupReadPort, and the controller is registered normally. The four public GET resources are store pages, store listing pages, listing detail and pickup pages. Non-eligible resources are concealed with standard problems. Writes remain denied. Flutter customer navigation is registered in the session-aware router; store/listing pages, search, exact-price filtering, deterministic sorting, details and logout use the shared architecture. Live Java is the default; explicit debug-only `PLATERA_MARKETPLACE_FIXTURES=true` selects synthetic previews.

`CartDraft`, `Order`, `BasketReceiver` and `PickupHandoff` establish immutable one-store package/price models, lifecycle rules and validated read-only handoffs. The shared basket candidate fixture aligns with Cognitive recommendation fields. Persisted carts, transactional checkout, order history and reservation writers remain MKT-002/MER-002/INT-001. Recovery PR #17 is merged; it added no public basket/order/write endpoint or migration. Future contract/security/router changes still require affected-owner review.

## MKT-003 screen pass

The `feature/marketplace-MKT-003` task branch applies the shared store, offer, image-placeholder, price and search/filter components to customer store discovery, store listings and listing details. The existing browse paths, server filtering/paging, price strings, sign-out behavior and failure/retry states remain in place. Layouts switch between a compact offer list and a two/three-column offer grid. Browser evidence uses the explicitly synthetic Marketplace fixture; no food image assets or Barakah screen fidelity are claimed. Cart, pickup selection, checkout, order history and cancellation now use MKT-002's Java operations through the shared customer navigation; see the [handover](../handovers/MKT-003.md).

## MKT-004 customer cognitive screens

The Meals tab is the assistant. Its screens live in `mobile/lib/features/cognitive/` and call Java through `CognitiveRepository`, using the live pantry, meal plan, feedback, preference and recipe APIs since 27 December 2026. `MarketplaceCheckoutService.confirmQuote` replaces the cart with a quoted basket after rechecking the revision, products, unit prices, stock and pickup under the cart lock. For a preview without the pending Java providers, use a debug build with `PLATERA_COGNITIVE_FIXTURES=true`. Status and open contract points are in the [handover](../handovers/MKT-004-CUSTOMER-COGNITIVE.md).

## Phase 6 refinement

Start-up errors, home loading, tablet layouts, package sizes and assistant wording were refined without changing Java or the contracts. See the [handover](../handovers/MKT-PHASE6-REFINEMENT.md) and [Android builds](../ANDROID_RELEASE.md).

## Phase 7 delivery

The final [audit, subsystem description, demo and report material](../phase7/customer/README.md) are kept together. The audit fixed a repaired meal plan that could not reach the cart.

## V3 delivery boundary

V3 customer cognitive UI belongs to Omar Qaid, including the existing `features/cognitive/` files: meal request, camera permission/capture, ingredient confirmation, pantry, single/multi-day results, evidence, substitution, repair, what-if, basket and consent/reset/feedback. Moayed owns inference and Java cognitive APIs. Reuse the [shared design/navigation specification](../UI_UX_DESIGN_SYSTEM.md) and reviewed fixtures; do not duplicate backend reasoning. Qaid coordinates shared Flutter infrastructure and assigned search benchmarking; no stock writer.
