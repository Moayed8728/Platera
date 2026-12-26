# Phase 4 quote, workflow and storage handover

Owner Moayed Mohamed. Branch `feature/cognitive-phase4-persistence-prep` from main `58177a1`. On 27 December 2026 the lead reported affected-owner approval of the Phase 4 proposal, reservations and LangGraph dependency. This is the lead's account of the decision. Normal affected-owner and independent PR review remains due. Existing Phase 4 PRs #100, #102 and #103 are the baseline.

## Runtime and persistence

Verified v2 recommendations now issue an optional owner-scoped `cartQuote` containing an opaque receipt ID, transient plan ID and initial version, the recommendation snapshot ID, listing IDs, package counts, per-package MYR price, total and expiry. The Java receipt also keeps product, ingredient and package facts for Qaid's transactional read. The earlier of ten minutes and selected listing expiry governs access. Receipts are bounded to 2,048 per process and 32 per customer, pruned on use, and lost on process restart. Legacy recommendation replies retain their existing shape. A full receipt store returns the informational recommendation for refresh. Qaid's cart revision and explicit confirmation request is specified in the [quote contract](../contracts/CART_QUOTE_PROPOSAL.md). Marketplace owns cart mutation and its checkout checks.

The [Flyway ledger](../DATABASE.md#migration-coordination-and-ledger) records V12 pantry, V13 plans and V14 preferences in that order. The reservations take effect on merge. The repository protocol requires that merge before versioned SQL. Three JDBC providers are exercised against disposable PostgreSQL schemas in test resources. They have no public routes on this branch.

| Issue | Implemented | Remaining |
|---|---|---|
| #33, #37, #41 | Authenticated v2 quote issuance, owner-scoped Java lookup, expiry, exact per-line prices, schema and fixtures | Qaid's price-checked cart transaction, revision precondition and Flutter confirmation. Review continued suitability of single-instance receipt storage before any multi-instance deployment. |
| #30 | Pantry capability issuance, owner-scoped create/list/get/correct/delete, canonical quantity/unit validation, optimistic versioning and atomic idempotent consumption against PostgreSQL | Merge V12 allocation, add the reviewed migration and retention cleanup, activate the HTTP provider with the accepted capability contract, and connect independently verified pantry contributions to recommendations and planning. Camera-origin input remains gated. |
| #29, #30 | Saved plan identity and revisions, durable proposals and selected drafts against PostgreSQL, persisted hard allergy/diet codes, explicit fresh-verifier confirmation hook. LangGraph invokes the existing multi-day, repair and what-if algorithms. | V13 migration and lifecycle jobs, public saved-plan providers, authoritative workflow snapshot and checkout-basket serialization, automatic repair trigger and fresh Java validation adapter. The current draft wire needs explicit meal times and source storage validity to supply the planner's required inputs. |
| #31 | PostgreSQL consent, isolation, neutral reads, generation-fenced reset and withdrawal, expiring idempotent feedback and persistence of bounded policy results. The workflow calls the existing Python learning policy. | V14 migration and retention jobs, approved Java-to-policy bridge, independently validated feedback receipts, public preference API and ranking input wiring. |
| #32 | LangGraph 1.3.6 is locked. Typed nodes route interpretation, clarification, recommendation, planning, repair, alternatives and learning. The private recommendation endpoint uses the graph. Other routes run through the typed graph in development tests. | Review dependencies and private structured planning/feedback adapters as their providers activate. |

The graph has acyclic transitions, a recursion limit of six, deterministic node paths, no checkpointer or database, and tracing disabled per invocation. Algorithm-level time and state limits remain in the existing search and planner. The graph API follows the [LangGraph StateGraph documentation](https://docs.langchain.com/oss/python/langgraph/use-graph-api).

## Withheld neural models

| Issue | Current artifact and status | Outstanding acceptance and development |
|---|---|---|
| #24 ANN/DNN | `ai-service/models/matching-v0.1/experiment/ann.json` and `dnn.json`, with corresponding `.pt` checkpoints and checksums in their manifest. Both CPU exports were smoke-tested with a synthetic mention. `WITHHELD`. | Independent acceptance of adjudicated labels and split provenance, signed Phase 5 held-out replay with matched baselines and precision/recall/F1, confusion, misleading-name cases and latency. Production wiring still needs to keep neural proposals behind symbolic validation. |
| #25 CNN | `ai-service/models/cnn-mendeley-known-v1/cnn.pt` with `cnn-ood-gate-v3/ood-gate-v3-review-manifest.json` and its frozen floor. Checkpoint and gate links verified. `WITHHELD`, public manual entry remains available. | Elnamla and the lead sign the final protocol and independently accept protected known/OOD results, including the approved 5% unknown-scene cap. Capture sessions remain unverified. The enabled Java image validation, private inference timeout and confirmed addition flow remain development and review work. |

The final protocol signatures and result records remain open. No Phase 5 scores, threshold changes or model enablement are part of this increment.

## Checks

- `.\mvnw.cmd -B -ntp clean verify` with PostgreSQL 17.10 on port 18461 and private FastAPI on port 18462 passed 289 tests, with zero skipped. The signed-in integration test verifies issued quote prices and owner isolation. PostgreSQL store tests exercise the disposable schemas.
- The final focused Maven run `-Dtest=PantryStorePostgresTest,MealPlanStorePostgresTest,PreferenceStorePostgresTest,RecommendationQuotesTest,PhaseTwoSnapshotIntegrationTest test` passed nine cases, including quote expiry and the known-expiry pantry projection.
- `uv --directory ai-service run --locked pytest -q` passed 308 tests.
- `docker compose config --quiet`, `docker compose up --build -d`, and `uv --directory ai-service run --locked python ../scripts/smoke_stack.py --origin http://127.0.0.1:18464 --exercise-failure` passed on isolated project `platera-phase4-next-check`. A local signed-in HTTP call issued MYR 13.50 with two line prices, plan version, snapshot and expiry using a synthetic pickup slot in that project's database.
- `uv --directory ai-service run --locked python ../scripts/verify_model_evidence.py` passed all 24 checks. The verifier reads frozen evidence and hashes.
- `git diff --check` passed.

## Delivery

All listed issues remain partial. No Marketplace, Merchant, Administration or Flutter implementation is changed by this branch. The lead owns PR creation, review coordination and final-head Foundation acceptance. Permitted AI assistance contributed to implementation and development verification.
