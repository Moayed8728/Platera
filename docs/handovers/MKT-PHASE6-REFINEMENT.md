# Phase 6: customer experience refinement

Current final-round update, 29 December 2026. Moayed explicitly takes over the remaining customer integration, regression and acceptance tasks. Qaid's contributions below retain their attribution. No personal Qaid acceptance is manufactured. Historical server/contract/parser/planner blockers below are superseded by the merged V16 implementation, live Flutter repository proof, final V6 freeze and corrected budget-proof handling. See the [final engineering acceptance handover](PHASE6-FINAL-ENGINEERING-ACCEPTANCE.md) for current evidence, the five preserved expectation mismatches and pending human/device work. Current release signing inputs were unavailable; the historical release entry below does not establish a signed release of this delivery.

Owner: Omar Qaid. Issue: #43 (partial). Branch: `feature/marketplace-phase6-refinement`. Date: 28 December 2026.
AI assistance (Claude Code) was used for the code, tests, measurements and this page. Omar Qaid is responsible for reviewing it.

No Java, Python, contract, migration, dependency or model setting changed. Photo recognition stays off.

## What changed

| Area | Before | Now |
|---|---|---|
| Start-up, damaged secure storage | Endless loading screen | Opens sign-in |
| Start-up, no connection or server error | Signed-in customers were shown the sign-in form | "Can't reach PLATERA", with "Try again" and "Use another account". The sign-in is kept |
| Release built without a server address | Failed on its first request | Says that this copy can't connect |
| Release APK | No signing set up | Signed; see [Android builds](../ANDROID_RELEASE.md) |
| Home offers | Requested only after the stores had loaded | Requested together |
| Home offers, stores without a demo category | Hidden | Shown |
| Store search | One request per letter | Waits 250 ms, as home search already did |
| Paging and searching | Results disappeared while loading | Last results stay, dimmed and not tappable |
| Tablets | Banner filled the screen; bottom bar; one column of stores | Banner capped at 170; side navigation from 840 wide; two columns |
| Product cards | Empty space under the text | Height follows the text size |
| Package sizes | "325 G", often repeated after the name | "325 g", written once |
| Order times | `2026-12-28 07:10` | `Mon 28 Dec 2026, 07:10` |
| Assistant, incomplete food records | "PLATERA needs a clearer request" | Says that the food's information is incomplete and offers "Browse offers" |
| Meal what-if that changes another day | Listed without comment | Says which other days change |
| Plan repair | No note on cost | Says that it keeps most of the plan and may not be the cheapest |

## For review

- **Omar Elnamla:** `session.dart`, `app_router.dart` and `auth_flow_test.dart`. A network failure still keeps the token and 401 or 403 still deletes it. Only the screen shown in between changed, so the old test's expectation did too.
- **Moayed:** `build.gradle.kts`.

## Physical tablet

No tablet, ADB log or Android SDK was available, so **the reported crash was not reproduced and its cause is not known**. Reading the code found the start-up and signing problems above. The [likely causes](../ANDROID_RELEASE.md) are not confirmed.

Android can also close the app while the camera is open, which loses the photo. The customer can take it again. Restoring it was left out because it could appear in another person's session.

## Checks

Run on 28 December 2026 after merging `main` at `7ce126b`.

| Check | Result |
|---|---|
| `dart format`, `flutter analyze` | Clean |
| `flutter test` | 196 passed |
| New request and search tests on the old screens | Failed, as intended |
| Chrome, live backend, phone size (412 × 915) | Added to cart, chose a pickup time, ordered, saw it in Orders; reconnected after the server was blocked without signing in again |
| Chrome, live backend, tablet size (1280 × 800) | Orders, profile, pantry, camera page and planner opened; reconnected the same way |
| `scripts/customer_journeys.py` on a throwaway stack | 52 of 52 checkouts, 68 of 68 baskets, 58 of 60 possible journeys, 66 of 67 correct refusals, 2 of 37 shared sentences. The same as Phase 5, except that J22 now passes |

Java and Python tests were not rerun, because this branch does not change that code. The Phase 5 results in Git were not changed. The journeys test the services, not the app's screens. Collection, repair, what-if and feedback were tested on screen afterwards; see [below](#live-check-of-the-remaining-screens).

Screens: [phone before and after](../evidence/mkt-phase6-phone-before-after.png), [tablet before and after](../evidence/mkt-phase6-tablet-before-after.png), [ordering, assistant and offline](../evidence/mkt-phase6-screens.png). All use synthetic data in Chrome, not Android.

