# MKT-004 customer cognitive experience and basket import

Date: 27 December 2026
Owner: Omar Qaid
Branch: `feature/marketplace-phase4-ai-integration`, rebased on main `b7275e2`
Refs #37 (MKT-004) and #41 (INT-001). Related: #33, #29, #30, #31, #25.

## Cart confirmation contract

`PUT /api/v1/cart` now accepts the approved [quote confirmation](../contracts/CART_QUOTE_PROPOSAL.md): quote ID, expected cart revision and `confirmed: true`. `MarketplaceCheckoutService.confirmQuote` reads the owner's quote through `RecommendationQuotes.find`, then rechecks the revision, store, product, ingredient, package, unit price, stock, expiry and pickup in one transaction before replacing the cart. Any other field in a confirmation is refused. The `{items}` body behaves as before. No migration, security or Merchant change.

Moayed reported the owners' approval on 27 December 2026. Independent review still applies: Garrah for the stock and pickup checks, Elnamla for quote ownership, Moayed for the OpenAPI change.

## What works with live Java

- **Assistant (Meals tab):** text request, suggested prompts, budget, people, diet and allergy controls. Outcomes for matches, no match, clarification, changed stock and outage. Matches are hidden as soon as the request is edited, so an allergy added later never sits beside unchecked matches.
- **Results:** products, store, total, budget left, Java's own explanation and match evidence. The recipe name and ingredients appear once the recipe route is open; until then the products name the match.
- **What-if on one meal:** a new budget or number of people. Offered only when the request had nothing else in it, so allergies and diets can't be dropped.
- **Basket to cart:** current prices and stock are shown first. An existing cart is replaced only after a separate confirmation. A changed price, sold-out product or expired quote leaves the cart alone and offers a fresh match. A lost answer is settled by reading the saved cart.

## Built against the draft contracts, waiting for a Java provider

These screens are complete and tested with the synthetic double. With live Java they say the feature isn't switched on yet.

| Screen | Needs |
|---|---|
| Pantry: add, search, edit, use, remove, version conflicts | Pantry HTTP API (its storage was merged in #104), and an ingredient list customers can read (no contract exists) |
| Camera: capture, gallery, preview, confirm, manual entry | Accepted recognition gate. Java answers `RECOGNITION_UNAVAILABLE` today and the screen explains it |
| Two or three day planner, saved plan, repair comparison, plan what-if | Meal plan HTTP API, and a cart quote on saved plans. Until then a plan's basket can be reviewed but not moved to the cart |
| Feedback, consent, withdrawal, reset | Feedback and preference APIs |

Preview them with a debug build and `--dart-define=PLATERA_COGNITIVE_FIXTURES=true`. A banner marks the data as synthetic, and release builds refuse the flag.

## Contract gaps for Moayed

1. The live request grammar accepts only a budget and people. "What can I cook using rice and eggs?", "Recommend affordable meals without seafood." and "Plan meals for three days." all return `REQUEST_REQUIRES_CLARIFICATION`. The app explains this and doesn't interpret text itself.
2. `GET /recipes/{id}` is in the contract but security returns 403.
3. Recommendations carry no feedback reference (the quote's transient plan ID isn't an accepted feedback receipt), so feedback can't refer to one. Its buttons stay disabled with live Java.
4. Nothing lists a customer's saved plans. The app keeps the reference only until it closes, so a saved plan can't be reopened after a restart.
5. Plan alternatives accept a budget, people and preferences. Choosing another recipe, a substitution or pantry items has no contract, so the app doesn't offer them. The free-text preferences field is unused because of the open privacy point.

## Other changes to review

- New dependency `image_picker` 1.2.4 and two iOS permission texts. Moayed coordinates dependencies.
- The unrouted `recommendation_view.dart` and its test are replaced by the new screens.
- The former Meals tab content (ready meals) moved to `/customer/meals/ready`, with a shortcut on the new tab.
- Titles in the shared `EmptyState` and error widgets are now centred, because long ones wrapped to the left.

## Checks

| Command | Result |
|---|---|
| Java suite in two parallel halves, PostgreSQL 17.10 and live private FastAPI | 298 passed, 0 skipped |
| `flutter test --concurrency=2` | 139 passed |
| `flutter analyze`, `dart format --set-exit-if-changed`, `flutter pub get --enforce-lockfile` | Passed |
| `uv run --locked pytest -q` in `ai-service` | 309 passed |
| Isolated Compose stack: `smoke_stack.py --exercise-failure`, `validate_browse_contract.py`, `test_maven_bootstrap.py` | Passed |
| Live API script, recommendation to cancelled order | 17 of 17 passed. Covers unconfirmed, priced and mixed requests, wrong role, signed out, another customer's quote, stale cart, price change after review, five parallel confirmations (one succeeded) and repeated checkout (one order) |
| `git diff --check` | Passed |

Every new screen is also tested at 320 px with 2x text, 360 px, and 800 px with 1.3x text.

Evidence: [live request to cart](../evidence/mkt004-live-basket-journey.jpg) in Chromium at phone width, taken shortly before the switch to quote IDs, which didn't change these screens, and [synthetic screens](../evidence/mkt004-synthetic-screens.jpg) rendered by a widget test, whose black card outlines are a test renderer effect.

**Not checked:** an Android or iOS build or device, including the real camera and permission prompts. Pantry persistence after a restart or new sign-in, because no Java pantry exists. The brief supplied to this session ended partway through its security section, so anything after "private user data" was not seen.

The journey was repeated in Chromium with quote IDs and reached the cart. Some headless runs stalled because the browser stopped drawing frames, also on the sign-in page.

**Existing issue, not changed:** in the web build, editing the address by hand after opening the cart changes the URL but not the screen. In-app navigation is unaffected.

## Coverage

- **#37 MKT-004: partial.** The assistant, results and basket flow are live. The remaining screens need the Java providers above, then a live end-to-end check.
- **#41 INT-001: partial.** Recommendation, confirmed quote, cart and order work live. Merchant collection of such an order wasn't repeated here, and independent review remains.

The project lead owns the PR, reviews, merge and issue status. AI assistance was used for code, tests and documentation; Omar Qaid remains responsible for review and the assessed disclosure.
