# Customer demo

For Omar Qaid's part of the live demo. [Overview](README.md)

**Rehearsed on 3 January 2027** in Chrome on a fresh database: scenes 1, 2 and 5 from start to finish. Scenes 3 and 4 were run on an earlier stack, where the price change, pickup time and label dates were entered through the database or the store API instead of the store screens. **Rehearse all five on the real demo device.**

## Before the demo

On Windows, from the repository folder:

```powershell
.\scripts\New-DevEnv.ps1          # only if .env does not exist
docker compose up --build -d
.\scripts\Seed-MarketplaceDemo.ps1
Get-Content -Raw .\scripts\phase6-live-fixture.sql |
  docker compose exec -T database sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
.\scripts\Run-Android.ps1         # emulator
```

Use a throwaway database: orders change the stock. The second script adds a pickup time for tomorrow to Example Pantry.

**Accounts.** Local development only. They do not exist in a release.

| Role | Email | Password |
|---|---|---|
| Customer | `customer@example.invalid` | `platera-demo-2026` |
| Store (Example Pantry) | `merchant@example.invalid` | `platera-demo-2026` |

**Data in Example Pantry on a fresh database**

| Product | Price | Stock |
|---|---|---|
| Chicken breast, 400 g | RM 9.00 | 4 |
| Broccoli, 250 g | RM 4.50 | 6 |

**For scene 4, sign in as the store on the same day and:**

1. **Pickup**, **New window**: start within the next hour or two, and **end less than 6 hours from when you will create the plan**. Save.
2. **Listings**, open Chicken breast, **Label date**: choose a date at least a week away, tick the confirmation, **Save label date**. Do the same for the Broccoli that is on sale, not the expired one.

Without both steps the plan is refused.

## Scene 1: from a sentence to an order (normal case)

| Step | Expected |
|---|---|
| Sign in as the customer. Show search, a category and a product | Discounts, stock and dates are visible |
| **Meals**, tap "Dinner for two, RM20" | One match: Chicken and broccoli skillet, Example Pantry, RM 13.50, RM 6.50 left |
| **Review basket** | 1 chicken, 1 broccoli, "Total today RM 13.50", "Allergens weren't checked" |
| **Add basket to cart**, **Choose pickup time**, pick a time, **Place order** | "Order placed", status Placed |

Say: "The AI suggested it. Java checked the price and stock again before the order."

## Scene 2: the store hands it over

| Step | Expected |
|---|---|
| Sign in as the store, **Orders**, **Mark ready** | "Ready for pickup" |
| **Confirm collected**, confirm | "Collected" |
| Back as the customer, **Orders** | "Collected · RM 13.50" |

Using two devices avoids signing in and out.

## Scene 3: the price changes during checkout (edge case)

| Step | Expected |
|---|---|
| Customer: put one Broccoli, 250 g from Example Pantry in the cart and open checkout | The total is shown |
| Store: open the same listing, change **Sale price**, **Save listing** | Saved |
| Customer: choose a time, **Place order** | "Prices changed. Nothing was ordered." |
| **Use current prices** | The new total, then the order can be placed |

Set the price back to RM 4.50 afterwards, because scene 4 depends on it. Use broccoli here so that enough chicken is left.

## Scene 4: a two-day plan

| Step | Expected |
|---|---|
| **Meals**, **Meal plans**, **Plan meals**, 2 days, RM40, allergy "No", accept the storage note, **Create my plan** | RM 27.00 in total, RM 13.00 left: 2 chicken, 2 broccoli |
| **Save this plan**, **What if?**, People, 3 | Refused. "The lowest budget that works today is RM 40.50" |
| **Keep my current plan**, **Confirm and review basket**, **Add basket to cart** | The basket in the cart, RM 27.00 |

Needs at least 2 packages of each. Scene 1 leaves 3 chicken and 5 broccoli.

To show repair, raise the chicken price by RM 0.80 after saving, then tap **Check for changes**: before RM 27.00, after RM 28.60.

## Scene 5: the AI service stops (outage)

| Step | Expected |
|---|---|
| `docker compose stop ai-service`, then ask for a meal | "The meal assistant is unavailable right now. Shopping still works." |
| **Discover**, add a product | It goes into the cart |
| `docker compose start ai-service`, wait about 10 seconds, **Try again** | The match is back |

If the cart already holds another store's food, the app first asks about starting a new cart.

## Avoid on stage

- A very low budget such as RM 5. With the showcase stores loaded, the answer talks about missing information instead of the budget ([finding 2](AUDIT.md#open-findings)).
- A plan without the same-day pickup time above ([finding 1](AUDIT.md#open-findings)).
- Saying that the neural models or photo recognition are running. They are switched off.

**If something fails:** show the [screenshots](AUDIT.md#what-was-checked-on-screen) and say that they are from the 3 January check.

## Likely questions

- **What if two people buy the last package?** Stock is reserved inside the order transaction, so the second order is refused and nothing is saved.
- **What if the phone loses the connection while ordering?** The app asks again with the same key and the server returns the same order.
- **Can the AI set a price?** No. It can only suggest products. Java reads the prices.
- **What about allergies?** One-meal requests with an allergy are refused, because no store has given checked allergen information.
- **Is this real store data?** No, it is synthetic.
- **Was AI used to build it?** Yes. See the [contribution page](CONTRIBUTION-OMAR-QAID.md#ai-assistance).
