# Phase 4: what people still have to test, review and sign

For Moayed Mohamed, Garrah Thabit, Omar Elnamla and Omar Qaid. 27 December 2026. Prepared with AI assistance. **The Android results below are automated observations, not personal signatures.** Current status and original screenshots: [closure report](PHASE4-CLOSURE.md).

The project lead reports that the other members completed their reviews and acceptance responsibilities. That report is recorded here without requesting those approvals again. Personal joint-run records are still absent from section B and #41. Existing GitHub approvals, including the later retrospective reviews on #113 and #116, are recorded in the closure report. Blank human fields are intentionally not signed by an agent.

Write results in this file, or in a comment on the issue or pull request.

## A. Android run (Moayed)

Use the merged build of `fix/phase4-limits-and-substitutions`. Take one screenshot per step. Record the commit, emulator name and Android version.

Automated execution: 27 December 2026, merged main `8541e4969910aa7ac3569a267802e9cd20f157b6`, existing `PLATERA_Pixel_7` / `emulator-5554`, Android 17. All 22 steps passed through real app/ADB interaction. See the closure report's 22-row evidence table and 40 original screenshots. This does not fill in Moayed's human tester signature.

**Prepare**

1. `docker compose up -d --build`. V15 is applied when Java starts.
2. `.\scripts\Run-Android.ps1 -Avd "<your emulator>"`.
3. In the Merchant app, use the synthetic development merchant (Example Pantry). Add a pickup window for later today with **New pickup window**. It must end within the next 6 hours, before the first planned meal.
4. Register a new synthetic customer. Do not use a real photo or personal data.

| # | Do this | Expected | Pass / fail |
|---|---|---|---|
| 1 | Merchant: open the broccoli listing, **Label date**. Try to save without the checkbox, then with it and a date at least 4 days ahead | Not saved without the checkbox. Then "Label date saved" | PASS (automated; screenshots in closure report) |
| 2 | Customer: Meals, My pantry, **Add ingredient**. Add 700 g chicken breast with a date 5 days ahead, and tick that you stored it as the label says | The item is in the list. No storage claim is made without the tick | PASS (automated; screenshots in closure report) |
| 3 | Edit the amount, then **I used some** with 100 g, then search | The amount changes once. Search finds the item | PASS (automated; screenshots in closure report) |
| 4 | Close the app fully, open it and sign in again | The same pantry item is there | PASS (automated; screenshots in closure report) |
| 5 | Add 400 g cauliflower the same way (for step 11) | Two items | PASS (automated; screenshots in closure report) |
| 6 | Meal plans, **Plan meals**: 2 days, 2 people, RM30, allergy **Yes**, Peanuts, accept the notice, **Create my plan** | "More information is needed". No plan is offered | PASS (automated; screenshots in closure report) |
| 7 | **Change my plan**, allergy **No**, turn on the pantry switch, create | Two days, chicken from the pantry, broccoli in one shared basket, the total, the money left, leftovers and "Allergens weren't checked" | PASS (automated; screenshots in closure report) |
| 8 | **Save this plan**, close the app, open Meal plans | The plan is listed and opens | PASS (automated; screenshots in closure report) |
| 9 | Merchant: change the broccoli price. Customer: **Check for changes** | "Your plan needs a change" with before, after and the difference. The saved plan and cart are unchanged. **Keep my current plan** works | PASS (automated; screenshots in closure report) |
| 10 | **What if?**, Budget, then People | Each gives a comparison, or names the reason it does not work. Nothing is saved before **Accept new plan** | PASS (automated; screenshots in closure report) |
| 11 | **What if?**, Ingredient, cauliflower instead of broccoli | The condition is shown, and **Check this change** stays off until you agree. After accepting, the meal says "Cauliflower instead of broccoli, as you agreed" | PASS (automated; screenshots in closure report) |
| 12 | Open the plan after a restart | The swap is still there | PASS (automated; screenshots in closure report) |
| 13 | Make a new plan the same way (without a swap), save it, **Confirm and review basket**, add it to the cart | Today's prices are checked. An existing cart is replaced only after you confirm | PASS (automated; screenshots in closure report) |
| 14 | Ask "RM20 for two", open **Why this meal?** | Recipe, ingredients, products, total and money left. No nutrition or confidence figure | PASS (automated; screenshots in closure report) |
| 15 | Answer "Is this a good match?" with personalization off | The app asks you to turn it on first | PASS (automated; screenshots in closure report) |
| 16 | Turn on personalization, rate a match, **Reset what was learned**, then turn it off | Each deletion asks first. After a reset it stays on and is empty. After turning it off, feedback is not accepted | PASS (automated; screenshots in closure report) |
| 17 | Meals, My pantry, **Scan**: open the camera and close it without a photo | Back in the app without an error. The app uses the phone's camera app and requests no camera permission of its own, so **no PLATERA prompt appears** | PASS (automated; screenshots in closure report) |
| 18 | Take a photo of any object, then **Identify** | "Photo recognition is off". No ingredient is guessed | PASS (automated; screenshots in closure report) |
| 19 | **Enter it myself** and save an item | The item is in the pantry with the amount you typed | PASS (automated; screenshots in closure report) |
| 20 | **Choose photo** from the gallery, then **Discard photo**. Run `adb shell run-as com.platera.platera ls -R cache` (debug build) | No `scaled_…` file, no UUID folder and no UUID `.jpg` is left | PASS (automated; screenshots in closure report) |
| 21 | Turn on airplane mode and open My pantry, a plan and the assistant | A clear connection message with a retry. No old data is shown as current | PASS (automated; screenshots in closure report) |
| 22 | Set the largest font and turn on "Remove animations". Open the pantry, a plan and What if? | Nothing is cut off and every button can be reached | PASS (automated; screenshots in closure report) |

