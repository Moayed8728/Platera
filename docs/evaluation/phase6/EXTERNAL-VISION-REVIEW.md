# Phase 6 external vision review

Refs #43. This records preparation for a one-time independent evaluation of frozen DINOv2-S Adapted and EfficientNet-B0. The approved Dataset 1 run and the historical comparisons remain separate evidence. No model ran on these sources during preparation.

**Roster disposition.** Moayed subsequently released the exact 3,320-image provisional proposal below for a [developer-led external evaluation](EXTERNAL-VISION-DEVELOPER.md). Every scored image and derivative is ineligible for future independent acceptance. The archived proposal, original protocol and independent scorer remain unchanged. A future independent evaluation needs a fresh roster screened against this exposure as well as the earlier archives. The independent workflow below is retained for reference and must not be applied to this roster.

## Sources and provisional coverage

| Source | Acquired | Proposed | Audit outcome |
|---|---:|---:|---|
| A, original Vegetable Image Dataset test folder | 3,000 | 2,753 | 51 prior perceptual matches and 196 members of uncertain external image groups |
| B, Nattakarn Hugging Face test split | 623 | 0 | 619 exact earlier byte matches, two prior perceptual matches and two image-integrity exclusions |
| C, Kaggle Food or Not test subset | 586 | 400 | One prior perceptual match and 185 eligible reserves. Fourteen selected members were unavailable without an unrestricted download. |
| D, supplied Images.cv garlic ZIP | 143 | 128 | 15 prior perceptual matches quarantined. |
| E, Images.cv ginger test ZIP | 46 | 39 | Seven exact byte matches excluded. |
| **Total** | **4,398** | **3,320** | The proposal remains subject to independent label and leakage review. |

The original 3,153 A/C shortlist is unchanged. The revised, provisional proposal SHA-256 is `d0ce490d053fc48ccad4b067a1aa9d3abd5575274964968ebfe4152bfae68fe3`. Review can begin against this roster. The final checksum can only be confirmed after the remaining archived-cohort checks and independent label decisions.

