# Phase 6 readiness and the PLATERA development lab

Refs #43. Cognitive development by Moayed with Codex implementation, experiment
execution and testing assistance. Based on recovery commit `152f110`, merged in
PR #165. All candidates and measurements below are development evidence. The
scientific thresholds, protected inputs, existing results and live V5 pin retain
their original versions.

## Use the lab

Open <http://127.0.0.1:8770/> on the Windows development machine while the lab
is running. From the repository root, this reproduces the local launch:

```powershell
$ml = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$data = 'artifacts/phase6-readiness'
& $ml ai-service/experiments/phase6/recovery/lab.py --development --port 8770 --extra-match-run "$data/matching-adapted-v2" --extra-match-data "$data/regional-matching-v1.json" --extra-photo-run "$data/vision-cross-v1"
```

The base recovery artifacts are under `artifacts/phase6-recovery` and pinned E5,
MobileNetV3 and EfficientNet weights are under
`artifacts/phase6/candidate-bundle-v4/pretrained`. The lab uses the existing
locked Phase 6 experiment environment. If the new runs are unavailable, omit the
`--extra-*` arguments to use only base recovery artifacts.

- Choose a task and candidate. The selector shows a model hash and, for photos,
  the selected rejection gate. Matching and photography report distinct score
  types. Request parsing is deterministic and reports no probability.
- Optionally set an expected outcome. For a match, choose a canonical
  ingredient. For a request, supply expected fields to score the complete
  extraction. With no expected fields, the comparison scores outcome only.
- Select a JPEG/PNG or use **Start camera** and **Take photo**. The lab uses the
  browser's real camera API. It accepts photos up to 5 MiB and 16 megapixels,
  and limits large camera captures before encoding.
- Read the prediction, expectation, scores, thresholds and inference latency.
  Model loading is excluded from reported inference time. The session table
  tracks correctness, abstention, unsupported inputs incorrectly accepted and
  mean latency per candidate. Unlabeled trials count as runs, outside accuracy.
- Export JSON to keep the manual trial record. The export includes evaluated
  text and answers. Photo bytes are omitted. The local tool has no persistent
  test history unless the operator exports the session.

For a USB-connected Android device, authorize that device, then use:

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $adb devices -l
& $adb -s '<device-serial>' reverse tcp:8770 tcp:8770
```

Open `http://127.0.0.1:8770/` in the phone's browser and grant camera permission.
File selection works if browser camera access is unavailable. The
[Android reverse-port procedure](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server)
keeps the service bound to loopback. This lab is a repository development tool
outside the Flutter customer navigation, Java catalogue and production API.
Requests require the exact loopback origin and a per-process nonce. The server
does not use a customer account, database, stock or shopping cart.

## Ingredient matching

The follow-up derives train-only E5 concept prototypes from per-source-group
embeddings. Frozen multilingual E5 supplies the representations. ANN, DNN and
linear heads learn listwise scores over the same 48 ingredients, with a separate
no-match outcome and a bounded ambiguity policy. The previous fit, model
selection and calibration partitions remain grouped. The fresh regional
holdout excludes all earlier pilot benchmark groups and names, and excludes
brands that entered any fitted partition. Score thresholds prioritize supported
matches under the 2% unsupported acceptance cap on calibration.

