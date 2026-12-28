"""New Phase 6 colour+texture baseline with the same development outlier exposure.

Fixed C=1; train-only scaling. No protected photo, original model or gate changed.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.append(str(ROOT / "scripts"))
from data import write
from vision_data import development_rows, prepare_arrays, CLASSES


def pixels(payload):
    import io
    import numpy as np
    from PIL import Image, ImageOps
    if not isinstance(payload, bytes) or not 1 <= len(payload) <= 5 * 1024 * 1024:
        raise ValueError("Bounded photo required")
    with Image.open(io.BytesIO(payload)) as image:
        if image.format not in ("JPEG", "PNG") or image.width * image.height > 16_000_000:
            raise ValueError("Invalid photo format/dimensions")
        return np.array(ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"), (224, 224), method=Image.Resampling.BILINEAR)).transpose(2, 0, 1)


def features(array):
    import numpy as np
    from PIL import Image
    from image_baselines import colour_histogram, gradient_histogram
    image = np.asarray(Image.fromarray(array.transpose(1, 2, 0)).resize((64, 64), Image.Resampling.BILINEAR), dtype=np.float32) / 255
    return np.concatenate((colour_histogram(image), gradient_histogram(image)))


def probability(data, array):
    import numpy as np
    x = (features(array) - data["mean"]) / data["scale"]
    z = x @ np.asarray(data["weight"]).T + data["bias"]
    p = np.exp(z - z.max())
    return p / p.sum()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("known-membership", "known-images", "unknown-membership", "unknown-images", "out"):
        p.add_argument("--" + field, type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import confusion_matrix, f1_score
    from threadpoolctl import threadpool_limits
    rows = development_rows(args.known_membership, args.unknown_membership)
    arrays = prepare_arrays(rows, args.known_images, args.unknown_images)
    f = {key: np.stack([features(image) for image in images]) for key, images in arrays.items()}
    scale = StandardScaler().fit(f["train"])
    x = {key: scale.transform(value) for key, value in f.items()}
    y = {key: np.array([CLASSES.index(r["label"]) for r in rows[key]]) for key in ("train", "validation")}
    # Uniform soft labels represented as six equal-weight copies, matching OE CE.
    ux = np.repeat(x["unknown-train"], 6, axis=0)
    uy = np.tile(np.arange(6), len(x["unknown-train"]))
    weights = np.concatenate((np.ones(len(y["train"])), np.full(len(uy), .15 / 6)))
    with threadpool_limits(limits=4):
        model = LogisticRegression(alpha=1, solver="newton-cholesky", max_iter=100, random_state=2026122806).fit(
            np.concatenate((x["train"], ux)), np.concatenate((y["train"], uy)), sample_weight=weights)
    artifact = {"productionActivation": "WITHHELD", "featureVersion": "colour64-hog144-v1",
                "mean": scale.mean_.tolist(), "scale": scale.scale_.tolist(),
                "weight": model.coef_.tolist(), "bias": model.intercept_.tolist(), "classes": list(CLASSES)}
    known, unknown = model.predict_proba(x["validation"]), model.predict_proba(x["unknown-validation"])
    decisions = []
    for cap in (.05, .02):
        threshold = float(np.nextafter(np.sort(unknown.max(1))[::-1][int(len(unknown) * cap)], np.inf))
        accepted = known.max(1) >= threshold
        decisions.append({"cap": cap, "threshold": threshold, "unknownAccepted": int((unknown.max(1) >= threshold).sum()),
                          "unknownTotal": len(unknown), "knownAccepted": int(accepted.sum()), "knownTotal": len(known),
                          "correctWhenAccepted": int((accepted & (known.argmax(1) == y["validation"])).sum())})
    write(args.out / "head.json", artifact)
    # Export replay validates the independent numeric adapter before freezing.
    assert np.max(np.abs(probability(artifact, arrays["validation"][0]) - known[0])) < 1e-8
    write(args.out / "report.json", {"scope": "New fixed classical baseline, development calibration only", "productionActivation": "WITHHELD",
          "alpha": 1, "equivalentC": 1, "solver": "newton-cholesky", "maxIterations": 100, "actualIterations": model.n_iter_.tolist(),
          "converged": bool((model.n_iter_ < 100).all()), "outlierExposureWeight": .15,
          "knownAccuracy": float(np.mean(known.argmax(1) == y["validation"])), "knownMacroF1": float(f1_score(y["validation"], known.argmax(1), average="macro")),
          "knownConfusion": confusion_matrix(y["validation"], known.argmax(1)).tolist(), "rejectionComparisons": decisions})
    write(args.out / "manifest.json", {"productionActivation": "WITHHELD", "files": {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in sorted(args.out.iterdir())}})
    print(json.dumps({"knownAccuracy": float(np.mean(known.argmax(1) == y["validation"])), "comparisons": decisions}))


if __name__ == "__main__":
    main()
