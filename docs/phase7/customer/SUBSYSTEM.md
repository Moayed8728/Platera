# Customer subsystem

How the customer side works on 3 January 2027. [Overview](README.md)

## Architecture

```mermaid
flowchart LR
  A[Flutter app] -->|HTTPS and JSON, signed-in user| B[Java: Marketplace]
  A --> C[Java: Cognitive API]
  A --> D[Java: accounts]
  B --> E[Java: Merchant stock and pickup]
  B --> C
  C -->|checked facts only| F[Python AI service]
  B --> G[(PostgreSQL)]
  C --> G
  D --> G
  E --> G
```

- **Flutter never calls Python or the database.** Python has no database access.
- **Java decides** who the customer is, prices, stock, orders and pickup.
- **The AI only suggests.** A suggestion becomes a cart only after the customer confirms and Java checks it again.

## Flutter

| Part | Where |
|---|---|
| Navigation: Discover, Meals, Orders, Profile | `mobile/lib/features/marketplace/marketplace_routes.dart`, `core/routing/` |
| Browsing, cart, checkout, orders | `features/marketplace/presentation/` |
| Assistant, pantry, camera, plans, conversations | `features/cognitive/presentation/` |
| API calls | `marketplace_repository.dart`, `checkout_repository.dart`, `cognitive_repository.dart` |
| State (Riverpod) | `shopping_providers.dart`, `cognitive_providers.dart`, `conversation_providers.dart` |
| Shared design | `core/theme/`, `core/widgets/` |

Carts, pantry and plans are kept on the server, not the phone.

## APIs

All paths start with `/api/v1`. Full details are in the [contracts](../../API_CONTRACTS.md).

| Purpose | Calls | Module |
|---|---|---|
| Account | `POST /auth/register`, `POST /auth/login`, `GET`/`PATCH /users/me`, `/users/me/password` | Administration |
| Browse (no sign-in needed) | `GET /stores`, `/stores/{id}/listings`, `/listings`, `/listings/{id}`, `/stores/{id}/pickup-slots` | Marketplace |
| Cart | `GET`/`PUT /cart` | Marketplace |
| Checkout | `POST /checkout/intents`, then `POST /checkout` with an `Idempotency-Key` | Marketplace |
| Orders | `GET /orders`, `/orders/{id}`, `POST /orders/{id}/cancel` | Marketplace |
| Meals | `POST /recommendations`, `/recommendations/{id}/feedback`, `GET /recipes/{id}` | Cognitive |
| Pantry | `/pantry`, `/pantry/{id}`, `/pantry/{id}/consumptions` | Cognitive |
| Plans | `/meal-plan-snapshots`, `/meal-plans`, and `/revalidate`, `/alternatives`, `/confirm` | Cognitive |
| Choices | `/cognitive-preferences`, `/conversation-memory`, `/conversations` | Cognitive |

Errors use problem JSON with a `code`, such as `PRICE_CHANGED`, which the app turns into plain words.

## From cart to collection

1. **Cart.** One per customer, one store per cart. Each change gets a new revision.
2. **Intent.** Java checks prices and stock again and freezes the lines and total for 24 hours. Nothing is reserved yet.
3. **Checkout, in one transaction.** Java locks the intent, the customer and the cart, compares everything again, creates the order and asks Merchant to reserve stock and a pickup place. If one step fails, everything is undone.
4. **Repeat safety.** The app sends the same `Idempotency-Key` when it tries again, and Java returns the first order. An intent can be used once.
5. **After the order.** `PLACED`, `READY_FOR_PICKUP`, `COLLECTED`; or `CANCELLED`, only from `PLACED`, which releases stock and the pickup place.

A recommendation or plan reaches the cart through a **quote**. The app sends the quote's ID and the cart revision the customer saw. Java compares product, package, price, stock and pickup again. One difference refuses it and leaves the cart as it was.

## Database

Marketplace owns the tables of migration V10.

| Table | Holds |
|---|---|
| `marketplace_cart`, `marketplace_cart_line` | The current cart and its revision |
| `checkout_intent`, `checkout_intent_line` | The frozen checkout |
| `marketplace_order`, `marketplace_order_line` | The order, with names and prices as bought |
| `checkout_receipt` | Used keys with a SHA-256 fingerprint of the request, so a repeat is recognised |

It reads stores, products and pickup through Merchant's read interfaces. Merchant writes `inventory`, `stock_reservation` and `pickup_booking`. Cognitive owns the pantry, plan, preference and conversation tables.

## Security and privacy

- The customer comes from the verified sign-in token, never from the request. Another customer's order answers 404.
- A disabled account cannot check out or cancel, even if it was signed in.
- Personalization and conversation memory are off until the customer turns them on. Memory also needs the server setting `CONVERSATION_MEMORY_ENABLED`, which is off by default.
- Allergies and diets are never relaxed by a suggestion.

## Limitations

- Synthetic stores in Johor Bahru, MYR only. No payment or delivery.
- One store per order. A cancelled order cannot be reopened.
- A cart does not reserve stock.
- Photo recognition and the neural candidates are switched off.
- Order status is refreshed by the customer; there are no notifications.
- Meal plans need a pickup within 6 hours, and label dates from the store.
- Tested in Chrome and on an emulator in Phase 4, not on a physical device.
