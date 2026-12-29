# Conversation memory: customer contract, draft for review

Omar Qaid's part of [ADR 0006](../decisions/0006-conversational-context-proposal.md) and the [context proposal](COGNITIVE_CONTEXT_PROPOSAL.md). 29 December 2026, Refs #43. Prepared with AI assistance (Claude Code).

**Status, 29 December 2026: design agreed by all three owners.** Moayed's and Omar Elnamla's agreement was passed on by Omar Qaid; Omar Elnamla's page still says pending, and each records their own approval. The Flutter side is built against preview data. **The server side doesn't exist yet**, so nothing works live. Example data: [conversation-context.json](fixtures/conversation-context.json).

## What the current proposal is missing

| # | Gap or conflict | Proposed answer |
|---|---|---|
| 1 | A revision takes a typed field, but customers type "make it RM30". Flutter must not interpret language | An operation that takes the sentence. Java and Python return the proposed change |
| 2 | Nothing says how confirmed facts become a meal match | `POST /recommendations` accepts a conversation and its revision instead of text |
| 3 | After a restart the app has no conversation ID, and it must not keep one on the phone | A list of the customer's own active conversations. The customer picks one; the app never picks |
| 4 | Expired is `410`, but [ADR 0005](../decisions/0005-phase4-cognitive-access-and-privacy.md) says never to tell expired from missing or foreign | `404` for all three |
| 5 | Active conversation count | Lead selects at most three. Starting over deletes the explicitly selected context; other contexts require explicit selection |
| 6 | "Retained preferences" could mean this conversation or for good | This conversation only. Lasting preferences stay in Personalization, with its own consent |

## Operations

All are under `/api/v1`, for signed-in customers. Java takes the customer from the session, never from the body.

