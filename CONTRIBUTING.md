# Contributing

Start with [module ownership](docs/MODULE_OWNERSHIP.md) and claim an assigned issue before changes. Follow [development workflow](docs/DEVELOPMENT_WORKFLOW.md), [coding standards](docs/CODING_STANDARDS.md) and [testing strategy](docs/TESTING_STRATEGY.md). Cross-module changes require affected owners to review the contract and verification plan.

Record your individual contributions with links to issues, PRs, decisions, tests and presentation work. Each team member is jointly responsible for the final system.

All four developers and their agents use [AGENTS.md](AGENTS.md) and the same requirements/contracts. Claude imports those instructions; Cursor loads `.cursor/rules/platera.mdc`. Private conversation history is not an approval record. Record cross-module agreements in issues/PRs and affected module documentation or handovers.

From 21 December 2026, every implementing collaborator and coding agent delivers a tested, committed, pushed task branch to Moayed as project lead. Include the branch/link, commit, related issues, actual checks, remaining criteria and which issues the branch fully covers. The lead or an explicitly designated human handles PRs, reviewer coordination, acceptance, merging and closure. Agents stop at the branch handoff and never auto-close issues or milestones. A partial branch must explicitly say the issue is not ready to close. Use `Refs #<issue>` rather than automatic-closing keywords in agent commits.

Serialize shared-file edits through the [designated owner](docs/MODULE_OWNERSHIP.md). Establish the shared design/navigation specification before parallel screen development. Implementers synchronize with latest main at task start and before handoff; the lead verifies it again before merge. Preserve every developer's behavior through conflicts and run affected regressions. Deliver one coherent change set per branch; the lead submits independently reviewable PRs and requires independent review and passing CI on the final synchronized head. Follow [Phase 3 readiness gates](docs/PHASE_2.md).
