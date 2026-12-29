# Omar Elnamla: progress in every phase

Omar Elnamla (GitHub `OmarElnamla`) owns Administration, authentication, security review and independent evaluation. This page says what is done and what is next. If it disagrees with [AGENTS.md](../../AGENTS.md), the [requirements](../../docs/REQUIREMENTS.md), the [contracts](../../docs/API_CONTRACTS.md) or Git, they are right and this page is out of date.

**Working for Omar Elnamla:** check `git log origin/main` first, continue at "Next", and update this page in the same branch when a step is finished. **Working for someone else:** use it as background only.

Last updated: 30 December 2026.

| Phase | State | Work | Evidence |
|---|---|---|---|
| 1 Foundation | Done | ADM-001: sign-up, sign-in, JWT, roles, Flutter session (#6; PR #13) | [Module page](../../docs/modules/administration.md) |
| 2 Marketplace foundation | Done | ADM-002: merchant approval, listing moderation, audit log, overview, admin app (PRs #12, #14) | Same page |
| 3 Administration | Merged; human security review not recorded | ADM-003: sign-in limit, accounts, disable and token revocation, password, profile name, order counts (#39; PRs #52–#57, #61, #68–#70, #72, #80) | [ADR 0004](../../docs/decisions/0004-administration-security-and-privacy.md), [handover](../../docs/handovers/ADM-003.md) |
| 3 Evaluation | Merged; protected tests not run | EVAL-002: matching data and baselines, human labels, image review, 200 unknown photos, final test protocol (#40; PRs #56, #62, #73, #85, #86, #92, #96, #97) | [Handover](../../docs/handovers/EVAL-002.md), [limitations](../../docs/evaluation/LIMITATIONS.md) |
| 4 Responsible AI | **Merged** (PRs #101, #107, #109, #111); [closure record](../../docs/handovers/PHASE4-CLOSURE.md) still says "blocked" | Security tests, privacy, consent, retention | [Acceptance record](../../docs/handovers/PHASE4-ACCEPTANCE.md), [ADR 0005](../../docs/decisions/0005-phase4-cognitive-access-and-privacy.md) |
| 5 Evaluation | Merged (PRs #123, #128–#131). **Both final tests run once; ANN, DNN and CNN failed and stay off.** Personal records still missing | EVAL-001 (#42): ANN 26 of 43 names, DNN 25 of 43 (minimum 80%); CNN accepted 19 of 200 unknown photos (limit 10) | [Phase 5 report](../../docs/handovers/PHASE5-INDEPENDENT-EVALUATION.md), [closure](../../docs/handovers/PHASE5-CLOSURE.md) |
| 6 Quality | First part, reviews and privacy contract merged (PRs #132, #139, #143). **Conversation storage (PR #149), test rules (PR #150), Moayed's fixes (PR #151), their check (PR #152) and the frozen models (PRs #154, #155) merged**; Moayed approved the storage himself on 30 December; memory stays off until the release checks are done. Model tests still closed | QA-001 (#43) | [Storage handover](../../docs/handovers/PHASE6-CONVERSATION-STORAGE.md), [Phase 6 report](../../docs/handovers/PHASE6-INDEPENDENT-EVALUATION.md), [candidate review](../../docs/handovers/PHASE6-CANDIDATE-REVIEW.md), [fix review](../../docs/handovers/PHASE6-FIX-REVIEW.md), [conversation privacy](../../docs/contracts/CONVERSATION_PRIVACY_CONTRACT.md), [draft protocol](../../docs/evaluation/phase6/PROTOCOL.md) |
| 7 Release | Not started; until 21 January 2027 | Own part of the report and demo | [Roadmap](../../docs/ROADMAP.md) |

## Next

1. **Request test first.** Everything is frozen (data `C:/Platera-review/phase6/nlp-v3`). Omar Elnamla accepted the checksum `d1b60c90…6c0b`. When Moayed accepts the same one: record it in `protocol.json` (not part of the checksum), commit, `open` once, run `scripts/phase6_request_run_v6.py`, and `score`.
2. **[Amendment 3](../../docs/evaluation/phase6/AI-ONLY-AMENDMENT.md) (no human checks) is proposed.** Only after Dr. Sim, Moayed and Omar Elnamla approve it: `ask … --second` into `ai/names-second` and `ai/photos-second`, then `merge-ai`, then freeze as below. Never start `--second` before.
   **Until then, names and photos follow [Amendment 2](../../docs/evaluation/phase6/AI-LABEL-AMENDMENT.md)**, accepted by both. Claude's blind answers are frozen in `ai/names` and `ai/photos`; never ask again. `send/for-qaid.zip` holds person A's names and the photo check for Omar Qaid. Then `scripts/phase6_ai_labels.py page matching … --first <A's file>` makes person B's page (not Omar Elnamla, not Moayed; Garrah if willing), and `merge` applies the limits; for photos with `--earlier photos/omar-elnamla-20261230-failed-controls.json`. After that: `freeze`, `leaks`, checksum and label record in `protocol.json`, both accept, `open` once, `predict.py` for each method **one after another**, `score`. The AI-filled names file in Downloads is refused; never use it. All pages from Amendment 1 and before are old.
3. Private Phase 6 material is in `C:/Platera-review/phase6`. **Never** put it in Git, show it to Moayed, or say where it was collected. Moayed's verified bundle is in `models/bundle/candidate-bundle-v4`, its Python in `models/venv`.
4. All decisions and missing parts are in the [report](../../docs/handovers/PHASE6-INDEPENDENT-EVALUATION.md). The lecturer's permission for the pretrained models is confirmed by Moayed.
5. Run `scripts/phase6_invariants.py --worlds 1500 --large 60` again after every change to search, planning or repair. Conversation memory: Omar Elnamla approved the [contract](../../docs/contracts/CONVERSATION_PRIVACY_CONTRACT.md) on 29 December; findings 9, 10, 11 and 13 are fixed (PR #151) and checked, see the [handover](../../docs/handovers/PHASE6-CONVERSATION-STORAGE.md#second-check-after-pr-151); the stricter contract sentence about unclear messages is approved by both; Moayed [approved the storage](../../docs/handovers/PHASE6-V16-TECHNICAL-REVIEW.md) on 30 December; finding 14 is fixed (PR #153); Moayed took over Omar Qaid's remaining customer tests. It stays off until the release checks are done and Moayed decides in writing.
6. Phase 5 records still missing: statements from Garrah (sheet A) and Qaid (sheet B), Moayed's confirmations on #42, and Omar Elnamla's acceptance of the [amendment](../../docs/evaluation/phase5/ACCEPTANCE-AMENDMENT.md). **Never run the Phase 5 tests again.** The raw matching result is private: `C:/Platera-review/matching-final-result-RAW-PRIVATE.json`.

Still open from Phase 4: Omar Elnamla confirms the reviews in the [acceptance record](../../docs/handovers/PHASE4-ACCEPTANCE.md), and a person other than Omar Elnamla reviews this work.

## Do not

- Run or open a protected test, or show its labels or photos to a model developer.
- Switch on photo recognition because an integration works.
- Change Moayed's algorithms, Omar Qaid's customer screens or Garrah's merchant code. Report the problem to them.
- Choose a migration number, open or merge a pull request, or close an issue. The project lead does that.
- Put an AI tool in a commit as author or co-author. Make one commit per major change.