| Operation | Request | Answer |
|---|---|---|
| `GET /conversation-memory` | – | `enabled`, `version` |
| `PATCH /conversation-memory` | `enabled`, `expectedVersion`, like `/cognitive-preferences` | The new setting. Turning it off deletes every conversation in the same transaction |
| `POST /conversations` | `text`, `consentVersion` | `201`, a [turn](#a-turn) |
| `GET /conversations` | – | `items`: own active conversations, zero to three |
| `GET /conversations/{id}` | – | The conversation |
| `POST /conversations/{id}/turns` | `text`, `expectedRevision` | A turn. Nothing has changed yet |
| `POST /conversations/{id}/confirmations` | `expectedRevision`, `acceptSafetyChange`, and either `proposalId` or `dropOpenRestriction: true` | The conversation with its next revision |
| `DELETE /conversations/{id}` | – | `204`. Orders, plans, the cart and Personalization stay |
| `POST /recommendations`, version 3 | `conversationId`, `expectedRevision`, optional pantry as in version 2 | The version 2 answer. Quote, cart and checkout checks do not change |

Creating and confirming need an `Idempotency-Key`. The same key and body give the first answer again.

### A turn

- `outcome`: `PROPOSED`, `UNCHANGED` or `NEEDS_CLARIFICATION`.
- `conversation`: `id`, `revision`, `expiresAt`, the confirmed `facts` and `openRestrictions`: any of `ALLERGY`, `DIET` and `EXCLUSION` that was mentioned but not answered. A new conversation starts at revision 0 with empty facts.
- `proposal`, only when proposed: `id`, `expiresAt` and `changes`. Each change has `field`, `before`, `after` and `relaxesRestriction`.
- `clarifications`: codes, as in recommendations. The text itself is never stored or sent back.

**Facts:** budget, people, days, minutes, ingredients to use, leave out and prefer, diets, the allergy state (`allergyStatement`, as in recommendations) and the allergy codes (`allergies`, as in meal plans). A field that was not mentioned does not change. Removing something that was left out, a diet or an allergy sets `relaxesRestriction`, and Java refuses to confirm it without `acceptSafetyChange: true`.

### Errors

| Answer | What the app does |
|---|---|
| `404 CONVERSATION_NOT_FOUND` | "This conversation has ended." Offers a new one and fills nothing in |
| `409 CONVERSATION_CHANGED` | Loads it again and shows the current facts |
| `409 PROPOSAL_EXPIRED` | Asks the customer to send the change again |
| `409 RESTRICTION_OPEN` | Shows the unanswered allergy, diet or leave-out question. No search until it is answered |
| `409 CONVERSATION_LIMIT` | Three are active. Asks the customer to delete one |
| `409 CONVERSATION_MEMORY_VERSION_CHANGED` | Loads the setting again |
| `409 CONSENT_REQUIRED` | Offers the setting; never turns it on |
| `409 IDEMPOTENCY_CONFLICT` | Loads again |
| `429`, `503` | Keeps the typed text and offers to try again. The normal assistant still works |

## What the customer sees

1. **Off by default.** The assistant works as today, one message at a time. The switch says, in Omar Elnamla's words: "Remember my conversations. PLATERA keeps your budget, people, food choices, allergies and diet for up to 2 hours, not your messages. Allergies and some diets are sensitive information. Turning this off deletes everything it remembers."
2. **Always visible:** what is remembered, as chips, with one **Start over** button. Without an allergy it says "No allergy given in this conversation", because conversations never share one.
3. **Before and after:** each change is shown before it counts. One button, "Use this and find meals", confirms and then searches.
4. **Safety:** removing a restriction has its own question, naming it. It is never part of the normal button.
5. **Follow-ups:** "make it RM30", "for three people", "without broccoli". If a message is unclear, the facts stay and the app asks.
6. **More than one day:** opens the planner with the facts filled in. The customer confirms the allergies and the diet again there. The planner can't use left-out, wanted or preferred foods or a time limit, so the app names what is lost and asks first.
7. **Ending:** expiry, sign-out and another account clear the screen. Nothing is kept on the phone.

## Questions to decide

| # | Question | Who | Suggestion |
|---|---|---|---|
| 1 | May allergy and diet codes be stored? | Omar Elnamla reviews revised lead decision | Store normalized allergy codes with separate explicit memory consent. No raw medical statements. Preserve Java safety validation and fail safely for unavailable, expired or ambiguous context |
| 2 | How long? | Omar Elnamla | As proposed: 30 minutes idle, 2 hours at most |
| 3 | Disabled accounts, rate limits and backups | Omar Elnamla | Delete when the account is disabled; share the recommendation limit; state the backup period in the notice |
| 4 | Are gaps 1 to 6 answered correctly? | All three | – |
| 5 | Who writes the Java controller and the store? | Moayed decides | Omar Elnamla the store, consent and deletion, as Moayed asked; the controller is not assigned yet. **Decided since:** see [below](#omar-qaids-decision) |
| 6 | Migration number | Moayed | Reserve one in [DATABASE.md](../DATABASE.md) after the decisions |

## Omar Qaid's decision

Given by Omar Qaid on 29 December 2026 and written down by an AI assistant (Claude Code). It covers the customer side only. Omar Qaid first chose "mentioned only" and one conversation, then changed both the same day; this is the current decision. Where it differs from the text above, this section counts.

| Point | Decision |
|---|---|
| Allergies | **Follows Moayed:** store the exact normalized allergy code, with separate consent and never the customer's sentence. Diets stay stored as codes, as in [Facts](#a-turn). Omar Elnamla first asked for "mentioned only" and then accepted this with conditions |
| Number of conversations | **Follows Moayed:** at most **three** per customer. Omar Elnamla first asked for one and then accepted this with conditions |
| Everything else here | **Approved:** off by default, before and after for every change, 30 minutes idle and 2 hours at most, `404` for an expired conversation |
| Open restriction | **Approved:** an unanswered allergy, diet or leave-out question blocks the search (`RESTRICTION_OPEN`) |

For the app this means:

- The chips name the confirmed allergy or diet.
- A list shows up to three conversations by their remembered facts, because no messages are kept. The customer picks one; the app never picks. **Start over** deletes only the open one.
- With three active, a new one needs the customer to delete one first. The app never deletes one by itself.
- An open question stays on screen with two answers: confirm it, or "Search without this restriction", which asks once more.
- The planner may show the remembered allergy and diet, but the customer must confirm both before a plan can be made. The app now asks for this when the planner opens from a conversation.

**Answers passed on by Omar Qaid on 29 December 2026:** Moayed confirmed both points, `404` for expired, missing and foreign conversations, and that nobody's conversation is deleted automatically at the limit of three. Omar Elnamla accepted both points with conditions, written on `feature/admin-phase6-conversation-decisions` in the [privacy contract](CONVERSATION_PRIVACY_CONTRACT.md). The app follows the ones that concern it: the switch text, only the fixed allergy and diet codes, no search past an undelivered message, `dropOpenRestriction`, `CONVERSATION_LIMIT` and the sentence about allergies.

| Part | Who |
|---|---|
| Java controller, Python context processing, reasoning | Moayed |
| Store, consent, authorization, retention, isolation, and the migration number with Moayed | Omar Elnamla |
| Flutter screens and the app's Java client | Omar Qaid |

**Moayed and Omar Elnamla, please check these shapes before writing the server side.** Omar Qaid's side chose them because the design left them open: `openRestrictions` as a list of kinds, so that the app can say what is open (Omar Elnamla's page has one flag, `openRestriction`), revision 0 for a new conversation, `CONVERSATION_MEMORY_VERSION_CHANGED` and `items` in the list.

## Customer tests to write

Consent off and on; first message, follow-up and correction; unclear message changes nothing; a safety change needs its own yes; start over; expired; changed on another phone; turned off during a request; lost answer retried once; account switch; no memory service; preview without a server; 320-wide screens with large text. Then a live run from two messages to a cart.

## Approvals

Implementation update. The project lead confirms all three owners' architectural
agreement in the current assignment. ADR 0006 records that attribution and the
final shapes. Moayed now implements the controller and stateless reasoning against
`ConversationStorage`; Elnamla implements that transactional port under V16.
The port and lifecycle details are in the Cognitive implementation handover.
The earlier pending notes below are historical. No personal signature is added.

The lead selected exact normalized allergy codes on 29 December 2026 with separate
explicit consent, 30-minute idle expiry, a two-hour absolute ceiling and at most
three contexts. Context deletion and reset take effect immediately. Authorization
is customer-scoped, unaffected restrictions survive every revision, and Java
independently validates safety against fresh authoritative facts. Raw medical
statements are never persisted. This replaces the earlier flag-only suggestion.
The earlier team approvals reported by the lead do not establish approval of this
revision. Qaid and Elnamla must explicitly approve this revised design.

Qaid's proposed 404 for foreign/missing/expired contexts still conflicts with the
ADR's 410 for expired contexts. Elnamla must resolve this privacy behavior before
integration. Controller/store allocation, backup retention, account disablement,
rate limits and exact DTOs must also be settled. The lead coordinates the next
available Flyway version after these decisions and the required merged reservation.

| Owner | Part | Approved |
|---|---|---|
| Omar Qaid | Customer flow and app contract | **Approved, 29 December 2026**, as written in [the decision](#omar-qaids-decision) |
| Omar Elnamla | Consent, storage, retention, ownership, deletion | **Agreed with conditions, passed on by Omar Qaid on 29 December 2026.** Their own record is pending |
| Moayed Mohamed | Exact normalized allergy codes, separate consent, 30-minute idle and two-hour absolute expiry, maximum three contexts, immediate reset/deletion, preserved safety restrictions | **Lead decision recorded, 29 December 2026. Revised owner approvals and migration allocation pending.** |
