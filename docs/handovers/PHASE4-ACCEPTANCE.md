# Phase 4: security and responsible AI acceptance

For Moayed Mohamed (lead), Omar Qaid and Garrah Thabit. 27 December 2026. Tested on `main` `62a5af3`, which contains Moayed's `e343b00` (PR #110). Branch: `feature/admin-phase4-acceptance`. Refs #31, #33, #41, #42.

**Result:** the server side holds. No test let one customer read, change or detect another customer's data, and no meal or plan was offered when an allergy or diet could not be checked. **Phase 4 is not ready to be accepted as a whole:** the app cannot add pantry food yet, so the manual alternative to the camera does not work, and the human reviews below are open.

Tests, code reading and this text were prepared for Omar Elnamla with AI assistance (Claude Code). **This is not a human approval.**

## Findings reported earlier

| Finding | Status | Evidence |
|---|---|---|
| Dearer meal before the cheaper one | **Resolved** | `evaluation_smoke.py`: ranking 2 / 2, learning 40 / 40 and 5 / 5. Both failed before |
| A customer's own quotes run out | **Resolved** | The newest quote replaces that customer's oldest. `RecommendationAccessIntegrationTest` |
| One customer's use affects another | **Still reproducible** | Problems 2 and 3 |
| Deleted pantry food leaves a copy | **Resolved** | No row is left in the three pantry tables. `aRepeatedConsumptionCountsOnceAndDeletionLeavesNoCopy` |
| A plan cannot be deleted | **Resolved** | The plan and its drafts are gone. `aPlanNeedsConfirmationAndItsQuoteWorksOnlyForItsOwner` |
| Consent has no date | **Resolved** | `updated_at` is set. `feedbackNeedsConsentOwnershipAndTheRightVersionAndCountsOnce` |
| Preferences and plans are kept too long, no cleanup | **Resolved, except pantry food** | The hourly job deletes expired plans, snapshots, receipts and feedback of the right customer only. `expiredPrivateRowsAreDeletedAndCurrentOnesKept`. Pantry: problem 6 |
| Free text in preferences | **Resolved** | Refused with `400`, and not repeated in the answer or log |
| Feedback has no recommendation ID or version | **Resolved** | Another customer gets `404`, a wrong version `409` |
| Recipe details answer `403` | **Resolved** | `200` without an account, `404` for an unknown recipe. Pantry ingredient choices still need a customer |
| Photo time limit | **Needs more evidence** | The photo route makes no private call while recognition is off, so there is nothing to time. Test the 4-second limit when a recognition client exists |
| Android keeps a gallery photo; photo details are sent | **Still open** | `photo_source.dart` has not changed. Found by reading; not tried on a phone |

## Remaining problems

1. **The app cannot add pantry food (Omar Qaid).** This also breaks the camera's manual alternative. `ingredients()` in `cognitive_repository.dart` always fails, so no ingredient can be chosen and **Confirm and save** stays disabled. `addPantry` also omits `createCapabilityId`, which Java requires. Both providers exist: `GET /pantry/ingredients` and `POST /pantry/create-capabilities`. Found by reading the app; the Flutter tests use sample data.
2. **Many accounts can push out other customers' quotes (Moayed).** To reproduce: customer A gets a quote, then 64 other accounts get 32 quotes each. A's quote is gone, 10 minutes early. A then sees "not found" and has to ask again; no data is exposed. In the same way, after 4,096 customers in one minute the next customer gets `429` on the first request. Moayed's handover accepts the first limit for one Java instance; the lead should confirm both.
3. **The request limit can be avoided (Moayed).** In 100 requests, version 2 answered `200` 30 times and `429` 70 times. Without `contractVersion`, all 100 got `200`. `meal-plan-snapshots` and `pantry/create-capabilities` accepted 300 of 300, and each stores a row. Suggested: use the same limit for all of them.
4. **A plan cannot buy food in normal use (Garrah and Moayed).** Plans need a reviewed storage date for each listing. Nothing in the application writes `cognitive_listing_storage_evidence`; only tests do. The refusal is safe, but plans work only with food the customer already has.
5. **Allergens are still unknown for every product (Garrah and Moayed).** Merchants cannot declare them. PLATERA refuses correctly, but customers with an allergy get no meal. Also, the result and basket screens do not say that allergens were not checked when the customer mentions none (Omar Qaid).
6. **Unused pantry food is never deleted (Moayed and Omar Qaid).** After 90 days it is ignored but kept. The deletion waits for a notice to the customer.
7. **Photos on Android (Omar Qaid).** Problems 9 and 10 of the [responsible AI handover](PHASE4-RESPONSIBLE-AI.md). Fix them before recognition is switched on.

