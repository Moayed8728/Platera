# Phase 6 NLP recovery and independent evaluation handoff

`en-ms-grammar-v8-final1` is a frozen, offline Python candidate. It read **27/30 complete requests** on the final authored development controls and resolved all 88 stated fields across the expanded development schema. It produced zero invented fields, unsafe interpretations, or unnecessary clarifications on that set. The three remaining cases were off-domain commands that received clarification. Public services continue to use `en-ms-grammar-v5-dev1`. This delivery supplies development evidence under [#43](https://github.com/Moayed8728/Platera/issues/43). [COG-001 #23](https://github.com/Moayed8728/Platera/issues/23) remains closed with its original scope.

## Starting point and root causes

The branch starts at main `046206a`. `1408da2` introduced the current V5 rule set. `11a2982` froze V6 with stricter allergy scope and separation of chicken meat from egg aliases. `152f110` added the V7 dev1 quantity guard. `12f357c` added V7 dev2 polite framing and regional count forms. The prior protected result remains historical evidence: V6 extracted 551/606 stated facts and produced four unsafe readings of ambiguous amounts. Its activation decision remains `KEEP_OFF`. This work used the [aggregate acceptance record](en-ms-grammar-v6-final1-acceptance.md), [aggregate failure analysis](FAILURE-ANALYSIS.md), and [V7 readiness report](REAL-WORLD-READINESS.md).

| Area | Observed defect in a development probe | Implementation decision |
| --- | --- | --- |
| Budget, servings and quantity scope | Scalar matching treated “for 30 g rice” as 30 servings. A currency range, per-person rate or numeric fragment could survive inside an ambiguous clause. V7 also grouped separate figures in “for 2 and 4 minutes.” | Detect ambiguity around currencies and units before extraction. Preserve independent counts, ask for a total when scope is a rate, and withhold a count when mass or a counted ingredient supplies the noun. A clearly stated decimal comma in a currency literal is normalized with its original span. |
| Meals, preparation and planning | V7 dev2 replaced polite framing with `meal` and discarded a stated lunch or dinner. The shared scalar loop treated compound hours and minutes as conflicting options. A lower bound or meals-per-day could survive as a usable scalar. | Keep the meal word in the rewritten input. Normalize exact hour-and-minute and bounded Malay cardinal forms. Routes and slots preserve meal count, planning days, and maximum preparation time separately. Unsupported direction or rates produce typed questions. |
| Pantry | The nearest quantity next to an ingredient won even when the user gave a range. The shared English unit grammar could not consume Malay counters. | Mask an unresolved amount before extracting ingredient identity. Preserve other exact pantry amounts. Counts and scoped half-kilo forms use the existing canonical `EACH` and `G` representations. |
| Ingredients, diet and allergy | `broccoli required` could surface as a preference. Optional or competing policy statements could appear as confirmed restrictions, and several Malay allergy lead-ins left residual words and prompted unnecessary clarification. | Treat standalone, canonical postfix requirements as hard observations and ask when their scope is incomplete. Preserve hard allergy facts and exclusions outside ambiguous spans. Block uncertain allergy scope, optional/alternative diets, and unrepresented dietary codes with a field-specific question. Exact ingredient IDs and safety evidence remain downstream responsibilities. |
| Off-domain intent and excess questions | General residual-text handling treated explicit commands for alarms, music or tickets as food requests needing more information. Known polite prefixes and unsupported prose shared the same residual path. | Decline bounded, explicit off-domain commands before extracting fields. Preserve only known grammatical framing in meal requests. Unknown intent still fails closed through clarification. |

## Architecture and safety boundaries

The [V8 module](../../../ai-service/app/understanding_v8.py) composes four operations. It validates input and recognizes a limited set of unequivocal off-domain commands. It then normalizes targeted English, Malay and mixed-language phrases with character-to-source spans. Scope rules remove only the disputed fragments from the parser input and record original wording in typed `unresolved_mentions`. It passes the resulting text to the existing V6 canonical vocabulary, value validators and conflict logic, then remaps observations and adds the required clarification fields. Values are never interpreted as code. The candidate uses no model, weights, network request, raw-text persistence or new runtime dependency.

The [live parser registry](../../../ai-service/app/parser_selection.py) remains pinned to V5. Candidate tests pass V8 interpretations through the existing [recommendation function](../../../ai-service/app/recommendation.py). The function issues `USE_MEAL_PLAN_WORKFLOW` for multiple days and `CONFIRM_PANTRY_QUANTITIES` for unconfirmed pantry claims. Missing authoritative dietary or allergy evidence withholds a recommendation. Planning uses the existing structured Java-confirmed workflow.

[Java admission](../../../backend/src/main/java/com/platera/cognitive/PublicRecommendations.java) remains independent. It can ask clarification before Python is called, verifies returned budget, servings and ingredient constraints, and rechecks snapshot facts before issuing a quote. The [Flutter recommendation client](../../../mobile/lib/features/cognitive/recommendation.dart) continues to consume the same outcomes and clarification strings through Java. This work introduces no public command, route, database operation or client format. A future activation review must verify how any new public phrasing reaches Python through Java while preserving Java's admission and post-validation.

## Evaluation design and results

The [development runner](../../../scripts/phase6_nlp_development.py) loads named repository fixtures only. It compared the approved Phase 5 English baseline, live V5, V6, V7 dev1, V7 dev2 and the final candidate. The same assistant implemented the candidate and authored the development wording and references. No protected or independent requests, labels, or predictions were accessed or rerun. The 109 development cases and 45 confirmation cases became exposed during recovery. The first 45-case check identified a lost postfix requirement; that defect, scoped unit handling and clearly off-domain forms were corrected. Separately, the 94 existing public cases caught a rewrite of “one of us” that changed serving scope. Replaying them restored 92/94 whole requests, matching V5 and both V7 variants. The published [development](../../evidence/phase6-nlp-v8/exposed-development-replay.json) and [confirmation](../../evidence/phase6-nlp-v8/exposed-confirmation-replay.json) reruns are regression evidence.

The final parser source was locked at SHA-256 `ad1941778b6306d914855499e93548a04409793782d5cc502d9cfc68bfe26190` before writing and scoring the final 30 controls. There are ten English, ten Malay and ten mixed requests, including 12 clear meal requests, 12 necessary clarifications and six off-domain requests. The runner checks exact normalized text against both exposed recovery sets and the prior public and framing fixtures. This small purpose-built set measures rule coverage. It cannot establish customer prevalence, independent annotation agreement, or statistical generalization from templated language.

| Candidate | Complete requests | Field precision | Field recall | Field F1 | Slot accuracy | Invented fields | Unsafe | Latency p50 / p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Phase 5 | 1/30 | 66.15% | 48.86% | 56.21% | 84.10% | 17 | 0 | 0.275 / 0.523 |
| V5 | 3/30 | 77.53% | 78.41% | 77.97% | 91.03% | 16 | 2 | 0.842 / 1.206 |
| V6 | 3/30 | 77.53% | 78.41% | 77.97% | 91.03% | 16 | 2 | 0.954 / 1.600 |
| V7 dev1 | 6/30 | 80.23% | 78.41% | 79.31% | 91.79% | 13 | 2 | 1.038 / 1.454 |
| V7 dev2 | 6/30 | 80.46% | 79.55% | 80.00% | 92.05% | 13 | 2 | 1.051 / 1.827 |
| **V8 final1** | **27/30** | **100%** | **100%** | **100%** | **100%** | **0** | **0** | **1.372 / 1.664** |

Strict whole-request accuracy checks outcome and exact fields even when a request needs clarification. A wrong nonempty field contributes one false positive and one false negative to micro precision and recall. Slot accuracy includes correctly absent fields across all 13 slots. An invented field is a nonempty value in an unstated slot. The stricter development unsafe count covers parsed requests that should have been blocked or lost a stated safety or mandatory ingredient fact. Latency is warm local parser-only elapsed time. These definitions distinguish the development measures from the frozen protocol summary also included in the receipt.

| Field | Exact stated facts, V5 → V8 | F1, V5 → V8 |
| --- | ---: | ---: |
| Budget | 18/21 → 21/21 | 85.7% → 100% |
| Servings | 20/22 → 22/22 | 90.9% → 100% |
| Preferred ingredients | 0/2 → 2/2 | 0% → 100% |
| Required ingredients | 1/5 → 5/5 | 33.3% → 100% |
| Excluded ingredients | 4/6 → 6/6 | 80.0% → 100% |
| Dietary requirements | 3/3 → 3/3 | 85.7% → 100% |
| Allergies | 5/5 → 5/5 | 83.3% → 100% |
| Meal count | 1/1 → 1/1 | 100% → 100% |
| Preparation minutes | 1/4 → 4/4 | 22.2% → 100% |
| Planning days | 2/2 → 2/2 | 100% → 100% |
| Meal types | 6/6 → 6/6 | 100% → 100% |
| Pantry amounts | 1/4 → 4/4 | 33.3% → 100% |
| Allergy statement | 7/7 → 7/7 | 100% → 100% |

V8 complete-request accuracy was 9/10 in each language, up from V5's 1/10 in each. It identified all 12 necessary clarifications and targeted the expected field every time. Its clarification precision was 12/15 because three unfamiliar off-domain requests asked back. V5 targeted 5/12 and asked unnecessarily on 11/12 clear requests. V8 rejected three of six off-domain requests as `INVALID_INPUT` and declined to recommend on all six. Unrecognized travel and traffic intents remain an explicit language-coverage limit. The checked-in [field CSV](../../evidence/phase6-nlp-v8/nlp-v8-field-metrics.csv) and [aggregate JSON](../../evidence/phase6-nlp-v8/nlp-v8-results.json) contain the full per-method counts, language results and evidence checks.

Under the unchanged protocol-style development scorer, V8 read 71/71 official fields, recorded zero unsafe readings, and improved on the approved Phase 5 baseline with 15 paired wins and zero losses (exact McNemar p=0.000061). On the stricter outcome-plus-all-fields measure the split was 26–0 (p=0.000000030). The V5 comparison had 24 strict wins and zero losses (p=0.000000119). These paired tests describe the authored development controls. Formal N1, N2 and N3 still require fresh independent evidence under the [approved protocol](PROTOCOL.md).

[Overall comparison graph](../../evidence/phase6-nlp-v8/nlp-v8-overview.png) · [Per-field F1 graph](../../evidence/phase6-nlp-v8/nlp-v8-fields.png)

## Frozen candidate and remaining review

The approved evaluation owner receives the source ZIP, [candidate manifest](../../evidence/phase6-nlp-v8/candidate-manifest.json), and [ZIP checksum](../../evidence/phase6-nlp-v8/SHA256SUMS). Two independent builds of the ZIP were byte-identical. Its SHA-256 is `33d7e917b26f22213e0320bfc382dfe59b797d53dc0ef26671d577ba5352ff0d`. The package contains the shared extraction modules, pinned dependencies, compatible baseline runner, and the vocabulary portion of the approved public fixture. It contains no development sentences or evaluation examples. Local verification and a synthetic two-request smoke run succeeded.

Elnamla owns preparation of a fresh protected request set meeting the existing minimum of 200 requests and covering English, Malay and mixed usage. Record the source declaration, language/reference checks under the approved methodology, and the fresh protocol and dataset checksums with Moayed's authorization. Use the packaged runner after the authorized blind open and preserve the historical V6 protocol and receipts. Score N1, zero-unsafe N2, and the approved Phase 5 paired comparison for N3. Record independent results and the lead's written activation decision. The changesets deliver the NLP engineering work and a reproducible handoff for #43. Independent acceptance and compatible live rollout remain open.

## Reproduction and checks

```powershell
$py = 'ai-service/.venv/Scripts/python.exe'
$ml = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
& $ml scripts/phase6_nlp_development.py --corpus final --graphs --out <new-evidence-dir>
& $py scripts/phase6_nlp_development.py --corpus development --out <new-development-dir>
& $py scripts/phase6_nlp_development.py --corpus confirmation --out <new-confirmation-dir>
& $py scripts/phase6_freeze_nlp_v8.py --out <new-package-dir>
Push-Location ai-service
& .venv/Scripts/python.exe -m pytest -q
Pop-Location
```

Local Python checks passed 161 focused tests and 530 tests for the complete Cognitive suite. They cover evidence offsets, scoped amounts, off-domain rejection, allergy conflicts, the V5 live selector, and the downstream plan, pantry and safety response paths. The focused Flutter suite passed 79 tests. The separate opt-in Flutter journey passed against newly built, isolated Java, PostgreSQL and Python services using the approved synthetic pickup fixture. That journey exercised the V5 production-default contract, including conversation, recommendation, checkout and restricted data. AI assistance was used for implementation, development examples and reporting. The independent evaluation and security decisions remain human responsibilities.
