# Ingredient matching dataset v0.1 — datasheet

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). Status: **draft, pending independent annotation and Moayed's protocol review**. Do not tune on, or report results from, this version until its review is recorded below. It is a small initial manifest, not assessed evidence, and no model result has been measured on it.

## Purpose and unit

Each item is a shopper- or recipe-style **mention**, such as `santan` or `chiken breast`. Its label is the id of one **canonical ingredient**, or `null` when the mention is out of scope. Pair files give `(mention, candidate canonical, 0/1)` rows for the [V3 matching comparison](../../../EVALUATION_PLAN.md#v3-training-and-experimental-protocol): keyword, exact/alias, RapidFuzz, logistic regression and ANN/DNN.

## Source, rights and personal data

All text is original synthetic content written for PLATERA in December 2026. No scraping, licensed third-party data, paid services or personal data was used. It may be used freely within the project. It reuses the vocabulary of the repository's synthetic development catalog (chicken breast, broccoli, cauliflower, milk, eggs) and adds 43 further ingredients common in Malaysian groceries. **Synthetic assumption:** those additions are not yet Merchant catalog facts. Garrah's authoritative catalog metadata should confirm or replace them in a reviewed expansion.

## Composition

| | Count |
|---|---|
| Canonical ingredients | 48 in 14 families |
| In-scope mentions | 166: canonical 47, local (Malay) 42, alias 25, misspelling 21, descriptive 12, package-label 12, plural 4, spelling variant 3 |
| Out-of-scope mentions | 9 in 3 groups (household goods, unlisted foods, vague requests) |

A **family** is a cluster of lexically confusable ingredients, for example chicken breast / chicken thigh / whole chicken / chicken stock, or rice / glutinous rice / rice flour. Pairs between ingredients of one family are the **hard negatives**, the misleading-name cases.

## Splits (frozen by `scripts/evaluation_data.py build`)

Whole families and whole unknown groups are the split unit, so no ingredient, alias or hard-negative pair crosses splits. Groups are ordered by SHA-256 of `seed:groupId` and assigned greedily toward 60/20/20 by mention count. No one picked the test set by hand. A pair's candidates are drawn only from its own split: the true canonical, every other canonical in its family (hard negatives), and two seeded ordinary negatives from other families in the split. Each unknown mention gets three seeded negatives.

| Split | Families | Mentions (unknown) | Pairs | SHA-256 of `[id, text, label]` list |
|---|---|---|---|---|
| train | brassica, chicken, chili, coconut, nightshade-tubers, red-meat, rice, seafood | 100 (3) | 549 | `cbd04a5f1a560c317280a612e427d4010d6c44dafa61e11f080676a506ba5129` |
| validation | eggs, noodles, soy | 37 (3) | 192 | `823cd042735be82f641f23a456379ed66ea73f9d59408c1d86570f5b4cbbe798` |
| test | alliums, dairy-milk, leafy-greens | 38 (3) | 198 | `00d41934326be4b0f7e23b7ead295feedc5b1c50de44aba071f58b8c7d864a2d` |

Source `dataset.json` SHA-256 (canonical JSON): `8596a7b85142880e009ac81e4a8d9be800f5bec2b02c97dd47235463c47346df`. `splits.json` stores per-split label counts and mention IDs.

**Accepted lexical overlap.** Canonical words shared across splits (`chicken`, `rice`, `sauce` train/validation; `fresh`, `milk`, `red` train/test) are deliberate cross-family confusions, such as coconut milk (train) versus fresh milk (test). They share words, not ingredient identity. The audit lists them as warnings.

## Leakage and label audits

`check` fails when:

- the committed files differ from a fresh build;
- a group spans splits, or a mention is missing or duplicated;
- normalised text repeats or carries two labels;
- any cross-split mention pair has a `difflib` ratio of 0.9 or more;
- a pair uses a candidate from another split;
- a pair label disagrees with the mention label;
- positive pairs do not equal in-scope mentions.

There are no images in v0.1, so augmentation leakage does not apply yet.

**Test isolation.** `export` refuses the test split unless `--include-test-for-final-evaluation` is passed for the declared final run. Tune thresholds and models on validation only. The test labels are visible in Git. Keeping them out of tuning is a procedural rule enforced by review, not a secret.

## Annotation and adjudication

Annotator A's labels are in `dataset.json`. They were **drafted with AI assistance and still need Omar Elnamla's human review**. No independent annotation exists yet, so **no agreement figure is claimed**. Procedure:

1. The second annotator (B) runs `evaluation_data.py blind B`. The sheet has opaque IDs, a label-independent order and no labels.
2. B fills `labels` without seeing `dataset.json`.
3. `labels > annotator-A.json`, then `agreement annotator-A.json annotator-B.json` reports raw agreement, Cohen's kappa and disagreeing IDs.
4. A third team member adjudicates each disagreement, and the decision and reason are recorded here.
5. A labelling change alters the source hash. Rebuild and re-review the splits.

| Review | Who | Date | Result |
|---|---|---|---|
| Annotator A human review | Omar Elnamla | pending | — |
| Independent annotator B | to be agreed with Moayed | pending | — |
| Adjudication | to be agreed | pending | — |
| Protocol review | Moayed Mohamed | pending | — |

## Known limitations and biases

- The set is small. Test has 3 families and 38 mentions, so any accuracy has wide uncertainty. Report denominators and intervals.
- English and Malay only. Chinese and Tamil grocery names and code-mixed requests are absent.
- One author wrote the mentions. Phrasing diversity is limited, and the misspellings are invented rather than observed.
- Families were drawn by one person's judgement of lexical confusability.
- Grouping by family means the test measures **generalisation to unseen ingredients**. Matching a new phrasing of a known ingredient is a different protocol, and choosing between them is an open decision for Moayed.
- There are no quantities, brands or package sizes beyond a few package-label strings.

## Reconstruction

Run `uv --directory ai-service run --locked python ../scripts/evaluation_data.py build` from the repository root. It needs only the Python 3.12 standard library, with no network or paid service. Tests: `uv --directory ai-service run --locked pytest ../scripts/tests -q`.