Tester: ____________  Commit: ____________  Device: ____________  Date: ____________

## B. Joint run for #41 (Moayed, Omar Qaid, Garrah)

All three watch the same run on the same build. Python only recommends; Java must own every change.

| Step | Lead | Record |
|---|---|---|
| 1. Note the build commit, and the stock and pickup booking rows | Garrah | Listing ID, available and reserved packages; slot ID, capacity and reserved |
| 2. Ask "RM20 for two", open the details, review the basket | Omar Qaid | Quote ID, items, prices |
| 3. Import it after explicit confirmation, choose a pickup time, order | Omar Qaid | Order ID; the cart is empty |
| 4. Read the rows again | Garrah | Packages reserved once, one booking |
| 5. Tap **Mark ready**, then **Collected** | Garrah | Stock is reduced once |
| 6. Send the same collection request again through the API, because the app hides the button | Garrah | Same answer, no second reduction, booking kept |
| 7. Open Orders as the customer | Omar Qaid | "Collected", with the original price |
| 8. Place a **second** order, cancel it, and send the same cancellation again through the API | Omar Qaid | Stock and pickup place are released once |
| 9. Get a new match, change its price, then import it | Garrah and Omar Qaid | Refused; the cart is unchanged |
| 10. Run `docker compose stop ai-service`, then browse, order and open Orders | Moayed | Meals say they are unavailable. Shopping and orders still work |

SQL for steps 1, 4, 6 and 8:

```sql
SELECT * FROM inventory WHERE listing_id = '<listing>';
SELECT id, capacity, reserved FROM pickup_slot WHERE id = '<slot>';
SELECT * FROM stock_reservation WHERE order_id = '<order>';
SELECT * FROM pickup_booking WHERE order_id = '<order>';
```

Each person confirms only their own part, in their own words, from their own GitHub account on #41:

| Person | Confirms | Name, date, commit | Accept, or findings |
|---|---|---|---|
| Moayed | The recommendation is real, Python has no authority over orders, and step 10 worked | | |
| Omar Qaid | Confirmation, cart import, checkout, order history and cancellation | | |
| Garrah | Stock, pickup booking, collection and the repeated collection | | |

A signature for someone else, or a general "everyone agreed", does not count.

## C. Reviews after merging

Historical preparation list below. At final verification, #113 has an independent retrospective APPROVED review from Omar Elnamla; #116 also has one. Reuse these records. Other reported completed reviews require their existing personal provenance to be linked, rather than being repeated or fabricated.

GitHub shows no review on the pull requests below. All were merged with four passing checks by the account that opened them. A review now is a **retrospective review**. It must say so, carry its real date and never be described as approval before merging. The reviewer must be someone other than the author.

| PR | Author | Suggested reviewer | Check |
|---|---|---|---|
| #105 Customer screens and cart quotes | Omar Qaid | Moayed; Garrah for stock; Omar Elnamla for ownership | Quote belongs to the signed-in customer; the cart revision is checked under a lock; price, stock and pickup are read again; `image_picker` version |
| #106 Merchant catalog and pickup | Garrah | Omar Qaid | Only the store's own ingredients; full or late pickup times are left out; stock is locked in one order |
| #107 Responsible AI rules | Omar Elnamla | Moayed | ADR 0005 matches the code; protected data was not opened |
| #108 Chrome journeys | Omar Qaid | Garrah | Tests check stale prices and existing carts; screenshots contain only synthetic data |
| #109 Public routes | Omar Elnamla | Moayed | Only the intended routes are public; wrong roles get 403 |
| #111 Security acceptance | Omar Elnamla | Garrah or Omar Qaid | Isolation tests use two real accounts; open findings are described correctly |
| #113 Merchant acceptance | Garrah | Omar Qaid | Collection consumes stock once; the booking is kept |
| #114 Live customer screens | Omar Qaid | Moayed; Omar Elnamla for privacy | No hidden change to a cart or plan; photo copies are deleted; consent and allergen texts |
| #115 Closure fixes (also without a review) | Omar Qaid | Omar Elnamla for the browser rule; Garrah and Moayed for label dates | POST only, `dev` profile only; only the store's owner can write a date |

Text for the pull request comment:

> Retrospective review, done on <date>, after this pull request was merged. I checked: <list>. Commands run: <list>. Result: accepted / accepted with findings / changes needed. Findings: <list or none>.

## D. Decisions only the owners can make

These are the original coordination questions. Reuse the lead's reported approvals; do not present them as new approval requests. The closure report records actual implemented storage/allergen behavior, merged V15, limits, privacy results and the remaining evidence qualifications separately.

| Decision | Who |
|---|---|
| Is a store's own label check enough, or must a second person check it? | Garrah and Moayed |
| Is "stored as the label says" enough, or must the actual condition (for example chilled) be recorded? | Garrah and Moayed |
| Confirm the V15 allocation in review, because its reservation was still pending | Moayed |
| Confirm the request limits in the closure report | Moayed and Omar Elnamla |
| Confirm the camera, consent, pantry and swap texts | Omar Elnamla |
