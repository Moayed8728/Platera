# Final test protocol

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). **Status, 28 December 2026: both tests were run once and must not be repeated. The ANN, DNN and CNN all failed ([results](../handovers/PHASE5-INDEPENDENT-EVALUATION.md)).** The matching test ran without the written label declarations; the report discloses this. Prepared by Omar Elnamla with AI assistance (Claude Code). **Changed on 28 December 2026:** the existing pass rules are now part of what is signed (`activationRule`). No threshold changed. Both checksums changed; nobody had signed the earlier ones. The language and meal judgments have [their own protocol](HUMAN_JUDGMENTS.md). This page turns the recommended [EVAL-1 plan](../handovers/PHASE3-INDEPENDENT-EVALUATION.md) into fixed rules that the scoring scripts enforce. The tests themselves belong to Phase 5 (8–12 January 2027).

The exact values are in [final-test-protocol.json](final-test-protocol.json). To see what is still open:

```sh
uv run --no-project --python 3.12 python scripts/final_test_gate.py
```

## Order

1. The frozen [dataset v0.3](matching/HUMAN_REVIEW.md) and refit artifacts were located and staged privately on the lead's machine. Recorded hashes and all three split hashes match; no labels were displayed or committed. Moayed's final CNN version choice and Elnamla's personal custody confirmations remain open. [Metadata evidence](phase5/acceptance-preflight/matching-metadata.json).
2. The JSON file names every input, its hash and the hash of the scoring code. **All three verified v0.3 split hashes are now filled.** Final personal acceptance of the exact study checksums is still required; no signature was supplied by an agent.
3. The no-model `--check-inputs` verification completed on all 5,938 known photos; hashes and readability limits passed. Elnamla's existing 200-unknown-photo check is reused. Known/unknown near-duplicate comparison still needs both private custody folders together. [Known-photo counts](phase5/acceptance-preflight/known-inputs.json).
4. Omar Elnamla and Moayed each accept the checksum of each study: date, checksum and a link to where they said so. **Any later change to the rules, files or scoring code makes the acceptance invalid.**
5. Moayed authorises the run and Omar Elnamla runs it once. The result is published whatever it shows. A run that stops halfway leaves its result file behind and counts as used.

The private folders have the same place on every computer, and Git ignores them: `artifacts/evaluation/matching-v0.3` and `artifacts/evaluation/matching-v0.3-neural`.

The scripts cannot check who edited the file, so a reviewer compares each entry with its linked record.

## Matching test

- **Methods:** exact, keyword, RapidFuzz, logistic regression, ANN and DNN, all on the same reviewed release.
- **Choosing settings:** on validation only.
- **Main result:** the share of names answered correctly, including "no match", with a 95% interval.
- **Claiming a winner:** only if the two intervals do not overlap. With about 43 test names, "no clear difference" is a likely result.
- **Targets:** 80% of names correct (proposal minimum) and 85% (team target).
- **Also to disclose:** Moayed trains the ANN and DNN and also decided the disputed labels, including three changed test labels. Each name is compared with a few ingredients and not with all 48.
- **To disclose:** the v0.2 test was already scored once for the four conventional methods, and its labels are public in Git. v0.3 keeps the same ingredient families in the test, so it is not a fully unseen test for those methods.

Run it on an idle computer, because it also measures time:

```sh
uv run --locked --script scripts/matching_baselines.py --dir artifacts/evaluation/matching-v0.3 --neural ai-service --final --out docs/evaluation/matching/final-result.json
```

## Image test

- **Known photos:** the 1,189 protected test photos, compared with the majority, colour and gradient baselines without rejection.
- **Unknown photos:** the 200 new scenes. A scene counts as accepted if any of its photos is, the same rule as in the approved calibration.
- **Main results:** macro F1 on the known photos, and the share of unknown scenes accepted, with its interval.
- **Limit:** the approved one, at most 5% of unknown scenes accepted. This page does not change it.
- **Also reported:** how many known photos are accepted, overall and per vegetable. A model that rejects nearly everything meets the limit but is not useful.
- **Changed for the baselines:** they may choose from a wider range of settings than before, because the colour baseline's best setting was at the edge of the earlier range. This can only help the baselines on validation.

Moayed holds the known photos, so the scorer runs on Moayed's computer with Omar Elnamla present:

```sh
uv --directory ai-service/training run --locked python ../../scripts/cnn_final_evaluation.py --known-manifest <split folder> --known-images <image folder> --ood <ood-v3 folder>
```

Add `--check-inputs` to check the photos first. It compares hashes, finds photos the model cannot read and counts unknown photos that look like a known one. It prints counts only.

## Reviewing a revised CNN rejection

**Version 3 was reviewed on 27 December 2026** with generated images: 6 of the original 600 accepted, 3 of 600 new ones and 5 of 500 unfamiliar ones ([report](../handovers/PHASE5-INDEPENDENT-EVALUATION.md)). It is the version named in the JSON file.

**The first candidate should not go to the final test.** It accepted [275 of 600 generated images](images/cnn-mendeley-known-v1/REVIEW.md) that contain no vegetable. That finding stays in the record even if a later version does better. Revision 2 was pushed on 25 December and accepts 6 of the 600. [Its review](images/cnn-mendeley-known-v1/OOD-GATE-V2-REVIEW.md) asks for one more check, on the onion and chilli photos, before it is declared final.

For each revised version, Omar Elnamla will:

1. check its records and hashes, and that the protected sets are still unscored;
2. repeat the probe with the original images **and** with a new seed chosen at review time, because the original images are public and could have been used in training:

   ```sh
   uv run --no-project --python 3.12 --with torch==2.11.0 --with numpy==2.5.5 --with pillow==12.3.0 --index https://download.pytorch.org/whl/cpu python scripts/cnn_rejection_probe.py --model <new model folder> --seed <new number> --out <new file>.json
   ```

   For revision 2, use `--review-gate` instead of `--model`, and for version 3 `--photo-gate`;

3. report both results by image type next to the 275 of 600, together with the share of known photos accepted.

Moayed should say whether generated images were used in training. If they were, the probe says little about other images. **For Moayed to decide before that review:** how many probe images may be accepted. No limit was ever agreed; the 5% limit was approved for photos.

## Decisions for Moayed

| Question | Used unless changed |
|---|---|
| Accept these rules? | — |
| Include a baseline that looks names up in the alias table? | No. The table holds few of the 48 ingredients. It could be reported separately |
| A limit for the generated-image probe | None. The numbers are reported without pass or fail |
| A minimum share of known photos accepted | None. The share is reported and does not decide by itself |
| Must a neural model beat the best simple method to be switched on? | No. The comparison is reported and does not decide by itself |

The last two are written in the `activationRule` of each study. **Signing accepts them. To change one, do it before signing**, because a rule chosen after the result would not be fair.
