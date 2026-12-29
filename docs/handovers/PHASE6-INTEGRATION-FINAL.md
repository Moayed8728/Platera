# Phase 6 targeted final integration

Historical integration receipt retained below. The
[final engineering handover](PHASE6-FINAL-ENGINEERING-ACCEPTANCE.md) adds the final
476 distinct Java checks, live Flutter customer journey, Android debug build and
remaining human/device acceptance. Dr. Sim's permission is now confirmed by the
lead and Amendment 1 accepted by both owners through PR #158. Independent model
acceptance and release authorization remain required.

Baseline `702a090`, 29 December 2026. Refs #43. Codex assisted the implementation,
technical review and automated verification. This report supplies technical
evidence; human acceptance is recorded separately.

## Merged dependencies and migration

PR #147 reserved V16 at `8a9af63`; PR #148 merged the Cognitive implementation at
`7880fb9`; PR #149 merged Administration persistence/security at `702a090`.
Qaid's Flutter implementation is merged through PR #146 (`703c0e5`). The unchanged
`ConversationStorage` port connects the controller and Administration store.

The isolated Compose project `platera-phase6-final` started with Flyway target 15
and memory off. It contained six synthetic users, six listings, six inventory rows
and one recipe. A new synthetic account was authenticated before upgrade. The
same volume was then upgraded to target 16, with memory enabled only in the
ignored test override. V16 is successful in Flyway history. The baseline records
and authenticated session survived. No volume or existing data was deleted.
The repeatable seed and filled-database V15-to-V16 test are reused from the merged
Administration tests and rechecked by the targeted migration test.
The approved `scripts/phase6-live-fixture.sql` supplied the missing synthetic
pickup slot in this isolated stack. Without that slot the authoritative service
correctly refused a basket despite available stock. With it, the confirmed context
produced a live `RECOMMENDED` result. No inventory or allergen facts were changed.

## Automated live evidence

The [live receipt](../evaluation/phase6/memory-live-final.json) records actual
Java/PostgreSQL/Python calls using synthetic customers. It covers default-off
consent, stale consent-switch updates, multi-turn corrections, repeated facts,
allergy/diet retention, explicit retraction confirmation, three-context limits,
deletion, cross-context allergy isolation, cross-customer read/search isolation,
unresolved safety questions, expiration and immediate consent withdrawal.

Expiry was simulated by aging only a synthetic context's created/expiry timestamps,
preserving SQL constraints. Exact idle/absolute boundaries, deletion jobs, concurrent
creates/confirms/deletes and consent races are exercised by the test-clock storage
tests. Synthetic test credentials and session tokens remain under ignored artifacts.

`conversation_live_test.dart` uses Qaid's actual Dio repository and JSON decoders
against the live stack, including create, confirmation, follow-up, recommendation,
fixed allergy codes, list, deletion and withdrawal. It passed. Enable it explicitly
with `PLATERA_MEMORY_LIVE=true` and run
`flutter test test/features/cognitive/conversation_live_test.dart` against the
isolated backend at port 18099. It is skipped in ordinary CI, which has its own
Java/Python journeys. The existing 37 Flutter conversation/recommendation tests
passed, and analysis reported no issues. This is automated client compatibility
evidence, with no claimed physical phone/tablet or human UI acceptance.

## Findings 9 through 13

- **9. Unrecognized safety wording.** The context processor names recognized
  exclusion/allergy/diet cues, including skip, taknak, react-to and pantang. An
  unparsed remainder opens all safety kinds conservatively. A recognized cue
  never proves the rest of an unknown message safe. Flutter describes an unread
  message truthfully rather than claiming the customer declared all three kinds.
- **10. Repeated facts.** Recognized identical facts now return `UNCHANGED` with
  no reopened restriction. Existing open questions remain in Java and cannot be
  cleared merely by repeating a confirmed fact. Budget and allergy repeats were
  checked against the live store.
- **11. Invalid text.** Java checks blank, length and control characters before
  `beginTurn`, so an invalid request cannot change the pending-message gate.
