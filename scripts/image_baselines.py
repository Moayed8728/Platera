# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "numpy>=2.1,<3",
#     "pillow>=11,<13",
#     "scikit-learn>=1.6,<2",
# ]
# ///
"""Lightweight image-classification baselines for the agreed ingredient classes (EVAL-002).

Comparison methods for Moayed's CNN on the same frozen session splits, not a
production model: majority class, colour histogram + logistic regression, and
gradient-orientation histogram + logistic regression. Regularisation and the
unknown-rejection threshold are chosen on validation; test and ood are scored
only with --final.

    uv run --locked --script scripts/image_baselines.py --manifest docs/evaluation/images/v0.1 --images <dir>
    uv run --locked --script scripts/image_baselines.py --manifest ... --images <dir> --final --out <file>.json
"""
import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import image_data as idata  # noqa: E402

SIZE = 64
ALPHAS = (100.0, 10.0, 1.0, 0.1, 0.01)
SEED = 20261224


def load(path):
    import numpy as np
    from PIL import Image
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB").resize((SIZE, SIZE)), dtype=np.float32) / 255.0


def colour_histogram(pixels, bins=4):
    import numpy as np
    quantised = np.minimum((pixels * bins).astype(int), bins - 1)
    index = quantised[..., 0] * bins * bins + quantised[..., 1] * bins + quantised[..., 2]
    histogram = np.bincount(index.ravel(), minlength=bins ** 3).astype(np.float32)
    return histogram / histogram.sum()


def gradient_histogram(pixels, cells=4, orientations=9):
    """HOG-style: unsigned gradient orientations weighted by magnitude, per cell, L2-normalised."""
    import numpy as np
    grey = pixels.mean(axis=2)
    gx, gy = np.zeros_like(grey), np.zeros_like(grey)
    gx[:, 1:-1] = grey[:, 2:] - grey[:, :-2]
    gy[1:-1, :] = grey[2:, :] - grey[:-2, :]
    magnitude = np.hypot(gx, gy)
    angle = (np.degrees(np.arctan2(gy, gx)) % 180) // (180 / orientations)
    step = SIZE // cells
    features = []
    for row in range(cells):
        for col in range(cells):
            block = (slice(row * step, (row + 1) * step), slice(col * step, (col + 1) * step))
            features.append(np.bincount(angle[block].astype(int).ravel(), weights=magnitude[block].ravel(),
                                        minlength=orientations)[:orientations])
    vector = np.concatenate(features)
    return vector / (np.linalg.norm(vector) + 1e-8)


FEATURES = {"colour_histogram": colour_histogram, "gradient_histogram": gradient_histogram}


def metrics(gold, predicted, classes):
    labels = list(classes)
    matrix = {g: {p: 0 for p in labels + [idata.UNKNOWN]} for g in labels + [idata.UNKNOWN]}
    for g, p in zip(gold, predicted):
        matrix[g][p] += 1
    per_class, f1s = {}, []
    for label in labels:
        tp = matrix[label][label]
        fp = sum(matrix[g][label] for g in matrix if g != label)
        fn = sum(matrix[label][p] for p in matrix[label] if p != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1, "support": tp + fn}
        if tp + fn:
            f1s.append(f1)
    known = [(g, p) for g, p in zip(gold, predicted) if g != idata.UNKNOWN]
    return {"images": len(gold), "accuracy": sum(g == p for g, p in known) / len(known) if known else None,
            "macroF1": sum(f1s) / len(f1s) if f1s else None, "perClass": per_class, "confusion": matrix}


def rejection(gold, predicted):
    unknown = [p for g, p in zip(gold, predicted) if g == idata.UNKNOWN]
    known = [p for g, p in zip(gold, predicted) if g != idata.UNKNOWN]
    return {"unknownImages": len(unknown),
            "correctRejection": sum(p == idata.UNKNOWN for p in unknown) / len(unknown) if unknown else None,
            "falseAcceptance": sum(p != idata.UNKNOWN for p in unknown) / len(unknown) if unknown else None,
            "knownWronglyRejected": sum(p == idata.UNKNOWN for p in known) / len(known) if known else None}


