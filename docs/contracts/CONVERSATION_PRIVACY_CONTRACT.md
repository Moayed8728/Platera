# Conversation memory: access, storage and privacy

Omar Elnamla's part of [ADR 0006](../decisions/0006-conversational-context-proposal.md), next to Omar Qaid's [customer contract](CONVERSATION_CUSTOMER_CONTRACT.md). For Moayed Mohamed and Omar Qaid. 29 December 2026, Refs #43. Prepared with AI assistance (Claude Code).

**Status: built, merged in PR #149 and switched off.** See the [handover](../handovers/PHASE6-CONVERSATION-STORAGE.md). This page describes what the server does now.

**Decision: approve, with the changes below.** The base is sound: off by default, no messages stored, one owner, short life, and before and after for every change.

## Answer to the lead's decision of 29 December

Moayed chose exact allergy codes and up to three conversations. The first version of this page wanted neither. **Both are accepted, with these conditions.**

| Point | Why it is acceptable | Conditions |
|---|---|---|
| **Exact allergy codes** | Saved meal plans already keep allergy codes for 30 days ([ADR 0005](../decisions/0005-phase4-cognitive-access-and-privacy.md), section 5). Two hours, with its own consent, is less. A code can also be shown and checked, while "an allergy was mentioned" cannot | [See below](#allergy-and-diet-codes). Diets follow the same rules |
| **Up to three conversations** | They are short, belong to one customer and are chosen by that customer | [See below](#up-to-three-conversations) |

### Allergy and diet codes

1. **Consent names them.** Text for the switch: "Remember my conversations. PLATERA keeps your budget, people, food choices, allergies and diet for up to 2 hours, not your messages. Allergies and some diets are sensitive information. Turning this off deletes everything it remembers." One switch is enough: who does not want this leaves it off and uses the normal assistant.
2. **Only the 14 allergy codes and 5 diet codes that the app already has.** Anything else, such as "kiwi", or an unclear word such as "nuts", is not stored. It opens a question and blocks the search.
3. **Only after the customer confirms the exact code.** Until then it exists only in the open proposal, for at most 10 minutes.
4. **A remembered code is not proof that food is safe.** Java checks current product facts every time. The planner shows the allergy and the diet, and the customer confirms both before a plan is made.
5. **It stays in the conversation.** It is not copied to Personalization, other conversations, logs, statistics or "leave out". A plan that the customer saves keeps its own codes for 30 days, as today.

### Up to three conversations

1. The database enforces the limit with a place number from 1 to 3, unique for each customer. Expired conversations do not count and are removed first.
2. A fourth gets `409 CONVERSATION_LIMIT`. Nothing is deleted until the customer chooses one. "Start over" deletes only the open conversation.
3. **Restrictions do not move between conversations.** A new one starts empty, and the app must say so: "No allergy given in this conversation." Otherwise a customer who told one conversation about an allergy may trust another that does not know it.
4. Neither the app nor the server ever picks a conversation.

## Changes required

| # | Problem in the drafts | Required |
|---|---|---|
| 1 | **A new allergy can be lost.** The customer writes "I'm allergic to nuts". The app asks back or waits for a yes, and the old facts stay. "Find meals" then searches without the allergy | A restriction that is unclear or not yet confirmed blocks the search. See [below](#1-an-open-restriction-blocks-the-search) |
| 2 | Allergy and diet codes are stored, but the consent text does not say so. An allergy is health information, and halal can show a religion | The conditions for [codes](#allergy-and-diet-codes) |
| 3 | ADR 0006 answers `410` for an expired conversation | `404` for missing, expired and not yours, as Omar Qaid proposes |
| 4 | Expired rows are deleted once an hour, so "up to 2 hours" could be 3 | Refuse expired rows at once, and delete them every 5 minutes |
| 5 | A late retry of "create" could bring back a deleted conversation | Keep the used key, without any content, for 2 hours. See [retries](#retries) |
| 6 | Nothing says who decides that a change removes a restriction | Java compares before and after itself. It never trusts Python or the app for this |
| 7 | Work that started before memory was turned off could still be saved | Check consent, revision and expiry again after Python answers, in the transaction that saves |

### 1. An open restriction blocks the search

- When a message mentions an allergy, a diet or something to leave out, and it is not confirmed yet, Java sets `openRestrictions` on the conversation at once. This needs no confirmation, because it only makes the search stricter.
- While it is set, `POST /recommendations` with this conversation answers `409 RESTRICTION_OPEN`. The app shows the open question.
- It stays set when the proposal expires or another message replaces it.
- A message that was not read or not understood may contain a restriction. Recommendations remain blocked until its open safety questions are explicitly resolved or safely dismissed. A later clear budget or servings message cannot clear them. Safe dismissal requires the separate confirmation and preserves every confirmed allergy, diet and exclusion.

  Approved by project lead Moayed in the current assignment on 29 December 2026.
  This records his express decision, without manufacturing Elnamla's signature.
- A restriction in an answer that came too late still counts, although the answer itself is refused.
- Only two things clear it: confirming a restriction of that kind, or a separate yes to "Search without this restriction". When there is no proposal to confirm, the confirmation carries `dropOpenRestriction: true` instead of `proposalId`, always with `acceptSafetyChange: true`.
- With a confirmed allergy or diet, one-meal matching refuses, as it does today, and offers the planner.
- If Python or the network fails, the message was not read. The app keeps the text on screen and does not search with the old facts until the customer sends it again or removes it.

## Answers to the open questions

| Question | Answer |
|---|---|
| How long? | 30 minutes without use, 2 hours at most. Only sending, confirming or searching counts as use; reading does not |
| How long is a proposal valid? | 10 minutes, and never longer than its conversation. One open proposal at a time |
| How many conversations? | Up to three, with the [conditions above](#up-to-three-conversations) |
| Disabled account | Access stops at once, as for every other request. The rows go at their normal time, at most 2 hours later. No extra deletion is needed |
| Rate limit | Creating, sending and searching share the recommendation limit of 30 a minute, because each calls Python. **Deleting and turning memory off are never limited** |
| Expired conversation | `404`, the same as missing or not yours. Moayed and Omar Qaid agree |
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
| Conversation | Owner, place 1 to 3, revision, confirmed facts, `openRestrictions`, unread message yes or no, created, expiry | Expiry, "Start over", or memory turned off |
| Proposal | Its conversation, base revision, the facts after the change, expiry | Confirmed, replaced or expired, or with its conversation |
| Used key | Owner, key, operation, conversation and proposal ID, revision, expiry. **No facts and no checksum**, because short messages can be guessed from a checksum | After 2 hours |

- Facts are typed columns with limits: money, people, days, minutes, ingredient IDs, and allergy and diet codes from the fixed lists. No column can hold free text or open JSON; the database refuses any other word. Ingredient IDs are checked against the catalogue when they are saved.
- Never stored: messages, quotes from them, photos, prices, stock or anything a model claims about safety.
- Turning memory off deletes conversations and proposals in the same transaction. Orders, plans, the cart and Personalization stay.
- Nothing goes into the admin audit log, statistics, evaluation data or training. Logs follow [ADR 0005](../decisions/0005-phase4-cognitive-access-and-privacy.md), section 4: no message, no fact, and no account next to an operation.

## Changes at the same moment

Every write locks in the same order: memory setting, conversation, proposal. This also makes counting to three safe. Then it checks, in this order: memory on, owner and expiry, revision, proposal. With memory off, the answer is `409 CONSENT_REQUIRED` for every ID, so it says nothing about a conversation. Python is never called while a lock is held.

### Retries

| Retry | Answer |
|---|---|
| Create, conversation still there | The conversation as it is now |
| Create, refused because there were three | Tried again as new, because nothing was created |
| Create, conversation deleted or expired | `404 CONVERSATION_NOT_FOUND`. Never a new conversation |
| Confirm, already applied and still the newest revision | The conversation |
| Confirm, but something changed later | `409 CONVERSATION_CHANGED` |
| A message, after its answer was lost | Read again, with the revision the app knows, as long as the confirmed facts are the same |
| Same key for another operation | `409 IDEMPOTENCY_CONFLICT` |

Because no checksum is kept, a create retry with other text is not reported as a conflict. It returns the first conversation, whose facts the customer sees before anything counts.

## Tests before a merge

1. A second customer tries every operation on the first customer's conversation and proposal: `404`, and nothing changes. Merchant, administrator and signed-out requests are refused.
2. Memory off: nothing is stored. Turned off while Python works: nothing is saved and nothing is left.
3. **An allergy, diet or exclusion that is unclear, unanswered, expired or replaced always blocks the search**, also when "kiwi" or "nuts" has no code. English, Malay and mixed.
4. Removing a restriction without the extra yes is refused, also when the app or Python says that it is harmless.
5. Expiry after 30 minutes and after 2 hours, with a test clock; reading does not extend it; the rows are gone after the clean-up.
6. Four creates at the same moment leave three conversations. Two confirms, and confirm against delete at the same moment. Every retry in the table above.
7. The database contains no message. The logs and error answers contain no message and no allergy or diet.
8. A restriction in one conversation never appears in another, and the new one says that none was given.
9. A disabled account and an old token are refused.

## Who builds what

Moayed decided on 29 December:

| Owner | Part |
|---|---|
| Moayed | Java controller, Python input and output, reasoning |
| Omar Qaid | App screens and calls |
| Omar Elnamla | Storage, access rules, privacy, retention, separation of customers |

**Another person must review the security of Omar Elnamla's part**, because nobody should approve their own work. Moayed reviews it himself.

### Where the controller and the storage meet

The storage offers these operations to the controller. Every one takes the owner from the session. Moayed can build against a test double from the first day.

| Operation | What the storage guarantees |
|---|---|
| Read or change the memory setting | Turning off deletes everything in the same transaction |
| Find what an earlier create key made | So that a retry does not call Python again |
| Create, with consent version and Python's result | Three at most, never brings one back |
| List, read, delete | Only the owner's, only unexpired |
| Load for a message | Facts, revision and consent version, read before Python is called |
| Save a proposal | Checks those versions again, replaces the older proposal, sets `openRestrictions`, and calculates `relaxesRestriction` itself |
| Confirm | One time only; refuses to remove a restriction without the extra yes, with `409 RESTRICTION_OPEN` |
| Load for a search | Refuses while a restriction is open |
| Check before answering a search | The conversation, its revision and the consent are still the same |

### Migration

V16, reserved by Moayed in PR #147: memory setting, conversation, proposal and used key. No existing table changes.

Suggestion for the schedule: keep the feature behind a server switch that is off, and leave it out of the release if the tests above do not pass by 10 January 2027. The deadline is 21 January, and the final model tests come first.

## Approvals

Implementation update by Moayed, before the storage was built. The project lead confirms the owners' agreement in the
current assignment. The approved wire field is `openRestrictions`, a list of
ALLERGY, DIET and EXCLUSION. Qaid's PR #146 fixes revision zero, `items`, the stale
switch code, the three-context limit code and the explicit drop operation.
No per-owner signature has been synthesized from the earlier draft table below.
V16 reservation is PR #147. The Cognitive controller remains disabled until the
Administration storage and security implementation passes independent review.

| Owner | Part | Approved |
|---|---|---|
| Omar Elnamla | This page | **Approved by Omar Elnamla, 29 December 2026**, recorded in `d40be7d` on `feature/admin-phase6-conversation-storage`, also reproduced in PR #150. |
| Omar Qaid | `RESTRICTION_OPEN`, codes and three conversations: approved in [his decision](CONVERSATION_CUSTOMER_CONTRACT.md#omar-qaids-decision). New here: the consent text, `dropOpenRestriction`, `CONVERSATION_LIMIT`, and "No allergy given in this conversation" | **New parts pending** |
| Moayed Mohamed | Codes, three conversations, `404`, 30 minutes and 2 hours, and the owners: decided. New here: the conditions, the storage operations and the migration number | **New parts pending** |
