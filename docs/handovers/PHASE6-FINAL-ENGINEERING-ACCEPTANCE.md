# Phase 6 final engineering and acceptance handover

29 December 2026. Moayed's Cognitive work and expressly assigned takeover of
Qaid's remaining customer verification. Refs #43. Prepared with Codex assistance.
This records automated engineering evidence, not human acceptance or Phase 6 closure.

## Baseline and delivery

Application baseline `25a6e88` contains PR #157. This delivery incorporates
`282b00c`, PR #158, which records both owners' acceptance of Amendment 1.
Neither merge changes application code relative to the tested application baseline.
Branch `feature/phase6-final-engineering-acceptance` includes decisions `ba92307`
and engineering evidence/live Flutter coverage `6c7b8fd`. The branch's final Git
head identifies this handover revision. Independent review and Foundation on the
final synchronized head are required before merge.

## Completed engineering verification

The original, unchanged `scripts/customer_journeys.py` ran against isolated live
Java, PostgreSQL and Python services using disclosed synthetic development fixtures.
All 164 scenarios executed without infrastructure failures. Valid baskets were
69/69, quote imports 57/57 and checkouts 53/53. Plan purchases were 3/3, repair
checks 5/5 and what-if checks 5/5. The original command exited 1 with five
expectation mismatches; these have not been removed or reclassified as passes.

T-E01 (`chikcen`) and T-E08 (unspecified swap) clarify safely. P08 and X06 refuse
unsafe/unavailable material but return different reason codes from the historical
expectations. X04 lacks the historical authoritative expiry fact required for a
specific expiry explanation. See [scope dispositions](PHASE6-SCOPE-DISPOSITIONS.md)
for exact limitations and proposed decisions. No production fix or scope waiver
is claimed for these five cases.

Expanded `mobile/test/features/cognitive/conversation_live_test.dart` now exercises
the real Flutter Dio clients through marketplace filtering/details, recommendation,
quote import, pickup, checkout, same-key checkout replay, order history,
cancellation, conversation restrictions/deletion/withdrawal and token clearing.
The live test passed against the real isolated services. It does not substitute
for operating customer screens or a physical camera.

| Check | Actual result |
|---|---|
| Python, `uv run --locked pytest` | 450 passed |
| Script suite | 211 passed, 11 optional ML environment skips, 9 subtests |
| Flutter unit/widget suite | 227 passed, 1 opt-in live test skipped |
| Opt-in actual Flutter client/live service test | 1 passed separately |
| Java clean verify | 442 passed, 34 external PostgreSQL checks skipped |
| Six external PostgreSQL classes, separate fresh database | All 34 passed, no skips |
| Distinct Java checks exercised across both runs | 476 passed |
| Android debug build and APK signature verification | Passed |

Structured public counts and original mismatches are in
[final-engineering-acceptance.json](../evaluation/phase6/final-engineering-acceptance.json).
Raw local logs are under ignored `artifacts/phase6-final/`, including
`python-final.log`, `script-tests-final.log`, `java-final.log`,
`java-external-db.log` and `android-debug-build.log`. Raw replies, credentials and
account tokens are excluded from Git. No protected scientific experiment was run.

## Memory, migration and owner review

The existing non-destructive V15-to-V16 receipt and live memory evidence remain
valid. This round reran storage, retention, revision/concurrency, HTTP/controller,
authorization and real Python checks. A separate regression database was created
without removing existing databases or Docker volumes. No migration was rewritten.
Production memory remains disabled by default; only the isolated test override
enables it.

The [V16 technical review](PHASE6-V16-TECHNICAL-REVIEW.md) supplies exact schema,
Java source references, test evidence and privacy limitations. The recommendation
is scoped approval after Moayed personally reviews those findings. His personal
approval has not been entered. Elnamla must independently review any security or
session changes; Garrah owns Merchant/expiry and collection semantics. Current
branch review must be independent of its implementation.

## Android and human acceptance

Current debug APK is
`C:\Platera\mobile\build\app\outputs\flutter-apk\app-debug.apk`, SHA-256
`f120a11526355c4d99778b6ae1bfcb7741e05d9df2bd7aa09a61c2a0e6e9ed2d`.
It uses the development origin `http://localhost:8080`.
No attached device or emulator was reported by ADB. Signing credentials and an
authorized HTTPS release origin were unavailable, so a legitimate release APK
and physical startup/camera/performance/crash results remain outstanding.

The [human acceptance checklist](PHASE6-HUMAN-ACCEPTANCE-CHECKLIST.md) contains
exact installation, reverse-port, startup, crash-log, frame and memory commands,
the customer/memory screen checklist and required witnesses. Moayed owns the
customer takeover. No Qaid signature or jointly witnessed acceptance is invented.

## Evaluation and scope boundaries

[Recorded lead decisions](../evaluation/phase6/LEAD-FINAL-ROUND-DECISIONS.md)
and PR #158 establish Amendment 1 acceptance and the lead's conditional evaluation
authorization. Dr. Sim's pretrained-model permission is recorded as the lead's
confirmation, without fabricated correspondence. Required independent labels,
Malay review, final dataset freezes and checksum approvals still control opening
protected tests. Elnamla owns those evaluations and their published aggregate
decisions. No results are inferred from development performance.

Frozen ANN, DNN, E5, custom CNN, MobileNetV3 and EfficientNet remain unchanged and
disabled. Parser V6 remains a frozen evaluation candidate. The
[activation runbook](PHASE6-ACTIVATION-RUNBOOK.md) identifies candidates,
authoritative hashes, preprocessing, thresholds, missing runtime integration,
fallback, authorization and rollback. Independent acceptance alone does not silently
install a missing runtime loader or authorize release.

Learned-personalization performance claims lack an approved real feedback corpus.
Expiry-specific repair needs an authoritative historical status contract. The
[scope dispositions](PHASE6-SCOPE-DISPOSITIONS.md) propose bounded deferrals for
owner/academic decision; no mandatory assessed requirement is silently waived.
Historical Phase 5 protocol/declaration limitations remain unchanged.

## Final closure checklist

- Independent review and all four Foundation jobs on the synchronized delivery head.
- Moayed's personal V16 approval and actual customer screen acceptance.
- Physical phone/tablet, camera and startup/crash/performance evidence.
- Legitimate release credentials and approved HTTPS deployment configuration.
- Explicit owner/academic disposition of the documented residual scope and mismatches.
- Elnamla's blinded labeling, Malay review, final freezes/checksum approvals and
  independent aggregate evaluation decisions.
- Controlled implementation/verification of accepted candidates only, followed by
  explicit release authorization, post-activation regressions and final acceptance.

Phase 6 remains open. Phase 7 has not begun.
