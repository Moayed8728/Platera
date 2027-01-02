# Report material: customer subsystem

Draft text for the team report. Put it in your own words and follow the course rules on AI use. [Overview](README.md)

## Draft section

**Purpose.** The customer application lets people in a simulated Johor Bahru market find discounted surplus food, turn a short request into an affordable basket, order it and collect it from one store.

**Design.** The app is written in Flutter and talks only to a Java service. Java keeps accounts, prices, stock and orders in PostgreSQL. A separate Python service interprets requests and searches for meals, but it has no database access and cannot place orders. This separation means that a wrong suggestion cannot become a wrong price or an order without the customer's agreement.

**From suggestion to order.** Each suggested basket carries a short-lived quote. When the customer confirms, Java reads every product again and refuses the quote if a price, package, stock level or pickup time has changed. Checkout then freezes the cart and creates the order, the stock reservation and the pickup booking in one transaction. A repeated request with the same key returns the first order, so a lost connection does not create a second one.

**Human control.** The customer confirms every basket, plan, repair and pantry change. Personalization and conversation memory are optional and off at first. Unknown information is treated as unknown: requests with allergies are refused when no checked allergen data exists.

**Evaluation.** The same 164 scripted journeys were run on the final services. They use synthetic data and were written by the developers, so they test correctness, not satisfaction.

**Limitations.** One store per order, no payment, no real store data, and no completed test on physical devices. Meal plans depend on a pickup within six hours.

## Figures

| Figure | File | Suggested caption |
|---|---|---|
| Architecture | [Diagram](SUBSYSTEM.md#architecture) | The app reaches data and AI only through Java |
| Shopping | [Image](../../evidence/mkt-phase7-shopping.jpg) | Browsing, search, product, one-store rule, cart and pickup time |
| Ordering | [Image](../../evidence/mkt-phase7-orders.jpg) | A changed price, a lost reply, and an order until collection |
| AI journeys | [Image](../../evidence/mkt-phase7-assistant.jpg) | Request, match, pantry, plan, repair and basket review |
| Errors and consent | [Image](../../evidence/mkt-phase7-account-errors.jpg) | Validation, no results, offline, AI outage, unclear allergy and consent |

State under each: "Chrome at phone size, synthetic data, 3 January 2027."

## Numbers over time

Customer journeys, same script family, synthetic data:

| Measure | Phase 5, 27 December | Now, 3 January |
|---|---|---|
| Correct baskets | 68 of 68 | 69 of 69 |
| Quotes moved to the cart | 56 of 56 | 57 of 57 |
| Possible checkouts | 52 of 52 | 53 of 53 |
| Possible journeys as expected | 58 of 60 | 60 of 60 |
| Invalid requests refused as expected | 65 of 67 | 66 of 67 |
| Shared sentences as expected | 2 of 37 | 35 of 37 |

Sources: [Phase 5 report](../../evaluation/customer-journeys/REPORT.md) and [current summary](../../evidence/phase7-customer-journeys-summary.json), which include 95% intervals. The sentence result improved because Moayed improved the request parser. The 37 sentences were known during that work, so this is **not** an independent test of language understanding.

## A failure worth reporting

The final audit found that a repaired meal plan could not reach the cart. The server was right, but the app reused an old price from memory. Earlier tests missed it because they checked repair and cart separately. It shows why whole journeys must be tested, not only parts. [Details](AUDIT.md#fixed-a-repaired-plan-could-not-reach-the-cart)

## Do not claim

- That users were satisfied, or that a user study was done.
- That it works on physical phones or tablets, before that test is recorded.
- That the custom neural models run in the app.
- That food is safe or free of allergens.
