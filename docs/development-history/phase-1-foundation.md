# Phase 1: Foundation

**Dates:** 15–16 December 2026 · **State:** complete · [Index](MASTER-INDEX.md) · Next: [Phase 2](phase-2-marketplace-foundation.md)

The foundation report calls this work "Phase 0 and Phase 1". There is no separate Phase 0 record.

## 1. Objectives

Give four people a base they could build on at the same time: three applications that talk to each other, a database, shared rules for contracts and ownership, and automatic checks.

## 2. Implemented features

- Java API with a public health check, PostgreSQL and a private Python service, started together with Docker Compose.
- An authenticated call from Java to Python. If Python stops, Java reports "not ready" (503) and recovers when it returns.
- A Flutter app with a connection check, on Android and later in Chrome (PR [#1](https://github.com/Moayed8728/Platera/pull/1)).
- First database migration (V1): users, stores, ingredients, products, listings, inventory and recipes, with made-up Johor Bahru data.
- Draft API contracts, a task list, ownership rules and a CI workflow with four jobs.

No customer, merchant or admin feature existed yet.

## 3. Technologies and concepts introduced

| Technology | Role |
|---|---|
| Flutter / Dart | Mobile app |
| Java 21, Spring Boot, Spring Security, JPA | Main backend |
| PostgreSQL 17, Flyway | Database and versioned schema changes |
| Python 3.12, FastAPI | Private AI service |
| Docker Compose, GitHub Actions | Local stack and automatic checks |

Concepts: [modular monolith](CONCEPTS.md#modular-monolith), [migration](CONCEPTS.md#database-migration), [fail closed](CONCEPTS.md#fail-closed), [contract first](CONCEPTS.md#contract-first).

## 4. Algorithms and architectural decisions

There was no algorithm yet. The decisions still hold today:

| Decision | Reason | Record |
|---|---|---|
| Flutter calls Java only; Java calls Python; Python has no database access | One place decides about identity, money and stock | [ADR 0001](../decisions/0001-stack-and-boundaries.md) |
| One Java application instead of many small services | Avoids copied data and transactions across services | [ADR 0001](../decisions/0001-stack-and-boundaries.md) |
| Python suggests, Java checks again and alone commits an order | A wrong suggestion cannot become a wrong purchase | [ADR 0002](../decisions/0002-reasoning-and-commerce.md) |
| Start with rules; add machine learning when there is data and a reason | Small pilot, repeatable evaluation | [ADR 0002](../decisions/0002-reasoning-and-commerce.md) |
| Business routes closed by default | A forgotten rule refuses access instead of giving it | [ADR 0003](../decisions/0003-identity-and-contract-status.md) |

The original proposal used Vue and Laravel. The team changed to Flutter and Spring Boot; the project lead reported the lecturer's approval on 20 December ([alignment](../references/PROPOSAL_ALIGNMENT.md)).

## 5. Relevant source files

- [V1 migration](../../backend/src/main/resources/db/migration/V1__identity_catalog_and_recipe_knowledge.sql)
- [HealthController.java](../../backend/src/main/java/com/platera/core/health/HealthController.java), [CognitiveHealthClient.java](../../backend/src/main/java/com/platera/core/health/CognitiveHealthClient.java)
- [main.py](../../ai-service/app/main.py), [compose.yaml](../../compose.yaml), [foundation.yml](../../.github/workflows/foundation.yml), [smoke_stack.py](../../scripts/smoke_stack.py)

These links show today's files, which later phases changed.

## 6. Dataset and model development

No model. The only data was synthetic seed data and 30 benchmark scenarios for later evaluation.

## 7. Training and evaluation results

None. The report says that evaluation had to wait for the features.

## 8. Problems and solutions

| Problem | Solution |
|---|---|
| The computer's default Java was version 8, and `JAVA_HOME` was wrong | Used the Java 21 that comes with Android Studio |
| The first web test ran without the security configuration | Security was added to the test explicitly |
| The Docker image had no `unzip`, so Maven chose another archive | Installed `unzip` and checked the ZIP checksum |

## 9. Failed approaches

None recorded.

## 10. Commits, pull requests and issues

[`d8be66c`](https://github.com/Moayed8728/Platera/commit/d8be66c) (foundation), [`a9bfd31`](https://github.com/Moayed8728/Platera/commit/a9bfd31) (Chrome preview, PR [#1](https://github.com/Moayed8728/Platera/pull/1)). No issue is recorded for this phase. [Full list](COMMITS-AND-PULL-REQUESTS.md#phase-1).

## 11. Team contributions

Moayed Mohamed made both commits. PR [#1](https://github.com/Moayed8728/Platera/pull/1) was merged from Omar Qaid's account.

## 12. Testing and acceptance evidence

- Java 8, Python 10 and Flutter 2 tests passed. An Android APK was built and showed "Services online" on an emulator.
- The Compose stack passed the outage and recovery check.
- GitHub Actions could not run yet, because the repository was not on GitHub.

Sources: [foundation report](../FOUNDATION_REPORT.md), [CORE-001 handover](../handovers/CORE-001.md).

## 13. Outstanding limitations at the end of the phase

- Release signing and iOS were left for later. Signing was set up in [Phase 6](phase-6-quality-and-refinement.md); no iOS test is recorded in any phase.
- Approval of the changed technology and the AI-use rules was still open. Both were reported as settled in Phase 2.