The new corpus has 1,444 training, 445 selection and 384 calibration rows. The
holdout contains 24 genuine Malaysian-market titles from Open Food Facts and
24 explicitly authored controls. Regional brand data provides more real language,
but positive titles are sparse and commercial category labels remain weak.
Human-translated [LexMT](https://huggingface.co/datasets/alvations/food-and-beverage)
provides a separate lexical probe, scored on the frozen heads with normalized
prior titles excluded. LexMT terms are CC BY-SA 4.0, translated by the source
author. The mapping to PLATERA concepts is our explicitly recorded crosswalk.

| Method | Correct of 48 | Supported correct of 14 | Unsupported accepted of 29 | Correct clarifications of 5 |
|---|---:|---:|---:|---:|
| Prior ANN | 32 | 12 | 12 | 3 |
| Prior DNN | 33 | 12 | 11 | 3 |
| RapidFuzz | 33 | 11 | 10 | 3 |
| E5 similarity | 34 | 10 | 8 | 5 |
| Prototype ANN | 33 | 9 | 8 | 3 |
| Prototype DNN | 33 | 10 | 9 | 3 |

The prototypes trade recall for lower unsupported acceptance. They do not
beat RapidFuzz on correct supported matches and remain far above the real-world
rejection limit on this holdout. The first prototype training attempt stopped
when a new calibration objective returned extra fields in its threshold tuple.
The failed log and partial artifacts remain local. The recovered run used the
same declared setup and evaluated the holdout once.

The LexMT crosswalk retained 101 unseen English/Malay terms after exact
development-name exclusion. Prototype ANN matched 8/13 supported terms and
DNN matched 9/13. Both accepted 5/79 unsupported terms and clarified 4/9 vague
terms. This corroborates the remaining recall and rejection limits on a
different source whose translations were supplied by the publisher.

The [Intake24-MY dataset](https://bridges.monash.edu/articles/dataset/Intake24-MY_Malaysian_Food_List/27684102)
has CC BY 4.0 metadata and a published workbook checksum. The available download
routes returned a timeout or an empty payload during this round. It was not
used in the measurements. A validated copy, followed by bilingual adjudication
of identity and ambiguity, would add useful independent terms. Genuine
code-switched product titles and safe, difficult look-alikes still need coverage.

## Computer vision

The new acquisition added 150 Flickr photographs via Openverse and 47 iNaturalist
photographs. Per-file attribution and rights metadata are retained locally.
Flickr supplied eggplant, carrot, garlic and ginger before Openverse returned
HTTP 429 for repeated category searches. iNaturalist supplied far-OOD wildlife
under explicitly allowed photo licenses. Prior Commons benchmark photos and
their authors remain retired. Three sources supply training and the new
benchmark uses new Flickr and iNaturalist photos. Content and perceptual hashes
and author groups screen for duplicates and partition overlap.

The second vision backbone is [DINOv2 small](https://huggingface.co/timm/vit_small_patch14_dinov2.lvd142m)
at pinned revision `4610ca143709d58a633b6397a74412c2c3842454`. Its publisher
card reports Apache-2.0. The comparison has a frozen-backbone head and a fourth
epoch model with the last backbone block and terminal normalization selectively
fine-tuned from epoch three. The model learns a dedicated unknown class and is
evaluated with four predeclared gates. The evidence includes accepted precision,
known coverage and rejection counts separately. The existing EfficientNet
candidate was replayed on these same new development photos.

| Variant and gate | Forced known correct | Known accepted | Correct among accepted | Unknown accepted |
|---|---:|---:|---:|---:|
| EfficientNet reference, combined gate | 8/21 | 2/21 | 2/2 | 0/8 |
| Frozen DINOv2, energy relative to unknown logit | 14/21 | 11/21 | 10/11 | 0/8 |
| Frozen DINOv2, combined gate | 14/21 | 8/21 | 8/8 | 0/8 |
| Adapted DINOv2, combined gate | 11/21 | 10/21 | 9/10 | 0/8 |

Unfreezing improved selection loss but reduced forced accuracy on the new
photos. Frozen DINOv2 improves exploratory coverage over EfficientNet, though
its 52.38% coverage and 90.91% accuracy among accepted known images fall below
the independent requirements. The eight unknown cases are all wildlife and
produce no reliable estimate of near-OOD risk. Potato, tomato, comparable
kitchen backgrounds, mixed ingredients, packages and prepared foods need
fresh capture groups with reviewed labels.

## Request understanding

V7 dev2 adds constrained request framing, regional person counts and explicit
budget phrasing. It retains evidence spans and keeps unresolved restrictions and
conflicts intact. On 31 newly authored English, Malay and mixed request
scenarios, V5 and V7 dev1 each got 20 whole requests and 92/94 fields correct.
V7 dev2 got 31 whole requests and 94/94 fields correct. No unsafe interpretation
was recorded for any candidate. The 31 scenarios share construction groups and
the same assistant authored the fixture and implementation. They establish
targeted regression coverage. On the 94 previously exposed public requests,
V7 dev2 retained 92/94 whole requests and zero scored unsafe outcomes.

The [MASSIVE 1.1](https://github.com/alexa/massive/blob/main/NOTICE.md) check
adds independently human-authored and localized language. V5 and V7 dev2 each
accepted **0/100** off-domain requests from 50 paired English/Malay groups.
MASSIVE contains general assistant requests rather than independently authored
PLATERA meal constraints. A bilingual reviewer still needs to provide and check
unseen meal requests, mixed-language ambiguity and expected structured outcomes
before claiming a representative improvement.

## Evidence and readiness

The [aggregate receipts](readiness-results.json) contain checksums, provenance,
group counts, metrics and training curves. Local artifacts are under
`artifacts/phase6-readiness`. Source images, title CSVs/workbooks, unverified
metadata, per-case predictions and model weights remain local.

Use these commands from the workspace root to repeat the experimental workflow
with new output paths. Published photo and product APIs are mutable, so exact
reproduction uses the local acquisition snapshots recorded in the receipts.

```powershell
$ml = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$py = 'ai-service/.venv/Scripts/python.exe'
$src = 'ai-service/experiments/phase6/recovery'
$a = 'artifacts/phase6-readiness'
$old = 'artifacts/phase6-recovery'
$weights = 'artifacts/phase6/candidate-bundle-v4/pretrained'
& $ml "$src/acquire_diverse.py" regional --out "$a/regional-v1"
& $ml "$src/acquire_diverse.py" flickr --out "$a/flickr-v1"
& $ml "$src/acquire_diverse.py" inaturalist --out "$a/inaturalist-v1"
& $ml "$src/regional_matching.py" --previous "$old/matching-data-v1.json" "$old/matching-data-v2.json" --regional "$a/regional-v1" --out "$a/regional-matching-v1.json"
& $ml "$src/matching.py" --data "$a/regional-matching-v1.json" --e5 "$weights/e5" --out "$a/matching-adapted-v2" --prototype-adaptation
& $ml "$src/regional_reference.py" --data "$a/regional-matching-v1.json" --previous-data "$old/matching-data-v2.json" --previous-run "$old/matching-run-v2" --e5 "$weights/e5" --out "$a/matching-reference.json"
& $ml "$src/lexmt_probe.py" --source "$a/lexmt-food-beverage.tsv" --data "$a/regional-matching-v1.json" --historical-data "$old/matching-data-v1.json" "$old/matching-data-v2.json" --run "$a/matching-adapted-v2" --e5 "$weights/e5" --out "$a/lexmt-probe.json"
& $ml "$src/vision_cross.py" --commons "$old/photos-v2" --previous "$old/vision-run-v2/partition.json" --new-sources "$a/flickr-v1" "$a/inaturalist-v1" --dino "$a/dinov2/model.safetensors" --reference "$old/vision-run-v2" --pretrained $weights --out "$a/vision-cross-v1"
& $py "$src/readiness_nlp.py" --out "$a/nlp-v7-dev2.json"
& $py "$src/external_nlp_controls.py" --archive "$a/massive-1.1.tar.gz" --out "$a/nlp-massive.json"
```

DINO weights came from its pinned Hugging Face revision using the existing
`huggingface_hub` library with `token=False`. The initial implicit token was
expired. The public unauthenticated download was successful. LexMT was
downloaded from the pinned revision recorded by its evaluation receipt.

The browser flow was exercised in Edge with a genuine public JPEG and a
simulated camera stream. The checks exercised candidate selection, matching
clarification, request fields, rejection scores, latency, export, clearing and
origin protection. ADB reported zero attached devices. The lab is available
for operator evaluation with a physical camera.

No candidate qualifies for an independent submission. The next evaluation
materials need independently reviewed regional product labels, all six camera
classes in multiple real capture settings, representative near-OOD scenes and
bilingual meal requests. Share only confirmed development manifests and hashes
with the evaluator for overlap screening. The three Phase 6 activation gates
remain governed by the existing independent protocol.
