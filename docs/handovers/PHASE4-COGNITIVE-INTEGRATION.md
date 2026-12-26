# Phase 4 Cognitive integration handover

Owner Moayed Mohamed, `@Moayed8728`. Branch `feature/cognitive-phase4-integration` from main `3a9eb30`. This branch delivers independently testable Phase 4 increments. CORE-005 #47 is closed on GitHub. The approved decisions and exact wire/retention dependencies are indexed in the [Phase 4 contract baseline](../contracts/PHASE4.md).

## Implemented on the branch

- **Java and FastAPI recommendations.** The private `POST /internal/v1/recommendations` accepts the existing legacy and v2 shapes. It bounds request bytes and search, requires the service token and returns explicit clarification, infeasibility and v2 incomplete outcomes. Deterministic NLP supplies source spans. Symbolic rules validate canonical and confirmed substitution references, package search checks whole-package quantities, stock and single-store spend, and Mamdani ranking orders feasible results. No user identity travels in the request. The authoritative catalog adapter adds a pickup check using the earliest slot end with remaining capacity, matching checkout's requirement that each listing outlive the slot. Batch identities come from Merchant listings, with product IDs retained for canonical mapping.
- **Allergen alignment.** Elnamla's Phase 4 branch reported that unequal allergen strings could pass a complete declaration. The rule now requires known codes and clarification on unresolved vocabulary, including legacy `peanut`/`peanuts` disagreement and `prawn` without an approved code. Exact declared matches still block. This applies to both ingredient and product facts and uses the existing planning codes.
- **Independent verification and cart handoff.** Java matches v2 snapshot/restriction evidence and recomputes exact quantities, reference membership, prices, stock, expiry and confirmed budget on purchase-only candidates. Java's caller must supply independently confirmed constraints. This adapter does not yet verify pantry or substitution allocations and requires the caller to restrict it to the supported scope. The existing `BasketReceiver` produces a read-only quote and rechecks current prices and listing state. No public recommendation route or cart writer is registered in this branch.
- **Transient planning.** The Python planner searches bounded daily recipe combinations and reuses the package search across two or three meals. It allocates pantry lots by expiry, then available packages, and returns unused source quantities. It credits only sources with recorded expiry and storage evidence extending past the last meal. This conservatively excludes sources that might be usable on an earlier day or with another shopping trip. The planner carries uncooked quantities only; each day is one meal, at an explicit time, with common servings and one combined budget.
- **Repair and alternatives.** Pure functions run against fresh validated inputs. Repair prioritizes unchanged meals, then the fewest changed packages among baskets found, then cost. It reports changed lines/days, cost delta and constraint or source problems. Search caps or the reduced candidate space prevent a global minimum-change claim. What-if evaluates one explicit change to budget, servings, pantry use or a curated confirmed substitution. A minimum extra budget is reported only when the bounded search fully proves it for the validated source model. Source or evidence gaps produce clarification or an explicitly bounded result. These results do not mutate a saved plan, pantry, cart or order.
- **Adaptive policy.** The pure policy uses confirmed canonical ingredients in a feasible candidate as its context. Cold start is neutral. Explicit acceptance adds 1 and rejection subtracts 1. A correction subtracts 1 from the rejected ingredients and adds 1 to the chosen canonical replacement. Weights clip to `[-5, 5]`; the average normalizes to `[0, 1]`. If the request has explicit ingredient preferences, the learned input contributes one quarter of the fuzzy preference feature. There is no exploration or shared-model training. The update requires consent. Duplicate receipts, durable reset and account isolation belong to the future Java transaction.
- **Camera.** The private endpoint returns the accepted 503 problem after service authentication and declines to read the upload body. The hold remains tied to the [frozen CNN evidence](PHASE3-FINAL-DELIVERY.md) and the independent final-protocol gate. The fallback message directs manual entry. The Java upload, image validation and confirmation providers still require activation work. Manual entry does not produce an inference result.

The v2 private schema now references the existing validated Java snapshot field definitions. This aligns listings with the actual package projection and keeps the public and private paths. Examples live in [the Phase 4 recommendations fixture](../contracts/fixtures/phase4-recommendations.json). No database migrations or dependency changes are included.

## Verification and runtime evidence

