## Task and module

For the human project lead or a human explicitly designated by the lead: use the implementer's pushed branch and handoff to complete this PR. Implementing agents stop at branch delivery and do not create/update this PR, coordinate reviewers, merge or close issues.

Task ID, owner and module. Link the GitHub issue with `Closes #` when all criteria are met.

## Summary and scope

Behaviour, affected files and acceptance criteria covered

## Integration and safety

Database migrations, contract changes, cross-module dependencies, security implications, rollback and limitations

## Verification

Exact commands and outcomes. Attach screenshots for relevant UI changes and identify follow-up tasks or missing checks.

## Review

- [ ] Scope and requirements match the issue.
- [ ] Ownership, contracts and architecture fit the design.
- [ ] Security and failure paths are covered.
- [ ] Tests and CI evidence are recorded.
- [ ] An eligible teammate has reviewed the implementation and all conversations are resolved.

- [ ] PR is one independently reviewable change with phase, owner, allowed files and dependency links.
- [ ] Latest main is integrated; prerequisites merged; final-head CI is current.
- [ ] Shared-file coordinator and affected producer/consumer approvals are recorded.
- [ ] Migration version is allocated in the ledger; compatibility/rollout documented.
- [ ] Conflict resolutions preserve both branches' accepted behavior; affected regressions rerun.
- [ ] Cross-module decisions and next steps are in repository/GitHub handovers.
