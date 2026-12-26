# Omar Elnamla: progress in every phase

Omar Elnamla (GitHub `OmarElnamla`) owns Administration, authentication, security review and independent evaluation. This page says what is done and what is next. If it disagrees with [AGENTS.md](../../AGENTS.md), the [requirements](../../docs/REQUIREMENTS.md), the [contracts](../../docs/API_CONTRACTS.md) or Git, they are right and this page is out of date.

**Working for Omar Elnamla:** check `git log origin/main` first, continue at "Next", and update this page in the same branch when a step is finished. **Working for someone else:** use it as background only.

Last updated: 26 December 2026.

| Phase | State | Work | Evidence |
|---|---|---|---|
| 1 Foundation | Done | ADM-001: sign-up, sign-in, JWT, roles, Flutter session (#6; PR #13) | [Module page](../../docs/modules/administration.md) |
| 2 Marketplace foundation | Done | ADM-002: merchant approval, listing moderation, audit log, overview, admin app (PRs #12, #14) | Same page |
| 3 Administration | Merged; human security review not recorded | ADM-003: sign-in limit, accounts, disable and token revocation, password, profile name, order counts (#39; PRs #52–#57, #61, #68–#70, #72, #80) | [ADR 0004](../../docs/decisions/0004-administration-security-and-privacy.md), [handover](../../docs/handovers/ADM-003.md) |
| 3 Evaluation | Merged; protected tests not run | EVAL-002: matching data and baselines, human labels, image review, 200 unknown photos, final test protocol (#40; PRs #56, #62, #73, #85, #86, #92, #96, #97) | [Handover](../../docs/handovers/EVAL-002.md), [limitations](../../docs/evaluation/LIMITATIONS.md) |
| 4 Responsible AI | **In progress** | Part 1 merged in PR #101. Part 2 is on `feature/admin-phase4-responsible-ai` | [Handover](../../docs/handovers/PHASE4-RESPONSIBLE-AI.md), [ADR 0005](../../docs/decisions/0005-phase4-cognitive-access-and-privacy.md) |
| 5 Evaluation | Not started; 8–12 January 2027 | EVAL-001 (#42): run each protected test once | [Protocol](../../docs/evaluation/FINAL_TEST_PROTOCOL.md), [harness](../../docs/evaluation/HARNESS.md) |
| 6 Quality, 7 Release | Not started; 13–21 January 2027 | Security and acceptance checks; own part of the report and demo | [Roadmap](../../docs/ROADMAP.md) |

## Phase 4 steps

| Step | State | Waiting for |
|---|---|---|
| Customer-only rule for all 21 cognitive operations, with a contract test | Done | — |
| Isolation of cart, checkout and orders between customers | Done | — |
| Consent, withdrawal and reset rules | Done, not stored | — |
| Protected data check; recognition is still off | Done | — |
| Evaluation of planning, repair, what-if and learning on development data | Done | — |
| Access and log privacy of the private Python service | Done | — |
| Store consent, learned preferences and feedback | Blocked | **Moayed:** migration number (V12 or later) and who writes it |
| Isolation tests for pantry, plans, feedback and preferences | Blocked | **Moayed:** the Java endpoints |
| Feedback tests | Blocked | **Moayed:** a recommendation ID and version in the response |
| Photo upload tests | Blocked | **Moayed:** the Java upload endpoint |
| Ranking and learning cases pass | Blocked | **Moayed:** fix for [finding 4](../../docs/evaluation/responsible-ai/RESULTS.md) |
| Consent switch and reset in the app | Blocked | **Omar Qaid:** the screen, after the endpoint |
| Allergen declarations with the 14 contract codes | Blocked | **Garrah:** confirm whether merchants can enter them |
| Independent review of this work | Blocked | **A person** other than Omar Elnamla |

## Next

1. When Moayed adds an endpoint: test sign-in, role, another customer's data and logs, following ADR 0005.
2. When a migration is allocated: connect `PersonalizationConsent` to it.
3. Before Phase 5: Omar Elnamla and Moayed accept the final test protocol. Until then `scripts/final_test_gate.py` stays closed.

## Do not

- Run or open a protected test, or show its labels or photos to a model developer.
- Switch on photo recognition because an integration works.
- Change Moayed's algorithms, Omar Qaid's customer screens or Garrah's merchant code. Report the problem to them.
- Choose a migration number, open or merge a pull request, or close an issue. The project lead does that.
- Put an AI tool in a commit as author or co-author. Make one commit per major change.
