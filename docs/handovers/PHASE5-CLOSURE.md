# Phase 5 scientific closure record

28 December 2026. Moayed Mohamed, Cognitive/lead. Refs #24/#25/#40/#42.
Branch: `docs/phase5-final-closure`. AI assistance: OpenAI Codex inspected recorded
evidence, consolidated the scientific report and drafted this handoff. No human
signature, declaration or review is supplied by this document.

**Decision: PHASE 5 BLOCKED on the acceptance items below.** Both final model
studies and the component comparisons are delivered, including negative results.
A failed activation gate does not require a rerun, retraining or deployment.
All three neural models remain disabled by their frozen rules and the lead's
latest instruction. No Phase 6 work or completion tag is authorized here.

## Inspected baseline and delivery

Inspected main: `33294bc21bdd959d20c6321eeaf76b66b8684ec5` (merge #130).
This is the **evaluation baseline**, not a claim of final accepted phase commit.
The closure branch starts at that main and changes documentation only.

| Member | Delivered evidence reused |
|---|---|
| Moayed | Component comparisons/ablations, generated profiles and objective pilot; paired cost/conservation/minimal-change oracles; historical loss/latency figures; acceptance preparation and provenance reconciliation, #124/#125/#126 |
| Omar Qaid | Live Java/Python/PostgreSQL scripted journeys, exact baskets/checkouts and search comparisons, #119/#120; reviewer form/checker and qualified review preparation |
| Garrah | Authoritative synthetic Merchant mutation fixtures; 13/13 expected outcomes, stock/pickup/checkout retry and concurrency results; [Merchant handover](PHASE5-MERCHANT-EVALUATION.md) |
| Omar Elnamla | Custody/input/hash verification, frozen protocols, independent evidence checks, ANN/DNN/CNN one-time final scoring and aggregate publication, #123/#128/#129/#130 |

The [final scientific report](../evaluation/phase5/REPORT.md) incorporates all
members' actual results without pooling incompatible datasets or treating
AI-assisted expected journeys as independently judged customer outcomes.
Original experiments, archives, plots and failed attempts are preserved.

## Final measurements and gates

| Study | Final result | Frozen criterion | Disposition |
|---|---|---|---|
| ANN | 26/43 names, 60.47% | At least 80%, meaning 35/43 | **KEEP_OFF** |
| DNN | 25/43 names, 58.14% | Same | **KEEP_OFF** |
| Best matching baselines | RapidFuzz and logistic regression, each 28/43, 65.12% | Paired comparators; neither meets 80% | Report, no neural advantage demonstrated |
| CNN | 1,167/1,189 known photos correct, 98.15%, macro F1 .9816; **19/200 unknown scenes accepted** | At most 10/200 unknown scenes accepted | **KEEP_OFF** |

CNN rejection coverage is 533/1,189 (44.83%), with 532/533 correct when accepted.
Median CPU latency is 2.689 ms/photo. Known accuracy cannot override the failed
unknown gate. ANN/DNN matching is qualified by the provenance/deviation below;
it is not presented as a fully blind generalization study.

Both study receipts exist and their one-time runs are consumed. Keep all weights,
thresholds, datasets and scorer bytes frozen. Do not rerun, tune on those cases,
replace results or invent new acceptance thresholds. Runtime deterministic and
manual-camera behavior remains unchanged.

## Methodology and academic acceptance

| Requirement | Evidence and present disposition |
|---|---|
| Baselines, metrics, failures, loss/confusion/latency and reproducibility | Final aggregate receipts, component manifests/raw outputs, recorded historical curves and scientific report supplied |
| At least 80% extraction on 40 labeled prompts (proposal target) | Generated pilot has 40 distinct texts but only eight patterns, 105/105 provided fields; objective-method substitution remains subject to the amendment decision below. No independent real-language success claim |
| At least 80% ingredient matching (proposal target) | Actual ANN/DNN and baseline values are below target. Publish failure; neither activation nor a changed target follows |
| Budget/stock compliance and basic keyword recipe comparison | Reused scripted customer/merchant/oracle evidence; objective pilot candidate 40/40 feasible outcomes, bare keyword 18/40, validated keyword 40/40. Limited synthetic recipe diversity disclosed |
| Nine comparison families and ablations (EVAL-001/internal plan) | Matching, CNN, search, ranking agreement, multi-day, adaptation, repair and what-if results retained. Symbolic rules have 16 rule-on checks, but no located paired neural-candidate rules-on/off result. Membership sensitivity and blinded ranking/explanation results also not located; do not mark completed |
| Human annotations versus objective ground truth | The course/proposal summaries require labeled evidence, not a verified fixed two-human procedure. The internal plan does require independent human review until explicitly amended. Do not infer a waiver from general AI-use permission |
| Academic sources, attribution and disclosure | Available summaries checked; original private approved documents not freshly available. Responsible owners must ensure any final amendment matches their retained sources. Assessed AI-use disclosure and individual contributions remain required; final report PDF/demo/release belong to #44, not newly started here |

Immutable amendment normalized SHA-256:
`55c5df5d740e79191da0607c5d5096efdbb636964949dd0871943250d361bfe8`.
Moayed's explicit acceptance is in
[his #42 comment](https://github.com/Moayed8728/Platera/issues/42#issuecomment-8129733168).
Elnamla's [general approval](https://github.com/Moayed8728/Platera/issues/42#issuecomment-8129803767)
is retained, but his merged handover still leaves the full amendment and 38 meal
judgments open. No other explicit resolving record was found in the inspected
#42 comments or #123/#125/#126/#128/#129/#130 reviews/comments.
Do not ask Moayed to repeat his accepted amendment. Resolve only the outstanding
scope conflict; do not silently reclassify preference/explanation as arithmetic.

## ANN/DNN protocol deviation and declarations

The written pre-run lead authorization required declaration/provenance
reconciliation before matching scoring. The evaluation nevertheless ran with
those declarations unresolved. The committed protocol records Elnamla's report
of a verbal exception and states that no written record was seen. The latest lead
instruction confirms the reported failures and KEEP_OFF decision; it does not
prove an earlier exception. Record this as a protocol deviation and obtain its
human disposition, without backdating or rerunning the study.

Both 212-label matching sheets now reached Elnamla. No relabeling is requested.
Outstanding personal records are Garrah's A attribution/exposure/AI-use statement,
Qaid's B exposure/AI-use statement (role acceptance already exists), and the
source of Moayed's final approval of 40 AI-assisted adjudications. Follow the
[append-only reconciliation procedure](../evaluation/phase5/REVIEW-METADATA-RECONCILIATION.md).
If the records already exist, link them; if not, obtain only truthful missing
statements. Inability to verify must remain disclosed and receive an explicit
academic/methodology disposition, not an automatic waiver.

High agreement with earlier public/AI-assisted labels is not proof of copying,
and no such accusation is made. It also cannot establish independent annotation.
Developer adjudication, three changed held-out labels, previously public test
names and restricted candidate sets limit the result. Preserve failed scores
with those qualifications even if declarations remain unresolved.

## Evidence preservation

[Closure evidence](../evaluation/phase5/closure-evidence.json) records the source
commit, published receipt hashes, frozen scorer/model inventory and actual remote
acceptance/review observations. Private labels/photos are not copied into Git or
printed. The unchanged complete matching result remains in Elnamla's custody,
SHA-256 `d3fb3242977a793df1f88013ad51e14a310b3b6db3bc19141c580518d2593b82`.
The public redaction has a different hash by design; neither is overwritten.
The amendment and protocol are immutable inputs to this consolidation, even where
their historical status text predates the final runs.

## Independent review and checks

PR #123 has a recorded Moayed approval on its supplied commit. At inspection,
#125/#126/#128/#129/#130 have no submitted reviews; merges and generic issue
approval do not establish an independent review of these final changes.
Qaid's [review preparation](MKT-PHASE5-INDEPENDENT-REVIEW.md) explicitly says its
AI-assisted findings await his confirmation. Reuse actual human review records
if supplied; do not invent reviewer acceptance or reopen completed technical work.

Baseline Foundation:
[main run 52172369348](https://github.com/Moayed8728/Platera/actions/runs/52172369348)
completed **SUCCESS, all four jobs**, on the inspected `33294bc` baseline.
PR #130's [Foundation run 52171903739](https://github.com/Moayed8728/Platera/actions/runs/52171903739)
passed all four jobs. A workflow run on the pushed closure branch is required
before handoff; its exact head/run/outcome is reported with the pushed commit.
It is not an independent human acceptance.

| Local command/check | Actual result |
|---|---|
| `uv run --project ai-service --locked python -m pytest scripts/tests -q` | 133 passed, 11 skipped, 9 subtests passed; optional training/image dependencies account for skips |
| `uv run --project ai-service --locked python scripts/protected_data_check.py` | 42/42 passed; runtime recognition still disabled |
| `uv run --project ai-service --locked python scripts/verify_model_evidence.py` | 24/24 historical model-evidence checks passed |
| `uv run --project ai-service --locked python scripts/final_test_gate.py` | Both CLOSED because already scored once |
| Read-only final-summary consolidation | Exactly equals the committed aggregate; no inference or scientific rerun |
| Committed-byte inventory, amendment hash and relative links | 52 frozen paths unchanged; exact accepted study digests reproduced; all edited-document links resolve |

Historical model check messages such as "test not scored" refer to old artifact
records at their creation time; they are not a fresh claim that the separately
recorded final studies never ran. CI/regression checks use synthetic fixtures and
integrity checks, not the protected evaluation commands.

## Tracker reconciliation for the human lead

Read-only GitHub status at inspection; no issue was changed by this branch.

| Issue | Actual state | Coverage / correct next disposition |
|---|---|---|
| #42 EVAL-001 | OPEN | Partial: consolidated final measurements complete; methodology scope, missing ablation/review evidence, declaration/deviation disposition and final independent acceptance remain. Not ready to close |
| #24 ANN/DNN | OPEN | Final evaluation complete with negative activation decision. Full acceptance remains partial on independent-label provenance and review; not a reason to rerun or enable |
| #25 CNN | OPEN | Final negative study complete. Full issue still promises verified source/session grouping and bounded upload/inference, while source sessions are unverified and runtime upload remains deliberately unimplemented/disabled. Do not claim the entire issue satisfied or implement an unsafe runtime to close it |
| #40 EVAL-002 | CLOSED | Historical tracker state retained; source/session and declaration qualifications are carried explicitly into #42. Its closed state does not certify those missing records |
| #23/#28 | OPEN | Related extraction/ranking evidence is qualified above. This evaluation handoff is not full implementation-issue acceptance |
| #33/#41 | OPEN | Phase 4 integration dependencies remain open in the tracker. Lead reports Phase 4 accepted; reuse its evidence and reconcile tracker state separately, without repeating implementation or unwitnessed acceptance |
| #43/#44 | OPEN | Future QA/release responsibilities, not started by this assignment |

All final model scoring is completed. No new protected evaluation, training or
gate change is a prerequisite invented by this closure. Genuine outstanding
actions are exactly the methodology/evidence disposition, personal
declaration/deviation reconciliation, and independent final review/lead
acceptance in [the action card](../evaluation/phase5/MINIMAL-ACTIONS.md).
The [prioritized Phase 6 backlog](../evaluation/phase5/PHASE6-PRIORITIES.md) is
prepared, not executed. No mandatory Phase 5 requirement is silently deferred.
