# V16 technical review for Moayed's personal decision

Final-round verification at `25a6e88`. The store, rules and V16 migration have no
diff from merged `702a090`, so the findings below remain applicable. The final
round reruns the complete Java suite and separate externally backed checks.
Recommendation for Moayed is **approve the scoped implementation after personally
reviewing this evidence and the documented retention/replay limits**. The
assistant's review and the architectural approvals do not supply his approval.

## Moayed's personal decision, 30 December 2026: approved

Moayed's words, sent in the team chat and passed on by Omar Elnamla:

> I have reviewed the V16 storage and security evidence and approve the implementation, including the documented retention, revision and replay limitations.
>
> I accept the documented limitations for Phase 6, with public deployment security requirements remaining outstanding for future production readiness.
>
> This is my personal implementation approval.
>
> Conversational memory activation remains subject to the remaining release acceptance requirements.

The approval covers the storage as merged in `702a090`; the store, its rules, the
clean-up job and V16 are unchanged on `main` `32c6c51`. It does not switch memory
on. Statements below that his approval is pending describe the time before it.

## Source references

| Concern | Exact source reference |
|---|---|
| Fixed sensitive-code domains, owner FK and database limits | [V16 SQL](../../backend/src/main/resources/db/migration/V16__administration_conversation_memory.sql#L1) |
| Consent, withdrawal and atomic deletion | [store choose](../../backend/src/main/java/com/platera/administration/privacy/ConversationMemoryStore.java#L69) |
| At most three contexts and independent creation | [store create](../../backend/src/main/java/com/platera/administration/privacy/ConversationMemoryStore.java#L91) |
| Pending-message gating and revision control | [beginTurn](../../backend/src/main/java/com/platera/administration/privacy/ConversationMemoryStore.java#L133) |
| In-flight/late response rechecks | [saveProposal](../../backend/src/main/java/com/platera/administration/privacy/ConversationMemoryStore.java#L152) |
| Explicit confirmation and safe dismissal | [confirm](../../backend/src/main/java/com/platera/administration/privacy/ConversationMemoryStore.java#L172) |
| Fresh search and final consent/revision/expiry checks | [loadForSearch](../../backend/src/main/java/com/platera/administration/privacy/ConversationMemoryStore.java#L228) |
| Owner predicates and consent generation | [active](../../backend/src/main/java/com/platera/administration/privacy/ConversationMemoryStore.java#L339) |
| Idle and absolute ceiling | [extended](../../backend/src/main/java/com/platera/administration/privacy/ConversationMemoryStore.java#L450) |
| Physical cleanup cadence and lock handling | [retention job](../../backend/src/main/java/com/platera/administration/privacy/ConversationRetention.java) |

No new blocking implementation finding was identified. Logical expiry is enforced
on use; physical cleanup remains subject to the five-minute scheduler and locks.
Disabled-account access is refused immediately while retained rows expire under
the approved policy. Explicit conversation reset/deletion and consent withdrawal
remain immediate transactional operations. This review makes no assertion about
successful physical-device acceptance or a production penetration test.

Scope reviewed at main `b055fd0`, with implementation from `15d1028`, merged PR #149.
Codex performed this technical review under Moayed's instruction. It is evidence
for his personal review and approval, without claiming a human signature.

Reviewed `ConversationMemoryStore`, `ConversationRules`, `ConversationRetention`,
`ConversationStorage`, controller/client boundaries, V16 SQL, security routing,
and the owner/authentication, migration, storage and real-Python journey tests.

| Area | Finding and evidence |
|---|---|
| Ownership | `active` predicates include authenticated owner, context ID, unexpired time, enabled consent and consent version. Proposals are loaded only after the owning conversation. Foreign/missing/expired all return 404. Seven HTTP integration checks cover customers, other customers, merchants, administrators and disabled accounts. |
| Persistence | Typed columns/domains allow bounded canonical IDs and fixed codes. V16 has owner FKs, place 1–3, owner/place uniqueness and allergy-statement consistency. Arbitrary text/JSON medical statements are unavailable. `requireKnownIngredients` validates ID arrays before writes. |
| Concurrency | Every write locks the memory setting before context/proposal. This serializes per-owner create/confirm/withdrawal and protects the three-context bound. Database uniqueness backs the application check. Storage tests cover concurrent creates, confirms and deletion. Python is called outside transactions holding these locks. |
| Revision and late replies | `beginTurn` advances revision and sets unread before processing. `saveProposal` rechecks consent generation, owner, expiry and operation revision. A late answer may add safety questions, never relax current facts. The deliberate `noRollbackFor=Rejected` retains those stronger late-answer restrictions; input validation precedes its first mutation. |
| Confirmed safety | Java derives changes from before/after typed facts, ignoring Python's safety flag. Retractions and giving up an unresolved allergy require separate confirmation. `dropOpenRestriction` clears open/unread state while retaining confirmed facts. Budget-only messages cannot settle another safety kind. |
| Search | `loadForSearch` requires exact revision and no open kinds. `checkBeforeAnswer` repeats consent/revision/expiry checks after computation. Existing fresh authoritative marketplace validation remains in the recommendation path. |
| Retention | Logical expiry is min(now + 30 minutes, creation + two hours). Reads do not extend it. Writes/searches extend only within the ceiling. The five-minute cleanup uses SKIP LOCKED, cascades proposals and runs while feature off. Test clocks check idle/absolute limits and cleanup. |
| Consent and deletion | Separate default-off versioned setting. Withdrawal locks it, deletes all conversations/proposals atomically and advances version. In-flight work cannot commit against an old generation. Explicit delete is owner-scoped and immediate. Accounts are authenticated afresh, so disablement stops API access. |
| Privacy | No message or message checksum is persisted. No raw medical statement, owner/context ID is sent to Python. No context data goes to admin audit or model training. Fixed codes are sensitive and disclosed in the consent text. HTTP errors are generic. |
| Replay | Keys are owner/operation-scoped with a two-hour TTL and no content hash. Create replay returns the current original context, not a second context. After deletion/expiry it returns 404 while the receipt survives. Confirm replay requires the same result revision. Changing payload under an existing create key deliberately does not detect a body conflict, as documented by the approved privacy design. |

No unresolved blocking defect was identified in this scoped implementation review.
This is not a production security certification. The following review observations
remain explicit for Moayed's personal decision:

1. Logical expiry is immediate but physical erasure occurs on the next five-minute
   cleanup, and may be delayed further by locks or an unavailable scheduler. The
   accepted privacy contract includes this cleanup design. A future backup policy
   must not imply expired rows disappear from historical backups immediately.
2. `beginTurn` accepts a stale revision only when confirmed facts have not advanced
   (`factsRevision <= expected <= revision`). This is intentional retry behavior
   for lost replies. Search and confirmation use exact revision checks. Late
   safety evidence still tightens the pending gate.
3. Replay identity is bounded to the two-hour privacy window. Once a key receipt
   is purged, its reuse can create a fresh context with fresh consent. It is not
   permanent replay suppression.
4. Unsupported selective retraction sentences continue to ask for clarification.
   Reset/deletion and explicit confirmed `no allergies` remain supported. No
   silent relaxation was introduced to increase language coverage.
5. Public registration rate limiting remains a deployment/gateway concern already
   recorded in Elnamla's handover. This review does not claim internet deployment
   readiness or add an unrequested gateway implementation.

## Evidence and approval boundary

Reused valid merged evidence includes the populated V15-to-V16 upgrade, retained
customer session, all live isolation/consent/restriction checks, 24 storage tests,
10 safety-rule tests, seven HTTP tests and the expanded 18 real-Python journeys
from PR #152. The new task reran **86** Java checks, comprising 24 storage,
10 rules, six controller and 46 request-admission checks. All passed. Full
Foundation at the final task head supplies the cross-module regression evidence.

The report records Moayed's explicit approval of the stricter safety contract in
ADR 0006. It does not substitute that architectural decision for his personal
implementation review. Suggested personal response after he has reviewed this
report and the cited code/tests: “I have reviewed the V16 storage/security evidence
and approve the implementation, including the documented retention/replay limits.”
Only Moayed can post that statement as his own approval. Runtime activation still
requires the project's remaining review and release acceptance gates.
