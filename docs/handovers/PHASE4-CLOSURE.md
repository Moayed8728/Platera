# Phase 4 closure report

27 December 2026. Prepared by Omar Qaid, who reports that the project lead, Moayed Mohamed, authorized them to coordinate closure and fix acceptance-blocking defects in all four modules. Omar Qaid also reports that all team members agreed. The authorization ends when Phase 4 closes.

Branch `fix/phase4-closure`, based on main `ff49d66` (PR #114). Refs #29, #30, #33, #37, #41.

**Result:** both known defects are fixed and tested. **The acceptance tag is not recommended yet.** What remains needs people or an Android device, and is listed under [Open before the tag](#open-before-the-tag).

## Defects fixed

### 1. Adding pantry food from a browser returned 403

`POST /api/v1/pantry/create-capabilities` fell under the browser rule for `/api/v1/pantry/*`, which has no POST. It now has its own rule, for POST only. The rule exists only in the `dev` profile and still allows only the two local addresses. Sign-in and customer role checks are unchanged. Tests confirm that POST on a pantry item and DELETE on the new path are still refused.

### 2. A plan could not buy food

The planner correctly refuses a listing without a reviewed storage date, but no part of the application could enter one. The store can now do it:

- In the listing form, the merchant enters the date printed on the label and confirms having read it and stored the packages as the label says. The app does not suggest the "Sell until" date.
- `PUT` and `DELETE /api/v1/merchant/stores/{storeId}/listings/{listingId}/storage-evidence` work only for the approved owner of the listing. Another store's listing gives 404. A past date or a missing confirmation gives 400.
- The date is withdrawn when packages are added or "Sell until" changes, because the food may be another batch.
- Who confirmed the label is stored with the date and not shown in any API.
- The planner rules did not change. A missing date, or one before the last meal, still refuses the plan.

No migration was needed: the V13 table already existed.

**To confirm in review (Garrah and Moayed):** the store's own label check counts as the review of a storage date. No second person checks it. If the team wants one, the date must wait for an administrator, which needs a migration.

**Known limit:** a plan quote that was already issued stays usable for up to 10 minutes after a store withdraws the date.

## Evidence

| Requirement | Evidence | State |
|---|---|---|
| Recommendation, cart, checkout, collection, repeated collection | [Live Cognitive handover](PHASE4-LIVE-COGNITIVE.md) with Android screenshots, [Merchant acceptance](PHASE4-MERCHANT-ACCEPTANCE.md) | Verified earlier |
| Stock and pickup booking after collection and cancellation | [Merchant acceptance](PHASE4-MERCHANT-ACCEPTANCE.md) | Verified earlier |
| Pantry, planning, repair, what-if, confirmation replay | [Final follow-up](PHASE4-FINAL-ACCEPTANCE.md), [customer handover](MKT-004-CUSTOMER-COGNITIVE.md) | Verified earlier |
| Feedback, withdrawal, reset, isolation between customers | [Security acceptance](PHASE4-ACCEPTANCE.md) | Verified earlier |
| Pantry from a browser on another address | Chrome from `localhost:7357`: capability and item both 201 | Verified now |
| Plan with purchased food | Chrome: refused, two label dates entered in the Merchant screen, plan of RM27.00, basket in the cart. [Screenshots](../evidence/phase4-closure-label-date-plan.jpg) | Verified now |
| The same path as an automated test, with no inserted evidence rows | `aPlanBuysFoodOnlyWhileTheStoreHasConfirmedItsLabelDate` | Verified now |

| Check on this branch | Result |
|---|---|
| Java, PostgreSQL 17.10 and the live private service | 336 passed, 0 skipped |
| Flutter tests; analysis and format | 169 passed; clean |
| Python | Not repeated: no Python file changed since 312 passed on `a89a8e4` |
| GitHub Foundation | Passed on main `ff49d66`. Not run on this branch, because it starts with a pull request |

## Open before the tag

| # | Requirement | Who |
|---|---|---|
| 1 | Review and merge this branch with the four Foundation jobs passing. The browser rule needs Omar Elnamla, the storage date rule Garrah and Moayed | Reviewers, lead |
| 2 | Android run of the AI screens that have only Chrome evidence: pantry, planner, repair, what-if, feedback, and the camera's permission prompt and manual fallback. Also check on Android that no photo copy stays in the app cache | Omar Qaid |
| 3 | The joint run for #41, witnessed and signed by each person | Moayed, Omar Qaid, Garrah |
| 4 | Independent review of PRs #105 to #109, #111, #113 and #114. GitHub shows no review on them. PRs #110 and #112 have approvals | Affected owners |
| 5 | Human confirmation of the security, camera, consent and pantry notice texts in the [security acceptance](PHASE4-ACCEPTANCE.md) | Omar Elnamla |
| 6 | Fix or accept two request limit findings: many accounts can push out another customer's quote, and some routes have no limit (problems 2 and 3 there) | Moayed |
| 7 | Fix or defer the saved-plan substitution. It waits for the V15 migration decision | Moayed |

A general statement that everyone agrees does not replace items 3 to 5. Each reviewer should record their own decision on GitHub or in the named document.

## Accepted limits, not defects

- Allergies and diets are always refused, because no product has a checked declaration. The app says so.
- Photo recognition stays off until Phase 5 accepts it. Manual entry works.
- The protected evaluation was not opened or run.
- Unused pantry food is ignored after 90 days but not deleted. The customer notice now exists, so Moayed can add the deletion.

## Recommendation

Tag Phase 4 only when items 1 to 7 are recorded as done or explicitly accepted by the responsible person. No tag was created.

AI assistance was used for code, tests and this report. The named people remain responsible for review and for the course disclosure.
