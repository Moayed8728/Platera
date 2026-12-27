# Human review of the ingredient labels

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). **Finished on 26 December 2026, as recorded by Moayed.** Garrah Thabit completed sheet A on Omar Elnamla's laptop, Omar Qaid completed sheet B, and Moayed decided the 40 open items with AI-assisted suggestions. Version 0.3.0 is private and on Moayed's computer. See the [record](../../handovers/COG-005-ADJUDICATED-PREVIEW.md) and its [limits](../LIMITATIONS.md). The labels in [v0.2](v0.2/DATASHEET.md) are still AI-assisted drafts. The plan below is unchanged and names Omar Elnamla as annotator A.

| Step | Who | Result |
|---|---|---|
| 1. Label all 212 items from a blank sheet | Omar Elnamla (annotator A) | `annotator-A` folder, finished |
| 2. Accept the role, then label from a blank sheet | Omar Qaid (annotator B; role accepted 25 December 2026) | `annotator-B` folder, finished |
| 3. Compare the two sheets | Omar Elnamla | Agreement figures and a list of open items |
| 4. Decide every open item | Moayed Mohamed, or another person who is not A or B | `adjudication.csv`, finished |
| 5. Fill in the attestation | All three, each for themselves | `attestation.json` |
| 6. Build v0.3 and rerun the baselines | Omar Elnamla | `v0.3` folder and new results |

Garrah Thabit separately confirms or replaces the 43 ingredients that are not in the catalog. That can change the vocabulary, so do it before step 1 if possible.

**Done on 25 December 2026:** Garrah confirmed all 43 as named, with no replacements or removals, so the vocabulary does not change. His sheet (one `confirm` row per ingredient, reviewer and date) is kept outside Git with the other review files. On the same day Omar Qaid accepted the annotator B role. Both were reported through Garrah's session; each person confirms in their own attestation (step 5).

## For an annotator

**Easiest: the browser page.** Read the [guidelines](ANNOTATION_GUIDELINES.md), then open the page you were given: `qaid-blind-labels.html` in `for-Qaid.zip`, or `omar-blank-labels.html`. Choose an ingredient or "No match" for each of the 212 names, and add a note whenever you are unsure. Answers are saved in that browser as you go, so continue on the same computer. At the end click **Download my answers** and give the file to Omar Elnamla. The rules below still apply.

**Or use the CSV folder.** Work only from your folder and the [guidelines](ANNOTATION_GUIDELINES.md). Do not open the dataset, model results or the other person's sheet, and do not ask an AI to choose a label.

1. Open `batch-01.csv`. For each `mention`, write one id from `vocabulary.csv` in `label`, or the word `null` when nothing in the list is the same ingredient.
2. Write `yes` or `no` in `uncertain`. If `yes`, say why in `notes`.
3. Leave `id` and `mention` as they are. In Excel, save as **CSV UTF-8 (Comma delimited)**.
4. Repeat for all eight batches. There are 212 items; stop and continue whenever you like.

Omar Elnamla's draft was AI-assisted, so label from the blank sheet without looking at it, and record that you had seen it before.

## Commands for the evaluation owner

Run from the repository root. Keep the finished sheets outside Git until everyone agrees to publish them.

```powershell
# Blank folders (already made on Omar Elnamla's machine)
uv run --no-project --python 3.12 python ai-service/review/prepare_annotation.py prepare --annotator A --out C:/Platera-review/annotator-A
uv run --no-project --python 3.12 python ai-service/review/prepare_annotation.py prepare --annotator B --out C:/Platera-review/annotator-B

# What is still missing (repeat for B)
uv run --no-project --python 3.12 python scripts/annotation_review.py status C:/Platera-review/annotator-A

# Browser page: what is still missing, then convert the finished file (repeat for A)
uv run --no-project --python 3.12 python scripts/annotation_review.py status labels-omar-qaid.json
uv run --no-project --python 3.12 python scripts/annotation_review.py import labels-omar-qaid.json --out C:/Platera-review/B-complete.json

# CSV folder: when it is finished (repeat for B)
uv run --no-project --python 3.12 python ai-service/review/prepare_annotation.py collect --package C:/Platera-review/annotator-A --out C:/Platera-review/A-complete.json

# Agreement, adjudication sheet and blank attestation
uv run --no-project --python 3.12 python scripts/annotation_review.py compare C:/Platera-review/A-complete.json C:/Platera-review/B-complete.json --out C:/Platera-review/comparison

# After steps 4 and 5
uv run --no-project --python 3.12 python scripts/annotation_review.py release --review C:/Platera-review/comparison --version 0.3.0 --out docs/evaluation/matching/v0.3
```

Do not run `compare` until both sheets are finished: it copies each person's labels into one folder.

## For the adjudicator

`adjudication.csv` lists disagreements, items either person marked uncertain, and items where both differ from the current dataset. For each row fill in:

- `decision`: a vocabulary id or `null`. Follow the guidelines, not a model and not a majority.
- `kind`: needed only when the type of item changes. An ingredient that becomes `null` needs `flavoured`, `category-difference`, `unsupported-claim` or `misleading-name`. A `null` that becomes an ingredient needs a word such as `alias`, `local` or `descriptive`.
- `rationale`, `adjudicator` and `date` (YYYY-MM-DD).

## What the release does

It stops if a decision or an attestation is missing, if AI chose any labels, if the three people are not different, or if the result fails the leakage checks. It writes a new version and leaves v0.2 unchanged. Every ingredient family stays in the split it had in v0.2, so a corrected label cannot move test items into training. The tool cannot check whether the attestations are true.

Afterwards a person writes the v0.3 datasheet, and Moayed retrains ANN and DNN on v0.3. The held-out test is then scored once under the [final test protocol](../FINAL_TEST_PROTOCOL.md). Report v0.2 and v0.3 results separately.

## How to report agreement

**The guidelines give away some answers.** The text of 33 of the 212 items appears in them, for example `chicken nuggets` and `santan`, and both annotators read them first. Many other items are simply a vocabulary name. High agreement on those shows little.

`compare` therefore reports three figures: all items, without items named in the guidelines, and also without exact vocabulary names. Report all three with raw agreement, Cohen's kappa and the item count. Do not change the guidelines now, because the blank sheets were made for this version.