| Check | Observed result |
|---|---|
| `.\mvnw.cmd -B -ntp clean verify` from `backend` with isolated PostgreSQL 17.10 on port 18431 and FastAPI on port 18432 | 230 tests passed before the Python allergen-rule follow-up. The integration test inserted pickup capacity in a rolled-back transaction, computed a MYR 13.50 basket from synthetic database offers, verified stock/cart state, and rejected the basket after a price increase. The follow-up fixture passed all 10 cases in `.\mvnw.cmd -B -ntp -Dtest=RecommendationClientTest test`. |
| `uv --directory ai-service run --locked pytest -q -rs tests ../scripts --ignore=../scripts/test_maven_bootstrap.py` | 338 passed, 8 optional dependency skips covering Pillow, PyTorch and scikit-learn. The earlier unfiltered Windows run reached four Linux bootstrap failures because Windows Python could not launch `sh`. |
| Allergen cases R7 from `scripts/responsible_ai_scenarios.py` at Administration revision `b3d8904` | Seven of seven independent development scenarios passed against this branch. The run selected the allergy scenarios only. |
| `docker run --rm --mount "type=bind,source=<checkout>,target=/src,readonly" -w /src python:3.12-slim python scripts/test_maven_bootstrap.py` | All four Linux bootstrap cases passed. |
| `flutter pub get --enforce-lockfile`, `flutter analyze`, `flutter test` from `mobile` | Lockfile resolved, analyzer clean, and 107 tests passed. |
| `docker compose config --quiet`, `docker compose up --build -d` with project `platera-phase4-check` and port 18434 | Isolated stack built and ran. `scripts/smoke_stack.py --origin http://127.0.0.1:18434 --exercise-failure` passed migrations, seed, readiness, outage and recovery. `scripts/validate_browse_contract.py --origin http://127.0.0.1:18434` passed browse, identity, authorization and CORS contract checks. |
| Private Compose service requests using the checked-in fixture | V2 returned HTTP 200 with `RECOMMENDED` and MYR 13.50. The disabled camera provider returned HTTP 503 `RECOGNITION_UNAVAILABLE`. |
| `git diff --check` | Passed. |

Local regression and integration results are development evidence. The lead owns PR creation and final-head Foundation and independent review acceptance. Permitted AI assistance contributed to contract reconciliation, implementation, tests and this handover. The human author reviews the branch and carries the disclosure into the assessed submission.

## Affected-owner handoff

| Owner | Integration input and outstanding decision |
|---|---|
| Qaid | Use the existing Business OpenAPI, v2 fixture, fallback problem and `BasketCandidate` projection. Public consumer enablement still needs the Java CUSTOMER route, a reviewed verified-constraint round trip, plan/snapshot ownership and explicit cart confirmation against fresh state. |
| Garrah | Review pickup slot and listing/package snapshot semantics, including stock depletion, price change and expiry cases in the tests. The planner requires authoritative storage facts through the final planned meal. Its source fixtures are synthetic. |
| Elnamla | The [Administration Phase 4 branch](https://github.com/Moayed8728/Platera/tree/feature/admin-phase4-responsible-ai) now provides proposed CUSTOMER matchers and consent rules off main. Review integration against that branch before opening public Cognitive routes. Pantry capability replay, owner-scoped storage, privacy lifecycle, recommendation feedback receipts and the independent CNN gate remain provider dependencies. |
| Moayed | Reserve Cognitive versions in the accepted Flyway ledger before writing migrations. Complete the reviewed public/provider DTOs, pantry/plan and preference transactions, safe model integration and the typed LangGraph dependency review. |

## Issue coverage

| Issue | Coverage | Remaining acceptance |
|---|---|---|
| #25 COG-006 | Partial | Private disabled gate and manual fallback only. Independent protocol and held-out acceptance, image mediation/validation and confirmation are pending. |
| #29 COG-010 | Partial | Transient repair and what-if are checked. Java saved-plan identity/version, automatic invocation on live changes, confirmed draft flow and a user-selected recipe alternative are pending. |
| #30 COG-011 | Partial | Transient multi-day conservation is checked. Pantry CRUD/consumption, durable plan store, deletion and PostgreSQL persistence regressions require an allocated schema and reviewed provider contract. |
| #31 COG-012 | Partial | Bounded adaptation is exercised in fuzzy ranking. Java consent receipts, replay, isolation, reset and deletion are pending. |
| #32 COG-013 | Partial | Typed Python orchestration exists for the private provider. LangGraph dependency approval and integration are pending. |
| #33 COG-003 | Partial | Private v2 wire and independent exact-purchase checks are implemented. Public Java validation and rollout, restricted pantry/substitution validation, structured unavailable response and fully live candidate ownership remain pending. |
| #37 MKT-004 | Coordination only | Qaid owns the Flutter integration. Use the checked-in fixtures while the provider is finalized. |
| #41 INT-001 | Partial | Private provider to read-only basket revalidation is covered. Qaid owns final end-to-end handoff/checkout and integration acceptance. |

The frozen ANN/DNN manifests withhold activation. The private provider uses canonical aliases and symbolic rules and does not claim neural matching. Phase 5 held-out and Phase 6 work were outside this branch.
