# CNN source and class decision — approval required

Prepared 25 December 2026. Refs #25, #40, #42, #47. No image bytes downloaded; public JSON
metadata only. [Reproducible audit](../../ai-service/review/audit_cnn_metadata.py) and
[recorded evidence](../../ai-service/review/evidence/cnn-source-metadata-v1.json).

## Source and licence

**Vegetable Recognition Dataset**, Mendeley Data V1, DOI `10.17632/chv7dmvtfm.1`.
[Original publisher](https://data.mendeley.com/datasets/chv7dmvtfm/1); AKSHAT karwal,
Avantika Som, Aryan Singh Patel and Divesh Sisodia; published 16 April 2024.
[Metadata](https://data.mendeley.com/public-api/datasets/chv7dmvtfm) and
[folder tree](https://data.mendeley.com/public-api/datasets/chv7dmvtfm/folders/1)
provide actual file counts, checksums and byte sizes.

Publisher licence: **CC BY 4.0**. It permits copying, adaptation and redistribution, including
commercial use, with appropriate credit, source/licence links and a description of modifications;
no implied author endorsement or additional legal restrictions. See the
[licence deed](https://creativecommons.org/licenses/by/4.0/). It supplies no warranty and does
not clear privacy/publicity/third-party rights. Record the citation/author/licence/source per
original, transformations (resize/EXIF removal) and attribution in any distributed experiment.
The listing's licence is not approval of every depicted scene or specimen/session claim.

## Actual available entries

These are publisher-folder **entries before deduplication**, not independently verified originals.
The source contains no reviewed PLATERA validation split; its train/test names are shown only
to audit the source, not adopted as our held-out protocol.

| Source label | Published train | Published test | Total entries | Total bytes | Recommendation |
|---|---:|---:|---:|---:|---|
| Brinjal | 813 | 203 | 1,016 | 3,156,853 | Include as `brinjal` / eggplant, pending human identity review |
| Carrot | 815 | 203 | 1,018 | 3,318,772 | Include as `carrot` |
| Chilli | 817 | 204 | 1,021 | 2,638,565 | Defer: colour/freshness/subtype scope unverified |
| Garlic | 940 | 234 | 1,174 | 2,999,776 | Include as `garlic` |
| Ginger | 825 | 206 | 1,031 | 3,655,654 | Include as `ginger` |
| Onion | 825 | 206 | 1,031 | 4,165,406 | Defer: generic onion does not certify red onion/shallot |
| Potato | 802 | 200 | 1,002 | 3,944,231 | Include as `potato`, not sweet potato |
| Tomato | 814 | 203 | 1,017 | 2,411,600 | Include as `tomato`, not sauce/soup |
| **Total** | **6,651** | **1,659** | **8,310** | **26,290,857** | **26.29 MB / 25.07 MiB sum of file bytes** |

Download-all ZIP transfer size is **not published in this metadata** and was not downloaded or
guessed. Individual-file acquisition would transfer the sum above plus protocol overhead;
approved six classes total **6,258 entries / 19,486,886 bytes** before removal. A generated ZIP
can differ. This corrects the earlier broad estimate based only on the description. The alternative
[Vegetable Identification dataset](https://data.mendeley.com/datasets/dc5r4jhbd3/1) reports six
classes × 800 and its API lists a 2,421,841,664-byte ZIP; classes are eggplant, beans, ladies finger,
pointed gourd, potato and onion. Its class/catalog fit and transfer cost make it a weaker choice here.

## Approved acquisition decision CNN-1

Moayed approved acquisition and audit of the first source for six labels in this proposed order:
`brinjal, carrot, garlic, ginger, potato, tomato`. This is within the required 6–10 classes, avoids
unverified onion/chilli subtype mappings, and uses more entries for garlic. Unknown remains a
separate rejection pool, not a seventh training class. Approval of this option does not authorize
invented session IDs, use of unreviewed private scenes or final evaluation before split review.

Difference from original eight: retain tomato/potato/garlic; add brinjal/carrot/ginger; remove
broccoli/cauliflower/chicken-egg and defer red-onion/fresh-red-chili. Elnamla must accept the
class/manifest/baseline change; Garrah accepts meanings; Qaid accepts displayed labels; Moayed
approves training scope. The current `image_data.py` and CNN manifest audit intentionally enforce
the old eight; no setting was silently changed. Approval triggers a small coordinated data-contract/
class-list change before training, with its tests and new version, rather than monkey-patching tools.

**Recipe/catalog reality:** the seeded recipe is only chicken-and-broccoli skillet, with a curated
cauliflower option. None of the candidate vegetables occurs in that recipe, and the validated
snapshot has only chicken breast/broccoli/cauliflower canonical ingredients. Garlic/tomato/potato
exist only in the larger experimental matching vocabulary; brinjal/carrot/ginger require reviewed
canonical additions. There is no honest six-class set in this source that already integrates with
the seeded recipe. Prefer six unambiguous recognition classes now, then author original simple
vegetable recipes (e.g. potato/carrot/garlic skillet; tomato/brinjal/garlic stew) as separately reviewed
Cognitive knowledge with Garrah's catalog mapping. Do not invent Merchant stock or mark those
proposed recipes available. If immediate existing-recipe overlap is essential, choose original team
photos for the original eight classes instead; still needs expanded reviewed knowledge/catalog.

## Quality limitations and grouping gate CNN-2

Metadata already establishes **94 excess identical entries in 75 hash groups**, with **24 duplicate
groups crossing publisher train/test**; zero cross-class identical-hash groups. Remove redundant
identical bytes globally and quarantine any future conflicting labels. Do not reuse the published
split. SHA values are publisher claims until bytes are checked locally. Small JPEG byte sizes
(about 3 KB average) mean the description's high-resolution claim is not verified; inspect actual
dimensions, compression, rotations/derived files and label visibility after acquisition approval.

Human audit must establish single primary ingredient, no unsafe subtype assumptions, no people/
documents/private identifying scenes, genuine rights/attribution and original-versus-derived status.
No assessed performance claim from this metadata. Camera images under Malaysian lighting and
backgrounds may differ; include independently captured team test sessions for domain-shift analysis.

Recommended protocol: hash original bytes; decode safely and compare pixel-normalized exact
hashes; run existing 64-bit perceptual dHash (distance ≤6) and manual review. Build **connected
components** joining shared specimen/session/source and near-duplicate links, not just adjacent
pairs. Remove derivatives where original provenance cannot be established. Assign entire groups
60/20/20 train/validation/test by frozen seed with per-class coverage; augmentation only in train.
Do not manufacture session IDs from numeric filenames or pretend folder names are capture sessions.
If all examples of a class belong to one unresolved group, it cannot supply all splits: obtain team
originals or quarantine the source for development-only use. Target at least 40 audited originals
per class across ≥8 genuine sessions, with at least two independent sessions in each held-out split;
use more available groups where proven. These are minimum collection goals, not a guarantee of
adequate final statistical power. Record actual counts/denominators and uncertainty intervals.

Unknown validation and separate held-out OOD groups: permitted other foods, non-food, empty
backgrounds and multiple ingredients. Freeze them before threshold fitting; never tune on OOD test.
Elnamla publishes reviewed manifest/splits/hashes; Moayed verifies gates before training. Approval
of source/classes permits the acquisition/audit stage; actual training requires accepted manifest,
class contract, rights and group audit. If grouping cannot be established, use team originals.

## Hardware and exact training plan

Already verified locally: RTX **3050 Ti Laptop, 4 GB VRAM**, Python 3.12.7, Torch 2.11.0+cu128.
Synthetic batch-16 CUDA optimizer step allocated **131,380,224 bytes**; this measures tensors,
not the whole driver/process, and does not guarantee real-data throughput. Custom six-class model
uses about 40.4k parameters, 128×128 RGB, batch16, workers0, FP32; 4 GB VRAM should fit, with
CPU / batch8 or4 fallback if actual monitoring disagrees. Recommend ≥8 GB system RAM, 16 GB
comfortable with other apps; reserve 1 GB experiment space in addition to the existing isolated
training environment and any permitted originals. No GPU purchase or cloud service is required.
No real-image runtime estimate until the first approved epoch is measured.

After gates: lock class order and source/split hashes; train from scratch with seed20261225,
Adam/cross-entropy, default50 / maximum100 epochs, patience10 and best-validation checkpoint.
Fit temperature and unknown threshold on validation only. Restore checkpoint, compare predictions,
verify checksum/CPU inference/no retention/UNKNOWN/malformed-image behavior. Compare majority,
colour and gradient baselines on identical partitions. Freeze protocol and run held-out test/OOD
once and publish curves, confusion matrix, macro/per-class F1, unknown acceptance/rejection,
latency, memory and failures. The image byte audit and affected-owner acceptance are pending.

## Acquisition result

The publisher's official per-file download endpoint returned **HTTP 403** with a browser
challenge. HEAD and GET both failed. The acquisition helper now probes one file and stops before
batch scheduling when the publisher denies the request. The retry exited 1 and wrote zero JPEGs.
The available metadata still verifies counts and publisher-reported hashes only. Actual resolution,
pixel duplicates, near-duplicates, privacy, specimen groups and splits await source access.

If the approved six folders are obtained through the publisher, place them in a local directory
outside Git. The audit checks files against the approved size/hash inventory, stores one copy per
SHA-256, decodes actual dimensions, computes normalized pixel hashes and builds perceptual
similarity components for manual review. Similarity components are review leads. Capture groups
remain unset until reviewers establish them. A partially available source yields an error count.

```powershell
uv --directory ai-service/training run --locked python ../review/acquire_cnn_candidate.py --local-source C:\Platera-review\approved-six --out C:\Platera-review\mendeley-v1
```

Elnamla reviews class distributions, grouping, rights and independent splits. Garrah approves
the mapping to reviewed recipe/catalog meanings. The user request makes those prerequisites for
training. No final split, model weights or training metrics exist for this source yet.