Problems 2 and 3 were measured with temporary tests that are not committed. Problem 1 blocks Phase 4 acceptance. Problems 2 and 3 should be fixed or accepted by the lead before release.

## Security tests of the new routes

All in `CognitiveAcceptanceIntegrationTest`: 11 tests over HTTP, with PostgreSQL and the running Python service.

| Requirement | Result |
|---|---|
| Pantry, plans and feedback of another customer | The same `404` as for an invented ID, for reading, changing, deleting and confirming |
| Another customer's snapshot, pantry item or create capability | Refused |
| Preferences of another customer | One customer's reset does not touch another's learning |
| Withdrawal and reset | Learning and feedback are deleted. An old recommendation or key cannot bring them back |
| Repeated consumption and feedback | Counted once. The same key with other content gets `409` |
| Confirming a plan | Needs `userConfirmed: true`, a key and the owner. The cart does not change |
| Recommendation or plan to cart | Only the owner's account can import the quote |
| Changed password, disabled account, administrator | `401`, `401` and `403` on every private route |
| Private input | Not repeated in answers or in the log; answers are not cached |
| Photos | Java never reads one while recognition is off (`RecommendationAccessIntegrationTest`). A pantry item marked as coming from the camera gets `503` |

## Merchant safety

| Check | Result |
|---|---|
| Allergy or diet in a meal request | A question, never a meal |
| Allergy or diet in a plan | `NEEDS_CLARIFICATION`; no plan and no allergy code is stored |
| The same plan without the restriction | Works, so the refusal is caused by the missing evidence |
| Listing without a storage date | Not used in a plan |

## Android evidence

The four screenshots show an RM13.50 recommendation, the basket, the placed order and the collected order. Prices and items agree, and no private data is visible. They do not show the pantry, plans, consent, the camera or an allergy. The merchant steps were done through the API. This branch was not run on a phone or emulator.

## Phase 5 readiness

**Not ready:** the rules are written, but nobody has accepted them. `final_test_gate.py` keeps both tests closed, and no protected test was run or opened.

| Still needed | Who |
|---|---|
| Accept the protocol, each with the checksum that the gate shows | Omar Elnamla and Moayed |
| Name the frozen matching data, model folders, unknown-photo list and result files | Moayed |
| Confirm the six-class split and the onion and chilli pool personally | Omar Elnamla |
| Allow the Phase 5 run | Moayed |

| Protected data | Result |
|---|---|
| `protected_data_check.py` | 42 / 42: no leakage, checksums match, no test scored, every model withheld |
| `verify_model_evidence.py` | 24 / 24 |
| Not checked | The photo files, near-duplicates and reviewed labels, which are outside Git |

## Checks

| Check | Result |
|---|---|
| Java, with PostgreSQL 17.10 and the Python service | 328 passed, 0 skipped |
| `pytest` in `ai-service` | 311 passed |
| `pytest scripts/tests` | 86 passed, 8 skipped (image libraries not installed) |
| Flutter 3.47.9 | 142 passed |
| `responsible_ai_scenarios.py` | 27 / 27, 38 / 38, 37 / 37 |

Not run: Docker Compose, a phone or emulator, and GitHub CI, which starts with a pull request. This branch adds tests and documents only.

## Reviews

| Review | Prepared | Human decision |
|---|---|---|
| Security of quotes and cart | With AI assistance | **Open:** Omar Elnamla |
| Recipe route open to everyone | With AI assistance | **Open:** Omar Elnamla and Moayed |
| Camera and consent text | With AI assistance | **Open:** Omar Elnamla |
| `feature/admin-phase4-responsible-ai` (merged in PR #107) and this branch | — | **Open:** a person other than Omar Elnamla |
| Problems 2 and 3: fix or accept | — | **Open:** Moayed |

## Issues

All four stay open.

| Issue | Now covered | Remaining |
|---|---|---|
| #31 Preferences | Consent, learning, reset and isolation over HTTP | App connection; human review |
| #33 Java workflows | Ownership and privacy of every live route | Problems 3 to 5; photo provider |
| #41 Checkout and basket | Quotes from recommendations and plans reach only the owner's cart | Joint live run by the team; human security approval |
| #42 Evaluation | Data intact, gate closed | Accepted protocol and the Phase 5 run |

**Follow-up needed:** one change by Omar Qaid for problem 1, and one by Moayed for problems 2 and 3 if they are not accepted.
