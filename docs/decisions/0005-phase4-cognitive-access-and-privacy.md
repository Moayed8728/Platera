# ADR 0005 — Phase 4: access, consent and privacy for the cognitive features

Status: **proposed** by Omar Elnamla, 26 December 2026, updated 27 December, prepared with AI assistance (Claude Code). Moayed, Omar Qaid and Garrah have not reviewed it. It applies the CORE-005 decisions (D11–D13, D22, D23) and [ADR 0004](0004-administration-security-and-privacy.md) decision 7 to the features built in Phase 4. It adds no new API.

## 1. Who may call what

`SecurityConfiguration` now has the role rule for every customer operation in the contracts. Since PR #110 every path has a provider except listing availability and photo confirmation; the photo route has one that is switched off. `CognitiveAcceptanceIntegrationTest` checks the rules below on the live routes. **A new provider needs no security change** if it uses these paths.

| Paths under `/api/v1` | Role | Belongs to |
|---|---|---|
| `recommendations`, `ingredients/{id}/substitutions` | Customer | Nobody: the request is not stored. A result can carry a cart quote, which belongs to the customer for up to 10 minutes |
| `recommendations/{id}/feedback` | Customer | The customer who received that recommendation |
| `ingredient-recognitions`, `.../confirm` | Customer | The customer who sent the photo, for 10 minutes |
| `pantry`, `pantry/{id}`, `.../consumptions` | Customer | The customer |
| `meal-plan-snapshots`, `meal-plans`, `meal-plans/{id}/...` | Customer | The customer |
| `cognitive-preferences` | Customer | The customer |
| `GET recipes/{id}`, `GET listings/{id}/availability` | Everyone, without an account | Nobody: public facts |

Merchants and administrators are refused. There is no administrator access to a customer's pantry, plans, feedback or preferences. `/internal/v1` is never reachable through Java's public address, and Python accepts only calls with the service token.

**Rules for every provider**

1. Take the customer from `@AuthenticationPrincipal AuthenticatedUser`. Never read an account from the request.
2. Put the owner in the SQL condition (`WHERE id = ? AND owner_id = ?`), for reads and for writes.
3. Give the same `404` for another customer's ID and for one that does not exist.
4. Add a test in which a second customer tries to read, change and delete the first customer's row.

| Answer | Meaning for the app |
|---|---|
| `401 UNAUTHENTICATED` | Signed out, expired, revoked or disabled. The app signs the user out |
| `403 FORBIDDEN` | Wrong role |
| `404` | Missing, expired or not yours. Do not say which |
| `409 CONSENT_REQUIRED` | Personalization is off. Offer the setting; never switch it on automatically |
| `409`, version changed | Another device changed it. Load again and ask |
| `429` with `Retry-After` | Too many photos. Offer manual entry |
| `503` | The assistant is unavailable. Shopping still works |

## 2. Consent to personalization

[`PersonalizationConsent`](../../backend/src/main/java/com/platera/administration/privacy/PersonalizationConsent.java) holds the rules, with tests. Moayed's `PreferenceStore` applies them, with the tables of V14.

| Situation | Result |
|---|---|
| Never asked, or using the assistant | Off. Neutral ranking. Shopping and the assistant work normally |
| Turned on | Learning may start, from nothing |
| Feedback while off | Refused and **not stored** |
| Turned off | Learned state and feedback are deleted in the same transaction. Orders, pantry and plans stay |
| Reset | The same deletion; the choice stays on |
| Turned on again | Starts from nothing |
| Background learning that began before a reset | Discarded, because the version changed |

**For the screen (Omar Qaid):** a switch that is off by default, its current state, and a separate **Reset** that asks for confirmation. Say that turning it off deletes what was learned. Do not ask for consent at sign-up or before a purchase.

**For the storage (Moayed):** one row per customer with `enabled`, `version` and `updated_at`, locked while it changes. Delete rows whenever `erasesLearningOf` is true.

## 3. Photos

- Check size, file signature and decoded dimensions before the model runs. Do not trust the `Content-Type` header.
- Keep the photo in memory only. No temporary file, no database, no log, no evaluation dataset.
- Drop EXIF data, which can contain a location. The app removes it before sending, and the server does not rely on that.
- Delete every temporary copy on the phone, including the ones the photo plugin makes.
- When recognition is off, unsure or slow, offer manual entry.
- **Recognition stays off** until the protected image test has been run and accepted. A working integration is not enough.

## 4. Logs, audit and reporting

| May be logged | Must never be logged |
|---|---|
| Operation, outcome, error category, duration, model and rule version, a random request ID | Request text, allergies, diets, pantry contents, preferences, photos, tokens, passwords, emails |

- **Do not combine an account ID with any of the first column** in a log line. Together they show what a person does.
- **Consent changes do not go in `admin_audit_event`.** That log shows the person's email to every administrator. The consent row already records the choice, its version and its time.
- **No AI overview was added to the admin app.** No recommendation, photo or feedback request exists yet, so every number would be empty. When providers exist, count requests by operation, outcome and model version, without accounts, and extend the existing Overview tab. Never show accuracy there: production requests have no correct answers to compare with.

## 5. Retention

| Data | Kept for | Deleted earlier by |
|---|---|---|
| Photo | The request only | — |
| Recognition receipt | 10 minutes, in memory | — |
| Cart quote: products, amounts and prices | Up to 10 minutes, in memory | A restart |
| Recommendation text and history | Not stored | — |
| Meal plan, including its allergy codes | 30 days | The customer |
| Feedback events | 30 days | Turning off, or reset |
| Learned preferences | Until turned off or reset | — |
| Pantry entry | 90 days after its last confirmation, with notice | The customer |
| Conversation, including allergy and diet codes | 30 minutes without use, 2 hours at most; deleted every 5 minutes | The customer, or turning memory off |
| Key of a conversation request, without content | 2 hours | — |
| Replay receipts, including `pantry_create_capability` | 24 hours | Deleting the plan or the pantry entry they describe |

`CognitiveRetention` deletes expired rows every hour, and `ConversationRetention` those of conversations every 5 minutes. **Not deleted yet:** pantry entries after 90 days, until the customer notice exists.

## Open decisions

1. **Disabled accounts (Moayed, Omar Elnamla).** Accounts can be disabled but not deleted. Proposed: disabling blocks access at once, keeps the data, and the periods above still apply.
2. **Name of the version conflict (Moayed).** The preferences contract gives `409` no code. **Used since PR #110:** `PREFERENCES_VERSION_CHANGED`, like `PANTRY_VERSION_CHANGED`.
