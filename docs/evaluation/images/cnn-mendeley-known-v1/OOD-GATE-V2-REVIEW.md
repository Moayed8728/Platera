# Evidence review: CNN rejection revision 2, 25 December 2026

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40); candidate `cog-006-ood-gate-v2` from COG-006 [#25](https://github.com/Moayed8728/Platera/issues/25), built by Moayed Mohamed. Checked for Omar Elnamla with AI assistance (Claude Code); Omar Elnamla has not yet read or accepted this page. Nothing in the model, its rule or its thresholds was changed. **No protected test photo was opened or scored.**

## Result

- **The failure found in the first candidate is largely fixed for generated images.** Revision 2 accepts 6 of the original 600, down from 275.
- **It is not shown to work on photographs.** The rule for real vegetables became looser, and nobody has measured the effect on the onion and chilli photos.
- **The records are consistent.** The gate, report, checkpoint and manifest match their recorded hashes, and the protected sets are marked unscored. The default model still answers "unknown" to everything.

**Recommendation:** keep it switched off, and run the onion and chilli check below before declaring it the final version.

## Probe results

Images accepted as a vegetable. The first two sets are the ones the [final test protocol](../../FINAL_TEST_PROTOCOL.md) asks for. The third was added for this review: kinds of image the gate was not fitted on, fixed in the script before revision 2 was run on them.

| Set | First candidate | Revision 2 |
|---|---|---|
| Original images, seed 20261225 | **275 of 600** | 6 of 600 |
| Same kinds, new seed 683836176 | 266 of 600 | 2 of 600 |
| Unfamiliar kinds, seed 683836176 | 312 of 500 | 5 of 500 |

| Kind (100 images each) | First candidate | Revision 2 |
|---|---|---|
| Flat colour, original / new seed | 51 / 49 | 0 / 0 |
| Flat grey | 0 / 0 | 0 / 0 |
| Two-colour gradient | 56 / 53 | 2 / 1 |
| Pixel noise | 100 / 100 | 0 / 0 |
| Blurred noise | 0 / 0 | 0 / 0 |
| Random rectangles | 68 / 64 | 4 / 1 |
| Stripes | 68 | 0 |
| Checkerboard | 62 | 0 |
| Page of text | 73 | 0 |
| Cloud-like texture | 47 | 2 |
| Shaded ball on a plain background | 62 | 3 |

**Were generated images used in training?** Yes. The gate was fitted on generated noise, ramps, ellipses, repeating waves and plain surfaces, and each of the six original kinds closely resembles one of these. The unfamiliar set was added for that reason. All of these are still computer-made images, and the gate was fitted to tell computer-made images from this dataset's photos. A good result here says little about a photo of an onion, a plate of rice or a table.

## Known vegetables

These are Moayed's figures. The photos are on Moayed's machine, so they were not recomputed.

| | First candidate | Revision 2 |
|---|---|---|
| Known validation photos accepted | 360 of 1,190 (30.3%) | 783 of 1,190 (65.8%) |
| Of those, named correctly | 360 | 781 (99.7%) |

Acceptance is uneven: brinjal 88%, tomato 86%, potato 79%, carrot 52%, garlic 49%, ginger 42%. The 0.995 rule was added after revision 1 missed its accuracy target on these same photos, so expect the figures to be somewhat optimistic.

## What is missing

**Onion and chilli were not checked again.** The approved limit is at most 5% of unknown photo groups accepted. The first candidate met it (66 of 1,333) with a confidence threshold of 0.99982. Revision 2 lowers that to 0.995 and adds the new gate. The gate was fitted to accept this dataset's vegetable photos, and the onion and chilli photos come from the same dataset, so it may not stop them. More than twice as many known photos now pass; the number of unknown ones is not recorded.

**Request to Moayed:** run revision 2 once, unchanged, on the approved onion and chilli pool, and publish the groups accepted out of 1,333. This is a measurement on photos already used for calibration, not a protected test. If more than 5% pass, the final test would probably fail as well, and it can only be run once.

## Before the final test

- Moayed declares the final version. For revision 2 the protocol entries would be model folder `docs/evaluation/images/cnn-mendeley-known-v1`, manifest `ood-gate-v2-review-manifest.json`, SHA-256 `638db6383a0a55b4f809c3fe7f6887af002f5147dcb57ffb9f1965ef558b2f6f`. They are left empty until then.
- Omar Elnamla confirms in person. The [results page](OOD-GATE-V2-RESULTS.md) records an approval by Omar Elnamla, Omar Qaid and Garrah Thabit, as reported by Moayed. The final test still needs each person's own record.
- The scorer change that loads revision 2 was read: it verifies the evidence hashes, refuses an altered gate, and loads the model before any protected photo is opened.

## Reproduce

```sh
uv run --no-project --python 3.12 --with torch==2.11.0 --with numpy==2.5.5 --with pillow==12.3.0 --index https://download.pytorch.org/whl/cpu python scripts/cnn_rejection_probe.py --review-gate --out <new file>.json
```

Add `--seed 683836176` for the new seed and `--unfamiliar` for the third set. Leave out `--review-gate` for the first candidate; its original evidence file was reproduced byte for byte.

Records: revision 2 [original](gate-v2-probe-original.json), [new seed](gate-v2-probe-new-seed.json), [unfamiliar](gate-v2-probe-unfamiliar.json); first candidate [new seed](first-candidate-probe-new-seed.json), [unfamiliar](first-candidate-probe-unfamiliar.json).