def latency(function, items, repeats=3):
    samples = []
    for _ in range(repeats):
        for item in items:
            start = time.perf_counter_ns()
            function(item)
            samples.append((time.perf_counter_ns() - start) / 1000)
    samples.sort()
    return {"p50_us": round(statistics.median(samples), 1), "p95_us": round(samples[int(0.95 * (len(samples) - 1))], 1)}


def run(manifest_dir, images, final=False):
    import numpy as np
    from sklearn.linear_model import LogisticRegression

    rows = {row["imageId"]: row for row in idata.load_manifest(manifest_dir)}
    splits = json.loads((manifest_dir / "splits.json").read_text(encoding="utf-8"))
    classes = splits["classes"]

    def subset(name):
        chosen = [rows[iid] for iid in splits["splits"][name]["imageIds"]]
        return [images / row["file"] for row in chosen], [row["label"] for row in chosen]

    data = {name: subset(name) for name in ("train", "validation", "test", "ood")}
    known_train = [(path, label) for path, label in zip(*data["train"]) if label != idata.UNKNOWN]
    train_paths, train_labels = [path for path, _ in known_train], [label for _, label in known_train]
    report = {"protocol": "eval-002-image-baselines-v1", "classes": classes,
              "splitSha256": {n: splits["splits"][n]["sha256"] for n in splits["splits"]}, "testScored": final, "methods": {}}

    majority = max(sorted(set(train_labels)), key=train_labels.count)
    scored = ("validation", "test", "ood") if final else ("validation",)
    report["methods"]["majority"] = {"config": {"predict": majority},
                                     **{n: metrics(data[n][1], [majority] * len(data[n][1]), classes) for n in scored}}

    for name, feature in FEATURES.items():
        matrix = lambda paths: np.array([feature(load(p)) for p in paths])
        x_train = matrix(train_paths)
        x_val, y_val = matrix(data["validation"][0]), data["validation"][1]
        known_val = [i for i, label in enumerate(y_val) if label != idata.UNKNOWN]
        best = None
        for alpha in ALPHAS:
            model = LogisticRegression(alpha=alpha, max_iter=5000, random_state=SEED).fit(x_train, train_labels)
            predicted = model.predict(x_val[known_val]).tolist()
            score = metrics([y_val[i] for i in known_val], predicted, classes)["macroF1"] or 0.0
            if best is None or score > best[0]:
                best = (score, alpha, model)
        _, alpha, model = best
        confidence = model.predict_proba(x_val).max(axis=1)
        guesses = model.predict(x_val)

        def with_threshold(threshold, conf=confidence, guess=guesses):
            return [g if c >= threshold else idata.UNKNOWN for g, c in zip(guess, conf)]

        # Threshold: maximise macro-F1 of known classes plus correct rejection of validation unknowns.
        candidates = sorted({0.0} | {round(float(c), 4) for c in confidence})
        threshold = max(candidates, key=lambda t: ((metrics(y_val, with_threshold(t), classes)["macroF1"] or 0.0)
                                                    + (rejection(y_val, with_threshold(t))["correctRejection"] or 0.0), -t))
        entry = {"config": {"alpha": alpha, "searched_alpha": list(ALPHAS), "rejectBelowConfidence": threshold,
                            "imageSize": SIZE, "fitted_on": "train only (known classes)"}}
        for split in scored:
            x = matrix(data[split][0])
            conf, guess = model.predict_proba(x).max(axis=1), model.predict(x)
            predicted = [g if c >= threshold else idata.UNKNOWN for g, c in zip(guess, conf)]
            entry[split] = {**metrics(data[split][1], predicted, classes), "rejection": rejection(data[split][1], predicted),
                            "latencyPerImage": latency(lambda p: model.predict_proba(feature(load(p))[None, :]), data[split][0])}
        report["methods"][name] = entry
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--final", action="store_true", help="also score test and ood (declared final run)")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = run(args.manifest, args.images, args.final)
    for name, entry in report["methods"].items():
        for split in ("validation", "test", "ood"):
            if split in entry:
                print(f"{name:20s} {split:10s} acc={entry[split]['accuracy']} macroF1={entry[split]['macroF1']}")
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
