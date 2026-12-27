# Omar Elnamla: progress in every phase

Omar Elnamla (GitHub `OmarElnamla`) owns Administration, authentication, security review and independent evaluation. This page says what is done and what is next. If it disagrees with [AGENTS.md](../../AGENTS.md), the [requirements](../../docs/REQUIREMENTS.md), the [contracts](../../docs/API_CONTRACTS.md) or Git, they are right and this page is out of date.

**Working for Omar Elnamla:** check `git log origin/main` first, continue at "Next", and update this page in the same branch when a step is finished. **Working for someone else:** use it as background only.

Last updated: 28 December 2026.

| Phase | State | Work | Evidence |
|---|---|---|---|
| 1 Foundation | Done | ADM-001: sign-up, sign-in, JWT, roles, Flutter session (#6; PR #13) | [Module page](../../docs/modules/administration.md) |
| 2 Marketplace foundation | Done | ADM-002: merchant approval, listing moderation, audit log, overview, admin app (PRs #12, #14) | Same page |
| 3 Administration | Merged; human security review not recorded | ADM-003: sign-in limit, accounts, disable and token revocation, password, profile name, order counts (#39; PRs #52–#57, #61, #68–#70, #72, #80) | [ADR 0004](../../docs/decisions/0004-administration-security-and-privacy.md), [handover](../../docs/handovers/ADM-003.md) |
| 3 Evaluation | Merged; protected tests not run | EVAL-002: matching data and baselines, human labels, image review, 200 unknown photos, final test protocol (#40; PRs #56, #62, #73, #85, #86, #92, #96, #97) | [Handover](../../docs/handovers/EVAL-002.md), [limitations](../../docs/evaluation/LIMITATIONS.md) |
| 4 Responsible AI | **Merged** (PRs #101, #107, #109, #111); [closure record](../../docs/handovers/PHASE4-CLOSURE.md) still says "blocked" | Security tests, privacy, consent, retention | [Acceptance record](../../docs/handovers/PHASE4-ACCEPTANCE.md), [ADR 0005](../../docs/decisions/0005-phase4-cognitive-access-and-privacy.md) |
| 5 Evaluation | **CNN test run once and failed (19 of 200 unknown photos accepted, limit 10): stays off. ANN and DNN not tested**, on `docs/phase5-skip-human-requests`; earlier work merged (PRs #123, #128) | EVAL-001 (#42): inputs, pass rules and scoring code frozen, checks on development data, security tests, Moayed's experiments rechecked, decisions, freezing and scoring added to Moayed's judgment packet | [Phase 5 report](../../docs/handovers/PHASE5-INDEPENDENT-EVALUATION.md), [protocol](../../docs/evaluation/FINAL_TEST_PROTOCOL.md) |
| 6 Quality, 7 Release | Not started; 13–21 January 2027 | Security and acceptance checks; own part of the report and demo | [Roadmap](../../docs/ROADMAP.md) |

## Next

1. The image test is finished. **Never run it again**; a changed CNN needs new unknown photos and new approvals.
2. The matching test waits for the label declarations of Garrah, Qaid and Moayed ([reconciliation](../../docs/evaluation/phase5/REVIEW-METADATA-RECONCILIATION.md)) and for Omar Elnamla's acceptance of the matching checksum on #42. Moayed has accepted it and authorised one run on those conditions.
3. Moayed's private files are in `C:/Platera-review/phase5-transfer-20261228`, checked. After the approvals, install them with its `INSTALL_PRIVATE.py`. Never put them in Git.
4. The 40 requests in `C:/Platera-review/phase5-acceptance-ec8ee6b` ([steps](../../docs/evaluation/HUMAN_JUDGMENTS.md)) are **skipped**: Moayed agreed on WhatsApp on 28 December. Still open: Omar Elnamla's acceptance of the [amendment](../../docs/evaluation/phase5/ACCEPTANCE-AMENDMENT.md), which also replaces the 38 meal cases. Moayed accepted it on #42.
5. When its gate opens: run the matching test **once**, then publish the summary from `scripts/phase5_results.py` and fill in the model decisions in the report. Keep the raw matching result out of Git: it lists the test names.
6. Changing a scoring script changes the checksum. Put the new hash in `final-test-protocol.json` or `human-judgments-protocol.json` and ask both people again.

Still open from Phase 4: Omar Elnamla confirms the reviews in the [acceptance record](../../docs/handovers/PHASE4-ACCEPTANCE.md), and a person other than Omar Elnamla reviews this work.

## Do not

- Run or open a protected test, or show its labels or photos to a model developer.
- Switch on photo recognition because an integration works.
- Change Moayed's algorithms, Omar Qaid's customer screens or Garrah's merchant code. Report the problem to them.
- Choose a migration number, open or merge a pull request, or close an issue. The project lead does that.
- Put an AI tool in a commit as author or co-author. Make one commit per major change.
