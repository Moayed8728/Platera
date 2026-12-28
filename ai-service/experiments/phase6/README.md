# Isolated Phase 6 development

These tools are outside the live API/image. Original training code and locks stay
unchanged. All candidates are WITHHELD pending fresh independent acceptance and
applicable academic permission. Use only development inputs as a model developer.

From the repository root on the RTX 3050 Ti laptop:

```powershell
uv sync --project ai-service/experiments/phase6 --locked --extra vision
$env:HF_HUB_DISABLE_IMPLICIT_TOKEN='1'
```

Completed runs already exist under ignored `artifacts/phase6`. **Do not repeat them
to resume this delivery.** For a future authorized development reproduction, choose
new output directories (all experiment commands refuse overwrites):

```powershell
uv run --project ai-service/experiments/phase6 --locked --extra vision python ai-service/experiments/phase6/data.py --out artifacts/phase6/reproduction-data
uv run --project ai-service/experiments/phase6 --locked --extra vision python ai-service/experiments/phase6/cache_embeddings.py --data artifacts/phase6/reproduction-data/dataset.json --out artifacts/phase6/reproduction-embeddings --cache artifacts/phase6/public-cache
uv run --project ai-service/experiments/phase6 --locked --extra vision python ai-service/experiments/phase6/train_matching.py --data artifacts/phase6/reproduction-data/dataset.json --embeddings artifacts/phase6/reproduction-embeddings --out artifacts/phase6/reproduction-matching
```

The vision, classical-baseline and calibration commands and actual paths are
recorded in the [handover](../../../docs/handovers/PHASE6-COGNITIVE-DEVELOPMENT.md).
They deliberately exclude test partitions. `predict.py` reads blind JSONL and
writes one prediction per id; it neither scores nor activates a model. Only the
independent custodian may use it on protected inputs after the approved one-time
opening. See the handover for exact commands and the frozen candidate list.

Study the [engineering guide](../../../docs/development-history/phase-6-cognitive-engineering.md)
and [actual results](../../../docs/evaluation/phase6/COGNITIVE-REPORT.md).
