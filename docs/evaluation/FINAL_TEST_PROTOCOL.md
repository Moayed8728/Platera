# Final test protocol

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). **Status: proposed. Nobody has accepted it, and neither final test may run yet.** Prepared by Omar Elnamla with AI assistance (Claude Code). It turns the recommended [EVAL-1 plan](../handovers/PHASE3-INDEPENDENT-EVALUATION.md) into fixed rules that the scoring scripts enforce. The tests themselves belong to Phase 5 (8–12 January 2027).

The exact values are in [final-test-protocol.json](final-test-protocol.json). To see what is still open:

```sh
uv run --no-project --python 3.12 python scripts/final_test_gate.py
```

## Order

1. The inputs are finished: the human-reviewed [dataset v0.3](matching/HUMAN_REVIEW.md) with ANN and DNN retrained on it, a CNN version that Moayed declares final, and the [unknown photos](images/OOD_COLLECTION.md).
2. Omar Elnamla fills the empty paths and hashes in the JSON file. The gate then prints a checksum for each study.
3. Omar Elnamla and Moayed each accept that checksum: date, checksum and a link to where they said so. **Any later change to the rules or files makes the acceptance invalid.**
4. In Phase 5, Moayed authorises the run and Omar Elnamla runs it once. The result is published whatever it shows.

The scripts cannot check who edited the file, so a reviewer compares each entry with its linked record.

## Matching test

- **Methods:** exact, keyword, RapidFuzz, logistic regression, ANN and DNN, all on the same reviewed release.
- **Choosing settings:** on validation only.
- **Main result:** the share of names answered correctly, including "no match", with a 95% interval.
- **Claiming a winner:** only if the two intervals do not overlap. With about 43 test names, "no clear difference" is a likely result.
- **To disclose:** the v0.2 test was already scored once for the four conventional methods, and its labels are public in Git. v0.3 keeps the same ingredient families in the test, so it is not a fully unseen test for those methods.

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

## Reviewing a revised CNN rejection

**The first candidate should not go to the final test.** It accepted [275 of 600 generated images](images/cnn-mendeley-known-v1/REVIEW.md) that contain no vegetable. That finding stays in the record even if a later version does better. Revision 2 was pushed on 25 December and accepts 6 of the 600. [Its review](images/cnn-mendeley-known-v1/OOD-GATE-V2-REVIEW.md) asks for one more check, on the onion and chilli photos, before it is declared final.

For each revised version, Omar Elnamla will:

1. check its records and hashes, and that the protected sets are still unscored;
2. repeat the probe with the original images **and** with a new seed chosen at review time, because the original images are public and could have been used in training:

   ```sh
   uv run --no-project --python 3.12 --with torch==2.11.0 --with numpy==2.5.5 --with pillow==12.3.0 --index https://download.pytorch.org/whl/cpu python scripts/cnn_rejection_probe.py --model <new model folder> --seed <new number> --out <new file>.json
   ```

   For revision 2, use `--review-gate` instead of `--model`;

3. report both results by image type next to the 275 of 600, together with the share of known photos accepted.

Moayed should say whether generated images were used in training. If they were, the probe says little about other images. **For Moayed to decide before that review:** how many probe images may be accepted. No limit was ever agreed; the 5% limit was approved for photos.

## Decisions for Moayed

| Question | Used unless changed |
|---|---|
| Accept these rules? | — |
| Include a baseline that looks names up in the alias table? | No. The table holds few of the 48 ingredients. It could be reported separately |
| A limit for the generated-image probe | None. The numbers are reported without pass or fail |
| A minimum share of known photos accepted | None. The share is reported |
