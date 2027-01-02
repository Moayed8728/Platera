# Remaining Cognitive scope dispositions

The [closure handover](PHASE6-CLOSURE.md) records the subsequent resolution of X04 and X06. This document retains the original results and proposed dispositions.

Final engineering round, 29 December 2026. Refs #43. Codex assisted inspection and
documentation. These are proposed dispositions for the responsible human owners,
without silently waiving an assessed requirement.

| Item | Implemented behavior and evidence | Prerequisite and proposed disposition |
|---|---|---|
| Persistent personalization | Explicit feedback, idempotent submissions, independent consent/reset/withdrawal and per-customer bounded preference weights are implemented. Synthetic integration exercises consent and persistence. | No purpose-approved Phase 6 customer-behavior corpus and matching permission for a new trained personalization study is identified in the current handovers. Keep the existing neutral cold start and incremental logic. Propose deferring a stronger learned model and real-user effectiveness claims until approved data and an evaluation plan exist. Moayed must accept that limited claim, and obtain academic approval if the assessed scope requires the deferred study. Synthetic clicks are not customer behavior. |
| Expiry-specific repair reason, X04 | Repair uses fresh purchasable offers and safely proposes replacements. A missing offer receives a general unavailable/unverified explanation. The 164-case live run still reports an exact-reason mismatch. | `MealPlanFacts` exposes available listings and reviewed storage evidence. A disappearing ID alone cannot distinguish expiry, delisting, moderation and other causes. The stored purchase has no authoritative historical reason. Garrah/Merchant and Moayed must approve an authoritative status/history projection before implementation. Propose retaining the truthful general explanation for this release, subject to explicit owner/academic disposition where required. Existing checkout expiry validation remains mandatory. |
| P08 and X06 reason assertions | Both requests are safely withheld with no basket. P08 returns `STORAGE_UNVERIFIED`; X06 returns `INGREDIENT_UNAVAILABLE` plus `UNVERIFIED_FACT`. | The older public journey script expects broader legacy codes. Preserve its original results. Ask the release owner to accept these accurate reason differences or agree a specific contract change. Do not fabricate an exact stock cause from absent data. |
| T-E01 and T-E08 shared sentences | The typo and unspecified substitution produce clarification. No unsupported ingredient or unconfirmed swap is used. | Preserve the original expected-result mismatch and record bounded language coverage. Any additional language behavior is a separately reviewed candidate, with no protected-data tuning. |
| Selective restriction retractions | Unsupported sentences such as “broccoli is ok now” ask back. Reset/deletion and explicit confirmed `no allergies` are supported. Open-question dismissal keeps confirmed restrictions. | Record this language limitation in human acceptance. No new grammar or weakened confirmation is introduced in the final engineering round. |

The final live service driver returned five unmatched original expectations out
of 164 cases. All 69 valid-basket checks, 57 quote imports and 53 checkouts passed.
Its exit code remains 1 and its five original failures remain visible. The full
main regression and the focused live Flutter checkout run provide separate evidence.
No failed original expectation is relabeled as a protected or scientific pass.

Pending owner decisions above are not Phase 6 acceptance. Where a requirement is
mandatory, its implementation or formally approved scope amendment is needed
before closure. The approved independent evaluation is Elnamla's separate work.
