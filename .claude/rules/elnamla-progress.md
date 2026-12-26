# Omar Elnamla: progress in every phase

Omar Elnamla (GitHub `OmarElnamla`) owns Administration, authentication, security review and independent evaluation. This page says what is done and what is next. If it disagrees with [AGENTS.md](../../AGENTS.md), the [requirements](../../docs/REQUIREMENTS.md), the [contracts](../../docs/API_CONTRACTS.md) or Git, they are right and this page is out of date.

**Working for Omar Elnamla:** check `git log origin/main` first, continue at "Next", and update this page in the same branch when a step is finished. **Working for someone else:** use it as background only.

Last updated: 27 December 2026.

| Phase | State | Work | Evidence |
|---|---|---|---|
| 1 Foundation | Done | ADM-001: sign-up, sign-in, JWT, roles, Flutter session (#6; PR #13) | [Module page](../../docs/modules/administration.md) |
| 2 Marketplace foundation | Done | ADM-002: merchant approval, listing moderation, audit log, overview, admin app (PRs #12, #14) | Same page |
| 3 Administration | Merged; human security review not recorded | ADM-003: sign-in limit, accounts, disable and token revocation, password, profile name, order counts (#39; PRs #52–#57, #61, #68–#70, #72, #80) | [ADR 0004](../../docs/decisions/0004-administration-security-and-privacy.md), [handover](../../docs/handovers/ADM-003.md) |
| 3 Evaluation | Merged; protected tests not run | EVAL-002: matching data and baselines, human labels, image review, 200 unknown photos, final test protocol (#40; PRs #56, #62, #73, #85, #86, #92, #96, #97) | [Handover](../../docs/handovers/EVAL-002.md), [limitations](../../docs/evaluation/LIMITATIONS.md) |
| 4 Responsible AI | **Tested; human acceptance open** | Merged in PRs #101, #107 and #109. The final tests are on `feature/admin-phase4-acceptance` | [Acceptance record](../../docs/handovers/PHASE4-ACCEPTANCE.md), [ADR 0005](../../docs/decisions/0005-phase4-cognitive-access-and-privacy.md) |
| 5 Evaluation | Not started; 8–12 January 2027 | EVAL-001 (#42): run each protected test once | [Protocol](../../docs/evaluation/FINAL_TEST_PROTOCOL.md), [harness](../../docs/evaluation/HARNESS.md) |
| 6 Quality, 7 Release | Not started; 13–21 January 2027 | Security and acceptance checks; own part of the report and demo | [Roadmap](../../docs/ROADMAP.md) |

## Phase 4 steps

| Step | State | Waiting for |
|---|---|---|
| Role rules, consent rules, isolation, evaluation on development data, log privacy | Done | — |
| Earlier findings tested again after PR #110 | Done: 8 resolved, 1 partly (retention: pantry food stays), 2 still open, 1 needs more evidence | See the acceptance record |
| Tests of pantry, plan, feedback and preference routes over HTTP | Done: `CognitiveAcceptanceIntegrationTest` | — |
| Security, recipe route and camera text reviews | Written, with AI assistance | **Omar Elnamla:** read and confirm them |
| The app can add pantry food, also as the camera's alternative | Blocked | **Omar Qaid:** problem 1 |
| Photo copies and details on Android | Blocked | **Omar Qaid:** problem 7 |
| Request limits | Blocked | **Moayed:** fix or accept problems 2 and 3 |
| Storage dates and allergen declarations | Blocked | **Garrah and Moayed:** problems 4 and 5 |
| Photo upload tests | Blocked | **Moayed:** image checks in Java; recognition is withheld |
| Independent review of this work | Blocked | **A person** other than Omar Elnamla |

## Next

1. Omar Elnamla confirms the reviews listed in the [acceptance record](../../docs/handovers/PHASE4-ACCEPTANCE.md).
2. Before 8 January 2027: Omar Elnamla and Moayed accept the final test protocol. Until then `scripts/final_test_gate.py` stays closed.
3. When a listed problem is fixed: repeat only its test, and update the acceptance record.

## Do not

- Run or open a protected test, or show its labels or photos to a model developer.
- Switch on photo recognition because an integration works.
- Change Moayed's algorithms, Omar Qaid's customer screens or Garrah's merchant code. Report the problem to them.
- Choose a migration number, open or merge a pull request, or close an issue. The project lead does that.
- Put an AI tool in a commit as author or co-author. Make one commit per major change.
