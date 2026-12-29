# Conversation memory: storage, access and review of the controller

For Moayed Mohamed, who reviews this storage, and Omar Qaid, who checks it with the app. 29 December 2026, branch `feature/admin-phase6-conversation-storage`, based on `main` `7880fb9`. Refs #43. Prepared for Omar Elnamla with AI assistance (Claude Code). **Not a human approval. The feature is off.**

**Result: storage, access rules, consent, deletion and separation of customers are built and tested, also with the real Python service. Moayed's controller is safe to connect. Five smaller points for Moayed are [below](#review-of-pr-148).**

## What was built

| Part | Where |
|---|---|
| Four tables, limits in the database | [V16](../../backend/src/main/resources/db/migration/V16__administration_conversation_memory.sql) |
| Moayed's `ConversationStorage` interface, unchanged | [ConversationMemoryStore](../../backend/src/main/java/com/platera/administration/privacy/ConversationMemoryStore.java) |
| What counts as a restriction, and as removing one | [ConversationRules](../../backend/src/main/java/com/platera/administration/privacy/ConversationRules.java) |
| Deletion every 5 minutes, also while the feature is off | [ConversationRetention](../../backend/src/main/java/com/platera/administration/privacy/ConversationRetention.java) |
| Customers only, and calls from the web app | `SecurityConfiguration` |

**To switch it on for a test**, set `CONVERSATION_MEMORY_ENABLED=true` in `.env` and restart Compose. The default is `false`: then the addresses answer `404` to a customer, and nothing can be stored.

## Behaviour that the reviewers should know

1. **The revision grows with every message**, not only when facts change. An answer to an older message then no longer fits. After a lost answer, the app may send its message again with the revision it knows.
2. **A message that was not read or not understood closes the search**, because it may contain an allergy. The conversation then shows all three kinds as open. Since PR #151 it stays closed until the customer names a restriction of each open kind or uses "Search without this restriction" ([why](#second-check-after-pr-151)). If Python did not answer at all, the next message that is understood still opens the search.
3. **A late answer is refused, but an allergy in it still counts.** It can only make the conversation stricter.
4. Java decides itself whether a change removes a restriction. Python's flag is ignored. "No allergies" after an unanswered allergy also needs the extra yes. Without that yes, the answer is `409 RESTRICTION_OPEN`.
5. Confirming "allergic to milk" also closes an older open allergy question, for example about kiwi, because the open question only has a kind and no name. This follows the contract: a new exact answer settles the question.

## Tests

| Check | Result |
|---|---|
| Storage against PostgreSQL, with a test clock | 24 passed: strangers, consent, open restrictions, expiry, three at most, retries, and several requests at the same moment |
| Safety rules | 10 passed |
| Over HTTP with sign-in and roles | 7 passed: other customers get `404`; merchants and administrators `403`; a disabled account is refused; no message in any table, log or error answer; Python gets no account and no conversation ID |
| With the real Python service | 12 passed: follow-ups, a remembered allergy, and ten restrictions that Python does not understand. Foundation runs these too |
| Upgrade of a filled database from V15 to V16 | Passed: memory starts off for everyone |
| Complete Java suite, with PostgreSQL and Python | 465 tests, 464 passed. The other one listed the migrations without V16; corrected, and it passed when that class ran again |

Two problems were found and fixed on the way: a refusal in my own code could leave a half-finished change, and Python's unclear answers did not always close the search (point 1 below).

**Not tested:** the app itself against this server, a real phone, many customers at once.

## Review of PR #148

Read in full, and 1,881 sentences with a restriction were sent through the new Python code.

| Checked | Result |
|---|---|
| Owner only from the session, never from the request | Correct |
| Python called without a lock, and everything checked again afterwards | Correct |
| A confirmed allergy, diet or excluded food lost by another message | Never |
| A sentence with a restriction proposed without it | Never |
| Facts that change on the way into the search, which goes through a sentence | None in 1,332 combinations of names. Names such as "free range egg" are refused, not misread |
| Deleting and switching off without a request limit | Correct |

