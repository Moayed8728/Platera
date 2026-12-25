# MKT-002 follow-ups from the ADM-003 handovers

Owners: Omar Qaid (Marketplace) and Garrah Thabit (Merchant). Implemented on Garrah's account (`GARRAH-10`) with Claude Code assistance. Related: MKT-002 #34, INT-001 #41, ADM-003 #39.

Approval: on 25 December 2026 Garrah reported that he and Qaid agreed to have these items done here. This is owner-reported, not a GitHub review, so **Qaid confirms in review**.

## Delivered

- **Checkout patch** (`MarketplaceCheckoutService.lockCustomer`), applied exactly as Omar Elnamla wrote it in [ADM-003-ORDER-COUNTS](ADM-003-ORDER-COUNTS.md#for-omar-qaid-two-checkout-bugs-are-on-main). The account row is locked with `FOR NO KEY UPDATE` only while the account is still an active customer. Otherwise the request gets `401 UNAUTHENTICATED`. This also applies to `cancelOrder`, which uses the same method.
- **Regression tests** in `merchant/reservation/MerchantCheckoutIntegrationTest`, run through the real checkout:
  - `aCustomerDisabledWhileCheckoutWaitsGetsNoOrder`: an administrator's disable holds the account row while checkout arrives. Checkout returns `401`, no order is created and no stock is held.
  - `aCustomerCanStartANewCheckoutWhileAnotherIsBeingPlaced`: in 8 rounds, a checkout and a new checkout intent for the same customer run together, and both return `201`.
  - Against the unpatched `main` code, both tests fail: the disabled customer still gets an order (`201`), and the parallel checkout deadlocks (`503`).
- **Customer account link**: a "Your account" button next to **Sign out** in `features/marketplace/presentation/marketplace_screens.dart`, which opens `AccountScreen`. A widget test covers it. The merchant link was already merged in #81.

## Checks

- `./mvnw -B -ntp clean verify`: **BUILD SUCCESS, 216 run, 0 failures, 7 skipped** (the usual external-service skips).
- `flutter analyze`: no issues. `flutter test`: **90 passed**.

## Not done here

- Whether Qaid will be the second labeller is his own decision.
- The 43-ingredient review needs Garrah's own answers. Annotation rules forbid an AI choosing the labels. A blank sheet is ready on Garrah's machine.