- **12. Selective retractions.** Unsupported wording such as “broccoli is ok now”
  still asks for clarification. The supported explicit `no allergies` proposal
  requires the separate safety confirmation; reset deletes the selected context.
  `dropOpenRestriction` clears unanswered questions while retaining confirmed
  restrictions. No new retraction grammar or weaker confirmation rule was added.
  Human release acceptance should acknowledge this bounded language coverage.
- **13. Budget wording.** `MINIMUM_UNPROVEN` now explains that no plan fits the
  current budget and the lowest workable budget has not been established. It no
  longer blames the food catalog when that code accompanies `NO_VALIDATED_SCHEDULE`.

## Storage/security review and checks

Reviewed the V16 constraints, owner predicates, consent-row-first locking,
revision/generation rechecks, late-answer handling, explicit safety comparison,
deletion/withdrawal, no-content replay keys and five-minute retention job.
Authorization uses fresh authenticated identity, with closed customer-only routes
while disabled. Reads cannot extend lifetime. Sources and Java recommendation
validation remain authoritative. The review is AI-assisted technical evidence,
without a fabricated human sign-off.

Local results include 437 Python tests passed. Targeted Java classes ran 62 tests:
24 storage, 10 safety rules, seven HTTP authorization, 12 real-Python journeys,
six controller and three migration tests. The first host-to-Python journey run
failed because the test port was attached only to an internal Docker network.
After exposing that port solely in the ignored loopback test override, all 12
journeys passed. The other 50 targeted tests passed. Production networking was
unchanged. Final Foundation results belong to the pushed PR head.

## Independent evaluations and release decision

Main's model gates remain closed. PR #150 (`a17ab6f`), merged during this assignment as `4124ee2`, records
acceptance of M2/M3/V2/V3/V4/N2/N3 by Elnamla and Moayed, with request-run
authorization reported from team chat. Reuse those merged records;
do not ask for duplicate rule approval. That branch explicitly says all tests
remain closed. No independent Phase 6 model acceptance results exist.

Still required are declared/frozen candidate and scorer identities, frozen data,
independent labels/provenance as applicable, protocol checksum acceptance and
per-run authorization. Matching needs the model bundle and blind labels; vision
also needs the remaining photo inventory. Requests need the final parser declaration
and Malay review. Pretrained academic permission remains unconfirmed in the latest
handover. Phase 5 ANN/DNN/CNN failures remain binding. No protected labels were
opened, experiments rerun, weights modified or neural model activated.

Elnamla's actual privacy approval is recorded in `d40be7d`, so the earlier pending
table entry is reconciled. The merged PRs contain no recorded independent GitHub
implementation reviews. The release switch remains off pending recorded human
implementation/security and customer acceptance. Only the isolated test stack was
enabled. Default activation must follow the lead's release decision after review.

## Final remaining checklist

PR #152 (`1aaf05a`) adds Elnamla's second integration check and six further
real-Python journey cases, including persistence of unanswered questions after
later clear messages. His report records 65 conversation checks, 437 Python
tests and 104 Cognitive Flutter tests passed. These remain automated evidence.
Finding 14 concerns two remaining inferred safety kinds being attributed to the
customer. The follow-up wording uses unresolved questions consistently for any
number of open kinds, including the separate confirmation dialog. A widget
regression supplies DIET/EXCLUSION after a later message and checks that searches
remain blocked without asserting a customer declaration.

The stricter pending-question behavior is retained. The earlier contract phrase
about any clear message reopening search conflicts with it. The lead and Elnamla
still need to record their contract decision. This wording fix changes no API,
state, safety rules, retention or model gate, and supplies no model evaluation score.

- Merge this focused integration fix after eligible independent review. Qaid reviews
  the customer wording/client compatibility; Elnamla reviews controller boundaries;
  Moayed records the human review of Administration persistence/security.
- Record customer screen acceptance and the bounded retraction behavior. Physical
  phone/tablet and release signing evidence remain in the Android release runbook.
- Use PR #150's merged protocol approvals and finish candidate/data freeze,
  independent evaluation and academic requirements before any model activation.
- Record the lead's memory release switch decision after the required reviews and
  final-head CI. #43 remains partially covered; Phase 6 is not declared accepted.
