# Customer audit

Run on 3 January 2027 from `main` at `174fe1d`, on throwaway Java, Python and PostgreSQL stacks with synthetic data, in Chrome at phone size (412 × 915). One scripted pass by the developer's AI assistant. **Not run on Android, and not a user study.** [Overview](README.md)

## Test results

| Check | Result |
|---|---|
| `flutter analyze` | No issues |
| `flutter test`, after all fixes | 233 passed, 1 skipped (the live test below) |
| Python service tests (`pytest`) | 530 passed |
| Live conversation, match, cart and checkout test (`conversation_live_test.dart`, before the fix) | Passed |
| `./mvnw test` | 467 run, 0 failed, 40 skipped because they need a database or the AI service |
| The 7 classes with those skipped tests, run again with both | 52 run, 0 failed, 0 skipped |
| `scripts/customer_journeys.py` | 161 of 164 as expected; see below |
| `scripts/protected_data_check.py` | Passed |

Not run: the protected model tests. No Java or Python code changed on this branch.

**Customer journeys** ([summary](../../evidence/phase7-customer-journeys-summary.json), run before the fix; they test the services, not the screens):

| Measure | Result |
|---|---|
| Correct baskets | 69 of 69 |
| Quotes moved to the cart | 57 of 57 |
| Possible checkouts completed | 53 of 53 |
| Possible journeys completed | 60 of 60 |
| Invalid requests refused as expected | 66 of 67 |
| Shared sentences answered as expected | 35 of 37 |
| Infrastructure failures | 0 |

