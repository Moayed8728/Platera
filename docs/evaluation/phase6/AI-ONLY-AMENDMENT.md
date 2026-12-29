# Amendment 3: test answers checked by AI only

For Moayed Mohamed and Omar Elnamla, who both decide, and for Dr. Sim, whose approval Moayed makes a condition. 30 December 2026. Refs #43. Asked for by Moayed, prepared for Omar Elnamla with AI assistance (Claude Code).

**Status: IN FORCE since 30 December 2026, with the approvals below. It replaces the human checks of [Amendment 2](AI-LABEL-AMENDMENT.md).** No protected test has been opened, and no model prediction on test data exists. The first blind AI answers were already counted when these rules were written, so the rules were made knowing how often Claude and the sources agree.

**The change:** nobody has to check names or photos any more. A second blind AI session replaces the human sample.

**Unchanged:** the models, the pass rules M1 to N3, the minimum sizes, the comparison with the simple methods, the statistics and the scoring code.

## Rules

**An AI never changes a source answer.** The answer comes from the public database or the photographer. AI can only keep a case or leave it out.

| Step | |
|---|---|
| First session | Done under Amendment 2: `claude-opus-5-6`, frozen |
| Second session | `claude-sonnet-5-6`, blind, the same questions, for all names and photos. It sees no source answer, no first answer and no prediction. One run, frozen |

| Case | Kept when |
|---|---|
| Name from the database | At least one of the two sessions gives the same answer |
| Vague name, written by AI | Both sessions would ask the customer |
| Machine-made variant | Its original name is kept |
| Vegetable photo | Both sessions name the same vegetable. If fewer than 60 remain, photos with one agreeing session fill up to 60, in the fixed order. They are counted |
| Photo of something else | At least one session sees none of the six vegetables. So a hard photo does not disappear because one session is misled |
| Photo that Omar Elnamla's earlier answers doubt | **Never.** Genuine human answers are kept and are not overruled, although that page missed 5 of 89 controls |

- If a minimum size is not reached, that test stays closed. New cases may then be added in the same way, before the test is opened.
- **Malay sentences:** nothing changes. They were already checked by AI only under Amendment 2, and the request test is frozen.
- If a complete, signed human check from Amendment 2 arrives before a test's data is frozen, Amendment 2 applies to that test.

## What every report must say

1. "The test answers come from public sources and were checked by two AI models of the same maker. **Nobody checked them by hand.**" The words "human label", "human-verified" and "independently verified by people" are not used.
2. Every decision is written as "ACCEPTED on AI-checked answers" or "REJECTED on AI-checked answers".
3. How often each session agrees with the source and with the other one, and how many cases were left out.
4. **How firm the result is:** for each rule, how many wrong test answers would be enough to change its result. This changes no decision.

## What gets weaker

- **Nobody can say how many test answers are wrong.** The human sample was the only measurement of that.
- **The two sessions are not independent of each other.** They come from the same maker and can share mistakes, for example on regional Malay foods. Their agreement does not prove that an answer is right.
- **Disputed cases drop out,** so the test may be easier than real use. This helps every method, also the simple ones.
- **Vague names and Malay sentences were written and checked by AI.**
- The word "independent" then means only: the test was built, frozen and scored without the model developers and without their predictions.

**Advice from Claude Code, which prepared this:** the smaller human check of Amendment 2 is the stronger choice. It is 134 names and 259 photos for one person and a few names for a second one, and the pages are ready. It makes the same result easier to defend.

## Tool

[phase6_ai_labels.py](../../../scripts/phase6_ai_labels.py): `ask --second` and `merge-ai`. It was tried with invented cases only. The second session starts only after the approvals.

## Decision

| Person | Decision |
|---|---|
| Dr. Sim (lecturer) | **Approved this specific change**, without any human check of names and photos, as confirmed by Omar Elnamla on 30 December 2026. No letter or message from the lecturer is on file |
| Moayed Mohamed | **Decided on 30 December 2026** to go on without human labelling or sample checks, on condition that Dr. Sim approves this specific change; the condition is met. The checksum of each test, which names this amendment, is Moayed's acceptance of the details |
| Omar Elnamla | **Accepted personally, 30 December 2026**, on the same condition |
