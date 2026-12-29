# Phase 6: why the models failed

For Moayed Mohamed, asked on 30 December 2026. Prepared for Omar Elnamla with AI assistance (Claude Code). Refs #43. **This analysis changes no result and no decision.** No protected test was run again, and no label was changed. It gives counts only: no name, photo, sentence or single answer. The test answers were [checked by AI only](AI-ONLY-AMENDMENT.md).

## Answer

| Possible cause | Finding |
|---|---|
| Fault in the evaluation pipeline | **No evidence.** The frozen photo code repeats Moayed's published practice counts exactly, and every file, threshold and package matches the frozen record |
| Wrong test answers | **Cannot explain the failures.** Some answers may be wrong, but the models fail just as much where both AI sessions and the source agree |
| Practice and test material differ | **Strong evidence, and probably the main cause.** The practice material was much easier and much more uniform |
| Weak models | **Yes, for real use.** They learned the practice material, not the task. Their limits for staying silent were set on examples that were too easy |

The practice data and the weakness belong together: a model is judged by how it handles new names and photos, so the difference is not an excuse for the result. The parser is another case: its rejection rests on one of 61 sentence patterns.

**Two corrections to the first report** came out of this analysis: the parser's advantage over the Phase 5 parser is less certain than stated ([requests](#requests)), and so is the disadvantage of E5 similarity against RapidFuzz ([comparisons](#comparisons)).

## Was the frozen setup used?

| Check | Result |
|---|---|
| Model bundle | 69 of 69 files match their checksums |
| Prediction code that ran | 19 of 19 files equal the bundle. One later file in the same folder, `original_matching_comparison.py`, was not used |
| Artifacts of every candidate and baseline | 44 of 44 match `protocol.json` |
| Scoring files | 10, 14 and 13 files (names, photos, requests) match |
| Thresholds, margins and temperatures | Equal in `protocol.json` and in the bundle |
| Packages | 47 of 47 have the locked version; Python 3.12.15, CPU |
| Predictions and receipts | The checksums match the scored files; each test was opened once |
| Input | 405 names unchanged; 836 of 836 photos match their checksum; no photo was refused as unreadable |

**Repeat on practice photos.** The frozen code ran again on the 1,190 practice validation photos, which are not protected:

| Model | Best guess right, now / published | Answered | Right among answers |
|---|---|---|---|
| Own CNN | 1,167 / 1,167 | 796 / 796 | 792 / 792 |
| MobileNetV3 | 1,185 / 1,185 | 1,189 / 1,189 | 1,184 / 1,184 |
| EfficientNet-B0 | 1,186 / 1,186 | 1,174 / 1,174 | 1,174 / 1,174 |

The seven name methods had already repeated their published practice counts before the test.

## Names

| Method | Right ingredient | Wrong ingredient | No answer, but there was one | Correctly none | Matched without one | Matched a vague name |
|---|---|---|---|---|---|---|
| ANN on E5 | 96 | 19 | 116 | 111 | 43 | 5 |
| DNN on E5 | 89 | 14 | 128 | 116 | 38 | 4 |
| E5 similarity | 7 | 0 | 224 | 153 | 1 | 0 |
| RapidFuzz | 78 | 22 | 131 | 122 | 32 | 6 |
| Logistic regression | 99 | 25 | 107 | 97 | 57 | 5 |
| Alias | 43 | 6 | 182 | 145 | 9 | 0 |
| Exact | 0 | 0 | 231 | 154 | 0 | 0 |

By kind of name. "Look-alikes" sound like an ingredient but are another food:

