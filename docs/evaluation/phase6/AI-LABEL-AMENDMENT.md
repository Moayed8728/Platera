# Amendment 2: AI-assisted labels and Malay check

For Moayed Mohamed and Omar Elnamla, who both decide. 30 December 2026. Refs #43. Asked for by Moayed, prepared for Omar Elnamla with AI assistance (Claude Code). It replaces the first draft of this amendment, which nobody had accepted.

**Status: ACCEPTED by both on 30 December 2026. No protected test had been opened, and no model prediction on test data existed.**

**Unchanged:** the models, the pass rules M1 to N3, the minimum sizes, the comparison with the simple methods, the scoring code, and the quality limits of [Amendment 1](LABEL-AMENDMENT.md).

## The idea in four sentences

1. Most answers already come from people: a public database for 281 names, and the photographer's description for the photos.
2. Claude, an AI model, gives its own blind answer to every name and photo. It either agrees with the source or raises a question.
3. **Claude never outvotes a person.** Where it disagrees or is unsure about a name, people decide.
4. People also check a random sample of what Claude and the source agree on. If too many are wrong, people check everything.

## How Claude works

| Rule | |
|---|---|
| Model | `claude-opus-5-6`, one run. The exact date and settings are recorded |
| Separation | A new session that gets only neutral numbers with the names or photos. No repository, private folder, web search, memory, source answers, human answers or model predictions |
| Order | Mixed at random with a fixed seed. Nothing shows what the source says |
| Question, names | "Which one of these 48 ingredients could a cook use instead in an ordinary recipe? Looking or sounding similar is not enough. Answer with one ingredient, NONE, VAGUE if you would have to ask the customer, or UNSURE." |
| Question, photos | "Is raw brinjal, carrot, garlic, ginger, potato or tomato clearly visible as a main thing? Answer with one of the six, SEVERAL, NONE or UNSURE. Something small, cooked or in the background does not count." |
| Frozen | All answers are saved with a checksum before any person checks them, and are never changed or asked again. A missing answer counts as UNSURE |

The session that prepared this amendment has already seen test material, so it cannot give the answers itself.

## Names: 308 to answer

| Case | Who decides |
|---|---|
| Claude agrees with the database | The database answer stands. A person checks a fixed random sample of **60**: 30 with an ingredient and 30 without |
| Claude disagrees or is unsure | Person A answers. If A does not agree with the database, person B answers too, and two equal votes among the database, A and B decide |
| 27 vague names | Persons A and B both answer. An AI assistant wrote these names, so Claude's answer does not count |
| No two equal human votes | Left out and counted |

- If A disagrees with a sample name, B answers it too, by the same rule.
- **More than 10% different in the sample (7 or more of 60):** people check all names.
- Machine-made variants follow their original name, as in Amendment 1.

## Photos: 1,310 available, 760 needed

| Case | What happens |
|---|---|
| Vegetable photo, Claude names the same vegetable | Usable |
| Vegetable photo, Claude says anything else | Left out and counted |
| Photo of something else, Claude says NONE | Usable |
| Photo of something else, Claude sees a vegetable or is unsure | **A person decides.** Otherwise the photos that are hardest for the models would disappear |

- Parts end at 66 usable photos per vegetable and 55 per other kind, in the fixed random order of Amendment 1.
- A person checks a fixed random fifth of the usable photos (about 170) with 40 hidden control photos. A photo on which they differ is left out. With 40 controls, two slips are still allowed; with one in ten, a single slip would fail the page.
- **More than 5% different:** a person checks all usable photos. **More than 5% of controls missed:** another person does that page again.

## Human answers that already exist

- **Omar Elnamla's 1,064 photo answers of 30 December are kept unchanged.** They missed 5 of 89 controls (5.6%, limit 5%), so they do not count as the human check. They still help: every usable photo where Omar Elnamla and Claude differ goes to a person as well. This can only make the check stricter.
- **Omar Elnamla's two name answers** are kept, but do not count: Omar Elnamla has read some of the AI-filled answers described next, and said so.
- **The names file that an AI tool filled in on 30 December is not used.** It was not made under these rules, and it says nothing about how it was made. Someone who has read it cannot be person A or B for the names, so Omar Elnamla is neither.

## The people

