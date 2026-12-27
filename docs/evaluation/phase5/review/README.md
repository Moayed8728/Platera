# Phase 5 acceptance: start here

Owner Moayed Mohamed. Refs #42/#24/#25. This packet continues accepted main `6a097ac`, which contains `ec8ee6b`. Completed experiments and their original evidence are unchanged. These are actionable human tasks; no signatures, labels, acceptance or activation is supplied by this packet.

Before starting manual annotation, check the [proposed objective-method amendment](../ACCEPTANCE-AMENDMENT.md). The lead authorized its preparation to reduce workload; it is not active until actually reviewed and accepted. The original procedure below remains available and its gates are unchanged.

## Exact outstanding counts

| Work | Outstanding now | Basis |
|---|---|---|
| Independent NLP prompt annotations | **40 distinct prompts, each reviewed twice: 80 complete annotation records** | Minimum 40 prompts in EVALUATION_PLAN.md. The prior 13 fully annotated parses are exposed AI-assisted development labels, not completed independent human annotations. The nominal arithmetic 40−13=27 is not a valid independence credit. |
| Suitability on the frozen legacy benchmark | **38 cases × two reviewers = 76 judgments** | scenarios.json has 30 basket cases and 8 edge cases. Include E07 service outage as a correct unavailable/empty outcome; do not silently drop it because a prior journey run used 37 sentences. Each judgment contains expected outcome, acceptable recipe set and reasoning. |
| Disagreement adjudication | Count unknown until both independent sheets are submitted | Every disagreement must be resolved or explicitly excluded with a reported denominator before scoring. |
| Broader unseen suitability study | **No approved fixed count exists** | The plan asks for diverse recipes/stores/languages and blinded suitability, but specifies no sample count. The 38 public, single-recipe cases cannot be called unseen or evidence of broad suitability. Do not invent a minimum or an approval. |
| Protected protocol acceptance | **Four personal study acceptances**: Moayed and Elnamla each accept matching and image hashes; **two** lead run authorizations; **two** Elnamla image confirmations | Exact JSON fields and gate requirements are in MOAYED.md and ELNAMLA.md. No completed records were found in current protocol. |

The 80 NLP records are prompt-level sheets, not 80 scalar fields. Each records all seven existing extractor fields (560 explicit field values across two reviewers), missing values, outcome and uncertainty. An absent scalar is null; an absent list is []; ambiguous facts require clarification, never an invented safe negative. Individual filled values are human work. All 40 prompts must be authored independently before distribution; evaluate once after labels are locked. Candidate and keyword baseline receive identical cases.

## Roles and files

- [Elnamla: author, freeze, custodian and protected evaluator](ELNAMLA.md).
- [Qaid: first independent annotation](QAID.md).
- [Garrah: second independent annotation and catalog facts](GARRAH.md).
- [Moayed: exact approvals, boundaries and activation decision](MOAYED.md).

Authority: [evaluation plan](../../../EVALUATION_PLAN.md), [independence instructions](../../../handovers/PHASE3-INDEPENDENT-EVALUATION.md), [final protocol](../../FINAL_TEST_PROTOCOL.md), existing final_test_gate.py. Two independent reviewers and disagreement resolution are required. Qaid/Garrah split is this task's proposed operational allocation, not a forged personal role acceptance. Each declares actual availability/exposure. If either authored the specific frozen case or saw the other's answers/predictions, record the conflict and have the custodian allocate an independent replacement before counting that judgment.

No AI prefilled answers, existing gold, model ranking, prediction or another reviewer's judgment is included. Public legacy suitability labels are already exposed in Git; disclosure is mandatory, and removing them from the packet does not erase prior exposure. NLP prompt texts and completed human labels are kept outside the developer repository. The current parser must remain frozen while Elnamla holds new labels; do not paste labels into an AI assistant or send them to Moayed before the protected evaluation/reporting decision.

## Commands and submission

Run from C:\Platera using Python 3.12 (or the existing service interpreter). The generator is standard-library-only.

```powershell
py -3.12 scripts/phase5_review_packets.py prepare --out C:\Platera-review\phase5-acceptance-ec8ee6b
# Elnamla authors inputs-to-author.json and fills his own custodian.json; then:
py -3.12 scripts/phase5_review_packets.py distribute C:\Platera-review\phase5-acceptance-ec8ee6b
```

Send Qaid **only** the qaid folder, and Garrah **only** the garrah folder, using the team's private file channel. The tool writes 40 blank NLP and 38 blank suitability entries to each. Human distribution/communication is not performed by this agent. Completed packets return privately to Elnamla at the same custodian directory, in qaid/ and garrah/. Never Git-add that directory or completed labels.

```powershell
py -3.12 scripts/phase5_review_packets.py validate C:\Platera-review\phase5-acceptance-ec8ee6b\qaid
py -3.12 scripts/phase5_review_packets.py validate C:\Platera-review\phase5-acceptance-ec8ee6b\garrah
py -3.12 scripts/phase5_review_packets.py compare C:\Platera-review\phase5-acceptance-ec8ee6b\qaid C:\Platera-review\phase5-acceptance-ec8ee6b\garrah --out C:\Platera-review\phase5-acceptance-ec8ee6b\agreement.json
```

The validator checks structure and claimed declarations, not who actually typed them. Compare emits counts/disagreement IDs only to a private file and prints no labels. It does not adjudicate or release data. Elnamla verifies personal evidence, freezes final labels/predictions and publishes only reviewed aggregate results, hashes, exposure statements and conclusions to #42 through his own account. Human acceptance evidence may link existing records instead of repeating an approval. No inference, protected scoring or completed experiment rerun is part of packet preparation.

## Closure checklist

Keep #42/#24/#25 partial until their full independent data, comparisons, review and current CI criteria pass. Complete frozen-protocol checks before one-time neural scoring. Reuse existing component/integration results. Feed genuine independent findings into the existing report without replacing its development results. Check activation gates; a gate passing its data/signature preconditions is permission to score, not model acceptance. Failed models remain withheld. Request lead-owned PR/review/merge under AGENTS.md; do not manufacture signatures or a phase-complete tag. No Phase 6 work is authorized here.
