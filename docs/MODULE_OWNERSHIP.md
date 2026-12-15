# Module ownership

| Module | Owner | Primary Java and Flutter scope | Other scope |
|---|---|---|---|
| Cognitive (COG) | Moayed Mohamed | `com/platera/cognitive`, `mobile/lib/features/cognitive` | `ai-service/`, recipe knowledge, recommendation history, tests, [module](modules/cognitive.md) |
| Marketplace (MKT) | Omar Qaid | `com/platera/marketplace`, `mobile/lib/features/marketplace` | Cart, order and customer pickup orchestration, tests, [module](modules/marketplace.md) |
| Merchant (MER) | Moayed Mohamed (acting); Garrah Thabit (original) | `com/platera/merchant`, `mobile/lib/features/merchant` | Stores, listings, products, inventory and slots, tests, [module](modules/merchant.md) |
| Administration (ADM) | Omar Elnamla | `com/platera/administration`, `mobile/lib/features/administration` | Users, credentials, roles, approval, moderation, reporting, tests, [module](modules/administration.md) |
| Core and integration | Moayed Mohamed; affected owners review | `com/platera/core`, `mobile/lib/core` | Root config, dependencies, migrations, contracts, workflows, schema conventions and shared verification |

Moayed may develop both Merchant and Cognitive on separate task branches. Garrah remains an academic team member. Marketplace and Administration ownership are unchanged. See [Phase 2 coordination](PHASE_2.md).

Java paths are under `backend/src/main/java` and tests mirror packages under `backend/src/test/java`. Flutter tests mirror `mobile/lib` under `mobile/test`. A module owns its endpoints and documentation. Migrations, routing, shared dependencies and API changes are coordinated with the lead. Merchant owns stock even when Marketplace requests a reservation. Marketplace owns the order even when Merchant fulfills it. Administration consumes existing reporting interfaces. See the [backlog](tasks/README.md) for narrower issue scope.
