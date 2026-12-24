# Offline training

Moayed owns this environment separately from the FastAPI runtime. It pins Python 3.12,
PyTorch 2.11.0 + CUDA 12.8, NumPy, RapidFuzz and the existing conventional baseline library
in its own `uv.lock`. Normal Docker/CI uses `ai-service/uv.lock` and never imports PyTorch
or retrains models. Windows and Linux training are supported; CPU inference exports are
ordinary bounded numeric JSON loaded by `app.matching`, without pickle execution.

The CUDA distribution was verified against the [official PyTorch version instructions](https://pytorch.org/get-started/previous-versions/#v2110).
The NVIDIA driver alone is not a CUDA test. Run the tensor/training preflight:

```powershell
uv --directory ai-service/training sync --locked
uv --directory ai-service/training run --locked python hardware.py --out ../../artifacts/hardware.json
uv --directory ai-service/training run --locked python train_matching.py --out ../../artifacts/matching-run
uv --directory ai-service run --locked pytest -q
```

Paths passed to training commands are relative to `ai-service/training`; run them from the
repository root with `--directory` as shown. Output directories must be new: experiments
are never overwritten. The preliminary example uses the existing v0.2 train/validation files
and frozen mention hashes. It never reads `pairs-test.jsonl` unless `--final` is supplied.
Do not use `--final` until independent label review and a declared frozen evaluation protocol
are accepted. Do not tune anything after observing held-out outcomes.

Features are the same 11 relational + 512 hashed-extra-token features as Elnamla's logistic
baseline. IDs, negative-type tags, labels and mention kinds do not enter the feature vector.
Mean/scale are fitted on train only. ANN: 523→32→1; DNN: 523→64→32→16→1. ReLU hidden
activation, final binary logit, BCEWithLogitsLoss with train class balancing, Adam, weight
decay, seed 20261225, batches 32, learning rate .001, at most 300 epochs, validation-BCE
early stopping with patience 20. A checkpoint is saved on each validation improvement.
Threshold maximizes validation F1, ties preferring the higher threshold. Neural selection
maximizes validation F1, ties preferring fewer parameters. A conventional model can win.

The JSON export retains float32-trained parameters and train-fitted scaling; it removes only
the PyTorch serialization/container dependency. Every run verifies probability agreement
with the restored checkpoint. JSON/native checkpoint/report checksums are recorded in
`manifest.json`. A configured consumer must supply the trusted JSON checksum. Exports
are bounded and finite-checked. Missing/bad models fail explicitly without silent fallback.
Every candidate still requires authoritative symbolic/safety validation; scores are uncalibrated
compatibility estimates and do not authorize allergies, diet, quantities or purchases.

The fixed `.05` candidate margin is a conservative development policy, not a calibrated or
held-out-validated confidence bound. A low score or near tie returns UNCERTAIN. The runtime
allows at most 100 candidates per call; catalog retrieval must narrow candidates before scoring.

Actual preliminary evidence is in `../models/matching-v0.1/`. Native `.pt` files are generated
by this pipeline and loaded only with `weights_only=True` in the trusted offline environment.
Do not load arbitrary customer-supplied weights or start training during application startup.

## CNN pipeline (real data still requires review)

The custom 40,552-parameter eight-class network uses three Conv/ReLU/MaxPool blocks,
fixed non-overlapping average pooling and two linear layers with training-only dropout.
On-demand JPEG/PNG decode uses RGB, EXIF orientation, 128×128 resize and [-1,1] normalization.
Only train applies random mirroring/brightness changes; no augmented files are stored.

```powershell
uv --directory ai-service/training run --locked python -m checks.cnn_pipeline --evidence ../../artifacts/cnn-smoke.json
uv --directory ai-service/training run --locked python train_cnn.py --manifest <reviewed-manifest-directory> --images <external-image-root> --out ../../artifacts/cnn-run --device auto --batch-size 16
```

The pipeline reuses Elnamla's image-manifest validator, session splitter and near-duplicate audit;
it additionally rejects paths escaping the image root and requires each known class in all splits,
plus validation unknowns and held-out OOD examples. Current proposed labels/licences are
enforced. The trainer uses Adam, cross-entropy, bounded epochs, early stopping and per-improvement
checkpointing. A bounded scalar temperature fits known validation logits; unknown threshold fits
known/unknown validation only. `--final` explicitly enables fixed-model test/OOD scoring.
No downloads, network, database or private upload occurs. `auto` uses CUDA if available and
otherwise CPU; on memory pressure rerun a new experiment with batch 8 or 4, or `--device cpu`.
Mixed precision is disabled until a real-data hardware benchmark justifies it. Deterministic
training remains enabled; fixed pooling avoids unsupported deterministic CUDA adaptive backward.

`CameraClassifier.load` verifies architecture/checksum, loads tensor weights with `weights_only=True`
and supports CPU. `predict` accepts bounded in-memory bytes only, has no retention/logging, and
returns UNKNOWN or PREDICTED_REQUIRES_CONFIRMATION. It never emits quantities, allergens,
freshness, expiry or safety. Recognition is not a confirmed pantry entry. Current size/pixel limits
are offline development bounds, not an approved CORE-005 API packet or public endpoint.

The smoke suite uses **generated random noise only**. Its two-epoch optimizer/load/rejection/CUDA
checks are pipeline evidence, not a food classifier, real OOD result or production CNN artifact.
No real-image CNN training is claimed before the [dataset review](../../../docs/handovers/COG-006-DATASET-REVIEW.md).
