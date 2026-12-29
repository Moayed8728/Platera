# Final independent evaluation packet

Current status, 29 December 2026. PR #156 records verified receipt of the candidate
package. PR #158 records both owners' acceptance of Amendment 1, which supersedes
the older full-label workload described below. Name/photo labels, independent
sampling and controls, Malay review, final freezes and checksum approvals remain
evaluation prerequisites. No protected results are claimed. See the
[final engineering handover](PHASE6-FINAL-ENGINEERING-ACCEPTANCE.md) for the
current development regression evidence and release boundaries.

Refs #43. Prepared with Codex assistance on 29 December 2026. No protected input,
label, model training or independent score was accessed or generated.

## Lead decisions recorded

Moayed expressly confirms Dr. Sim approved pretrained E5, MobileNetV3 and
EfficientNet in PLATERA, including the E5 representations used by the submitted
ANN/DNN heads. This records the responsible lead's statement, without inventing
lecturer correspondence or a signature. The earlier frozen bundle's
`academicApproval: UNCONFIRMED` is historical metadata and remains byte-identical.

Moayed also expressly approves the stricter conversation rule. Unresolved safety
questions block recommendations until explicitly resolved or safely dismissed.
A later clear budget/servings message cannot clear them. Dismissal requires its
separate confirmation and retains confirmed allergies, diets and exclusions.
ADR 0006 and the privacy contract now reflect that decision. His personal V16
implementation approval remains a separate action supported by the
[V16 technical review](PHASE6-V16-TECHNICAL-REVIEW.md).

## Corrected final parser

Candidate **`en-ms-grammar-v6-final1`**, source commit
`11a29828e3c5982004a986bdffc7f4b865c6e4c4`.
Descriptor `docs/evaluation/phase6/parser-v6-final/candidate.json` has SHA-256
`608fce79373c9cfd3155fb3176a4646a4b44e16956ad3efa9e19edca77d68d10`.

The V5 prefix rule treated chicken egg/stock as the only chicken “family” entry.
V6 restricts generic positive chicken/ayam preferences to exact canonical meat
names and strips bare chicken/ayam aliases from non-meat entries. Multiple meat
cuts remain ambiguous. Explicit chicken-egg requests stay exact. The same narrow
meat set protects Java admission. No new allergen knowledge is inferred.

The old V5 source, live parser pin, original scorer and frozen neural artifacts
are preserved. V6 is final for independent evaluation, with activation withheld.
The descriptor fixes the dependency closure, vocabulary, Python 3.12 environment
and lockfile. The separate runner is `scripts/phase6_request_run_v6.py`; it retains
the frozen scoring answer shape and Phase 5 baseline. The original runner is not
silently changed. The unopened NLP protocol now declares this superseding candidate and runner.
Elnamla must freeze the private data and obtain the final checksum acceptances before scoring.
Earlier rule approvals remain valid; previous candidate/scorer digests do not
authorize the new freeze.

Local archive `C:\Platera\artifacts\phase6\handoff\final\parser-v6-final1.zip`
has SHA-256 `aee0cd8755f50508d58d55d2c2ca55c5b41b46adecb66ff6b1925a113e6b375a`.
It contains the committed source closure and descriptor. Verify against the
descriptor before running. From the extracted repository-shaped directory:

```powershell
uv sync --project ai-service --locked
uv run --project ai-service --locked python scripts/phase6_request_run_v6.py --work <private-opened-work-folder>
```

Only Elnamla runs that command on protected inputs. It writes
`phase5-english-parser.jsonl` and `en-ms-grammar-v6-final1.jsonl` using exclusive
creation. Keep all independent outputs in his private evaluation work folder.
Developers must not receive those inputs or labels. A public two-sentence adapter
smoke test passed. Targeted development tests passed 51 cases including 13 new
meat/egg/stock/alias and multi-cut controls. Full Python suite passed 450 tests.

## Reduced neural bundle and reconstruction

Final ZIP **`C:\Platera\artifacts\phase6\handoff\final\candidate-bundle-v4-without-pretrained.zip`**.
Size 7,031,948 bytes. SHA-256
`026139a2eb72e6a3f9d1a3a08b51bce39de2c7b489d521e877d6690a2f9dd0bf`.
The earlier preliminary archive is retained in the parent handoff directory.

All 69 files declared by the original bundle manifest were verified locally.
The final ZIP contains 62 original files (including the manifest), plus the download
helper. All eight pretrained files are omitted. The original manifest SHA-256 is
`83a6bc03ebcf292383ec69d010c58bba3c10835cac5cc167ab97f9f57c02ac71`.
Original artifacts, heads, thresholds, calibration, notices and manifest were not
modified. ZIP entries were verified against the original bytes after compression.
The [transfer receipt](../evaluation/phase6/bundle-v4-transfer.json) gives every
omitted filename, byte count, exact revision and SHA-256.