| Names right | Variations (88) | Package names (20) | Other names (83) | Typos (40) | Look-alikes, none fits (74) | Unsupported (80) | Vague (20) |
|---|---|---|---|---|---|---|---|
| ANN on E5 | 46 | 7 | 26 | 17 | 42 | 69 | 0 |
| DNN on E5 | 43 | 5 | 23 | 18 | 44 | 72 | 0 |
| E5 similarity | 1 | 2 | 3 | 1 | 73 | 80 | 0 |
| RapidFuzz | 39 | 7 | 19 | 13 | 46 | 76 | 0 |
| Logistic regression | 48 | 6 | 28 | 17 | 30 | 67 | 0 |
| Alias | 27 | 5 | 8 | 3 | 65 | 80 | 0 |
| Exact | 0 | 0 | 0 | 0 | 74 | 80 | 0 |

No method can ask back, so all 20 vague names count as wrong for every method. Variations and package names are the closest to product descriptions.

| Names right | English (204) | Malay (152) | Mixed (49) |
|---|---|---|---|
| ANN on E5 | 109 (53%) | 74 (49%) | 24 (49%) |
| DNN on E5 | 103 (50%) | 79 (52%) | 23 (47%) |
| E5 similarity | 87 (43%) | 72 (47%) | 1 (2%) |
| RapidFuzz | 103 (50%) | 77 (51%) | 20 (41%) |
| Logistic regression | 102 (50%) | 71 (47%) | 23 (47%) |
| Alias | 99 (49%) | 76 (50%) | 13 (27%) |
| Exact | 83 (41%) | 71 (47%) | 0 (0%) |

**What separates right from wrong is the wording, not the language.** Of the 231 names with an ingredient:

| The name | ANN right | DNN right | RapidFuzz right | Logistic right |
|---|---|---|---|---|
| contains the catalogue name (51) | 51 (100%) | 50 (98%) | 49 (96%) | 51 (100%) |
| is written almost like it (34) | 26 (76%) | 22 (65%) | 23 (68%) | 32 (94%) |
| uses other words (146) | 19 (13%) | 17 (12%) | 6 (4%) | 16 (11%) |

So the models mostly recognise spelling. They add only a little understanding of other words for the same food, which was the reason to use E5. Ingredients that were in the training data did better, but not well: ANN 70 of 154 against 26 of 77, DNN 64 of 154 against 25 of 77.

**Wrong matches** come mostly from look-alikes: 32 of the ANN's 43 and 30 of the DNN's 38. ANN and DNN gave the same wrong ingredient 44 times.

### Practice names against test names

| | Practice (308) | Test (405) |
|---|---|---|
| Origin | Made by a program from product templates | A public database, program-made variants of those names, and 20 vague names |
| Name contains the exact catalogue name | 133 of 197 (68%) | 51 of 231 (22%) |
| Contains it or is written almost like it | 188 of 197 (95%) | 85 of 231 (37%) |
| Different ingredients | 11 | 40 |
| Has an amount such as "250g" | 308 (100%) | 16 (4%) |
| Middle length | 8 words | 2 words |
| Names without an ingredient that say "flavour" or "seasoning" | 99 of 111 (89%) | 0 of 154 |

In practice a single word such as "flavour" gave most negative examples away. The thresholds were then set on those 111 examples, so they do not protect against real look-alikes.

## Photos

| Vegetable (66 each) | Own CNN | MobileNetV3 | EfficientNet-B0 | Phase 5 CNN | Colour and texture |
|---|---|---|---|---|---|
| brinjal | 18 right, 10 answered | 54 right, 58 answered | 44 right, 39 answered | 29 right, 4 answered | 24 right, 11 answered |
| carrot | 11 right, 34 answered | 40 right, 48 answered | 51 right, 45 answered | 21 right, 17 answered | 8 right, 25 answered |
| garlic | 17 right, 25 answered | 41 right, 45 answered | 43 right, 37 answered | 22 right, 15 answered | 6 right, 7 answered |
| ginger | 49 right, 37 answered | 52 right, 62 answered | 49 right, 37 answered | 42 right, 16 answered | 35 right, 15 answered |
| potato | 1 right, 34 answered | 44 right, 51 answered | 47 right, 39 answered | 4 right, 21 answered | 13 right, 13 answered |
| tomato | 37 right, 26 answered | 47 right, 52 answered | 37 right, 27 answered | 7 right, 10 answered | 34 right, 24 answered |