The three mismatches are T-E01, T-E08 and P08. Moayed accepted them on [#44](https://github.com/Moayed8728/Platera/issues/44); the original expectations are kept.

## What was checked on screen

| Area | What happened | Result |
|---|---|---|
| Registration | Empty, invalid, short and mismatched entries explained; a new customer went straight to the shop | Pass |
| Sign-in | Wrong password refused without saying which part was wrong; still signed in after a browser restart; sign-out | Pass |
| Browsing | Home, 8 categories, offers, stores | Pass |
| Search and filters | "chicken", no matches, invalid price, maximum price RM 5, clear | Pass |
| Product details | Price, saving, amount, stock, date, other batches | Pass |
| Basket | Add, change amount, stock limit of 5 kept, other-store warning with "Keep my cart" and "Start new cart" | Pass |
| Checkout | Pickup time required; a price change stopped the order and had to be accepted | Pass |
| Lost reply at checkout | "We couldn't confirm your order"; checking again showed the order; the database held one order | Pass |
| Orders | Placed, ready, collected, cancelled, history. Stock fell by exactly the collected packages and nothing stayed reserved | Pass |
| Assistant | RM 13.50 match for RM 20, basket review, cart, order | Pass |
| Pantry | Empty, validation, add; an item without a date is not used for meals | Pass |
| Meal plan | Refused without label dates; RM 27.00 for two days; saved; what-if for 3 people refused with the lowest budget, RM 40.50 | Pass |
| Plan repair and quote | After a price rise, the basket review kept the old price and blocked the cart | **Failed, then fixed** |
| Conversation | Opt-in, confirm, follow-up; an unclear allergy blocked the search | Pass |
| Camera page | Explains privacy and offers manual entry. No photo was taken | Partly checked |
| Personalization | Off by default, explained | Opened only |
| Offline | Clear message, "Try again" recovered | Pass |
| AI service stopped | "The meal assistant is unavailable right now. Shopping still works." Adding to the cart worked | Pass |
| Small phone (320 × 640) and tablet (1280 × 800) | No layout errors on the screens opened | Pass |

Screens: [shopping](../../evidence/mkt-phase7-shopping.jpg), [orders](../../evidence/mkt-phase7-orders.jpg), [assistant and plans](../../evidence/mkt-phase7-assistant.jpg), [account, errors and consent](../../evidence/mkt-phase7-account-errors.jpg).

Two odd events were followed up. The layout overflow message on the first page load comes from Chrome's phone emulation: the web page has no viewport tag, so the first frame is too narrow. It does not appear in a normal window and cannot affect the Android app. A browser tab that stopped answering during long scripted sessions is still unexplained; it was only seen with the test driver.

## Fixed: a repaired plan could not reach the cart

- **Problem:** the chicken price rose to RM 9.80 and the customer accepted the repaired plan. The review still showed RM 9.00, said "Prices changed" and hid "Add basket to cart". Checking the plan again did not help.
- **Cause:** screens underneath kept the old offer in memory, and the review reused it. Java's prices were always right, so no wrong price could be charged.
- **Fix:** the app reads the products again when a plan is created, checked or changed, and when a basket review opens ([cognitive_providers.dart](../../../mobile/lib/features/cognitive/data/cognitive_providers.dart)).
- **Proof:** two new tests failed before the fix and pass after it. The same steps on the live services then put the plan in the cart at the new price.

## Open findings

None of these can cause a wrong charge or a double order.

| # | Finding | Effect | Owner | Suggested fix |
|---|---|---|---|---|
| 1 | A meal plan uses only stores with a pickup that **ends within 6 hours** (`MealPlanController.java:99`) | With the showcase pickup times (12:00, 17:00, 19:00), no store qualifies from 19:00 until 07:00. The customer reads "No store has everything a meal needs" and nothing about pickup | Moayed | Let the customer choose the first day. **The app's message now mentions the 6-hour pickup rule** and suggests trying the next day |
| 2 | With the showcase stores loaded, a RM 5 budget is answered with the code for missing information, because one unidentified product anywhere makes the whole answer "unknown" (`ai-service/app/search.py`) | **Customer side fixed after the audit, see below.** The app still can't say that the budget is the certain cause | Moayed, optional | Add a separate reason when a checked basket exists but costs too much |
| 3 | When a price changed, the cart listed the new price but kept the old total until "Update cart" was tapped | **Fixed.** The cart shows "Total after updating"; seen live: RM 27.00 became RM 28.60 | Omar Qaid | None |
| 4 | On the web, typing another address while the cart is open does not change the screen | Web only | Omar Qaid | After the release |
| 5 | At 320 wide, "Conversations" broke inside the word | **Fixed**, with a test | Omar Qaid | None |

**Finding 2, app side:** when the request was understood and searched, the app now says "No match for RM 5.00 for 2", suggests a higher budget and offers a what-if. Requests stopped by an allergy or diet keep the old message and never get that advice. Seen on the live services with the showcase stores: RM 5 gave "No match", and the what-if with RM 25 found the RM 13.50 meal ([screens](../../evidence/mkt-phase7-finish.jpg)).

The times in finding 1 come from the code and the showcase data. One case was confirmed live: the plan failed with a pickup the next day and worked after a same-day pickup was added.

## Release blockers

**Customer software:** none known after the fix above, once it is reviewed and merged.

**Still needed before the release:**

1. **Physical Android phone and tablet**, including camera permission and the reported tablet crash ([#43](https://github.com/Moayed8728/Platera/issues/43)).
2. **Signed release APK and an HTTPS server address.** See [Android builds](../../ANDROID_RELEASE.md). The APK must be rebuilt, because the app changed after the last build.
3. **Independent human review** of the Phase 7 changes.
4. **A decision from Moayed on finding 1.** The demo setup avoids it, but a real evening customer would meet it.

## Requirements

"Shown" means seen working in this audit or its tests. Model quality is not judged here.

| ID | Customer part | State |
|---|---|---|
| AC-01 | Working prototype with a usable interface | Shown in Chrome; Android device pending |
| AC-05 | Consent, explanations, limits | Shown; human review pending |
| V3-01 | Requests and clarification | Shown; 35 of 37 shared sentences. Allergies and diets for one meal are refused |
| V3-03 | Camera screen | Manual entry available; recognition is off |
| V3-07 | Repair | Shown, after the fix |
| V3-08 | What-if | People shown here; budget, pantry and swaps in [Phase 6](../../handovers/MKT-PHASE6-REFINEMENT.md) |
| V3-09 | Two or three days | Shown; finding 1 limits when it works |
| V3-10 | Pantry | Shown |
| V3-11 | Consent, feedback, reset | Tests here; live in Phase 6 |
| V3-13 | One design, all journeys connected | Shown |
| V3-14 | Shopping, cart, checkout, pickup, orders | Shown |
