# Customer journey evaluation (Phase 5)

Run on 27 December 2026 for Omar Qaid, for issue #42. It also gives evidence for #41 and #37. A coding assistant (Claude Code) wrote and ran the scripts and drafted this report; Omar Qaid reviews and discloses it.

**What this is.** Scripted developer tests with synthetic data, sent through the real Java, Python and PostgreSQL services. It is not a user study, so it says nothing about satisfaction. It is not a protected test: no held-out data, labels or closed gate was opened.

## Result

When the assistant understood the request, every basket it offered was correct and could be bought. It did not understand any of the 37 shared test sentences as written. It answered all of them with a safe request for clarification.

| Measure | Result | 95% interval |
|---|---|---|
| Shared `scenarios.json` sentences answered as expected | 2 of 37 | 2–18% |
| Offered baskets that were correct | 68 of 68 | 95–100% |
| Quotes imported to the cart, when nothing had changed | 56 of 56 | 94–100% |
| Checkouts completed, when the order was possible | 52 of 52 | 93–100% |
| Feasible journeys that behaved fully as expected | 58 of 60 | 89–99% |
| Impossible or invalid requests refused as expected | 65 of 67 | 90–99% |
| Infrastructure failures | 0 of 164 | – |

- A correct refusal counts as a success, in its own row. The language row is separate from the journey rows.
- "Correct" means right store and products, whole packages in stock, enough of each ingredient, exact total and within budget. A checker that uses only the test data decides this.
- The quote-expiry case (J21) is a separate run and is not in these counts.
- The intervals describe this scripted set, not real customers.

| Group | Feasible | Refusals |
|---|---|---|
| Shared baskets, in a wording Java accepts | 7 of 7 | 27 of 27 |
| Random shops, 3 stores each | 27 of 27 | 13 of 13 |
| Recommendation to checkout | 6 of 6 | 14 of 15 |
| Pantry and 2–3 day plans | 6 of 6 | 5 of 5 |
| Repair | 7 of 8 | 2 of 3 |
| What-if and swaps | 4 of 5 | 2 of 2 |
| Camera off, consent and feedback | 1 of 1 | 2 of 2 |

## Findings for Phase 6

Nothing was changed in the application during this evaluation. None of these stopped it.

**Later:** finding 5 is fixed on `fix/marketplace-invalid-request-codes`, with Moayed's approval reported by Omar Qaid. The script now expects the code in J09 and J12 too. The results here are the original ones.

| # | Case | Finding | Type | Owner |
|---|---|---|---|---|
| 1 | T-B01 to T-E08 | Java accepts only a few sentence forms. "I have RM15 for chicken and broccoli for 2." gets a clarification; "I have RM15 and want dinner for 2 using chicken breast and broccoli." works. The two passes expected a clarification anyway. | AI | Moayed |
| 2 | W07 | "Another recipe on day 2" also changed day 1. The comparison shows both changes and nothing is saved without consent, but the customer asked for one day. | AI | Moayed |
| 3 | X06 | When all chicken is sold out, the reasons are `BUDGET` and `STOCK`. The app therefore also says "The cost no longer fits the budget", which is wrong. | AI | Moayed |
| 4 | X04 | When a product expires, the reason is `STOCK`, not `EXPIRY`. The app says it sold out. The repair itself is right. | AI | Moayed |
| 5 | J22 | An invalid cart body gets status 400 without the `code` that the contract requires. | Marketplace | Omar Qaid |

Two behaviours to decide on, not counted as failures:

- **Repair prefers few changes over low cost.** In X02 it offered RM27.40 when RM24.60 was possible; in X11, RM24.60 when RM24.20 was possible. The app doesn't say that a cheaper basket exists.
- **Missing store data blocks plans.** Without label dates (P08) or allergen evidence (P09) a plan is withheld. This is the safe answer and is recorded as a Merchant metadata limitation.

## Search comparison, for Moayed

The same 40 random shops for every method (seed 20270108). The lowest price comes from a separate table calculation. "Can be bought" means it passed the checker and the real cart accepted it at the same total.

| Method | Found, of 27 solvable | Cheapest, of 27 | Can be bought | Largest extra cost | Median states | p50 / p95 ms |
|---|---|---|---|---|---|---|
| Exhaustive | 27 | 27 | 27 of 27 | RM0.00 | 17 | 1.5 / 4.2 |
| Greedy | 26 | 18 | 26 of 26 | RM3.90 | 6 | 0.6 / 1.1 |
| A* | 27 | 27 | 27 of 27 | RM0.00 | 9 | 1.4 / 3.4 |
| Branch and bound | 27 | 27 | 27 of 27 | RM0.00 | 17 | 1.5 / 3.5 |

No method returned a basket for the 13 impossible shops. In R37, greedy missed a basket that existed. These shops are small (two ingredients), so they don't show how the methods scale. Every basket's store, products, packages and price are in `results.json` under `record.search`.

## Repair and what-if

The catalog and the price rise are from Garrah's committed `merchant-scenarios.v1.json`. The stock and expiry changes are mine. Price and stock changes went through the Merchant API; expiry was set in the database because the clock can't be moved.