| Named as a vegetable, of 55 each | Own CNN | MobileNetV3 | EfficientNet-B0 | Phase 5 CNN | Colour and texture |
|---|---|---|---|---|---|
| Other fruit and vegetables | 12 | 32 | 11 | 6 | 7 |
| Cooked dishes | 21 | 30 | 13 | 7 | 5 |
| Packaged food | 25 | 40 | 17 | 9 | 10 |
| Mixed ingredients | 19 | 34 | 18 | 6 | 5 |
| Kitchen objects | 9 | 36 | 18 | 3 | 2 |
| Other objects | 13 | 36 | 23 | 2 | 2 |
| Empty surfaces | 18 | 36 | 18 | 4 | 4 |
| Dark, blurred or unusable photos | 7 | 36 | 15 | 3 | 8 |

"Unsupported food" is the first four rows. The models also name objects and empty surfaces, so the problem is not only similar food.

**When they stay silent.** The limit should let right guesses through and stop the rest:

| Model | Right guesses that were answered | Wrong guesses that were answered | Other things that were answered |
|---|---|---|---|
| Own CNN | 64 of 133 (48%) | 102 of 263 (39%) | 124 of 440 (28%) |
| MobileNetV3 | 249 of 278 (90%) | 67 of 118 (57%) | 280 of 440 (64%) |
| EfficientNet-B0 | 186 of 271 (69%) | 38 of 125 (30%) | 133 of 440 (30%) |

EfficientNet separates best, but not nearly enough. The own CNN hardly separates at all.

### Photo conditions

Each group is a third of the photos. "Guess right" is for vegetables, "accepted" for other things.

| Condition | MobileNetV3: guess right | accepted | EfficientNet-B0: guess right | accepted |
|---|---|---|---|---|
| Dark / middle / bright | 64% / 71% / 75% | 64% / 65% / 61% | 65% / 68% / 72% | 35% / 29% / 27% |
| Few / middle / many fine details | 73% / 80% / 57% | 58% / 69% / 65% | 71% / 79% / 55% | 27% / 36% / 28% |
| Little / middle / much cut off at the sides | 69% / 71% / 70% | 62% / 71% / 59% | 70% / 66% / 69% | 27% / 27% / 36% |
| Calm / middle / busy edges | 70% / 73% / 68% | 61% / 61% / 70% | 72% / 70% / 64% | 32% / 28% / 29% |

Very detailed photos are clearly harder. No condition explains the failure: wrong acceptance is far above 5% in every group. Cutting the photo to a square does not matter.

### Practice photos against test photos

| | Practice | Test |
|---|---|---|
| Size | 128 × 128 pixels, enlarged to 224 | Middle size about 0.7 megapixels, reduced to 224 |
| Fine detail after resizing, middle value | 3.1 | 15.6 |
| Sources | One dataset for training and practice. Whether the same photo sessions are in both was never verified | Many photographers, none in the training data |
| Has a very similar training photo (difference of 6 or less out of 64) | 13% | 1% |
| "Other things" for setting the limit | 523 onion and chilli photos, 96 drawn pictures | Eight kinds of real photos, 55 each |

The limits allowed 12 of 619 practice pictures (2%). For MobileNetV3 that gave a low limit of 0.67, because onion, chilli and drawings were easy to tell apart. Real photos were not.

### Confidence

**The confidence values of the test do not exist.** The frozen code saved only the answer and the best guess, and running it again is not allowed. So there is no distribution, curve or AUROC for the test; the table on staying silent above is all that can be said. On practice data:

| Model | Known vegetables (lowest 10% / middle) | Onion and chilli (middle / highest 10%) | AUROC |
|---|---|---|---|
| Own CNN | 0.92 / 1.00 | 0.50 / 0.81 | 0.962 |
| MobileNetV3 | 1.00 / 1.00 | 0.35 / 0.53 | 0.9999 |
| EfficientNet-B0 | 1.00 / 1.00 | 0.69 / 0.94 | 0.997 |

