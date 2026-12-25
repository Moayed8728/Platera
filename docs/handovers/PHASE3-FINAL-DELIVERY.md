# Phase 3 final delivery

Refs #23, #24, #25, #26, #27, #28, #34, #36, #40, #42 and #47. This report covers the bounded final assignment on main ad59289. No Phase 4 providers, workflows or screens were added.

## Module status

| Owner | Delivered Phase 3 work | Acceptance boundary |
| --- | --- | --- |
| Moayed Mohamed | NLP, human-adjudicated matching data, ANN/DNN weights, six-class CNN and v3 rejection candidate, knowledge, explicit rules, constrained search, fuzzy ranking and standalone composition. CORE-005 schemas and five privacy revisions are on main. | This branch supplies the remaining CNN development evidence. Independent component review, final-head CI and lead acceptance remain. Camera and live recommendations stay disabled. |
| Omar Qaid | Persistent cart, checkout, pickup selection, order history/cancellation, customer navigation and responsive screens. Transaction tests use real PostgreSQL. | #34 and #36 need independent acceptance. Existing IDs-only historic order details are a disclosed optional improvement, assigned to Qaid. |
| Garrah Thabit | Owned catalog writes, stock and pickup reservation, cancellation/release and collection, operational screens. | Merged Merchant providers are preserved. The proposed ingredient picker source is Java's canonical ingredient registry. The current form preserves the stored ID and supports unmapped products, and the picker endpoint/UI are not implemented. Keep that follow-up with Garrah rather than treating the contract as live integration. |
| Omar Elnamla | Identity/account controls, session revocation, profile editing, reporting, evaluation tooling, independent CNN evidence and frozen unknown photos. | Independent human security acceptance still needs its own review record. Photo preparation is accepted from his latest custody report, with limitations recorded below. |

## Dataset acceptance

Matching v0.3.0 is frozen privately with 212 items, 126/43/43 train/validation/held-out membership, and manifest SHA-256 7c4349e5cd09cb3fa6b6b74f43fd460c7a96c8d1a3623c8ced5e930016879939. Garrah completed A on Elnamla's laptop and Qaid completed B. Their original responses remain preserved. Agreement before adjudication was 202/212 (95.283%, kappa 0.949234). Moayed personally approved 40 AI-assisted recommendations and the final release passed the standard attestation and audit gates. Fifteen labels changed, including ten training targets, which justified the completed preliminary refit. Train/validation hashes match the saved ANN/DNN run, so there was no repeat training. Their native and JSON artifacts remain available and JSON inference was verified again. Validation pair F1 was ANN 0.5366 and DNN 0.5660, below the strongest conventional validation baseline. Held-out scoring remains Phase 5.

Elnamla's final 200-scene set is accepted for preparation based on his merged review record at 1c9d5ca. The [metadata verification](PHASE3-FINAL-PHOTO-ACCEPTANCE.json) confirms manifest SHA-256 7e65f411915013c7c293a53c27b36272a3a5e271237c63c47c94f97496cb49b8, 25 scenes in each of eight categories and unique hashes/scene IDs. The source-list SHA-256 is 14fcefbf4c3e91f0e3cb60ce26dcd1e14d197df6d9afcebf8e267561912022fc. His record says he personally reviewed all 200, replaced 16 raw onion/chilli or ambiguous scenes and five inspection findings, and accepted the replacements. Openly licensed web photos, including CC BY-SA entries, are the selected evaluation source under the lead's final assignment. Source/attribution records stay with the custodian. No new photographs are required.

The photos and sources remain private. Exact hashes have no overlap with known/calibration membership, while cross-dataset perceptual overlap has not been independently verified here. Re-encoding can evade an exact-hash check. Known Mendeley capture sessions remain unverified. These limitations are retained in final scientific reporting. No independent photo was scored.

## CNN final development candidate

V3 adds one prescribed calibration operation to the frozen v2 mechanism after the v2 photo failure. The pre-run protocol is [COG-006-V3-PROTOCOL.md](COG-006-V3-PROTOCOL.md), committed at 67153ee. It selects the confidence floor from the approved exposed unknown groups once, using no known labels to choose the floor. CNN weights, temperature and structural gate fit are preserved.

