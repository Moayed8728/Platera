"""Compare EVAL-002 baselines on the approved known-class validation partition only."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from mendeley_development import APPROVED_SPLITS, load

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import image_baselines as baseline


def run(manifest, images):
    grouped, _, classes = load(manifest, images)
    train, validation = grouped["train"], grouped["validation"]
    train_labels = [row["label"] for row in train]
    validation_labels = [row["label"] for row in validation]
    counts = Counter(train_labels)
    majority = max(sorted(counts), key=counts.get)
    methods = {"majority": {"label": majority, "validation": baseline.metrics(
        validation_labels, [majority] * len(validation), classes)}}
    with threadpool_limits(limits=2):
        for name, features in baseline.FEATURES.items():
            def matrix(rows):
                return np.asarray([features(baseline.load(images / row["file"])) for row in rows])

            train_features, validation_features = matrix(train), matrix(validation)
            runs = []
            for alpha in baseline.ALPHAS:
                model = LogisticRegression(alpha=alpha, max_iter=5000, random_state=baseline.SEED)
                model.fit(train_features, train_labels)
                prediction = model.predict(validation_features).tolist()
                result = baseline.metrics(validation_labels, prediction, classes)
                runs.append({"alpha": alpha, "validation": result})
            best = max(runs, key=lambda run: run["validation"]["macroF1"])
            methods[name] = {"config": {"alpha": best["alpha"], "imageSize": baseline.SIZE, "seed": baseline.SEED},
                             "validation": best["validation"],
                             "selection": [{"alpha": run["alpha"], "macroF1": run["validation"]["macroF1"]} for run in runs]}
    return {"protocol": "mendeley-known-validation-baselines-v1", "testScored": False, "oodScored": False,
            "classes": classes, "trainCount": len(train), "validationCount": len(validation),
            "hashes": {split: APPROVED_SPLITS[split][1] for split in ("train", "validation")},
            "legacyBaselineSourceSha256": hashlib.sha256(Path(baseline.__file__).read_bytes()).hexdigest(),
            "numpy": np.__version__, "scikitLearn": sklearn.__version__, "selectionMetric": "known validation macro F1",
            "methods": methods}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "images", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new evidence path")
    report = run(args.manifest, args.images)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    for name, method in report["methods"].items():
        print(f"{name}: accuracy={method['validation']['accuracy']:.6f}, macro F1={method['validation']['macroF1']:.6f}")


if __name__ == "__main__":
    main()