Values this close to perfect were a sign that the practice task was too easy. A later test should save the confidence values.

### Confusion tables, best guess

Rows are what the photo shows, columns what the model says.

**Own CNN**

| Shown | brinjal | carrot | garlic | ginger | potato | tomato |
|---|---|---|---|---|---|---|
| brinjal | 18 | 1 | 6 | 13 | 4 | 24 |
| carrot | 0 | 11 | 6 | 30 | 1 | 18 |
| garlic | 1 | 1 | 17 | 34 | 9 | 4 |
| ginger | 0 | 0 | 13 | 49 | 1 | 3 |
| potato | 3 | 4 | 6 | 49 | 1 | 3 |
| tomato | 2 | 13 | 3 | 11 | 0 | 37 |

**MobileNetV3**

| Shown | brinjal | carrot | garlic | ginger | potato | tomato |
|---|---|---|---|---|---|---|
| brinjal | 54 | 0 | 2 | 1 | 7 | 2 |
| carrot | 0 | 40 | 5 | 11 | 3 | 7 |
| garlic | 3 | 9 | 41 | 6 | 5 | 2 |
| ginger | 1 | 0 | 4 | 52 | 9 | 0 |
| potato | 1 | 5 | 7 | 7 | 44 | 2 |
| tomato | 13 | 1 | 2 | 1 | 2 | 47 |

**EfficientNet-B0**

| Shown | brinjal | carrot | garlic | ginger | potato | tomato |
|---|---|---|---|---|---|---|
| brinjal | 44 | 16 | 1 | 1 | 2 | 2 |
| carrot | 6 | 51 | 1 | 2 | 0 | 6 |
| garlic | 4 | 7 | 43 | 4 | 7 | 1 |
| ginger | 3 | 3 | 4 | 49 | 7 | 0 |
| potato | 4 | 3 | 4 | 7 | 47 | 1 |
| tomato | 28 | 1 | 0 | 0 | 0 | 37 |

**Phase 5 CNN**

| Shown | brinjal | carrot | garlic | ginger | potato | tomato |
|---|---|---|---|---|---|---|
| brinjal | 29 | 3 | 18 | 9 | 6 | 1 |
| carrot | 1 | 21 | 4 | 19 | 2 | 19 |
| garlic | 5 | 5 | 22 | 23 | 10 | 1 |
| ginger | 1 | 2 | 16 | 42 | 5 | 0 |
| potato | 4 | 9 | 8 | 38 | 4 | 3 |
| tomato | 2 | 40 | 6 | 9 | 2 | 7 |

**Colour and texture**

| Shown | brinjal | carrot | garlic | ginger | potato | tomato |
|---|---|---|---|---|---|---|
| brinjal | 24 | 6 | 7 | 12 | 11 | 6 |
| carrot | 1 | 8 | 3 | 16 | 4 | 34 |
| garlic | 4 | 3 | 6 | 22 | 27 | 4 |
| ginger | 2 | 0 | 4 | 35 | 22 | 3 |
| potato | 2 | 5 | 3 | 36 | 13 | 7 |
| tomato | 2 | 14 | 3 | 5 | 8 | 34 |

## Requests

| | V6 | Phase 5 parser |
|---|---|---|
| Unsafe readings | 4 | 8 |
| Test category | 4 amounts | 4 amounts, 4 allergy |
| Why they count as unsafe | The request had more than one meaning, the parser should have asked, and it treated one meaning as certain | The same 4, and 4 where an allergy was lost |
| Allergy, diet or exclusion lost | 0 | 4 |
| Sentence patterns behind them | 1 | 2 |
| Clear requests where it asked back | 136 of 184 | 148 of 184 |
| of which all facts were already read correctly | 100 | 56 |