| # | Finding for Moayed | Effect |
|---|---|---|
| 9 | For 22 of 57 ways to say it, such as "skip peanuts", "taknak udang" or "i react to nuts", Python answers "unclear" without naming a restriction, always or sometimes | **Was unsafe:** the search stayed open with the old facts. The storage now closes it. The app still cannot say what is open |
| 10 | Repeating something already known ("RM30" twice, "allergic to milk" again) is answered as unclear. `UNCHANGED` is never used | Annoying: the search closes for no reason. **Please fix before Omar Qaid's live test** |
| 11 | An empty or too long message closes the search and is refused only then. Check the text before `beginTurn`. Found by reading | Small |
| 12 | One allergy, diet or excluded food cannot be taken back by message ("broccoli is ok now"). Only "no allergies" and "Start over" work | Decide whether this is enough for the release |
| 13 | When more money would help but the lowest price is not proven, the customer reads "No set of meals works with today's food". 19 of 180 invented kitchens | Small: give `MINIMUM_UNPROVEN` its own text |

The planner itself is fine: in 1,500 small and 180 large invented kitchens, no rule was broken and all 155 existing plans were found. We did not repeat the 18 low-budget cases.

**For Omar Qaid:** after an unread message the app says "You mentioned an allergy, a diet and something to leave out". When all three are open, "PLATERA could not read your last message" is truer.

## Second check, after PR #151

Checked on `main` `dc7a0dc`, 29 December 2026.

| # | Now |
|---|---|
| 9 | Fixed. In 1,881 sentences with a restriction, every unclear one now closes the search, and no confirmed restriction was lost |
| 10 | Fixed. "RM20" twice is `UNCHANGED`, and does not settle an open question |
| 11 | Fixed. The text is checked before `beginTurn` |
| 12 | Kept on purpose: one allergy, diet or excluded food cannot be taken back by message. The project lead decides whether this is enough for the release |
| 13 | Fixed: `MINIMUM_UNPROVEN` has its own text |
| 14 | **Fixed in PR #153.** Before: After "hello there" and then "allergic to milk", two kinds stay open, and the app says "You mentioned a diet and something to leave out". The customer did not. Suggested: "PLATERA could not read one of your messages" whenever a kind was not named by the customer |

**One difference from the contract, and we advise keeping it.** The [privacy contract](../contracts/CONVERSATION_PRIVACY_CONTRACT.md) says that an unclear message closes the search "until another message is understood". Since PR #151 it stays closed until the customer settles it. That is stricter and safer. Under the old rule, 196 of 660 sentences with a restriction, such as "prawns give me hives", would be forgotten after a later "RM30". The price: after a greeting or a typo, the customer must tap "Search without this restriction" once. The contract sentence should be changed to match. Omar Elnamla and Moayed decide; it is not changed yet.

Tests for this: `ConversationJourneyIntegrationTest` now has 18 cases against the real Python service. All 65 conversation tests passed, as did the 437 Python tests and the 104 Flutter tests in `test/features/cognitive`. Not tested: the app against a live server, and a real phone.

## Still open

| Who | Action |
|---|---|
| Moayed | **Done on 30 December 2026:** he reviewed the evidence and approves the storage with its documented limits ([his words](PHASE6-V16-TECHNICAL-REVIEW.md#moayeds-personal-decision-30-december-2026-approved)) |
| Omar Elnamla and Moayed | **Done on 29 December 2026:** both approve the stricter sentence about an unclear message, and the contract has it |
| Omar Qaid | Live test with the switch on |
| Omar Elnamla | Confirm this review. The [privacy contract](../contracts/CONVERSATION_PRIVACY_CONTRACT.md) is approved since 29 December |
| Moayed | Decide in writing whether the switch is turned on for the release |