Dataset A's local folder matches the publisher's 15 named classes and 200 test images per class. The publisher lists CC BY-SA 4.0 and credits farm and market photography. Cite M Israk Ahmed, Shahriyar Mahmud Mamun and Asif Uz Zaman Asif, *DCNN-based vegetable image classification using transfer learning*, ICCCSP 2021, DOI 10.1109/ICCCSP52374.2021.9465499. Original publisher file-by-file hashes were unavailable. [Publisher listing](https://www.kaggle.com/datasets/misrakahmed/vegetable-image-dataset)

Dataset B was downloaded as the 291,760,607-byte test-only Parquet at revision `dcd4a762672597eb73c630fc9017e8ae93401dc7`. Its published shard SHA-256 `bd412ab49713a6685df9d50c5dbea13d90822fd040fba97426465cd6b2d194f4` verified. The 623 original member images were extracted without re-encoding. Among the 619 exact overlaps, 605 matched a retained multiclass development file. Some files also matched earlier test or quarantine records. The publisher card supplies labels and split counts, but no explicit licence was found. [Dataset card](https://huggingface.co/datasets/Nattakarn/fruit-and-vegetable-image-recognition)

Dataset C's publisher lists MIT, version 1, and states that the photos are augmented and derived from another dataset. The source collection and image-level rights are undisclosed. The test-only public index contained 10,000 files and 500 filename-declared source groups per label. The acquisition ranks these groups with SHA-256 using seed `platera-phase6-external-v1`. It ranks members within each group with the same seed, requests one version from each of the first 300 food and 300 non-food groups, and aborts an individual request if the returned type or range could be an archive. The 586 successful member transfers total 94,340,421 bytes. No full archive or training image was downloaded. The first 200 eligible per cohort enter the provisional roster, with reserves in rank order. Group identities are inferred from filenames. They do not establish the provenance of original photographs. [Publisher listing](https://www.kaggle.com/datasets/sciencelabwork/food-or-not-dataset)

The supplied garlic archive SHA-256 is `7dc92b4e06658d5a18fa75fd732e3264a7c952e2132f62aca259f28c7ccff7bd`. Its metadata lists 932 images, 32-pixel RGB output and no augmentation. Only the 143 original test members under `images.cv_wxqtljuxg2l8zqh2ptgkvv/data/test/garlic` were extracted. Images.cv lists a 932-image garlic class from a CC0-listed Fruit and Vegetable Image Recognition source. The ZIP provides no image-level licence or original-photo linkage. [Provider source listing](https://images.cv/data-sources/fruit-and-vegetable-image-recognition)

For ginger, `imagescv==0.1.2` was installed into an isolated tools directory and the documented `imagescv.info("ginger")` preflight reported that an API key is required before `imagescv.load("ginger")` can run. The official web downloader provided the 327-image ginger package with its 70/15/15 setting, no resize, RGB and no augmentation. Publisher metadata reports 232 train, 49 validation and 46 test. Only test files were extracted. The downloaded archive SHA-256 is `e80c412376b6ed24838b7113dc4310d9432e9b0d1e0c9c4b863d8d1d919cc717`. The card credits CC0 and an open-source image collection whose licence is unspecified. Image-level rights remain unverified. Both coverage archives, their extracted test photos and reviewer derivatives stay private. [Ginger card](https://images.cv/dataset/ginger-image-classification-dataset) · [SDK instructions](https://images.cv/python-library)

The proposed supported counts are carrot 187, eggplant 187, garlic 128, ginger 39, potato 185 and tomato 198. Ginger is 21 below the [Phase 6 protocol minimum of 60 photos per supported ingredient](PROTOCOL.md#the-three-tests). The proposal also contains 1,270 trained-but-unsupported produce, 726 provisionally unseen produce, 200 unfamiliar-food and 200 non-food photos. C's labels remain provisional until independent semantic review. Confirm that the food cohort does not contain a standalone ingredient from the 51 trained classes. The broad external cohorts do not establish the original protocol's eight negative subcategory quotas or its capture-group limits. The independent methodology review must account for those rules before a Phase 6 acceptance conclusion.

## Leakage and label review

The audit checks source-byte SHA-256 and EXIF-oriented RGB pixel digests. A 64-bit dHash distance of at most three, including reflections, flags possible near duplicates. If stored mean colour is available, each RGB mean must be within 18 levels. Confirmed historical exact overlaps are excluded. Historical perceptual matches, linked external image groups and unresolved label conflicts are quarantined. Exact external duplicates with agreement retain at most one representative. Perceptual similarity can miss large edits, changes of viewpoint and related photographs from the same capture series.

The private reference index contains 78,156 unique prior source digests. It covers the multiclass development partitions, historical Mendeley fingerprints, visual development pilots and both previous protected test-folder inputs. Both Phase 5 unknown-photo manifests supply 200 exact digests each. The previous 836-photo Phase 6 independent run supplies an aggregate data receipt only. For every historical cohort Elnamla can export the per-image fingerprints below or compare them privately and record the procedure, coverage, proposal SHA-256 and decisions. The private coverage table distinguishes which checks are supported for each reference cohort. Source independence from the original pretrained corpora cannot be verified here.

An additional fingerprint comparison reconstructed 576 deterministic images from earlier generated development and calibration controls. None matched any of the 3,320 revised proposed rows. The screening receipt is saved beside the new review manifest.

The private label worksheet preserves each source string, canonical taxonomy label, proposed cohort and reviewer decision. Confirm broad labels such as bean before counting them as an unseen class. Check the C candidates individually and replace unsuitable or mislabeled examples with the next approved reserve from the same cohort. Record every change and its reason. Produce a new immutable proposal and checksum whenever rows, labels or cohorts change. Keep the original proposed file and its `REVIEW_REQUIRED` disposition.

## Approval and scoring plan

Omar Elnamla verifies the labels, full reference matching, exclusions, cohort denominators, source independence and methodology and records independent approval against the exact final manifest SHA-256. The project lead confirmed general approval to proceed with preparation. Approval must name both frozen candidates and authorize one run on the final roster. Keep row-level data and the review evidence out of Git.

Moayed reports that Elnamla delegated the remaining external evaluation work to him. This is a record of the lead's report. The approved protocol assigns data freeze and one-time candidate execution to Elnamla, requires personal checksum acceptance from both owners, and withholds protected examples and answers from model developers. Amendment 3 changes label review while retaining evaluator independence and minimum sample sizes. No approved provision permits the model developer to take the independent role or to supply Elnamla's checksum acceptance. Moayed can perform preparation and authorize the exact final run in his own role. The proposal remains `REVIEW_REQUIRED`. [Protocol and access rules](PROTOCOL.md#order-of-work) · [Amendment 3](AI-ONLY-AMENDMENT.md)

The delegation follow-up matched all 3,320 proposal entries to the saved fingerprints and found zero overlaps with the available index. It reverified the reviewer ZIP and both candidate packages. The label worklist contains 3,320 proposed rows plus 185 reserves. The overlap worklist contains 265 flagged rows. Neither worklist contains recorded independent decisions. Phase 5 perceptual checks and earlier Phase 6 per-image overlap remain unresolved. No final manifest was sealed.

Measure closed-set cross-entropy and accuracy only for trained labels. Report macro precision, macro recall, macro F1 over represented labels, per-class support and scores and full 51-label confusion matrices. For the supported cohort, report forced recognition over all 51 outputs, accepted accuracy and coverage. Report false acceptance separately for trained unsupported produce, unseen produce, genuinely unfamiliar food and non-food, plus their combined unsupported denominator. Use 95% Wilson intervals for binomial rates, recording denominators and unrepresented groups. Latency is single-image p50 and p95 at frozen precision. Report by source, cohort and appropriate combined scope.

The existing V1–V4 thresholds apply. Accepted supported accuracy is at least 95%, supported coverage is at least 70%, and false acceptance is at most 5%. Use the approved colour/texture logistic baseline and archived Phase 5 CNN gate v3 on the exact same supported rows. Define the best simple method by correctly accepted supported images and use two-sided exact paired McNemar with positive wins and p below 0.05. Also report the paired CNN-versus-ViT exact test on correctly accepted supported decisions, and a separate paired comparison of forced recognition on all eligible trained-class rows. Results from absent categories remain unavailable and cannot establish acceptance coverage.

Full test curves use separately annotated final test accuracy and loss. Loss and accuracy by epoch come only from the signed training histories. Rejection and coverage graphs, confusion matrices, the PDF and numerical tables must come from the eventual authorized outputs. Both candidates remain gated.

## Reproduction

The private work area contains pinned inputs, fingerprints, acquisition inventories, all class counts and exclusions, review sheets and SHA-256 receipts. Run the new scripts using the existing Phase 6 Python environment. For Parquet extraction, install `pyarrow==20.0.0` into a separate target directory with `uv pip install --target <private-reader-directory> --no-deps pyarrow==20.0.0` and set `PYTHONPATH` to that target for the B extraction command. The frozen Python environment and locked scoring configuration remain unchanged.

```powershell
$extPython = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$extCode = 'ai-service/experiments/phase6'
$extPrivate = '<external evaluation work directory>'
$extLocalTest = '<authorized local Vegetable Images/test folder>'
& $extPython "$extCode/multiclass_external_acquire.py" a --source $extLocalTest --out $extPrivate
& $extPython "$extCode/multiclass_external_acquire.py" b --out $extPrivate
& $extPython "$extCode/multiclass_external_acquire.py" c --out $extPrivate --sample 300
& $extPython "$extCode/multiclass_external_coverage.py" garlic-zip --archive '<supplied garlic ZIP>' --out "$extPrivate/coverage-extension"
& $extPython "$extCode/multiclass_external_coverage.py" ginger-zip --archive '<official ginger ZIP>' --out "$extPrivate/coverage-extension"
& $extPython "$extCode/multiclass_external_references.py" --config "$extPrivate/prior-reference-config.json" --out "$extPrivate/prior-reference-fingerprints.json"
& $extPython "$extCode/multiclass_external_audit.py" --acquisition $extPrivate --additional-inventory "$extPrivate/coverage-extension/d-inventory.json" --additional-inventory "$extPrivate/coverage-extension/e-inventory.json" --references "$extPrivate/prior-reference-fingerprints.json" --frozen artifacts/phase6-multiclass/frozen-v1 --out "$extPrivate/audit-v3-coverage"
```

The prior-reference configuration identifies exactly which authorised local folders and metadata were read. Use a fresh audit output path when including new fingerprint evidence or changing the proposal. Do not overwrite an approved roster or a completed evaluation receipt.

### Private historical overlap handoff

For each archived Phase 5 unknown cohort, export only fingerprints from the exact 200-image folder. Run the command once with each matched pair of folder and member receipt. If only one cohort can be recovered, record the other as outstanding. For Phase 6, use the exact earlier 836-image scored roster, identified by the data receipt `fd5f6caf0c70bcebbe2287ec66600090593f614e3f1c2b520e5724dd36f21ea2`. Confirm membership against the reviewer’s archived inputs before the export. The 836 count alone does not establish membership.

```powershell
& $extPython "$extCode/multiclass_external_references.py" --export-folder '<archived Phase 5 v1 photos>' --expected-count 200 --match-members docs/evaluation/images/ood-v1.json --out '<private Phase 5 v1 fingerprints.json>'
& $extPython "$extCode/multiclass_external_references.py" --export-folder '<archived Phase 5 v3 photos>' --expected-count 200 --match-members docs/evaluation/images/ood-v3.json --out '<private Phase 5 v3 fingerprints.json>'
& $extPython "$extCode/multiclass_external_references.py" --export-folder '<verified earlier Phase 6 scored photos>' --expected-count 836 --out '<private Phase 6 fingerprints.json>'
```

Add exports to a new reference configuration as `manifests` entries with their cohort `name`, private `path`, `keys: ["rows"]` and `expectedSha256`. Remove the aggregate-only marker after its full cohort is indexed. Rebuild in a new output directory, inspect the quarantine and the label worklist, and replace any unsuitable C samples using the ranked reserves. Ensure the ginger class's small denominator is identified in the final review. Use the final file hash in the authorization after all decisions are applied.

Suggested one-line authorization for Elnamla after final review:

> I, Omar Elnamla, approve external manifest SHA-256 `<final SHA-256>` for one evaluation of frozen DINOv2-S Adapted and EfficientNet-B0. I reviewed the labels, provenance, exclusions, Phase 5 and earlier 836-photo overlap checks, and scoring methodology. My review evidence is recorded at `<private reference>`.

### Authorized scoring and evidence export

Transcribe the genuine approval into a private JSON file with `reviewer`, `approvedProposalSha256`, `approvalRecord`, and true values for `labelsReviewed`, `exclusionsReviewed`, `provenanceReviewed`, `methodologyApproved` and `oneRunAuthorized`. Add `projectLeadAuthorization` with `name`, `approvedProposalSha256` and `authorizationRecord` from Moayed's separate authorization of the same exact checksum. Set `historicalOverlapEvidence.phase5UnknownPerceptual` and `historicalOverlapEvidence.earlierPhase6Independent836` to the corresponding actual evidence identifiers. The scoring command records a one-time marker beside the approved proposal and refuses a second run from the same location. Keep that marker with the approved file even if scoring is interrupted. Independent review controls any decision about an interruption.

```powershell
$extProposal = '<final external-review-manifest.json>'
$extApproval = '<private authorization.json>'
$extReady = "$extPrivate/external-ready.json"
$extFrozen = 'artifacts/phase6-multiclass/frozen-v1'
$extResults = "$extPrivate/external-scoring"
& $extPython "$extCode/multiclass_external_score.py" seal-independent-review --proposal $extProposal --approval $extApproval --out $extReady
$extDigest = (Get-FileHash $extReady -Algorithm SHA256).Hash.ToLowerInvariant()
& $extPython "$extCode/multiclass_external_score.py" evaluate-once --authorized --proposal $extProposal --approval $extApproval --manifest $extReady --manifest-sha256 $extDigest --frozen $extFrozen --baseline-bundle artifacts/phase6/candidate-bundle-v4 --out $extResults
& $extPython "$extCode/multiclass_external_report.py" --results "$extResults/external-aggregate.json" --dataset1 artifacts/phase6-multiclass/dataset1-final-results-v1/dataset1-aggregate.json --audit-summary '<final audit-summary.json>' --provenance '<private reviewed reporting notes.json>' --frozen $extFrozen --out "$extPrivate/external-evidence"
```

Reporting notes contain `limitations` and `provenanceAndAudit` arrays of strings drawn from the approved review. Exported charts and the PDF read completed evidence without opening the evaluation images or loading a model. The external candidates remain disabled throughout.

### Verification at handoff

The expanded offline fixture suite passed all 17 checks and the Python service suite passed all 469 tests. The two independently produced coverage audits agreed on all 3,320 proposal rows and on the proposal checksum. The PDF, PNG and CSV renderer passed a disposable synthetic-results smoke test with the existing frozen training histories. No external candidate inference, final metrics or final acceptance decision were produced.
