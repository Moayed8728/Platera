# Contributing

Start with [module ownership](docs/MODULE_OWNERSHIP.md) and claim an assigned issue before changes. Follow [development workflow](docs/DEVELOPMENT_WORKFLOW.md), [coding standards](docs/CODING_STANDARDS.md) and [testing strategy](docs/TESTING_STRATEGY.md). Cross-module changes require affected owners to review the contract and verification plan.

Record your individual contributions with links to issues, PRs, decisions, tests and presentation work. Each team member is jointly responsible for the final system.

All four developers and their agents use [AGENTS.md](AGENTS.md) and the same requirements/contracts. Claude imports those instructions; Cursor loads `.cursor/rules/platera.mdc`. Private conversation history is not an approval record. Record cross-module agreements in issues/PRs and affected module documentation or handovers.

Serialize shared-file edits through the [designated owner](docs/MODULE_OWNERSHIP.md). Establish the shared design/navigation specification before parallel screen development. Synchronize with latest main at task start and before merging, preserve every developer's behavior through conflicts, and run affected regressions. Submit one coherent change per PR; require independent review and passing CI on the final synchronized head. Follow [Phase 3 readiness gates](docs/PHASE_2.md).
