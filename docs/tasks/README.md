# Task index and preserved foundation backlog

Current additions and full task definitions are in [V3 backlog](V3.md). Existing IDs and closed GitHub issues are preserved. MER-001/COG-004/ADM-001 foundations are merged; do not restart their first-task prompts. Use current status/acceptance and the next V3 task. The old rows below retain original task scope; V3 splits supersede their broad implementation sequencing.

Current delivery policy (21 December): implementers and their agents test, commit and push a scoped branch, then hand its name/link, commit, related issues and full/partial acceptance to the lead. Agents stop there. The human lead handles PRs, reviewers, merging and issue/milestone closure. Any older PR/merge instruction below describes the human integration stage and does not authorize an agent to manage it.

Each task ID is a project identifier. See [Phase 2 issue links and assignments](../PHASE_2.md). Shared file or schema changes require a scoped approval. Deliverables include implementation and reproducible evidence for each acceptance criterion.

## Core and integration

| Task | Owner and priority | Objective and scope | Dependencies | Acceptance and tests | Risk |
|---|---|---|---|---|---|
| CORE-001 | Moayed, P0 | Shared foundation, docs, verification, verified GitHub settings and approved platform scope | Owner decision for remote, course policy and proposal | Three app checks, Compose outage smoke, architecture and ownership docs, reviewer-confirmed remote checks after publication | Academic approvals and repository visibility |
| INT-001 | Omar Qaid, P0 | Integrate Marketplace checkout, Merchant reservation and fulfillment, Java-owned transaction, end-to-end fixtures | ADM-001, MER-002, MKT-002, COG-003 | Concurrent orders never oversell. Retry returns same order. Cancellation and collection adjust stock once. PostgreSQL integration tests | Price and stock changes mid-checkout |
| EVAL-001 | Moayed, P0 | Run baseline and candidate evaluation. Scope cognitive tests, `docs/evaluation/`, scripts and evaluation report | COG-002 for offline results; COG-003 and INT-001 for E2E | Versioned predictions, denominators, failures, fairness slices and timing with replayable commands | Leakage or small benchmark representation |
| QA-001 | Team, P0 | Run functional, security, reliability and usability checks; implementation fixes by owner | INT-001, ADM-002 | Invalid inputs, cross-role access, dependency failure and Android E2E evidence | Uncaught semantic integration faults |
| QA-002 | Moayed and team, P0 | Prepare prototype release, report, disclosures, logs, slides and rehearsal | EVAL-001, QA-001 and confirmed submission rules | Reproducible tag, result provenance, live normal and edge case demo, four speakers | Reproducibility and assessment deadlines |

## Cognitive

| Task | Owner and priority | Objective and scope | Dependencies | Acceptance and tests | Risk |
|---|---|---|---|---|---|
| COG-001 | Moayed, P0 | Extract budget, servings, exclusions and preferences. `ai-service/app/`, `ai-service/tests/`, cognitive module docs | CORE-001 local foundation | Deterministic parsed fields on annotated prompts, invalid input and ambiguity tests; report missing fields explicitly | Normalisation and conflicting constraints |
| COG-002 | Moayed, P0 | Recipe representation, reverse discovery, exact/fuzzy matching, substitutions, optimisation and ranking. Cognitive-owned backend/Python/test paths | COG-001, reviewed MER-001 snapshot shape | Compare exact baseline. Enforce quantity, dietary, expiry, availability and budget rules. Deterministic explanation evidence | False matches and unsafe inference |
| COG-003 | Moayed, P0 | Java recommendations and response verification; Omar Qaid implements Flutter assistant/basket interfaces through MKT-004. Cognitive-owned files and coordinated contract | COG-002, ADM-001, MER-001, MKT-002 | IDs and totals revalidated, 503 fallback, no reservation, valid basket handoff in integration test | Stale catalog and dependency loss |

| COG-004 | Moayed, P0 | Phase 2 recipe and ingredient knowledge, private typed snapshots and transport. Cognitive Java, Python, tests and Flutter feature DTOs | CORE-002; MER-001 before applying V3 on shared environments | Deterministic curated fixtures, typed cross-language payloads, invalid request and timeout tests | Snapshot compatibility and migration order |

## Marketplace

