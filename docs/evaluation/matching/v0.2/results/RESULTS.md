# Conventional matching baselines on v0.2 — results

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). Protocol `eval-002-matching-baselines-v1`. Run on 24 December 2026 by Omar Elnamla with AI assistance (Claude Code). The full machine-readable record, including every failure case, is in [baselines-2026-12-24.json](baselines-2026-12-24.json).

**Status: measured, but on a draft dataset.** The labels are still pending human and independent review (see the [datasheet](../DATASHEET.md#annotation-status)). Treat these as development baselines for comparison with Moayed's ANN/DNN on the same splits, not as assessed results. This is offline evaluation, not production monitoring. If adjudication changes labels, the dataset version and split hashes change, and these numbers must be rerun and not reused.

## Protocol

| Item | Value |
|---|---|
| Dataset | `platera-ingredient-matching` 0.2.0; split SHA-256 train `25ccb210…`, validation `9ea1978b…`, test `54e7652c…` |
| Task | Binary pair classification: is the candidate the mention's ingredient? Also mention-level: the top-scoring candidate if it clears the threshold, otherwise "no match"; correct when it equals the gold label, including `null` |
| Same inputs | Every method sees only the mention string and the candidate's canonical name |
| Selection | Each method's threshold maximises validation F1 (ties go to the higher threshold). RapidFuzz scorer and logistic `alpha` are chosen on validation. Logistic regression is fitted on train only |
| Held-out test | Scored **once**, with `--final`, after the configuration was committed (`235fdd9`, clean tree) |
| Latency | Per-pair scoring wall time, 5 passes over the split, single process, p50/p95 |
| Environment | Windows 11, AMD64 Family 25 CPU, no GPU; Python 3.12.15, numpy 2.5.5, scikit-learn 1.10.0, rapidfuzz 3.14.5 (pinned in `scripts/matching_baselines.py.lock`) |

| Method | Configuration selected on validation |
|---|---|
| Exact | Normalised strings equal (threshold fixed at 1.0) |
| Keyword | Share of the candidate's words found in the mention; threshold 0.66 |
| RapidFuzz | Scorer `ratio` (searched ratio, partial_ratio, token_sort_ratio, token_set_ratio, WRatio); threshold 0.63 |
| Logistic regression | 11 relational features (exact, keyword, Jaccard, four RapidFuzz scores, unmatched-token shares, length gap, digits) plus 512 hashed "extra mention word" indicators; `alpha` 10 (= C 0.1, searched 0.01–100), balanced class weight, lbfgs, seed 20261224; threshold 0.59 |

## Results on the held-out test split

225 pairs (34 positive), 43 mentions. Mention accuracy has a 95% Wilson interval in brackets.

| Method | Pair accuracy | Precision | Recall | F1 | TP / FP / FN / TN | Mention accuracy | p50 / p95 µs |
|---|---|---|---|---|---|---|---|
| Exact | 0.893 | 1.000 | 0.294 | 0.455 | 10 / 0 / 24 / 191 | 19/43 = 0.442 [0.30, 0.59] | 2.0 / 2.3 |
| Keyword | 0.893 | 0.917 | 0.324 | 0.478 | 11 / 1 / 23 / 190 | 20/43 = 0.465 [0.33, 0.61] | 2.7 / 3.2 |
| RapidFuzz | 0.898 | 0.720 | 0.529 | **0.610** | 18 / 7 / 16 / 184 | 25/43 = 0.581 [0.43, 0.72] | 2.7 / 3.0 |
| Logistic regression | 0.880 | 0.613 | 0.559 | 0.585 | 19 / 12 / 15 / 179 | 25/43 = 0.581 [0.43, 0.72] | 148.0 / 178.9 |

Validation (used for selection, so not an unbiased estimate): F1 exact 0.400, keyword 0.500, RapidFuzz 0.630, logistic 0.632. Mention accuracy 0.442, 0.488, 0.628 and 0.628.

## Analysis

- **Pair accuracy misleads here.** About 85% of pairs are negatives, so labelling everything "no match" already scores 0.849. Compare methods by F1 and mention accuracy.
- **RapidFuzz and logistic regression are indistinguishable on this test set.** Their mention-level intervals overlap almost completely. Logistic regression scored slightly better on validation and slightly worse on test, which is consistent with noise from a 43-mention test set. Neither is clearly better.
- **Local names are the main failure for every method.** All four miss `beras`, `pulut`, `bihun`, `kuey teow`, `daging kisar`, `daging kambing` and `tepung beras`. No string feature can link an unseen Malay name to an English canonical. A learned or knowledge-based matcher (Moayed's COG-005, or the curated alias table) is needed. This is the gap the ANN/DNN comparison should measure.
- **Fuzzy methods trade precision for recall within families.** RapidFuzz and logistic regression match `thin rice noodles` → flat rice noodles, `glass noodles` → yellow noodles and `beef mince` → beef brisket. These are hard negatives that share words.
- **Decoys.** The test set has only 6 misleading pairs. Exact and keyword rejected all 6. RapidFuzz accepted `beef jerky` → beef brisket. Logistic regression accepted that and `rice vinegar` → white rice. The slice is too small to rank methods. Treat it as failure examples, not a rate.
- **Latency.** The string methods take about 3 µs per pair. Logistic regression takes about 150 µs because of per-pair feature extraction and the single-row `predict_proba` call. All are negligible against a network request.
- **Weaknesses of these baselines.** No baseline uses the curated alias table, since it is not in the frozen inputs. An "exact or alias" baseline, which looks names up in the curated alias table, would be stronger and needs agreement with Moayed on which table version counts as allowed knowledge. The logistic model sees only 21 decoys (21 misleading pairs) and few local-name positives in train.

## Failure cases (test)

| Method | False positives (mention → candidate, type) | Examples of misses |
|---|---|---|
| Exact | none | brisket, ground beef, sticky rice, jasmine rice 5 kg, kuey teow |
| Keyword | thin rice noodles → flat rice noodles (hard) | as exact, plus white rcie |
| RapidFuzz | beef mince → beef brisket; wholegrain rice → white rice; glass noodles → flat rice / yellow noodles; **beef jerky → beef brisket (misleading)**; thin rice noodles → flat rice noodles; fresh egg noodles → flat rice noodles | daging kisar, beras perang, kuey teow, pulut, bihun, mee kuning |
| Logistic regression | as RapidFuzz, plus **rice vinegar → white rice (misleading)**, flat/yellow noodle confusions, rice vinegar → rice vermicelli | daging kisar, beras perang, kuey teow, pulut, bihun, mee kuning |

## Reproduce

From the repository root:

```sh
uv --directory ai-service run --locked python ../scripts/evaluation_data.py check
uv run --locked --script scripts/matching_baselines.py            # validation only
uv run --locked --script scripts/matching_baselines.py --final --out <new file>.json
```

Scores are deterministic. Latency varies by machine and load. Rerunning `--final` repeats the same declared protocol and gives no new information for model selection. A changed configuration needs a new protocol name and, ideally, a new held-out set.

## Comparison with neural models (validation only)

Moayed's frozen COG-005 exports (branch `feature/cognitive-COG-005`, not merged) were scored with this evaluator on 25 December 2026 under protocol `eval-002-neural-validation-check-v1`. Nothing was refitted or retuned. The run used the exports checked out at `d8a00fc` and verified their manifest checksums. Record: [neural-validation-2026-12-25.json](neural-validation-2026-12-25.json).

**The held-out test split was not scored for the neural models.** Moayed's training guide keeps it closed until the labels are independently reviewed, and `--neural` refuses `--final`. Validation data also chose every method's threshold, so all rows are optimistic. Do not compare them with the test table above.

209 pairs (32 positive), 43 mentions:

| Method | Precision | Recall | F1 | TP / FP / FN / TN | Mentions correct |
|---|---|---|---|---|---|
| Exact | 1.000 | 0.250 | 0.400 | 8 / 0 / 24 / 177 | 19 / 43 |
| Keyword | 0.750 | 0.375 | 0.500 | 12 / 4 / 20 / 173 | 21 / 43 |
| RapidFuzz | 0.773 | 0.531 | 0.630 | 17 / 5 / 15 / 172 | 27 / 43 |
| Logistic regression | 0.720 | 0.562 | **0.632** | 18 / 7 / 14 / 170 | 27 / 43 |
| ANN | 0.882 | 0.469 | 0.612 | 15 / 2 / 17 / 175 | 25 / 43 |
| DNN | 0.696 | 0.500 | 0.582 | 16 / 7 / 16 / 170 | 25 / 43 |

- **The published neural counts were reproduced exactly.**
- **No neural advantage is shown.** Four methods lie within 0.05 F1 on 32 positive pairs, which is too few to rank them. A larger network did not help.
- **The ANN makes the fewest wrong matches of those four** (2 false positives, against 5 to 7), but it misses more. With its rule to ask when unsure, it proposed the right item for 15 of the 32 mentions that have one, a wrong item once (`spinach pasta` → spinach), and asked for the rest.
- **Malay names: 0 of 8 for every method**, neural ones included. The neural models use the same spelling-based features as logistic regression, so they cannot link `telur` to egg. A bigger network will not fix this. Curated aliases or a different input representation might.

Do not compare these numbers with image-classification (CNN) accuracy: that is a different task with different classes and chance levels.