| Mechanism | Known validation accepts | Correct accepted | Onion/chilli groups accepted | Exposed original nonfood accepts |
| --- | --- | --- | --- | --- |
| Original confidence candidate | 360/1190 | 360/360 | 66/1333 | 275/600 |
| V2 structural gate and 0.995 confidence floor | 783/1190 | 781/783 | 214/1333 | 6/600 |
| V3 structural gate and photo-calibrated confidence floor | 497/1190 | 497/497 | 66/1333 | 6/600 |

V3 known coverage is 41.76%, its accepted-set accuracy is 100% on validation, and calibration false acceptance is 4.95%. Synthetic development has 2/600 accepted groups, all graphics, and the original noise slice has 0/100 accepts. The CPU calibration/replay took 47.8 seconds with two Torch threads. A GPU/full classifier refit was unnecessary for this bounded threshold operation. The original checkpoint is untouched.

Per-class accepts are brinjal 156/203, carrot 70/195, garlic 54/212, ginger 11/198, potato 97/192 and tomato 109/190. Ginger coverage is only 5.56%. No per-class coverage criterion was added after seeing this result. All frozen development checks passed. Calibration on the same unknown groups is optimistic, and these results establish no real-world false-acceptance guarantee.

The candidate is frozen in ai-service/models/cnn-ood-gate-v3. Its checksum-verifying CPU loader is ai-service/training/ood_gate_v3_review.py. The existing final scorer recognizes the v3 manifest while retaining the signed protocol gate. Neither the final protocol's signatures nor held-out results were filled in. Independent Phase 5 scoring remains pending and automatic recognition stays WITHHELD.

## CORE-005 and remaining findings

The five privacy fixes merged in PR #93: explicit CUSTOMER role, fixed allergy/diet codes and acknowledged storage notice, feedback deletion on reset/opt-out, own-plan deletion, and Java-issued expiring customer snapshots. Nine dedicated contract checks cover the revised draft. Existing public/private/basket contracts continue to validate. No schema version or database writer was added.

| Finding | Classification | Action |
| --- | --- | --- |
| Independent review and final-head CI for this candidate | A, mandatory acceptance | Elnamla reviews the fixed method, evidence hashes, limitations and loader. The lead creates the PR and obtains Foundation checks before merge. |
| Known capture-session uncertainty | A, explicit #25 acceptance limitation | The original approved split used similarity groups with unverified capture sessions. The human acceptance record must preserve that qualification. Do not claim guaranteed session independence. |
| Live camera, recommendation, pantry, plans, repair and adaptation | B, scheduled Phase 4 | Keep providers inactive. Use the reviewed contracts when the phase is authorized. |
| Held-out scientific comparisons and final model ranking | B, scheduled Phase 5, #42 | Keep both protected tests sealed and freeze the final protocol with the two named owner records before scoring. |
| Picker provider and richer historical order text | C, optional additions to the currently tested Phase 3 flows | Keep with Merchant/Marketplace owners. Current flows and fallbacks are tested. No takeover or silent claim of implemented picker integration. |

No new deferral has been approved. Previously scheduled Phase 4/5 work remains in its existing backlog. The human lead decides whether the disclosed dataset limitation satisfies the accepted #25 scope. This branch provides evidence and does not silently relax an acceptance criterion.

## Technical verification

| Check | Actual outcome |
| --- | --- |
| Locked Python Cognitive and script suite | 310 passed, 8 skipped for optional training dependencies |
| All scripts tests in the locked training environment | 56 passed |
| Fixed calibration-rule checks | 4 passed |
| V3 checksum, CPU inference and final-scorer adapter checks | 3 passed |
| Existing original model-evidence verifier | 24/24 passed |
| ANN/DNN release/input parity and CPU JSON loading | Passed for both models; no held-out inference |
| Java/PostgreSQL | Final Surefire reports cover 216 tests, zero failures, zero errors and zero skips, combining the initial suite and targeted infrastructure recovery below |
| Flutter | Locked dependencies, format (69 files, no changes), analyze and all 106 tests passed |
| Isolated Docker Compose | Built successfully; Java/Python health, PostgreSQL migrations/seed, Python outage fail-closed readiness and recovery passed |
| Live public contracts | Browse, identity, authorization and development CORS passed |
| Maven bootstrap | All 4 shell bootstrap checks passed in the Linux container |
| GitHub Foundation baseline ad59289 | All four jobs passed, run 51832362353 |
| This branch final-head Foundation | Pending human-created PR, because the workflow runs on PRs and main |
| Diff checks | Passed |