| Case | Change | Before | After | Reason given | Result |
|---|---|---|---|---|---|
| X01 | 500 g chicken RM9.60 → 11.20, budget RM26 | RM24.20 | RM24.60 | Budget | Bought |
| X02 | Same, budget RM40 | RM24.20 | RM27.40 | Budget | Bought |
| X03 | 500 g chicken: 4 → 1 left | RM24.20 | RM24.60 | Stock | Bought |
| X04 | 500 g chicken expired | RM24.20 | RM24.60 | Stock (finding 4) | Bought |
| X05 | Price rise, customer keeps the plan | RM24.20 | – | Budget | Plan and cart unchanged |
| X06 | All chicken sold out | RM24.20 | None | Budget, stock (finding 3) | Refused, plan kept |
| X07 | Every option above budget | RM24.20 | None | Budget | Refused |
| X11 | Pantry chicken used up | RM5.00 | RM24.60 | Stock | Bought |
| W01 | Budget RM30 → 40 | RM24.20 | RM24.20 | Your change | Bought |
| W02 | 2 people → 1 | RM24.20 | RM12.10 | Your change | Bought |
| W03, W04 | Budget RM20; 20 people | RM24.20 | None | Budget | Refused, plan kept |
| W05 | Use pantry chicken | RM24.20 | RM5.00 | Your change | Bought |
| W06 | Agreed cauliflower swap | RM24.20 | RM22.20 | Your change | Bought |
| W07 | Another recipe on day 2 | RM24.20 | RM5.00 | Your change | Failed (finding 2) |

For a price rise the app shows "A price changed" when a repair exists. Baskets bought from a plan: 3 of 3 new plans, 5 of 5 repairs, 4 of 5 what-ifs. An order stayed the same after later price, listing and plan changes (J20, X09).

## Recommendation to checkout

All of these were refused with the right code, and the existing cart or stock was untouched: listing switched off, price up, price down, sold out, expired, pickup full (each both before the cart and, where it applies, before checkout), another customer's quote, unknown quote, missing confirmation, added client price, stale cart revision, two stores, duplicate line, too many packages.

- Sending one checkout three times made one order and reserved stock once.
- When two customers bought the last packages at the same moment, exactly one order was made.
- **Quote expiry (J21):** after a real ten-minute wait the quote was refused as not found, and a fresh quote was imported and bought.

## Camera and personalization

Recognition stays off (its gate is closed). A photo gets `RECOGNITION_UNAVAILABLE` with no guess, and manual entry works. Learning is off by default. Feedback without consent is refused, repeated feedback counts once, reset keeps consent, and withdrawal deletes what was learned.

## Time

One client on a laptop (Intel i7-6600U, Docker on Linux), so these are not load figures.

| Call | Calls | p50 ms | p95 ms |
|---|---|---|---|
| Recommendation | 103 | 24 | 37 |
| Quote import | 72 | 10 | 13 |
| Checkout | 64 | 14 | 20 |
| New plan | 26 | 22 | 29 |
| Repair | 10 | 23 | 28 |
| What-if | 9 | 23 | 28 |
| Whole feasible journey, server time only | 58 | 72 | 158 |

With the AI service stopped, the customer waited 2.0 seconds for a clear message, and the ordinary cart still worked (E07).

## What the app shows

`mobile/test/features/cognitive/recorded_plans_test.dart` gives the replies recorded in this run to the real app screens. Totals, remaining budget and cost differences matched Java in all 8 recorded plans and repairs.

Android was not run again. The [Phase 4 emulator screenshots](../../evidence/phase4-final-android/) show the same screens: plan (`07`), repair (`09a`), what-if (`10a`, `10b`), swap (`11a`, `11b`), plan basket in the cart (`13c`), recommendation (`14`), consent (`15`, `16a`–`16e`), recognition off (`18`) and manual entry (`19`). They were taken on commit `8541e49` with other data.

## How expected results were set

- **Shared cases:** `docs/evaluation/scenarios.json`, unchanged.
- **Random shops:** a table calculation that shares no code with the search.
- **Plans and journeys:** worked out by hand and written beside each case.

After the first trial run I corrected four expectations that were my mistakes: ingredient order has no meaning (P06), the allergy code is `peanuts` (P09), and X02-style repairs need not be the cheapest (X11); the missing error code moved out of J09 and J12 into its own failing case, J22. I made X04 stricter, which turned it into a failure. After finding 1, the baskets are also tested in a wording Java accepts, and the original sentences stay in the results as failures.

## Limits

- One recipe and three ingredients. Larger catalogs may behave differently.
- E01, E04, E05 and E08 test the sentence itself, so they have no reworded version. E07 ran only reworded, because Java answers the original sentence before it calls the AI service.
- The case IDs J, P, X, W and C are new. Moayed, Garrah and Omar Elnamla still need to agree them.
- `docs/handovers/PHASE4-CLOSURE.md` still says Phase 4 is blocked, although Moayed's Phase 5 message says it is accepted. The page needs updating.

## Run it again

Use a throwaway stack: the script switches off all other listings. The main run takes about 80 seconds, and quote expiry about 10 minutes.

```sh
COMPOSE_PROJECT_NAME=platera-p5-eval BACKEND_PORT=18473 docker compose up -d --build
uv --directory ai-service run --locked python ../scripts/customer_journeys.py --project platera-p5-eval \
  --base http://localhost:18473 --out ../docs/evaluation/customer-journeys
# the same command with --only quote-expiry for J21
COMPOSE_PROJECT_NAME=platera-p5-eval docker compose down -v
```

Files: `results.json` (every check, call and basket, commit `29b4ec6`), `results.csv` (one line per case), `quote-expiry.json` and `.csv`, `replies.json` (used by the app test). The scripts exit with status 1 because of the findings above.
