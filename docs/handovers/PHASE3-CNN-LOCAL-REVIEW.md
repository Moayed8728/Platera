# Six-class CNN data review

Refs #25, #40, #47. Moayed approved acquisition and audit of Mendeley Vegetable Recognition Dataset V1.
The Windows source directory actually found was `C:\PLATERA-Datasets\Vegetable Recognition Dataset`.
The extracted tree contains a second same-named directory, followed by `Dataset/Train data` and
`Dataset/Test data`, each with eight class folders. The ZIP contains 8,310 files, is 26,957,682 bytes
and passed CRC checks. Its SHA-256 and aggregate audit are in the [local evidence summary](../../ai-service/review/evidence/cnn-local-audit-v1.json).

The import verified file sizes and SHA-256 against the pinned original [publisher inventory](https://data.mendeley.com/public-api/datasets/chv7dmvtfm).
Credit AKSHAT karwal, Avantika Som, Aryan Singh Patel and Divesh Sisodia, *Vegetable Recognition Dataset*,
Mendeley Data V1, DOI `10.17632/chv7dmvtfm.1`. The source is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Record source, licence and changes in distributed evidence. Selection, deduplication, grouping and
training preprocessing are PLATERA changes. License metadata and exact source bytes establish
publisher provenance. Subject privacy and underlying original capture provenance still need review.

| Class | Source | Unique verified | Quarantine | Provisional train | Validation | Test |
|---|---:|---:|---:|---:|---:|---:|
| Brinjal | 1,016 | 1,016 | 1 | 609 | 203 | 203 |
| Carrot | 1,018 | 1,018 | 45 | 583 | 195 | 195 |
| Garlic | 1,174 | 1,151 | 95 | 633 | 212 | 211 |
| Ginger | 1,031 | 1,026 | 38 | 592 | 198 | 198 |
| Potato | 1,002 | 960 | 1 | 575 | 192 | 192 |
| Tomato | 1,017 | 1,012 | 65 | 567 | 190 | 190 |
| **Total** | **6,258** | **6,183** | **245** | **3,559** | **1,190** | **1,189** |

All verified JPEGs decoded at 128×128, with 75 identical source entries removed and zero importer
errors. There were no further exact normalized pixel matches. The importer found 1,617 near-image
pairs. The split builder additionally joins components according to the existing EVAL-002 dHash
implementation. The union has 4,822 components, including a largest group of 143. All mixed-label
components are quarantined because similarity alone cannot determine which labels, if any, are wrong.
The split puts each retained component wholly in one partition and targets 60/20/20 per class.
Original train/test folder assignments are irrelevant to the new partition. The method prevents
the detected exact/dHash duplicates from crossing, subject to the limits of those detectors.

All sampled file names in the inventory are numeric within their class and zero of 6,183 checked
images have an EXIF date. No genuine capture-session ID has been established. Image similarity
can group many related frames but can miss the same specimen at a different angle, and can group
similar-looking different specimens. Treat these partitions as a **source-only development proposal**.
An independent specimen-level result needs documented capture groups, or separately acquired
team test images. Reproduce the proposal with the two commands below. Review files and original
images are local outside Git under `C:\Platera-review\mendeley-v1*`. The partition memberships,
quarantined items and split hashes are ready for review.
Use `owner-review.csv` in the local split proposal directory to open files by hash and add review
notes. A separate pass verified every membership hash, exact coverage of the audit inventory
and zero cross-partition exact-pixel or near matches under either implemented dHash.

```powershell
uv --directory ai-service/training run --locked python ../review/acquire_cnn_candidate.py --local-source 'C:\PLATERA-Datasets\Vegetable Recognition Dataset' --out C:\Platera-review\mendeley-v1
uv --directory ai-service/training run --locked python ../review/propose_cnn_splits.py --audit C:\Platera-review\mendeley-v1 --out C:\Platera-review\mendeley-v1-split-proposal
```

## Catalog mapping request for Garrah

**Please accept or amend these six canonical names and aliases, and confirm which SKU IDs, if any,
should map to them.** The checked-in Java seed has chicken breast, broccoli and cauliflower as
canonical ingredients. Each of the six needs a reviewed canonical ID before any live product mapping.
No current listing is proposed as a match. Models will classify image labels independently of live
stock. Proposed ingredient records and below recipe knowledge belong to Moayed after your fact review.

| Image label → proposed canonical name | Consumer aliases | Existing synthetic matching vocabulary | Boundaries and plausible knowledge usage |
|---|---|---|---|
| `brinjal` → brinjal | eggplant, aubergine, terung | Needs addition | Raw brinjal, exclude prepared/pickled dishes. Tomato–brinjal stew. |
| `carrot` → carrot | carrots, lobak merah | Needs addition | Raw carrot, exclude cooked mixes and juice. Potato–carrot skillet. |
| `garlic` → garlic | bawang putih, garlic cloves | `garlic` | Bulbs/cloves of the same ingredient. Exclude garlic bread, paste or flavoured products unless separately mapped by an owner. Season the two proposed dishes. |
| `ginger` → ginger | halia, fresh ginger | Needs addition | Whole fresh ginger, exclude galangal, paste and powdered spice. Ginger–carrot soup. |
| `potato` → potato | kentang, ubi kentang | `potato` | Raw potato, exclude sweet potato, chips and prepared mash. Potato–carrot skillet. |
| `tomato` → tomato | tomatoes | `tomato` | Raw tomato, exclude tomato sauce, ketchup and soup. Tomato–brinjal stew. |

Use G as the proposed recipe unit for all six. Retail units and package sizes come from reviewed
Merchant records. No visual dimensions, package quantities, allergy or freshness claims are derived.

## Independent review request for Elnamla

**Please review the proposed split hashes, grouping limits, quarantine and label/privacy evidence.**
The attached summaries and local memberships give counts and per-file hashes. Please accept the
source-only split for explicitly limited development, or identify additional evidence needed for the
final independent study. For final test independence, prefer a documented external/team capture set
with groups frozen before tuning. Keep unknown validation and held-out OOD separate. Suggested
collection includes approved other foods and non-food/empty/multiple-ingredient shots. Chilli and
onion are outside today's six-class audit and are not an accepted OOD set in this packet.

After Garrah's mapping, Elnamla's split/rights acceptance and actual validation/OOD input acceptance,
Moayed can run the CUDA training and CPU restore checks. The trainer currently pins the earlier
eight-class `image_data.py` contract. Review the new six-class contract with Elnamla before producing
a trainer-consumable manifest. The proposal deliberately emits review artifacts only. Current hardware
inspection reports Ryzen 7 6800H, 31.2 GiB visible RAM and RTX 3050 Ti Laptop with 4,096 MiB VRAM.
Start batch 16 FP32 with early stopping and checkpoint restore, with batch 8 available if needed.
No CNN training, learned weights, confusion/OOD results or GPU training metrics exist for this source yet.
Reviewer requests are prepared here for Moayed to share under repository policy.
