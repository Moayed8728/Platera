# Phase 3 marketplace experience handover

## Scope and contracts

The previous customer landing page showed a text banner and a short store list. Discover now shows an original food campaign, category browsing, catalogue-wide store search, price caps, availability-aware results, ordering by expiry, price or Ringgit savings, and image-led store cards. Meals opens the prepared-food catalogue. The cart badge, pickup, order history and Profile use the existing shopping and account flows. The shared theme, sign-in header, Android launch screen and launcher icon carry the PLATERA identity. Merchant and admin dashboards share the same metric card. The merchant product form can browse and select canonical ingredients. The administration filters wrap when space is limited.

- Omar Qaid reviews the storefront, discovery, shopping and navigation changes under `mobile/lib/features/marketplace` and shared components under `mobile/lib/core`.
- Garrah Thabit reviews the selector, merchant ownership and availability projection under `mobile/lib/features/merchant`, `backend/src/main/java/com/platera/merchant` and `scripts/marketplace-demo.sql`.
- Omar Elnamla reviews authentication, server authorization, administrative presentation and demo account isolation, including `SecurityConfiguration.java` and `mobile/lib/features/administration`.
- Moayed reviews shared contracts and coordinates the independent review and final Pixel 7 visual acceptance. The Java/OpenAPI changes add public `GET /api/v1/listings`, extend `GET /api/v1/stores` with optional search and category filters, and add merchant-only `GET /api/v1/merchant/ingredients`. Existing cart and transaction contracts are reused. There are no migrations or dependency additions.

## Development catalogue

| Verified measure | Demo count |
| --- | ---: |
| Independent merchant accounts / approved / stores | 40 / 40 / 40 |
| Distinct products / listings initially active | 280 / 560 |
| Merchant categories / pickup slots seeded | 8 / 360 |
| Persisted per-product image references | 0 |
| Distinct existing canonical ingredient IDs linked | 3 |

The merchant distribution is 8 supermarkets, 6 produce sellers, 5 bakeries, 5 restaurants, 4 butchers, 3 seafood sellers, 5 convenience stores and 4 cafés. Names and accounts are fictional. Each merchant signed in and accessed its own unique store with seven products. Database foreign keys enforced relationships, and the seed query reported catalogue cardinalities. The live acceptance run checked account-to-store ownership. An additional PostgreSQL query counted 280 distinct product labels, 560 listings with valid discount and inventory values, 560 owner-consistent listings, and 360 future pickup slots. Re-running the seed returned the same counts, preserving existing quantities. The opt-in script requires the Compose backend to report the exact `dev` profile. The seed uses stable demonstration IDs and does not run during migrations or normal startup.

The hero and eight category illustrations were created with ImageGen for PLATERA, cropped and exported as bundled WebP assets under `mobile/assets/marketplace`. They illustrate categories and carry no claim to represent the exact item or merchant. The Android sprout and plate vector mark was made for PLATERA. No external shop photographs or proprietary brand assets were imported. AI assistance was used for implementation, image generation and verification.

## Reproduce

From the repository root, with the development environment configured as in the README:

```powershell
docker compose up --build -d
./scripts/Seed-MarketplaceDemo.ps1
./scripts/Seed-MarketplaceDemo.ps1
uv run --project ai-service --locked python scripts/smoke_stack.py
uv run --project ai-service --locked pytest -q ai-service/tests scripts/tests
Set-Location backend
./mvnw.cmd -B -ntp verify
Set-Location ../mobile
flutter analyze --no-pub
flutter test --no-pub
flutter run -d emulator-5554 --dart-define=PLATERA_API_BASE_URL=http://10.0.2.2:8080
```

On the development stack, use `customer@example.invalid`, `showcase-01@example.invalid` through `showcase-40@example.invalid`, or `admin@example.invalid`. These fixtures use the development-only password `platera-demo-2026`. For manual checkout, choose an in-stock listing from one store, select an available pickup slot, then open the same store's merchant account to mark the order ready and collected. Use a separate order to verify cancellation restores availability. Confirm the resulting state in customer order history and the admin dashboard.

## Verification and acceptance

- Flutter analysis passed. All 106 widget tests passed, including the existing shopping, access and text-scale regressions.
- Java Maven verification reported 216 tests with no failures and seven skips. A separate run against disposable PostgreSQL 17 and FastAPI passed all seven previously skipped cases (`MerchantCatalogPostgresTest`, `KnowledgePostgresTest`, `PhaseTwoSnapshotIntegrationTest`). The final focused browse/adapter run passed 12 tests. The Docker Compose smoke passed for PostgreSQL, Flyway, Java and Python readiness. The live browse OpenAPI, identity, authorization and development CORS checks passed.
- Python regression run reported 310 passed and 8 skipped.
- A live API acceptance run against seeded PostgreSQL verified registration, all 40 merchant logins, search, persisted cart, pickup checkout, replay, cross-owner rejection, merchant fulfillment, order state, inventory decrement, a separate cancellation with stock restoration, ingredient-picker role restrictions and administrator statistics. This complements local Java tests that skipped external integration cases.
- Android debug build installed and ran on `PLATERA_Pixel_7` (`emulator-5554`). Runtime captures of the native splash, storefront, the checkout that placed a demo order, and customer, merchant and admin surfaces are in `C:/Platera-review/marketplace-android`. The customer-facing and merchant/admin evidence was captured across local builds of this branch. Public discovery requests eight offers per page and thumbnails use bundled WebP. Ten live local requests completed in 0.37 seconds and verified search beyond page one, six matching Produce stores, available-only offers, price caps, expiry and savings ordering, stable pages, and empty results. The server filters an in-memory availability projection. Formal latency, scrolling and memory profiling remain unmeasured.

Refs #36 for marketplace presentation, #41 and #43 for integration and QA evidence, and #47 for the additive contracts. This partially covers those open issues. Closed #22, #38 and #39 are related existing design, merchant and admin work. Shared styling and the selector improve those surfaces. Full merchant/admin and secondary authentication redesign, distinct product/store photos, remaining Android visual acceptance scenarios, independent review and final required CI are outstanding. The project lead owns PR and issue decisions.