## Live check of the remaining screens

Run on 28 December 2026 on branch `feature/marketplace-phase6-live-screens`, from `main` at `1ac7d25` (after PR #133), in Chrome at phone size against a throwaway Java, Python and PostgreSQL stack with synthetic data. One scripted pass by the developer's AI assistant, not a user study. [Screens](../evidence/mkt-phase6-live-flows.png).

| Flow | What happened |
|---|---|
| Feedback | Off by default and refused; sent once after opting in; reset forgot it but kept the choice; turning off asked first |
| Collection | Match, basket, cart and order RM 13.50; the store marked it ready and collected on the merchant screens; the customer saw "Collected". Stock went from 6 to 5 with nothing left reserved |
| Plan | RM 24.20 for two days, the hand-worked total; its basket reached the cart after confirmation |
| Repair, price rise | RM 24.20 to 27.40 shown; keeping changed nothing; accepting saved it |
| Repair, stock cut to 1 | Replacement and new amount shown, RM 35.80 |
| Repair, all chicken sold out | "No repair works"; the plan was kept |
| What-if | People, and another meal on day 2, compared before anything was saved |

Fixed as a result, with tests (198 Flutter tests pass):

- After opting in, the match still said "Turn on personalization first".
- Changing the number of people could also bring other meals without saying so. The notice is covered by a widget test; it was not seen live after the fix.
- Sizes were still repeated for names such as "Chicken breast, 1 kg", and 1000 g is now shown as 1 kg.
- Screen readers heard "1 packages" and "1 items".

For Moayed's service, not changed here:

- With stock cut to 1, repair offered RM 35.80 although one 1 kg pack would have covered both days for RM 24.60.
- Fewer people, or another meal on one day, can replace the meals on every day.
- With all chicken sold out, the reasons also include the budget.
- There is no list of recipes, so a what-if offers only meals the customer has already seen in a match.
- The explanation "It uses 0 confirmed pantry ingredient and unit combinations" is hard for customers to understand.

Not covered: the budget, pantry and ingredient what-ifs on screen, and Android.

## After Moayed's PRs #136 to #138

29 December 2026, branch `feature/marketplace-phase6-completion`, from `main` at `a6b7689`. Same kind of throwaway stack and Chrome at phone size, synthetic data. [Screens](../evidence/mkt-phase6-plan-answers.png).

**Fixed in Moayed's service:** another meal on day 2 now leaves day 1 alone, and sold-out chicken no longer blames the budget. This replaces those two points in the list above.

**Changed in the app**

| Before | Now |
|---|---|
| "Minimum verified cost: RM24.20" and similar technical reasons | Plain sentences, such as "The lowest budget that works today is RM 24.20" |
| "Change my plan" opened an empty form | Keeps days, people, diets and allergies, and fills in the lowest budget when there is one. Nothing is sent until the customer creates the plan again |
| A search that ran out of steps was titled "More information is needed" | "The check didn't finish" |
| A repair that works could say that safety information is missing | Says that something is no longer offered or changed |
| A product that left the shop was shown as "Product 03cb7b58" | "Chicken breast (no longer offered)", and only after the server confirms it |
| Nothing said that Malay works | The header says so, and there is a Malay example |

These are the "no plan fits" texts that Moayed and Omar Elnamla asked Omar Qaid to confirm. No Java, Python or contract file changed.

**Checked on screen**

| Flow | What happened |
|---|---|
| "Makan malam untuk dua orang, bajet RM20" | One match, RM 12.10 |
| Plan with RM 5 | Refused with the lowest budget, RM 24.20; that budget then gave a plan |
| What-if: 3 people, or RM 10 | Refused with RM 26.70 and RM 24.20; the saved plan stayed |
| What-if: budget RM 34 | Accepted by the service, same basket |
| What-if: pantry broccoli | RM 24.20 to RM 19.20, saved after accepting |
| What-if: cauliflower for broccoli | Needs the condition agreed; RM 24.20 to RM 22.20, saved |
| One chicken product sold out | Replaced, RM 24.60 |
| All chicken sold out | "No repair works", without blaming the budget |

**Tests:** all 203 Flutter tests passed on the final code. All customer journeys were run again: 53 of 53 checkouts, 69 of 69 baskets, 59 of 60 possible journeys, 65 of 67 correct refusals and 2 of 37 shared sentences. W07 (other meal on day 2) now passes. P08 and X06 count as failed because they expect the old reason codes; the plans were still refused. X04 still fails: an expired product is reported with a general reason. The results recorded for Phase 5 were not changed.

**Still true:** the 37 shared sentences are not understood as written, for example "I have RM15 for chicken and broccoli for 2."

## Customer review of PR #141

29 December 2026, branch `feature/marketplace-phase6-named-foods`, from `main` at `d5a2d62`. Prepared for Omar Qaid with AI assistance; not a human approval. Throwaway stack, synthetic data.

**Confirmed:** 35 of 37 shared sentences, 53 of 53 checkouts, 69 of 69 baskets, 59 of 60 possible journeys. `RM30.0` works. T-E01 (typo) and T-E08 (a swap) still ask back.

**Fixed in the app:** a food in the sentence is a wish, not a requirement. "I have RM30 for cauliflower for 2" therefore returned a chicken and broccoli meal without a word. The match now says "Without cauliflower" and how to require it ([screen](../evidence/mkt-phase6-named-food.jpg)).

**For Moayed, not changed here:** when every meal set was tried and none fits, `plan_meals` can still answer `INCOMPLETE`, because the search for the reason ran out of steps. Customers then read "The check didn't finish" and "a plan may still exist", although none does. With RM 3 in invented kitchens this was 11 of 40 with 3 recipes and 38 of 40 with 5. With 8 recipes the main search itself did not finish. Checked again on Moayed's open branch at `18169c7`, which finishes that search: 7 of 25 with 3 recipes, 24 of 25 with 5 and 25 of 25 with 8. Suggested fix: once the main search is complete, answer `INFEASIBLE` without a lowest budget.

**Tests:** 204 Flutter tests passed. Java and Python code is unchanged, so their suites were not run again.

### Conversation memory

Moayed asked for this in Phase 6, after approval of a shared contract. This replaces the earlier suggestion here to leave it out. The [customer contract](../contracts/CONVERSATION_CUSTOMER_CONTRACT.md) has [Omar Qaid's decision](../contracts/CONVERSATION_CUSTOMER_CONTRACT.md#omar-qaids-decision) of 29 December 2026. It follows Moayed's choices: exact allergy codes and at most three conversations. Omar Qaid passed on that Moayed confirmed this and that Omar Elnamla agreed.

**Built in Flutter, tested only with preview data.** The server side doesn't exist yet. The Meals screen shows "Conversations" only when the server answers `GET /conversation-memory`, so customers see nothing new until then. Prepared with AI assistance (Claude Code).

- Consent switch, up to three conversations, chips for what is remembered, before and after for each change, and "Start over".
- An unanswered allergy, diet or leave-out question blocks the search. Removing a restriction asks separately.
- An unsent message hides older changes and matches.
- Several days open the planner, which asks the customer to confirm the allergies and the diet again.
- Nothing is saved on the phone. Another account, the end of a conversation or turning it off clears the screen.
- Not included: using the pantry in a conversation, and swaps.

Checks on 29 December 2026: `flutter analyze` clean; 225 Flutter tests passed. After that run only the style of the "Search without this restriction" button changed, and the 21 conversation tests passed again. The flow was also used in Chrome with preview data ([screenshots](../evidence/mkt-phase6-conversation-preview.jpg)). Not tested on Android or with a real server.

The shared confirmation dialog now scrolls, because long questions were cut off on small screens with large text.

Next: a live run from two messages to a cart once the controller and the store exist.

## Performance

- **Home:** in Chrome, offers were requested 0.8 to 1.4 seconds after the stores on the old build and within 0.02 seconds on the new one (one phone-size and one tablet-size run each).
- **Store search:** four letters typed quickly make one request; a test covers this.
- **Images:** left alone. They are 380 × 508 and shared by category, so decoding them smaller would save little.
- **Not measured:** start-up time, dropped frames and memory. They need a profile build on a real device; a debug build in Chrome says nothing useful about them.
- Prices and stock are never cached for checkout. Java still checks them.

## Still open

1. Build and install the debug and signed release APKs, then test on a phone and a tablet.
2. Capture the tablet crash log if it still happens.
3. Approval of the [conversation memory contract](#conversation-memory), then the build. Moayed arranges the APKs and device tests in points 1 and 2.
4. Moayed: impossible plans reported as unfinished, see the [review of PR #141](#customer-review-of-pr-141).
5. Accepted Phase 6 models: none released, so nothing to connect.