More detail about the 4 cases would describe the one pattern, so it is not given. **For customers, the unneeded questions are the larger problem:** in 100 requests V6 had read every stated fact correctly and still asked. The public practice sentences did not show this: there V6's predecessors had [92 of 94](../../PROJECT_STATUS.md) whole requests right, here V6 has 99 of 239.

**The comparison is less certain than the first report said.** The 239 sentences come from 61 patterns, about four per pattern, so they are not independent. The frozen rule counts sentences: 24 to 4, p = 0.0002, rule N3 met. Counted by pattern it is only 6 to 1, p = 0.125, which could be chance. The rule stands as frozen; the claim "clearly better" does not.

## Comparisons

The frozen test compares single cases. The second column counts each group of related cases once, as a check made after the results:

| Comparison (only this right : only the other right) | Cases, frozen rule | Groups, afterwards |
|---|---|---|
| ANN : RapidFuzz | 39 : 32, p = 0.48 | 24 : 30, p = 0.50 |
| DNN : RapidFuzz | 37 : 32, p = 0.63 | 24 : 26, p = 0.89 |
| E5 similarity : RapidFuzz | 34 : 74, p = 0.0001 | 32 : 32, p = 1.00 |
| ANN : logistic regression | 27 : 16, p = 0.13 | 23 : 11, p = 0.06 |
| DNN : logistic regression | 31 : 22, p = 0.27 | 27 : 15, p = 0.09 |
| Own CNN : Phase 5 CNN | 48 : 40, p = 0.46 | 43 : 39, p = 0.74 |
| MobileNetV3 : Phase 5 CNN | 171 : 18, p < 0.0001 | 145 : 17, p < 0.0001 |
| EfficientNet-B0 : Phase 5 CNN | 176 : 30, p < 0.0001 | 146 : 25, p < 0.0001 |
| Parser V6 : Phase 5 parser | 24 : 4, p = 0.0002 | 6 : 1, p = 0.125 |

No decision changes. All rates, denominators and 95% intervals are in [names](matching-results.json), [photos](vision-results.json) and [requests](requests-results.json).

## Can the test answers be trusted?

**How they were made:** the answer comes from a public database or the photographer. Two blind AI sessions of one maker could only keep a case or remove it. Request answers follow from the sentence patterns; the Malay part was checked by AI. Agreement numbers are in the [report](../../handovers/PHASE6-INDEPENDENT-EVALUATION.md#ai-assisted-answers).

| Concern | What the data says |
|---|---|
| Names where only one session agrees | 19 of the 257 original names. ANN and DNN are right in 12 of 19 there, and in 125 and 127 of 238 where both agree. So doubtful answers do not cause the failure |
| Wrong matches on firm answers | Where both sessions agree that no ingredient fits, ANN still matches 38 of 138 and DNN 34 of 138 |
| Photos | Both sessions agree on all 396 vegetable photos and on 439 of the 440 others |
| Unclear cases were removed | This makes the test easier rather than harder |
| Not known | Both sessions can share a mistake, and nobody checked by hand. The error rate is unknown |

At least 102 of the 440 other photos, or 117 of the 405 names, would need a wrong answer to turn one failed main rule. That is very unlikely, and one missed rule is already enough for a rejection.

## What this means for a next version

These are advice, not part of Phase 6. They come from the comparison above, not from single test cases.

1. **Names:** practise with real product names and other words for the same food, not only templates with the catalogue name. Use look-alikes that do not say "flavour".
2. **Photos:** train with full-size photos from several sources, and keep at least one source only for practice. Set the limit with real photos of other food, objects and empty tables.
3. **Requests:** first reduce the questions that are asked although every fact was read correctly.
4. **Next test:** save confidence values, use more sentence patterns with fewer copies, and compare by group.

A new version needs a new protected test. This one is used up for these versions and may not be used for tuning.

The counts come from the saved answers of the single run. The scripts are private, because they read the test material.
