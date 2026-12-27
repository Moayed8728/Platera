# Phase 5 Merchant evaluation

Garrah Thabit · baseline `1bb8c88` (PR #117) · Refs #27, #29, #30, #41, #42.

## Dataset for Moayed and Omar Qaid

Use [merchant-evaluation.v1.json](../../backend/src/test/resources/merchant/scenarios/merchant-evaluation.v1.json) for synthetic development experiments. Its two stores share an owner, but every basket is limited to one store. It contains 9 product variants, 11 distinct listing batches and 2 pickup slots at a fixed UTC reference time. Seven variants have canonical ingredient mappings. The two unmapped variants include a misleading name. Listings use whole packages in G, ML or EACH. The exhaustive cases intentionally use grams only.

`MER5-S00` is the baseline Java-to-Cognitive offer list. Apply the removals and upserts of each later version directly to that baseline, keyed by listing UUID, then sort by UUID. The versions were captured cumulatively after the named stock, price, expiry, activity, package availability and pickup changes. Baseline stock includes unavailable listings. The offer versions include only purchasable listings. Pickup capacity is separate from stock, and a listing’s UUID identifies its batch even when it shares a product UUID with another listing.

`MER5-Q01`–`Q10` give exact feasible minima or a null minimum for an infeasible basket. For example, Q01 uses the two 500 g chicken batches once each and two broccoli packages for RM23.10. Q04 would fit RM22.10 only if it combined stock across stores. Q07 rejects the listing expiring exactly at the reference time and recalculates the minimum from the remaining variant. The test checks exact package witnesses against stock, unit, ingredient demand, expiry and price, and enumerates all in-stock integer combinations per store for an independent minimum.

The two-day cases aggregate demand before buying packages. P01 needs 600 g chicken and 250 g broccoli across both meals. Two chicken packages and one shared broccoli package cost RM20.60. P02 exceeds the stock of eligible broccoli even though either day fits alone. P03 places the second meal exactly at the synthetic label deadline and is infeasible. The fixture checks that the cutoff is strictly later than the meal and that pickup is available at the snapshot. Future availability is outside the assumptions.

The catalog retains the existing conditional broccoli-to-cauliflower candidate. Q09 proves the alternative package is available after the recount. Application of that candidate still requires the exact recipe condition and customer approval. The Phase 4 closure report already records the Android consent and persistence walkthrough.

Four listing storage records simulate label dates and review timestamps. They carry an explicit synthetic source, with no verified real-product declarations or temperature/handling instructions. All allergen evidence remains `UNKNOWN`. Storage evidence is separate from offer expiry. The live regression suite includes refusal when an allergy cannot be verified and checks that withdrawing a label date removes planning eligibility.

## Commerce and metrics

The [machine-readable results](PHASE5-MERCHANT-RESULTS.json) capture PostgreSQL counters for cancellation and replay, collection and replay, limited-stock contention, pickup contention and duplicate checkout. A run uses real Spring API transactions on disposable PostgreSQL. The live private-service checkout regression separately tests recommendation → quote → cart → pickup, stale price/expiry/stock rejection, and one-time reservation and settlement. Timing samples measure elapsed API operations and whole request races on one local machine.

| Case | Before checkout | After checkout or concurrent requests | After settlement and retry |
|---|---|---|---|
| T01 cancel | 5 on hand, 0 reserved, 0 pickup | 5 on hand, 2 reserved, 1 pickup | 5 on hand, 0 reserved, 0 pickup |
| T02 collect | 4 on hand, 0 reserved, 0 pickup | 4 on hand, 3 reserved, 1 pickup | 1 on hand, 0 reserved, 1 pickup |
| T03 stock contention | 3 on hand, 0 reserved, 0 pickup | 3 on hand, 3 reserved, 3 pickup. 3 of 10 requests placed orders. | |
| T04 pickup contention | 100 on hand, 0 reserved, 0 pickup | 100 on hand, 2 reserved, 2 pickup. 2 of 8 requests placed orders. | |
| T05 duplicate checkout | 5 on hand, 0 reserved, 0 pickup | 5 on hand, 2 reserved, 1 pickup. 1 of 5 identical requests placed an order. | |

The exhaustive check agreed with all 13 expected outcomes. All 6 feasible witnesses met stock, expiry, price and quantity constraints, and the remaining 7 cases had no feasible combination. These are fixture results for the declared cases. Mapping coverage is 7 of 9 synthetic variants.

The live Cognitive probe used the same recipe and prompt against all seven versions. The first four totals were RM11.00, RM12.10, RM13.70 and RM13.70. S04 and S05 returned `AUTHORITATIVE_EVIDENCE_REQUIRED` with empty results. S06 returned `NO_FEASIBLE_RECIPE` with empty results. The focused Java run passed 46 tests and the full backend run passed 344, with zero skips. The full run regenerated the fixture in memory and matched the committed content.

## Reproduction

Start isolated PostgreSQL 17 and the locked, loopback Cognitive service using the [Foundation backend job](../../.github/workflows/foundation.yml) settings. Point the five `PLATERA_TEST_DB_*` and `PLATERA_TEST_COGNITIVE_*` variables at those disposable services. From `backend` in PowerShell:

```powershell
.\mvnw.cmd -B -ntp '-Dtest=MerchantScenarioFixturesTest,MerchantCheckoutIntegrationTest,MerchantCatalogIntegrationTest,CognitivePersistenceIntegrationTest,CognitiveBasketCheckoutIntegrationTest,BasketImportIntegrationTest' '-Dplatera.measureMerchantEvaluation=true' '-Dplatera.probeMerchantEvaluation=true' test
.\mvnw.cmd -B -ntp '-Dplatera.measureMerchantEvaluation=true' '-Dplatera.probeMerchantEvaluation=true' clean verify
Get-FileHash src/test/resources/merchant/scenarios/merchant-evaluation.v1.json -Algorithm SHA256
```

Use `-Dplatera.writeMerchantEvaluation=true` with the focused command to regenerate the fixture. Compare bytes against the recorded SHA-256 after generation. Commerce measurements are emitted as JSON lines prefixed `MERCHANT_EVALUATION `. PostgreSQL fixture writes run in rollback-only test transactions or disposable test databases.

From `ai-service`, the focused Python regressions passed 74 tests using the locked environment.

```powershell
uv run --locked pytest -q tests/test_search.py tests/test_phase4_recommendation.py tests/test_phase4_planning.py tests/test_knowledge.py tests/test_basket_contract.py
```

## Ownership and acceptance

Moayed can import the snapshot versions and case IDs into the search or repair harness after reviewing the scope and fixture version. Qaid can replay the commerce cases against Marketplace and independently compare the recorded counts. The IDs are proposed for shared adoption. #27, #29, #30, #41 and #42 are partially supported by this packet. Integrated comparisons, joint acceptance and protected evaluations follow the existing owner and approval workflow. The final Phase 4 repository report still records missing personal acceptance evidence. The supplied Phase 4 acceptance direction was used to proceed with this isolated assignment.

Permitted AI assistance supported the test fixtures, review of the independent expected outcomes, execution and handover. The lead owns the PR, independent review and final Foundation acceptance.