| Task | Owner and priority | Objective and scope | Dependencies | Acceptance and tests | Risk |
|---|---|---|---|---|---|
| MKT-001 | Omar Qaid, P0 | Browse list/detail, cart and order foundation models/invariants, pickup and Cognitive basket receiving contracts, customer navigation and tests. [Recovery scope decision](../PHASE_2_RECOVERY.md) and GitHub #5 control | CORE-001, MER-001 for live catalog; ADM-001 for integrated identity/security | Working customer routes; loading/empty/failure/products; deterministic paging/filter/sort; one-store whole-package immutable models; validated read-only handoffs; no inventory persistence or checkout writers | Catalog projection drift and stale basket values |
| MKT-002 | Omar Qaid, P0 | Build one-store cart, checkout and history with approved Merchant interface. Marketplace-owned files and reviewed migrations | MKT-001, ADM-001, MER-002 | Enforce ownership, package counts, current pricing and idempotency; surface pickup and cancellation rules in tests | Concurrent checkout and duplicate requests |

## Merchant

| Task | Owner and priority | Objective and scope | Dependencies | Acceptance and tests | Risk |
|---|---|---|---|---|---|
| MER-001 | Garrah Thabit, P0 | Available-listing query and store projection. Merchant Java, Flutter feature, mirrored tests and module docs | CORE-001 schema, coordinated public and Java snapshot review | Only active, unexpired listings with available packages; UTC/decimal/unit mapping verified using Postgres and fixed time | Expiry boundary and availability races |
| MER-002 | Garrah Thabit, P0 | Owned listing edits, capacity, reservation/release/collection and incoming orders. Merchant scope and approved migrations | MER-001, ADM-001, shared order lifecycle review | Ownership and overbooking tests, atomic inventory mutations and one window per reservation | Order-state orchestration and deadlocks |

## Administration

| Task | Owner and priority | Objective and scope | Dependencies | Acceptance and tests | Risk |
|---|---|---|---|---|---|
| ADM-001 | Omar Elnamla, P0 | Customer signup, password hashing, JWT login, profile and role checks. Admin Java/Flutter/tests/docs plus coordinated core security and Flyway | CORE-001 and reviewed auth contract | Server-assigned role, hashed password, token expiry and signature tests, rejected unauthorized roles, safe Flutter session and logout | Trusting forged claims or storing tokens insecurely |
| ADM-002 | Omar Elnamla, P1 | Merchant approval, listing moderation, audit and admin UI. Admin-owned files and approved read models | ADM-001, MER-001 and review of privileged permissions | Admin-only decisions, dual-owner catalog visibility tests, audited moderation and minimal reporting | Bypass via merchant edits |

## Exact first-task prompts

**Moayed Mohamed**

> I am Moayed Mohamed, cognitive owner. Execute COG-001 from docs/tasks/README.md. Read AGENTS.md and the cognitive module, contracts, requirements and evaluation plan. Build deterministic request-field extraction with labelled fixtures for budget, servings, ingredients and ambiguity. Stay in ai-service/app, ai-service/tests and cognitive documentation. Use the existing project workflow and authorized task-scoped terminal and Git operations. Verify acceptance and report actual results. Coordinate any contract change and hand the tested, pushed branch, related issue IDs and actual results to the project lead. The agent stops at handoff.

**Omar Qaid**

> I am Omar Qaid, marketplace owner. Execute MKT-001 from docs/tasks/README.md. Read AGENTS.md, marketplace docs and candidate catalog contract. Build browse list and detail against a deterministic catalog test double pending MER-001. Keep changes in the Marketplace Java and Flutter features, matching tests and module docs. Cover loading, empty, failure and product/filter states. Use routine task-scoped terminal and Git operations, report actual test results and hand the tested, pushed branch, related issue IDs and actual results to the project lead. The agent stops at handoff.

**Garrah Thabit — Merchant**

> I am Garrah Thabit, active Merchant owner. Execute MER-001 from docs/tasks/README.md. Read AGENTS.md, database, merchant docs and catalog contract. Coordinate catalogue projection fields with Marketplace and Cognitive, then implement an available-listing projection against the seeded schema with expiry, availability, UTC and decimal tests. Limit changes to Merchant Java and Flutter features, tests and module docs. Use routine task-scoped terminal and Git operations, report actual tests and hand the tested, pushed branch, related issue IDs and actual results to the project lead. The agent stops at handoff.

**Omar Elnamla**

> I am Omar Elnamla, administration owner. Execute ADM-001 from docs/tasks/README.md. Read AGENTS.md, administration docs, database and candidate auth contract. Review role and JWT rules with the lead, then implement signup, hashed credentials, login, verified profile and Flutter token lifecycle. Stay in Administration Java and Flutter features, matching tests and module docs. Coordinate core security, routing and Flyway changes before editing shared paths. Use routine task-scoped terminal and Git operations, verify the security checks and hand the tested, pushed branch, related issue IDs and actual results to the project lead. The agent stops at handoff.
