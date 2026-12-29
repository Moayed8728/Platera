# Amendment 1: fewer answers by hand

For Moayed Mohamed and Omar Elnamla, who both decide. 29 December 2026. Refs #43. Asked for by Moayed, prepared for Omar Elnamla with AI assistance (Claude Code).

**Status: accepted by Omar Elnamla and explicitly approved by Moayed in the final engineering assignment on 29 December 2026, before any protected test opened. Amendment 1 now governs step 3 of the [protocol](PROTOCOL.md#order-of-work). No human labels or test results are supplied by this approval.**

**It changes only who checks which answers.** The models, the acceptance rules M1 to N3, the minimum sizes and the scoring code stay the same. No AI and no tested model gives or checks an answer.

## Manual work

| | Two complete label sets (now) | With this amendment |
|---|---|---|
| Omar Elnamla | 471 names and 1,310 photos, one by one | 308 names, and about 1,100 photos, 12 on a screen: click only those that fit |
| Second person | The same | About 75 to 120 names and 190 photos |
| Third person | Every difference | Not needed |
| Malay speaker | 23 sentences | 23 sentences. The second person may do this too |

## Names

1. **A machine-made variant gets the answer of its original name.** "Garlic 250g" and a typo of "garlic" mean garlic. This covers 169 names. An original that is one of the 48 frozen names needs no check; every other original is checked by a person.
2. **The source counts as one vote** when people linked the name to its food in a public database. It never counts for the 27 vague names, which an AI assistant wrote.
3. Omar Elnamla answers the other 308 names on the blind page, without seeing any proposal.
4. The second person answers, also blind: every name where Omar Elnamla and the source differ, all 27 vague names, and a fixed random fifth of the rest. The page does not show which is which.
5. **Two equal votes decide.** A name without a majority is left out and counted.

## Photos

1. The photographer's own description says what is on a photo. A person confirms it.
2. For each vegetable, Omar Elnamla sees its candidate photos in a fixed random order and clicks those where it is raw, clear and the main thing. **The others are left out**, not counted as unknown.
3. For the photos of other things, Omar Elnamla clicks any where one of the six vegetables is raw and a main thing. Those are left out. A small, cooked or background vegetable stays in as a hard case, as before.
4. A part ends when enough photos fit: 66 for a vegetable and 55 for each other kind, where 60 and 50 are needed. This depends only on the count, never on a model.
5. **Hidden control photos** from another group, about one in ten, show whether a person really looks.
6. The second person repeats a fixed random fifth of the accepted photos, with new control photos. A photo on which they differ is left out.

## Limits, fixed now

| Check | Limit | Otherwise |
|---|---|---|
| Names that differ in the random fifth | 10% | The second person answers all names |
| Photos that differ in the random fifth | 5% | The second person checks all photos |
| Control photos missed by one person | 5% | Another person does that page again |

Neither person may develop a model, use AI or ask others. Each signs a statement; the tool refuses a file without it. The tool also refuses to go on when a limit is broken.

## What gets weaker, and why it is acceptable

- **People see the expected vegetable** when they check photos, so they could agree too easily. The control photos and the second person measure this.
- **Unclear photos drop out**, so the result holds for photos in which a person clearly recognises the vegetable. The old rule also left unclear photos out.
- **Four of five names have one person plus the source** instead of two people. If the source and that person make the same mistake, it stays. The report must say so.
- Each report states how many cases were checked by whom, left out and changed.

## What stays by hand

The Malay check cannot be replaced: an AI assistant wrote the sentence patterns, and no Malay speaker has confirmed that they mean what the answer says.

## Tool

[phase6_checks.py](../../../scripts/phase6_checks.py) makes the pages, counts the votes and applies the limits. It was tried in a browser from the first page to the final set, with **simulated** clicks that are not labels.

## Decision

| Person | Decision |
|---|---|
| Omar Elnamla | **Accepted, 29 December 2026** |
| Moayed Mohamed | **Accepted, 29 December 2026**, explicitly stated in the final engineering assignment. |