- A and B are two different people who develop no model and no parser. They work alone, see no answer from Claude or the source, and sign the statement.
- **They may look a food up** in a dictionary, a recipe, a shop page or pictures. They may not use AI answers or summaries, translation apps, online encyclopedias, food databases or other people. "I looked, but I still don't know" is no vote, and in the sample it counts as a difference.
- Omar Elnamla cannot do the human photo check, because of the missed controls.

| Work | Before | With this amendment |
|---|---:|---:|
| Person A, names | 308 | 87, plus those Claude questions |
| Person B, names | about 75 to 120 | 27, plus those where A and the database differ |
| Full photo page | about 1,100 | None |
| Photo check | about 190 | about 190, plus those Claude or Omar Elnamla questions |
| Malay speaker | 23 sentences | None, unless a sentence stays unclear |

## What the report must say

1. "The test answers come from public sources and were checked by an AI model (Claude) and, for a sample, by people." They are never called human labels.
2. How often Claude agrees with the source and with the people: counts, share with 95% interval and Cohen's kappa, separately for names, vegetables and other photos.
3. How many cases were checked by whom, changed and left out.

## What gets weaker

- **Most answers are seen by no person of the team.** If a source and Claude make the same mistake, only the sample can show it.
- **The sample finds large problems, not small ones.** With 60 names, a true error rate of 20% goes unnoticed in 3% of cases, but 10% goes unnoticed in 61%. With 170 photos, 10% goes unnoticed in 1% and 5% in 52%. A model that passes or fails by a small margin must be reported with this in mind.
- **Claude is not fully independent of the project.** Claude Code helped to build the test sets and tools. Claude may also share typical AI mistakes with the tested models, for example on Malay names.
- **Unclear vegetable photos drop out**, as before, so the photo result holds for clear photos.

## Requests: AI-assisted Malay check

No fluent Malay speaker was found. Claude checks the 14 Malay and 9 mixed sentences instead. **This is an AI-assisted language check, never a human one.**

1. **Blind reading.** A new session without tools gets only the 23 sentences with neutral numbers. It does not see the intended meaning, the parser or any prediction. For each sentence it writes the foods, budget, people, meals, minutes, days, allergies, diet and exclusions, whether an app must ask back, and whether a customer in Malaysia could write it like this.
2. **Comparison.** Its reading is frozen and then compared with the intended meaning, fact by fact.
3. **Agrees and natural:** the sentence stays.
4. **Differs, unnatural or unsure:** the words are looked up in a Malay dictionary or another language reference, and the source is noted. The intended meaning is corrected only when that reference is clear. This happens before any parser answers.
5. **Still unclear:** the sentence pattern is left out and counted, or a fluent person decides. Nobody guesses.
6. The minimums stay: 200 sentences, 50 Malay and 30 mixed. Only one Malay and one mixed pattern can be left out. After that, new patterns must be written and checked in the same way before the data is frozen.

**What gets weaker:** Claude Code wrote these sentences, so Claude may find its own mistakes natural. The blind reading tests the meaning well, but says little about how real customers write. The report must say: "Malay sentences were written and checked with AI. No Malay speaker confirmed them."

## Order of work

1. Both accept this amendment. The lecturer's approval is recorded below.
2. The tool is extended and tried with invented cases. Its checksum and the two questions are frozen.
3. Claude answers in a separate session. The answers are frozen.
4. A and B do their pages. The votes are counted, and the limits are applied.
5. The data is frozen, both accept the final checksum, and the test is opened once.

[phase6_ai_labels.py](../../../scripts/phase6_ai_labels.py) asks Claude, makes the pages for people and applies the limits. It holds the full text of the questions and was committed before Claude saw a real case. The look-up rule is in [phase6_checks.py](../../../scripts/phase6_checks.py). Both were tried with invented cases only. The Malay session also gets the nine Malay food words of the sentences.

## Decision

| Person | Decision |
|---|---|
| Omar Elnamla | **Accepted personally, 30 December 2026**, with the Malay check |
| Moayed Mohamed | **Accepted, 30 December 2026**, with the extension for the Malay check, in the team chat, passed on by Omar Elnamla |
| Dr. Sim (lecturer) | **Approved** AI-assisted labelling and AI-assisted Malay checking, as confirmed by Moayed on 30 December 2026. No letter or message from the lecturer is on file |