After extracting the ZIP, run its standard-library-only helper with Python 3.12:

```powershell
python phase6_reconstruct_pretrained.py --bundle candidate-bundle-v4 --download
python phase6_reconstruct_pretrained.py --bundle candidate-bundle-v4
```

Downloads use `https://huggingface.co/<repository>/resolve/<revision>/<filename>`.
The helper fetches only missing declared files, verifies their checksums before
replacement, refuses a mismatching existing artifact and verifies all 69 frozen
files afterwards. A prior partial download requires inspection. It performs no
training, inference or scoring. Verification against the complete local bundle
passed without downloads.

| Family | Repository and exact revision | Weights SHA-256 |
|---|---|---|
| E5 | `intfloat/multilingual-e5-small`, `614241f622f53c4eeff9890bdc4f31cfecc418b3` | `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477` |
| MobileNetV3 | `timm/mobilenetv3_small_100.lamb_in1k`, `76b303ec28c466e9df37f4745dfb7aef20ab87ae` | `46d2c063b18125884c48937afa4c49e18128869e52e8db96df48bf0a4d7ff697` |
| EfficientNet-B0 | `timm/efficientnet_b0.ra_in1k`, `1b5383e5f79cc0f7fc067e372f8f26a5fa73f26a` | `d569899762ea9b1384ee07f4af64805cf8caa1c55f9253ebb1080dc40e87a2cd` |

E5 reconstruction includes config, tokenizer JSON, tokenizer config, special-token
map and SentencePiece model, each hashed in the transfer receipt. Rebuilding or
fine-tuning a network is not reconstruction and is not authorized by this packet.

The exact dependency environment is the committed
`ai-service/experiments/phase6/pyproject.toml` and `uv.lock` at source commit
`11a2982`. Use `uv sync --project ai-service/experiments/phase6 --locked --extra vision`.
The environment lock SHA-256 is
`cd2171727b78fc37036fb929f3b231299f2140a4fecc767543338cbcd6ec1a3e`.
The pyproject SHA-256 is
`337e38e18d66fe70921ac176da8a0b6617e9dd1f0d4a628a2402c27205709914`.
Pinned direct versions include Python 3.12, torch 2.11.0, torchvision 0.26.0,
timm 1.0.32, transformers 4.57.3, numpy 2.5.5, scikit-learn 1.10.0,
RapidFuzz 3.14.5, Pillow 12.3.0 and pydantic 2.13.4. UV 0.12.10 is the repository's
verified tool version. The lock uses the existing CUDA 12.8 wheel index; evaluation
configuration stays `device=cpu` as declared. Change of evaluation hardware or
environment requires recording it before the independent run.

Candidate identities/settings/checksums are in the unchanged
`docs/evaluation/phase6/candidate-submission-v1.json`: exact, alias, rapidfuzz,
logistic, embedding, `ann-20261229-risk2-v1`, `dnn-20261228-risk2-v1`,
colour-texture, `phase5-cnn-gate-v3`, custom-improved, mobilenetv3 and efficientnet-b0.
Its old NLP entries are superseded only for the new request study by the separate
V6 descriptor above. Matching/vision adapter invocation and thresholds stay as
frozen in the bundle's `adapter/README.md` and candidate submission. The bundle
contains no protected labels or photos.

The unopened machine-readable protocol now enrolls all seven frozen matching
methods and all five frozen vision methods directly from that unchanged
submission, plus the Phase 5 baseline and corrected V6 request parser. Criteria,
thresholds and original scoring code are preserved. Only final declarations and
runtime-source closure metadata are updated before test opening. All three gates
still refuse opening for missing independent data/provenance and final approvals.

## Remaining independent work

- Elnamla receives this final ZIP, reconstructs public weights and confirms the
  original 69 checksums on his own machine. Local verification is not his receipt.
- A qualified independent Malay speaker must review the **23 private sentences**.
  No named qualified reviewer is recorded. Elnamla assigns this person and keeps
  the sentences/answers private; model developers cannot perform that review.
- The NLP configuration already selects V6 and the separate runner. Elnamla freezes the final request data/scorer
  and both owners accept the resulting checksum. Existing reported request-run
  authorization must be reconciled with that exact final freeze before opening.
- Matching needs two independent human label sets and third-person adjudication,
  data/provenance freeze, checksum acceptances and study-specific run authorization.
- Vision additionally needs completion of the independent photo inventory and
  corresponding independent labels, freeze and authorizations.
- Moayed personally reviews the V16 technical report and records his own approval.
  The assistant has not supplied his signature or a human acceptance claim.

No candidate is activated by this handover. Phase 5 failures stand. Phase 6
independent scores remain pending. No Phase 7 work is included.
