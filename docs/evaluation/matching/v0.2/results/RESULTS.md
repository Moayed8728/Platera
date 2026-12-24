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

## Comparison with neural models

No ANN/DNN result exists yet. When COG-005 produces predictions on the same v0.2 test pairs, add them to this table using the same thresholds-from-validation rule and the same metrics. Do not compare these numbers with image-classification (CNN) accuracy: that is a different task with different classes and chance levels.
