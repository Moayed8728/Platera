# Conversation memory: access, storage and privacy

Omar Elnamla's part of [ADR 0006](../decisions/0006-conversational-context-proposal.md), next to Omar Qaid's [customer contract](CONVERSATION_CUSTOMER_CONTRACT.md). For Moayed Mohamed and Omar Qaid. 29 December 2026, Refs #43. Prepared with AI assistance (Claude Code).

**Status: proposed answer. Omar Elnamla has not confirmed it yet, and nothing is built.**

**Proposed decision: approve, with the seven changes below.** The base is sound: off by default, no messages stored, one owner, short life, and before and after for every change. Change 1 is a safety problem and must be solved before anyone builds.

## Changes required

| # | Problem in the drafts | Required |
|---|---|---|
| 1 | **A new allergy can be lost.** The customer writes "I'm allergic to nuts". The app asks back or waits for a yes, and the old facts stay. "Find meals" then searches without the allergy | A restriction that is unclear or not yet confirmed blocks the search. See [below](#1-an-open-restriction-blocks-the-search) |
| 2 | Allergy and diet codes would be stored. An allergy is health information, and halal can show a religion. One-meal matching refuses both today, so storing them helps nobody | Store only that an allergy or a diet was mentioned, never which. The planner asks again |
| 3 | ADR 0006 answers `410` for an expired conversation | `404` for missing, expired and not yours, as Omar Qaid proposes |
| 4 | Expired rows are deleted once an hour, so "up to 2 hours" could be 3 | Refuse expired rows at once, and delete them every 5 minutes |
| 5 | A late retry of "create" could bring back a deleted conversation | Keep the used key, without any content, for 2 hours. See [retries](#retries) |
| 6 | Nothing says who decides that a change removes a restriction | Java compares before and after itself. It never trusts Python or the app for this |
| 7 | Work that started before memory was turned off could still be saved | Check consent, revision and expiry again after Python answers, in the transaction that saves |

### 1. An open restriction blocks the search

- When a message mentions an allergy, a diet or something to leave out, and it is not confirmed yet, Java sets `openRestriction` on the conversation at once. This needs no confirmation, because it only makes the search stricter.
- While it is set, `POST /recommendations` with this conversation answers `409 RESTRICTION_OPEN`. The app shows the open question.
- It stays set when the proposal expires or another message replaces it.
- Only two things clear it: confirming the restriction, or a separate yes to "Search without this restriction" with `acceptSafetyChange: true`.
- A mentioned allergy or diet is stored as `MENTIONED`. One-meal matching then refuses, as it does today, and offers the planner. The planner must ask about **both** and must not leave the diet empty without saying so.
- The food named in an allergy is not copied into "leave out", because that would store the allergy under another name.

## Answers to the open questions

| Question | Answer |
|---|---|
| How long? | 30 minutes without use, 2 hours at most. Only sending, confirming or searching counts as use; reading does not |
| How long is a proposal valid? | 10 minutes, and never longer than its conversation. One open proposal at a time |
| How many conversations? | One for each customer, enforced by the database |
| Disabled account | Access stops at once, as for every other request. The rows go at their normal time, at most 2 hours later. No extra deletion is needed |
| Rate limit | Creating, sending and searching share the recommendation limit of 30 a minute, because each calls Python. **Deleting and turning memory off are never limited** |
| Backups | The project makes no database backups. Whoever adds them must first set a period and put it in the notice |
| Consent | Its own switch, off by default. Personalization consent is not reused, and neither switch changes the other |

## Who may call it

- Customers only. Merchants and administrators get `403`, and there is no screen for administrators.
- `/api/v1/conversation-memory` and `/api/v1/conversations/**` join the customer rule in `SecurityConfiguration`. Until then the server refuses them, because every path without a rule is closed. The web version also needs their CORS entries.
- The customer comes from the session. Every read and write has the owner in its SQL condition.
- A proposal must belong to the conversation in the address **and** to the customer. A foreign proposal gets the same answer as one that does not exist.
- Python gets the message, the facts and the food data. It gets no account and no conversation ID, and it stores nothing.

## What is stored

| Record | Content | Deleted |
|---|---|---|
| Memory setting | Owner, on or off, version, time | Never; it only records the choice |
| Conversation | Owner, revision, confirmed facts, `openRestriction`, created, last used, expiry | Expiry, "Start over", or memory turned off |
| Proposal | Its conversation, base revision, the facts after the change, expiry | Confirmed, replaced or expired, or with its conversation |
| Used key | Owner, key, operation, expiry. **No facts and no checksum**, because short messages can be guessed from a checksum | After 2 hours |

- Facts are typed columns with limits: money, people, days, minutes and ingredient IDs. No column can hold free text or open JSON.
- Never stored: messages, quotes from them, photos, prices, stock or anything a model claims about safety.
- Turning memory off deletes conversations and proposals in the same transaction. Orders, plans, the cart and Personalization stay.
- Nothing goes into the admin audit log, statistics, evaluation data or training. Logs follow [ADR 0005](../decisions/0005-phase4-cognitive-access-and-privacy.md), section 4: no message, no fact, and no account next to an operation.

## Changes at the same moment

Every write locks in the same order: memory setting, conversation, proposal. Then it checks, in this order: owner, expiry, consent, revision, proposal. Python is never called while a lock is held.

### Retries

| Retry | Answer |
|---|---|
| Create, conversation still there | The conversation as it is now |
| Create, conversation deleted or expired | `404 CONVERSATION_NOT_FOUND`. Never a new conversation |
| Confirm, already applied and still the newest revision | The conversation |
| Confirm, but something changed later | `409 CONVERSATION_CHANGED` |
| Same key for another operation | `409 IDEMPOTENCY_CONFLICT` |

Because no checksum is kept, a create retry with other text is not reported as a conflict. It returns the first conversation, whose facts the customer sees before anything counts.

## Tests before a merge

1. A second customer tries every operation on the first customer's conversation and proposal: `404`, and nothing changes. Merchant, administrator and signed-out requests are refused.
2. Memory off: nothing is stored. Turned off while Python works: nothing is saved and nothing is left.
3. **An allergy, diet or exclusion that is unclear, unanswered, expired or replaced always blocks the search.** English, Malay and mixed.
4. Removing a restriction without the extra yes is refused, also when the app or Python says that it is harmless.
5. Expiry after 30 minutes and after 2 hours, with a test clock; reading does not extend it; the rows are gone after the clean-up.
6. Two creates, two confirms, and confirm against delete at the same moment. Every retry in the table above.
7. The database, the logs and the error answers contain no message and no allergy or diet name.
8. A disabled account and an old token are refused.

## Who builds what

Moayed decides. Omar Qaid's draft gives the store, consent and deletion to Omar Elnamla. If so, **another person must review their security**, because nobody should approve their own work.

Suggestion for the schedule: keep the feature behind a server switch that is off, and leave it out of the release if the tests above do not pass by 10 January 2027. The deadline is 21 January, and the final model tests come first.

## Approvals

| Owner | Part | Approved |
|---|---|---|
| Omar Elnamla | This page | **Pending** |
| Omar Qaid | `RESTRICTION_OPEN`, the open question on screen, no allergy or diet names, planner asks both | **Pending** |
| Moayed Mohamed | Final contract, Python input and output, migration number | **Pending** |
