# Merchant demonstration

Use fresh synthetic data in a throwaway database. Plan separate store and customer browser contexts so both roles remain signed in. Use the [setup instructions](../../../README.md#run-locally-on-windows), with an isolated Compose project name, and the [customer demo](../customer/DEMO.md) for customer navigation. The signed-in development accounts are `merchant@example.invalid` and `customer@example.invalid`; their published fixture password is in the customer demo. These accounts are for the development profile.

From the repository root in PowerShell, initialize `.env` once in the demo checkout and use a new Compose project for each clean rehearsal:

```powershell
.\scripts\New-DevEnv.ps1
$env:BACKEND_PORT = '18473'
docker compose -p platera-merchant-demo up --build -d
.\scripts\Run-Android.ps1 -ApiPort 18473
```

For a browser rehearsal, use the web build and port in the [audit](AUDIT.md). The built-in development seed is sufficient for the steps below. The additional customer showcase catalog is optional and can change which basket ranks first.

## Baseline and timing

- Select **Example Pantry**. In the untouched seed, **Chicken breast, 400 g** costs RM9.00 with 4 packages and **Broccoli, 250 g** costs RM4.50 with 6 packages. Use the on-sale broccoli batch.
- On the demonstration day create a **Pickup** window starting 1 hour from now and ending 2 hours from now, with capacity 2. Use Kuala Lumpur time. A meal-plan demo requires an eligible window that ends before the first meal, normally scheduled 6 hours after plan creation.
- For a planning demo, open both on-sale listings and record separate **Label date** values at least a week ahead, using only the prepared simulated label cards. Tick the confirmation for each. For recommendation without multi-day planning, the live prompt below uses expiry and pickup eligibility. Explain that the synthetic label cards make no real food claim.

## Demonstration sequence

| Show | Exact actions | Expected output |
|---|---|---|
| Merchant workspace | Sign in as the merchant. Open the Example Pantry dashboard, then the **Products**, **Listings**, **Pickup** and **Orders** tabs. | Store dashboard and scoped counts load. The listing shows physical, reserved and sellable stock separately. |
| Catalog authoring | **Products → New product**. Use “Demo broccoli, 300 g”, Greens category, 300 G and match canonical broccoli. Then **Listings → New listing** and select that product. Enter original RM8.00, sale RM5.00, stock 3, and future sale expiry 2 days from now. | The product is saved and the new batch starts off sale. Initially enter sale RM8.00 to show validation, then correct it to RM5.00. Activate only after the checkout scene, so the seeded basket comparison stays stable. |
| Reserve via recommendation | In the customer context open **Meals**, use “Dinner for two, RM20”, review the basket, add it to cart, choose the prepared slot and place the order. | The untouched baseline proposes the RM13.50 skillet basket. The order is placed once. At the store each line reserves one package and the slot books one place. |
| Settle the order | In **Orders**, find the new placed order and use **Mark ready**, then **Confirm collected** and confirm the dialog. Refresh customer order history. | Customer and merchant see Collected. Chicken stock is 3 and broccoli is 5, both with zero reserved. The slot retains one booking. |
| Demonstrate replay and ownership | Use the audited API evidence to show a second identical collection request. Explain that the UI hides the action after collection. Open the PostgreSQL before-and-after and ownership regression evidence. | Collection returns the same state with no second decrement. Foreign order and listing requests are concealed. |
| Cancel a separate order | Customer creates another checkout using the same slot. Cancel it before fulfillment and refresh the merchant view. | The new reservation and pickup place are released and the stock remains 3 and 5. A retry releases nothing more. |
| Show planning limits | Use confirmed label dates and the early pickup for a two-day plan. Then withdraw one confirmed date or demonstrate a hard allergy with insufficient evidence. | Eligible plans can use combined whole packages. A missing label date can block the plan and unknown allergen evidence does not authorize a restricted purchase. Keep the collected order intact. |

## Rehearsal checklist

Record the tested commit, client/device, time zone and synthetic accounts. Capture dashboard, listing stock and expiry, pickup capacity, and collected order. Capture an invalid form state if available. Keep real identity, tokens and operational records out of screenshots. Rehearse on the final presentation device and create a new demo database per presentation sequence.

To reproduce the settlement evidence, open `psql` on the disposable demo database and set `order_id` to the full UUID from the checkout API. Run this query after placement, after collection and after the collection retry.

```sql
SELECT o.status AS order_status, b.status AS booking_status,
       p.reserved AS pickup_booked, r.listing_id, i.on_hand,
       i.reserved AS stock_reserved, r.status AS reservation_status
FROM marketplace_order o
JOIN pickup_booking b ON b.order_id = o.id
JOIN pickup_slot p ON p.id = b.pickup_slot_id
JOIN stock_reservation r ON r.order_id = o.id
JOIN inventory i ON i.listing_id = r.listing_id
WHERE o.id = :'order_id'::uuid
ORDER BY r.listing_id;
```
