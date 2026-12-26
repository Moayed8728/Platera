# Phase 4 closure report

27 December 2026. Prepared by Omar Qaid, who reports that the project lead, Moayed Mohamed, authorized them to coordinate closure and fix acceptance-blocking defects in all four modules. The authorization ends when Phase 4 closes.

| Branch | State |
|---|---|
| `fix/phase4-closure` (pantry in the browser, label dates) | Merged in PR #115 as `f9c94dc`, without a recorded review |
| `fix/phase4-limits-and-substitutions` (request limits, saved swaps, V15) | Pushed for review, based on `f9c94dc`. Refs #29, #30, #31, #33, #37, #41 |

**Result:** no known mandatory software part is missing. **The `phase-4-complete` tag is not recommended yet.** The Android run, the joint run, the reviews and four owner decisions are open. They are prepared in the [human acceptance document](PHASE4-HUMAN-ACCEPTANCE.md).

## Request limits

These are problems 2 and 3 of the [security acceptance](PHASE4-ACCEPTANCE.md). The sizes did not change: 30 requests a minute, 32 quotes per customer, 2,048 quotes and 4,096 counters in total.

| Problem | Before | Now |
|---|---|---|
| 1. Other accounts affect a customer | 64 busy accounts pushed out a customer's quote. After 4,096 customers in a minute, the next one was refused | When the store is full, the customer with the most quotes gives up their oldest. A customer's only quote is never removed for others. When the counter table is full, the counter with the fewest requests gives way, so nobody new is refused for that reason and nobody at the limit gets a fresh start. All customers together have a fixed maximum per minute |
| 2. The limit can be avoided | Leaving out `contractVersion`, or using the plan snapshot and pantry capability routes, had no limit | Every recommendation counts, in either version. Plan snapshots, pantry capabilities and planning (create, check, repair, what-if) each allow 30 a minute per customer, then answer `429` with `Retry-After: 60` |

**Limits that remain:** the counters live in one Java instance and are lost on restart. If all 2,048 quotes belong to different customers, a new match comes without a cart quote until one expires. Under a flood that fills the counter table, a customer with few requests can lose their count.

## Ingredient swaps in saved plans

V3-08 requires what-if substitutions, and V15 was only proposed, with no SQL. So this was mandatory and missing. It is now complete:

- `POST /api/v1/meal-plans/{id}/alternatives` accepts one `substitution` with the recipe, both ingredients, the exact condition shown and `confirmed: true`.
- Java accepts it only if the curated rule exists, and recalculates every quantity with the rule's ratio. Otherwise it answers `409 SUBSTITUTION_CHANGED`.
- `V15__cognitive_substitution_consent.sql` stores the confirmed rule with the plan draft. It is deleted with the plan.
- Check, repair and later what-ifs keep the swap. If the rule's condition, unit or ratio changes, the old draft can no longer be saved, and a repair offers the original ingredient again.
- Allergies and diets are never relaxed. Such a plan is still refused.
- The app shows the condition, asks for agreement, compares before and after, and saves only on **Accept new plan**.

The planner first tries to keep the swap in a repair, and offers the original only when the replacement no longer works. To undo a swap, the customer makes a new plan. The pantry's own replacement food may be used, and this is shown before accepting.

**To confirm:** Moayed's ledger said the V15 reservation should merge before any SQL. The SQL was written on the lead's later instruction, as reported by Omar Qaid. Moayed confirms the number in review. V1 to V14 did not change.

## Label dates and storage conditions

| Safety rule | Status |
|---|---|
| Food is planned only with a recorded date after the last meal | Met. Checked in Python and again in Java |
| "Sell until", names and categories never count as storage evidence | Met |
| The date belongs to one listing, and records who checked it and when | Met |
| The date does not carry over to other packages | Met. Adding packages or changing "Sell until" removes it |
| Missing, past or withdrawn dates refuse the plan | Met. A cart quote that was already issued stays usable for up to 10 minutes |
| The storage condition itself (chilled, frozen, dry) | **Not recorded.** The store confirms "stored as the label says", but the condition is not data |
| The kind of evidence is approved by Garrah and Moayed | **Open.** [Merchant acceptance](PHASE4-MERCHANT-ACCEPTANCE.md) asks for this decision, and none is recorded |

The recorded date meets the rules the software enforces. Whether the store's own confirmation is acceptable evidence is a safety decision for Garrah and Moayed. Nothing was invented to fill the gap.

## Mandatory requirements

"Software done" means implemented and covered by automated tests. It does not mean accepted.

| Requirement | Software | Still open |
|---|---|---|
| Assistant: request, clarification, outage (#33, #37) | Done | Reviews |
| Recommendation with products, prices and reasons (#33) | Done | Reviews |
| Recommendation to cart, checkout, cancellation, collection (#41) | Done | Joint run |
| No oversell, stable retries, Python failure leaves orders intact (#41) | Done | Joint run |
| Pantry: own data, versions, consumption counted once (#30) | Done, also in the browser | Android |
| Two or three day plan with one shared basket (#30) | Done | Android; label date decision |
| Repair, with before and after (#29) | Done | Android |
| What-if: budget, people, pantry, recipe, swap (#29) | Done | Android. Only recipes the customer has already seen can be chosen, because no route lists recipes |
| Saved swap with consent (#29, #30) | Done on this branch | Review; V15 confirmation |
| Feedback, consent, withdrawal, reset (#31) | Done | Android; text confirmation |
| Real algorithms through LangGraph, bounded, no database access (#32) | Done | Reviews |
| Camera: manual entry, no guess, photo copies deleted (#37) | Done | Android |
| Photo recognition | Off on purpose | Phase 5 decision |
| Allergies and diets | Refused safely, because no product has a checked declaration | Garrah and Moayed decide when declarations come |
| Request limits | Done on this branch | Review |
| Four Foundation jobs on the final commit | Not run: they start with a pull request | Lead |
| Independent review | — | PRs #105 to #109, #111, #113, #114, #115 and this branch |

## Checks

| Check on this branch | Result |
|---|---|
| Java with PostgreSQL 17.10 and the live Python service | 342 passed, 0 skipped. In the full run one test failed, because it lists the migrations and did not know V15. It was corrected and its class passed |
| Python | 318 passed |
| Flutter tests; analysis and format | 170 passed; clean |
| V14 to V15 on a database with a saved plan; V1 to V15 on an empty one | Both applied; the saved plan was kept |
| Chrome with live services: swap offered, agreed, compared, accepted | Worked. [Screenshots](../evidence/phase4-swap-chrome.jpg) |
| Live API script | 26 of 27. The price order check needs a second test recipe, which was not loaded. It passed earlier, and the ranking code did not change |
| Android, GitHub Foundation, protected tests | Not run |

## Before the tag

1. Merge this branch after an independent review and four passing Foundation jobs.
2. Moayed completes the Android run.
3. Moayed, Omar Qaid and Garrah complete and sign the joint run.
4. The retrospective reviews are recorded with their real dates.
5. The owners record the decisions in section D of the human acceptance document.

AI assistance was used for code, tests and this report. The named people remain responsible for review and for the course disclosure.
