# Phase 2 coordination

The [Phase 2 recovery decision and contracts](PHASE_2_RECOVERY.md) resolve issue #5's scope and coordinate corrections to PR #16. Cart/order foundations and pickup/basket contracts are Phase 2 requirements; persisted checkout and reasoning remain later work. Keep #5, #6 and #7 open until final reviewed acceptance.

Moayed Mohamed owns Cognitive (COG) and is the acting Merchant (MER) owner until further notice. Garrah Thabit remains the original Merchant owner and a member of the academic team. Preserve his contribution record. Omar Qaid owns Marketplace and Omar Elnamla owns Administration. Plan around three active developers without changing the assessed team membership or presentation requirements.

| Scope | GitHub tracking | Review and integration |
|---|---|---|
| CORE-002 coordination | [#2](https://github.com/Moayed8728/Platera/issues/2) | Review ownership records and verification infrastructure first. |
| MER-001 catalog, inventory and pickup reads | [#3](https://github.com/Moayed8728/Platera/issues/3) | Merchant owns listings and stock. Marketplace reviews read and reservation boundaries. Reserve Flyway V2. |
| COG-004 knowledge and typed snapshot validation | [#4](https://github.com/Moayed8728/Platera/issues/4) | Review Java↔Python and Flutter DTOs. Reserve Flyway V3 and merge after V2. |
| MKT-001 marketplace domain foundation | [#5](https://github.com/Moayed8728/Platera/issues/5) | Omar Qaid can use deterministic fixtures immediately. Integrate real catalog after MER-001 review. |
| ADM-001 identity and authentication | [#6](https://github.com/Moayed8728/Platera/issues/6) | Omar Elnamla owns authorization and Flutter sessions. V4 is reserved if a migration is needed and must follow earlier versions. Check registration and privileged account provisioning with the lead. |
| INT-002 integration verification | [#7](https://github.com/Moayed8728/Platera/issues/7) | Verify catalog-to-snapshot exchange. Full integration also requires live Marketplace and Administration code. |

Use GitHub Issues while Projects access is unavailable. The current CLI credential lacks `read:project`. Make MER and COG changes in separate branches and pull requests. Finish each required review and CI pass before merging. Compose validation must use isolated project names and databases. Phase 1 Chrome changes are tracked independently in [PR #1](https://github.com/Moayed8728/Platera/pull/1).

The proposal copy was located during Phase 2. It calls for Vue/Laravel, a basic keyword baseline and different numeric targets. Record the lecturer's decision for the design milestone. [Proposal alignment](references/PROPOSAL_ALIGNMENT.md)

Before Phase 3, verify owner-approved store identities, merchant approval and reservation boundaries, pickup capacity, recommendation basket inputs, the contract against the live Python service, and Marketplace/Administration test evidence. A role guard is a navigation tool. Java owns production authentication, authorization, inventory and order state.
