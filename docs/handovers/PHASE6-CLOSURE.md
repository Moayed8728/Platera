# Phase 6 engineering closure

**Experimental development is frozen. Formal Phase 6 acceptance remains open under [#43](https://github.com/Moayed8728/Platera/issues/43).** The review branch is `integration/phase6-final-cognitive`, synchronized with `origin/main` at `1e96d5f` and continuing from the consolidated `6ec29fc`. The [master study document](../PHASE6-MASTER.md) is the index to the scientific results, architectures, recoveries, mathematics, source, dataset lineage and distribution conditions. The [candidate lock](../evaluation/phase6/final-candidate-lock.json) binds all five selections. The active parser is V5. Ingredient aliases and manual camera entry remain the fallbacks, and conversational memory defaults off.

## Functional acceptance

| Requirement | Evidence and criterion status |
| --- | --- |
| V3-01 Request understanding | V5 live with deterministic admission and ambiguity clarification. V8 development complete, awaiting independent N1–N3 and separate reviewed Java admission. The two legacy language mismatches below remain visible. |
| V3-02 Ingredient matching | Completed the required baselines, custom ANN/DNN and semantic recovery. Both contextual candidates await independent M1–M3. The runtime uses approved deterministic aliases. |
| V3-03 Camera recognition | Original CNN, transfer-learning comparisons and selected CNN/ViT evidence preserved. Both selected candidates await independent V1–V4. Manual entry verified through the isolated stack. Physical camera behavior remains pending. |
| V3-04 Symbolic knowledge and validation | Recipe/ingredient relationships, exact units, curated conditional substitutions and Java validation checked. Only fresh Merchant metadata authorizes a purchase or safety claim. Any model proposal adapter still requires a separate reviewed taxonomy contract. |
| V3-05 Constrained search | Exhaustive, greedy, A* and branch-and-bound comparison retained. Both bounded approaches reached all 27 solvable cases in the 40-case oracle study. The runtime distinguishes search exhaustion from proven infeasibility and enforces package, budget, one-store, stock and reuse rules. |
| V3-06 Fuzzy ranking | Memberships, Mamdani inference, defuzzification and weighted baseline preserved. Ranking runs after deterministic hard-constraint filtering. |
| V3-07 Repair | Fresh snapshot, minimal repair preferences and explicit application. X04 and X06 use verified expiry/stock facts for purchases already saved in the owner's plan. Confirmed orders are untouched. |
| V3-08 What-if | Verified alternatives, bounded relaxations, explicit authorization of a named substitution and no implicit relaxation of hard restrictions. |
| V3-09 Multi-day plans | Verified two/three-day plans, storage/expiry evidence, conserved quantities, exact budget and pickup, and explicit selection and confirmation. P08 preserves the approved storage-specific refusal. |
| V3-10 Pantry | Java-owned persistence, quantity/unit checks, idempotent consumption and ownership verified. Manual entry is operational. Camera-assisted recognition remains gated. |
| V3-11 Personalization | Consent, reset, withdrawal, neutral cold start and bounded preference updates verified with synthetic fixtures. Static-versus-adaptive comparisons have simulated scope. Real customer effectiveness remains unverified. A stronger learned system is future work under the current freeze. |
| V3-12 Workflow | Existing LangGraph recommendation, clarification, planning, repair, what-if and failure handling verified. No change to production routing of model perception. |
| V3-13 Flutter usability | Role routes, shopping, pantry, plans, substitutions, memory and fallback are covered by automated checks. Human usability, real Android camera and physical phone/tablet evidence remain pending. |
| V3-14 Commercial and authority | Java remains authoritative for identity, prices, orders and inventory. Existing cart revision, transactional pickup, retry, collection and permission evidence is retained with #41. The renewed synthetic run covers quote, cart and checkout without changing the transaction. |

QA-001's functional and security checks have automated evidence for the supported prototype and the explicit limitations below. Regression after integration is required on this branch. Android E2E/usability and target-device performance still require physical devices. Planned correctness gates for the five final selections still require independent results. A successful Foundation run covers the technical checks, while independent scientific and human acceptance have their own records.

## Resolution of the five historical journey cases

| Case | Outcome and disposition |
| --- | --- |
| `X04` | Java now verifies `EXPIRED` for the saved listing ID and emits the expected `EXPIRY`. Repair uses only offers eligible in the fresh snapshot. |
| `X06` | Java now verifies `OUT_OF_STOCK` for the saved listing ID and emits the expected `STOCK`. No basket is proposed. Unverified and mixed causes retain their own explanations. |
| `T-E01` | V5 asks for clarification on unknown alias `chikcen`. Legacy expected a recommendation. Moayed and the affected customer owner decide the legacy coverage disposition. |
| `T-E08` | An unspecified alternative for broccoli asks for clarification. Legacy expected automatic cauliflower selection. The affected owners decide the legacy expectation against the approved requirement for an identified, confirmed substitution. |
| `P08` | A plan is withheld with `STORAGE_UNVERIFIED` for missing storage evidence. Legacy expected the broader `UNVERIFIED_FACT`. The affected owners record the reason-code disposition while preserving the storage rule. |

Only owner-authenticated, server-stored prior purchase IDs are eligible for the repair lookup. Existing `MerchantCatalog.offer` status is read from the same repeatable-read snapshot. Missing, inactive or pickup-ineligible offers retain a generic explanation. This alters no schema, public contract, pantry allocation, inventory, cart or order behavior. Original fixture expectations and prior receipts are intact. [Prior dispositions and original run](PHASE6-SCOPE-DISPOSITIONS.md)

## Memory, migrations and security

| Requirement | Automated evidence and boundary |
| --- | --- |
| Separate opt-in and safety | Opt-in/withdrawal, reset, switching, unresolved safety and confirmation tested through Flutter, Java and Python in an isolated stack. Confirmed restrictions persist within a context, and never transfer between unrelated contexts. Unsupported selective retractions clarify. |
| Retention and concurrency | Store and controller tests cover owner scope, stale revisions and replay, three contexts, 30-minute idle and two-hour absolute expiry, revision checks and deletion. Rules tests cover unresolved constraints. Live cross-account authorization and concurrency checks run with PostgreSQL in Foundation. |
| Privacy | Structured normalized fields and reason codes, without raw chat retention. Memory remains globally off unless authorized separately. Java persists state and validates access and authoritative facts. Python has no database access. Operational backup/retention policy and final affected-owner release review remain human decisions. |
| Flyway and contracts | V15 substitution consent and V16 memory apply successfully on a fresh PostgreSQL volume. Reuse the [historic V16 review and compatibility evidence](PHASE6-V16-TECHNICAL-REVIEW.md) for existing-data preservation and Moayed's reviewed storage approval in [#160](https://github.com/Moayed8728/Platera/pull/160). The current change introduces no migration and uses the existing public reason codes. |

## Verification evidence

- Focused Java check scheduled 88 tests. 82 passed and 6 live-service tests were skipped in that invocation. The live Flutter opt-in checkout test used the real Java, PostgreSQL and Python services. The safe model-off behavior is also covered by the prior [frozen compatibility receipt](../evidence/phase6-final-integration/candidate-smoke.json) and Foundation.
- The unchanged journey driver matched 161/164 original expectations, with 69/69 valid baskets, 57/57 quote imports, 53/53 checkouts and zero infrastructure failures. The 60 feasible journeys measured 187.7 ms p50 and 363.2 ms p95 on one local client. The runner exited `1` for the three unresolved expectations. [Closure journey receipt](../evidence/phase6-closure/live-journeys-summary.json)
- The earlier synchronized head `6ec29fc` passed all four [Foundation jobs](https://github.com/Moayed8728/Platera/actions/runs/53265323116), with 530 Cognitive tests and 91 focused experiment checks recorded in the [consolidation handover](PHASE6-FINAL-CONSOLIDATION.md). Use the [Foundation runs for the closure branch](https://github.com/Moayed8728/Platera/actions/workflows/foundation.yml?query=branch%3Aintegration%2Fphase6-final-cognitive) and record the result for its exact final head before merging.

## Android bench and physical-device instructions

The verified debug APK is `C:/Platera-review/phase6-final-integration/platera-phase6-debug.apk`. SHA-256 `ebfef2e72700ff31ebc8e18eb342707a98b7004a235416b825d033dabe00a197`. Android signature scheme v2 verified. The closure change touches Java only, so the existing APK's Flutter inputs are unchanged. No phone or tablet was attached. Release signing inputs and an approved HTTPS origin were unavailable.

1. Start a fresh, synthetic Compose project with Java on host port `18099` using the [test fixture procedure](PHASE6-FINAL-CONSOLIDATION.md#reproduction-and-handoff). Enable memory only in its isolated test environment and seed `scripts/phase6-live-fixture.sql`. Use synthetic customer, merchant and admin accounts.
2. Test a USB-debuggable physical phone and tablet in turn. Select the serial reported by `adb devices -l` and verify the APK hash. The debug bundle calls `http://localhost:8080` on-device. Use USB reverse forwarding to the isolated Java backend.

   ```powershell
   $apk = 'C:/Platera-review/phase6-final-integration/platera-phase6-debug.apk'
   Get-FileHash $apk -Algorithm SHA256
   adb devices -l
   $device = '<serial from adb devices -l>'
   $package = 'com.platera.platera'
   adb -s $device getprop ro.product.model
   adb -s $device getprop ro.build.version.release
   adb -s $device getprop ro.product.cpu.abilist
   adb -s $device reverse tcp:8080 tcp:18099
   adb -s $device install -r $apk
   1..3 | ForEach-Object {
       adb -s $device shell am force-stop $package
       adb -s $device shell am start -W -n "$package/.MainActivity"
   }
   adb -s $device shell dumpsys gfxinfo $package reset
   ```

3. Complete the [human checklist](PHASE6-HUMAN-ACCEPTANCE-CHECKLIST.md). Exercise camera permission allow and deny, capture one authorized synthetic-object photo, verify manual entry and customer confirmation, finish plan/repair/checkout, exercise another customer's isolation and withdraw/delete memory. Include a denied request and interruption/recovery in both form factors. Record build, device, timestamp, scenario and witness for each pass or failure. Capture only synthetic screens and avoid credentials or identifiers.
4. Save `adb -s $device shell dumpsys gfxinfo $package framestats`, `adb -s $device shell dumpsys meminfo $package` and `adb -s $device logcat -d -b crash` with the cold-start results and screenshots outside Git. Use `adb -s $device shell screencap -p /sdcard/platera-acceptance.png` and `adb -s $device pull /sdcard/platera-acceptance.png <local-evidence-dir>` for a screenshot. Record model latency/camera acceptance only where a separately authorized candidate test actually ran. Remove forwarding with `adb -s $device reverse --remove tcp:8080` after testing.

## Issues, final review and Phase 7

| Issue | Classification |
| --- | --- |
| #23 NLP, #24 matching, #25 vision | Original bounded issues are closed. Final V8, contextual ANN/DNN and CNN/ViT development is complete and awaits fresh independent acceptance in #43. |
| #26–28 symbolic inference, search and fuzzy ranking | Original Phase 3 implementation issues are closed. Their engineering and comparison evidence remains linked in the master record. |
| #29 repair/what-if, #30 pantry/planner, #31 preferences, #32 workflows, #33 Java validation | Original Phase 4 implementation issues are closed. Verified closure evidence above covers their integrated engineering. Three original journey expectations remain visible under #43. |
| #36–39 Marketplace, customer AI, Merchant and Administration | Original implementation issues are closed. Human device/usability and affected-owner release review remain pending under #43. |
| #41 end-to-end transactions | Original issue closed. Existing human/transaction evidence retains its original scope. The new run is automated evidence. |
| #42 scientific evaluation | Original issue closed. Historical evaluation results stand. No reviewer authorization exists for scoring the final candidate roster as part of this closure. |
| [#43](https://github.com/Moayed8728/Platera/issues/43) Phase 6 acceptance | **Open.** Implementation handed over, fresh candidate acceptance and human/device checks outstanding. Record actual affected-owner review and any explicit scope decisions before closure. |
| [#44](https://github.com/Moayed8728/Platera/issues/44) release and assessed work | **Phase 7, open and outside this handoff.** Final engineering artifacts are ready for review. Release acceptance has outstanding conditions. |

**Moayed's decisions and actions.** Review the final branch with affected owners, including Garrah for the repair explanation and Elnamla for security. Reuse recorded approvals for their original scope. Record a decision on each of the three legacy journey differences. Retain memory off until customer acceptance and lead authorization. Coordinate fresh candidate protocols and manifests with Elnamla if final-model acceptance is required in the current academic scope. See the [master matrix](../PHASE6-MASTER.md#final-experimental-acceptance-matrix) for exact gates and exposure limitations. Obtain required academic scope clearance for DINOv2 and confirm source/weight redistribution before distribution. Finish the physical checks and arrange approved signing and HTTPS inputs for release. No unresolved assessed requirement has been waived or deferred here.

**Review and cleanup.** Open the [comparison](https://github.com/Moayed8728/Platera/compare/main...integration/phase6-final-cognitive?expand=1) using the [prepared PR body](PHASE6-CLOSURE-PR.md). Check that the head includes latest main, obtain affected-owner review, and verify all four Foundation jobs on the same head. After lead-controlled merge and a clean local worktree, use the commands below for a history-preserving merge. For a squash merge, confirm the GitHub merge commit and retained evidence before deleting the branch.

```powershell
gh pr create --repo Moayed8728/Platera --base main --head integration/phase6-final-cognitive --title 'Consolidate Phase 6 Cognitive evidence and verify final integration' --body-file docs/handovers/PHASE6-CLOSURE-PR.md
```

```powershell
git fetch origin
git merge-base --is-ancestor origin/integration/phase6-final-cognitive origin/main
# Continue only after the merge is verified.
git switch main
git pull --ff-only
git branch -d integration/phase6-final-cognitive
```

The lead can remove the remote integration branch after confirming the PR is merged and its evidence remains reachable. Retain existing frozen provenance refs and archives. No Phase 7 work was started. Encoder/LoRA upgrades, new model or data work, and production or retailer integration sit in the future study backlog in the master document. AI assistance was used for the closure diff, checks and documentation under the repository disclosure rules.
