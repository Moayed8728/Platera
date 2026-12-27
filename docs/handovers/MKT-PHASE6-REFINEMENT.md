# Phase 6: customer experience refinement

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

Java and Python tests were not rerun, because this branch does not change that code. The Phase 5 results in Git were not changed. The journeys test the services, not the app's screens. The Chrome run did not cover collection, repair, what-if or feedback in the new screens; widget tests cover the last three with sample data.

Screens: [phone before and after](../evidence/mkt-phase6-phone-before-after.png), [tablet before and after](../evidence/mkt-phase6-tablet-before-after.png), [ordering, assistant and offline](../evidence/mkt-phase6-screens.png). All use synthetic data in Chrome, not Android.

## Performance

- **Home:** in Chrome, offers were requested 0.8 to 1.4 seconds after the stores on the old build and within 0.02 seconds on the new one (one phone-size and one tablet-size run each).
- **Store search:** four letters typed quickly make one request; a test covers this.
- **Images:** left alone. They are 380 × 508 and shared by category, so decoding them smaller would save little.
- **Not measured:** start-up time, dropped frames and memory. They need a profile build on a real device; a debug build in Chrome says nothing useful about them.
- Prices and stock are never cached for checkout. Java still checks them.

## Still open

1. Build and install the debug and signed release APKs, then test on a phone and a tablet.
2. Capture the tablet crash log if it still happens.
3. Moayed's service: changing one day's meal can change another; a sold-out product also reports the budget; an expired product reports as sold out. The app shows these answers and does not hide them.
4. Accepted Phase 6 models: none released, so nothing to connect.