The first isolated Compose start rejected the short synthetic service token. The local test-only token was corrected. The initial Java suite had 209 passes and four database connection errors because internal-only Compose networks did not expose test ports to the Windows runner. The disposable override was corrected, and the three affected test classes then passed all seven actual test methods. Final XML aggregation is 216 tests with no outstanding failures. Maven shell bootstrap tests could not find sh on Windows and passed when rerun unchanged in the Linux container. None of these environment recoveries changed repository runtime, Docker or database configuration. Test databases were isolated from existing user containers.

The Java checks covered identity, ownership, admin controls, migrations, catalog, merchant operations, persistent cart/order transaction behavior, reservations/concurrency, cancellation/collection and the actual Java-to-FastAPI snapshot hop. Current tests and the explicit source inspection confirm that the optional picker provider is absent. Android/iOS device execution was not available. No user acceptance or device test result is inferred from the widget suite.

## Human acceptance and issue disposition

One PR is sufficient for this delivery. Suggested title: Finalize CNN v3 development calibration and Phase 3 acceptance evidence.
Use Refs #25, #40, #42, #47. Source feature/cognitive-COG-006-photo-calibration-v3, target main. The lead creates and manages the PR.

After independent review and final-head CI, #23, #24, #26, #27, #28, #34 and #36 have component implementation evidence eligible for lead closure. #25 needs explicit independent acceptance of this calibrated development candidate and documented split limitation. #47 needs producer/consumer/privacy acceptance of the merged schema revision and checklist. Keep #42 open for Phase 5. #40 is already closed and now has the final label/photo preparation evidence. #39 is already closed, with the independent security review still needing a durable record. No issue or milestone was altered by the agent.

The minimal remaining human action is one consolidated acceptance pass: Elnamla independently reviews this v3 candidate and the identity/security changes; Qaid and Garrah confirm their consumed contracts; the lead records actual review links, accepts the documented limitations, verifies Foundation CI on the final head, merges, and closes only satisfied Phase 3 tickets. The assignment authorizes branch delivery and preserves the AGENTS.md division of responsibility.

All independently executable code, data-manifest verification and technical evidence for this scoped closeout are delivered, subject to the test outcomes above. The entire team's Phase 3 is not formally accepted until that human process completes. Phase 4 can start after formal acceptance; live recognition additionally needs its later activation evidence. No Phase 4 implementation was started.

## PR text for the human lead

Title: Finalize CNN v3 development calibration and Phase 3 acceptance evidence

Description: Freeze the original CNN plus structural gate with a single confidence-floor calibration on the approved exposed onion/chilli groups. V3 accepts 66/1333 calibration groups (4.95%) and correctly names 497/497 accepted known validation images, with 41.76% known coverage. Preserve the prior checkpoints, default abstention and all historical results. Package the checksum-verified CPU review loader and gated final-scorer support, accept Elnamla's completed v3 photo preparation from its custody record, and consolidate Phase 3 acceptance evidence.

Refs #25, #40, #42, #47.

Validation: Python 310 passed with 8 optional skips; training-environment scripts 56 passed; 7 v3-specific checks passed; model evidence 24/24; Java final reports 216 passed after documented local infrastructure recovery; Flutter 106 passed with analysis/format clean; isolated Compose migration/health/outage recovery and live contract checks passed. All four jobs passed on baseline main. Require independent review and all four PR jobs on this final head before merging.

Limitations: the 4.95% rate is calibration evidence, final held-out scoring remains Phase 5, Mendeley capture sessions remain unverified, and ginger validation coverage is 11/198. Runtime recognition remains disabled. No Phase 4 implementation or new approved deferral is included.

Review checklist: verify the frozen calibration protocol, hashes, fixed inference behavior, per-class limitations, protected-test gate and unchanged existing artifacts. Confirm the final photo review record and named owner acceptance. The lead performs issue acceptance and closure, preserving #42 for Phase 5.

Compare: https://github.com/Moayed8728/Platera/compare/main...feature/cognitive-COG-006-photo-calibration-v3?expand=1
