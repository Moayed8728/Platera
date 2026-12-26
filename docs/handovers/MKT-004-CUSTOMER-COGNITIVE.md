# MKT-004 customer cognitive experience and basket import

Date: 27 December 2026
Owner: Omar Qaid
Implementation: `feature/marketplace-phase4-ai-integration`, commit `44a3361`, merged in PR #105 with no review recorded on it
Verification: `feature/marketplace-MKT-004-verification`, rebased on main `bdcd6e6`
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

6. Quotes can run out ([review](PHASE4-RESPONSIBLE-AI.md), problem 2). A customer holds at most 32 for up to 10 minutes. After that, a match arrives without a quote: the app still shows the basket but says it can't move it to the cart.

## Other changes to review

- New dependency `image_picker` 1.2.4 and two iOS permission texts. Moayed coordinates dependencies.
- The unrouted `recommendation_view.dart` and its test are replaced by the new screens.
- The former Meals tab content (ready meals) moved to `/customer/meals/ready`, with a shortcut on the new tab.
- Titles in the shared `EmptyState` and error widgets are now centred, because long ones wrapped to the left.

## Verification against the full brief

The first session saw a brief that ended partway through section 12. The complete brief was checked on 27 December 2026. Omar Qaid chose Google Chrome instead of the Android emulator for runtime evidence, so **section 14's Android evidence is not provided**.

The verification branch adds tests for a revoked session, for an order placed from a match, and for the suggested prompts. It also makes two small fixes: the preview data now answers the app's own suggested prompts, and the selected day in a plan no longer has a check mark over its icon.

| Section 13 item | Live Java in Chrome 159 | Automated tests |
|---|---|---|
| Assistant navigation, valid request, clarification | Yes | Yes |
| Recommendation results | Yes, without recipe names | Yes |
| What-if confirmation | Yes, for one meal | Yes |
| Basket import, existing cart kept until confirmed | Yes | Yes, Java and Flutter |
| Changed stock and price | Price through the live API | Yes, Java and Flutter |
| Checkout, order history, cancellation | Yes | Yes, Java and Flutter |
| Confirmed order unaffected by later changes | Yes, listing price changed after ordering | Yes, Java and Flutter |
| Revoked session returns to sign-in | Yes | Yes |
| Photo upload with recognition off, manual entry form | Yes, Java answered 503 | Yes |
| Camera capture, permission denied, unknown result | No | Yes, with a fake photo source |
| Pantry actions, multi-day totals, plan repair and rejection, feedback, consent, reset | Not provided by Java; the app says so | Yes, synthetic data |
| Pantry persistence after a restart or new sign-in | **Not possible yet** | **No** |

Merchant collection was also checked through the live API: a recommendation order went from placed to ready to collected, the customer saw each status, and it could no longer be cancelled.

Security: the app holds no service token or evaluation data, and Java refuses a customer ID sent with a confirmation. The camera screen says a photo is sent only on Identify and isn't kept. Elnamla still needs to confirm that wording and the consent text.

Evidence, all captured from the running app in Chrome at phone width:

- [Live request to cancelled order](../evidence/mkt004-chrome-live-order.jpg)
- [Live screens waiting for a service, and the photo fallback](../evidence/mkt004-chrome-live-unavailable.jpg)
- [Pantry, planner, repair, results and feedback with synthetic data](../evidence/mkt004-chrome-preview.jpg). The app shows its synthetic-data banner.

## Checks

On the verification branch. Java and both live API scripts were repeated after the rebase; the Chrome captures were taken just before it, and it changed nothing in `mobile` or `ai-service`.

| Command | Result |
|---|---|
| Java suite in two parallel halves, PostgreSQL 17.10 and live private FastAPI | 311 passed, 0 skipped |
| `flutter test --concurrency=3` | 142 passed |
| `flutter analyze`, `dart format --set-exit-if-changed`, `flutter pub get --enforce-lockfile` | Passed |
| Live API script, recommendation to cancelled order | 17 of 17 passed. Covers unconfirmed, priced and mixed requests, wrong role, signed out, another customer's quote, stale cart, price change after review, five parallel confirmations (one succeeded) and repeated checkout (one order) |
| Live API script, merchant collection | 9 of 9 passed |

On the merged implementation, not repeated because nothing they cover changed: `uv run --locked pytest -q` in `ai-service` (309 passed), and the isolated Compose checks `smoke_stack.py --exercise-failure`, `validate_browse_contract.py` and `test_maven_bootstrap.py` (passed).

Every new screen is also tested at 320 px with 2x text, 360 px, and 800 px with 1.3x text.

**Not checked:** an Android or iOS build or device, including the real camera and permission prompts.

**Existing issue, not changed:** in the web build, editing the address by hand after opening the cart changes the URL but not the screen. In-app navigation is unaffected.

## Coverage

- **#37 MKT-004: partial.** The assistant, results and basket flow are live. The remaining screens need the Java providers above, then a live end-to-end check.
- **#41 INT-001: partial.** Recommendation, confirmed quote, cart and order work live. Merchant collection of such an order was checked through the live API. Independent review remains.

The project lead owns the PR, reviews, merge and issue status. AI assistance was used for code, tests and documentation; Omar Qaid remains responsible for review and the assessed disclosure.
