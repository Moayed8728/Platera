"""Original frozen ANN/DNN on the NEW public synthetic development set only.

No training, calibration, protected inputs or activation. Preserve old thresholds
and canonical-English input representation; new pipeline also has new alias data.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ai-service"))
from app.matching import NeuralMatcher, pair_features
from data import write


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("Refusing to overwrite evidence")
    import numpy as np
    from threadpoolctl import threadpool_limits
    from train_matching import metrics
    protocol = json.loads((ROOT / "docs/evaluation/final-test-protocol.json").read_text())["matching"]
    if hashlib.sha256((args.models / "manifest.json").read_bytes()).hexdigest() != protocol["neuralManifestSha256"]:
        raise ValueError("Original frozen manifest differs")
    manifest = json.loads((args.models / "manifest.json").read_text())
    dataset = json.loads((ROOT / "docs/evaluation/phase6/matching-development-v1/dataset.json").read_text())
    rows = [r for r in dataset["rows"] if r["split"] == "validation"]
    catalog = dataset["catalog"]
    ids = {c["id"]: i for i, c in enumerate(catalog)}
    truth = np.array([ids.get(r["label"], -1) for r in rows])
    start = time.perf_counter()
    x = np.array([pair_features(r["text"], c["name"]) for r in rows for c in catalog])
    report = {"scope": "Original unchanged models on NEW synthetic DEVELOPMENT validation, not a repeated protected evaluation",
              "productionActivation": "WITHHELD", "originalManifestSha256": protocol["neuralManifestSha256"],
              "datasetSha256": hashlib.sha256((ROOT / "docs/evaluation/phase6/matching-development-v1/dataset.json").read_bytes()).hexdigest(),
              "featureBuildingSeconds": time.perf_counter() - start, "methods": {},
              "comparisonLimit": "The new pipeline changes development training data and bilingual metadata as well as representations; not a pretrained-only causal ablation."}
    for name, metadata in manifest["models"].items():
        path = args.models / metadata["json"]
        original = NeuralMatcher.load(path, metadata["sha256"])
        data = json.loads(path.read_text())
        start = time.perf_counter()
        with threadpool_limits(limits=4):
            values = (x - data["mean"]) / data["scale"]
            for i, layer in enumerate(data["layers"]):
                values = values @ np.array(layer["weight"]).T + layer["bias"]
                if i < len(data["layers"]) - 1:
                    values = np.maximum(values, 0)
            scores = np.exp(-np.logaddexp(0, -values.ravel())).reshape(len(rows), len(catalog))
        elapsed = time.perf_counter() - start
        for ri, ci in ((0, 0), (len(rows) // 2, len(catalog) // 2), (len(rows) - 1, len(catalog) - 1)):
            assert abs(scores[ri, ci] - original.score(rows[ri]["text"], catalog[ci]["name"])) < 1e-8
        report["methods"][name] = metrics(scores, truth, data["threshold"], data["minimumMargin"], rows) | {
            "artifactSha256": metadata["sha256"], "modelVersion": original.model_version,
            "weightsChanged": False, "thresholdsChanged": False, "batchedHeadInferenceSeconds": elapsed}
        print(name, report["methods"][name]["namesCorrect"], "/", len(rows), "unchanged thresholds", flush=True)
    write(args.out, report)


if __name__ == "__main__":
    main()
