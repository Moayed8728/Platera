"""Run the frozen COG-006 development experiment. No protected image input."""
import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import torch

import cnn_rejection_probe as exposed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service" / "training"))
from cnn import CameraClassifier, decode  # noqa: E402
from mendeley_development import load  # noqa: E402
from ood_gate import OodGate  # noqa: E402

VERSION = "cog-006-ood-gate-v1"
SEED = 2026122601
FAMILIES = ("sensor", "softened", "lighting", "graphics", "material", "uniform")
PARTITIONS = {"fit": range(250), "calibration": range(250, 350), "development": range(350, 450)}
SIZE = 128


def generated_image(family, rng):
    base = rng.integers(25, 230, 3)
    axis = np.arange(SIZE)
    x, y = np.meshgrid(axis, axis)
    if family in ("sensor", "softened"):
        pixels = base + rng.normal(0, rng.uniform(18, 95), (SIZE, SIZE, 3))
        image = Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))
        return image.filter(ImageFilter.GaussianBlur(rng.uniform(2, 8))) if family == "softened" else image
    if family == "graphics":
        image = Image.new("RGB", (SIZE, SIZE), tuple(map(int, base)))
        draw = ImageDraw.Draw(image)
        for _ in range(int(rng.integers(2, 10))):
            left, top = map(int, rng.integers(0, 110, 2))
            right, bottom = np.minimum([left, top] + rng.integers(8, 85, 2), SIZE - 1)
            fill = tuple(map(int, rng.integers(0, 256, 3)))
            draw.ellipse((left, top, int(right), int(bottom)), fill=fill)
        return image
    if family == "lighting":
        texture = np.sin((x * rng.uniform(-1, 1) + y * rng.uniform(-1, 1)) / SIZE + rng.uniform(0, 6))
    elif family == "material":
        period = rng.uniform(3, 18)
        texture = np.cos(x / period) * np.sin(y / period + rng.uniform(0, 6))
    else:
        texture = np.zeros((SIZE, SIZE))
    dither = rng.normal(0, rng.uniform(0.4, 2), (SIZE, SIZE, 3))
    pixels = base + rng.uniform(12, 95, 3) * texture[:, :, None] + dither
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))


def png(image):
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


def synthetic_rows(partition, audit, seen):
    digest = hashlib.sha256()
    for index, family in enumerate(FAMILIES):
        for group in PARTITIONS[partition]:
            rng = np.random.default_rng([SEED, index, group])
            image = generated_image(family, rng)
            second = image.crop((2, 3, SIZE - 5, SIZE - 4)).resize((SIZE, SIZE), Image.Resampling.BILINEAR)
            for view in (image, second):
                tensor = decode(png(view))
                pixel_hash = hashlib.sha256(tensor.numpy().tobytes()).digest()
                if pixel_hash in seen:
                    raise ValueError("Duplicate normalized synthetic image")
                seen.add(pixel_hash)
                digest.update(pixel_hash)
                yield tensor, (family, group)
    audit[partition] = {"groupsPerFamily": len(PARTITIONS[partition]), "imagesPerGroup": 2,
                        "orderedTensorHashesSha256": digest.hexdigest()}


def batched_features(gate, rows):
    matrices, indices, labels, batch = [], [], [], []
    for tensor, label in rows:
        batch.append(tensor)
        labels.append(label)
        if len(batch) == 64:
            features, top, _ = gate.features(torch.stack(batch))
            matrices.append(features)
            indices.append(top)
            batch.clear()
    if batch:
        features, top, _ = gate.features(torch.stack(batch))
        matrices.append(features)
        indices.append(top)
    return np.concatenate(matrices), np.concatenate(indices), labels


def unknown_metrics(scores, labels, threshold):
    groups = defaultdict(lambda: defaultdict(list))
    for score, (family, group) in zip(scores, labels, strict=True):
        groups[family][group].append(float(score))
    return {
        family: {
            "groups": len(by_group),
            "acceptedGroups": sum(max(values) > threshold for values in by_group.values()),
            "images": sum(len(values) for values in by_group.values()),
            "acceptedImages": sum(value > threshold for values in by_group.values() for value in values),
        }
        for family, by_group in groups.items()
    }


def known_metrics(scores, indices, labels, gate):
    threshold = gate.parameters["threshold"]
    result = {}
    for name in gate.model.classes:
        rows = [(bool(value > threshold), gate.model.classes[index] == actual)
                for value, index, actual in zip(scores, indices, labels, strict=True) if actual == name]
        result[name] = {"images": len(rows), "accepted": sum(accepted for accepted, _ in rows),
                        "correctAccepted": sum(accepted and correct for accepted, correct in rows)}
    totals = {key: sum(row[key] for row in result.values()) for key in ("images", "accepted", "correctAccepted")}
    totals["wrongAccepted"] = totals["accepted"] - totals["correctAccepted"]
    totals["coverage"] = totals["accepted"] / totals["images"]
    totals["acceptedAccuracy"] = totals["correctAccepted"] / totals["accepted"] if totals["accepted"] else None
    return {"totals": totals, "classes": result}


def regression_rows():
    for index, (kind, make) in enumerate(exposed.KINDS.items()):
        rng = np.random.default_rng([exposed.SEED, index])
        for group in range(exposed.PER_KIND):
            yield decode(png(make(rng))), (kind, group)


def save(path, contents):
    payload = json.dumps(contents, indent=2, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(contents, stream, indent=2, allow_nan=False)
        stream.write("\n")


def run(partition, images, out):
    start = time.perf_counter()
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    checkpoint = exposed.MODEL / "cnn.pt"
    checkpoint_hash = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    model = CameraClassifier.load(exposed.MODEL, "cpu")
    unfitted = OodGate(model, {})
    known, evidence, _ = load(partition, images)
    audit, seen = {}, set()
    known_rows = lambda split: ((decode((images / row["file"]).read_bytes()), row["label"]) for row in known[split])
    known_fit, _, _ = batched_features(unfitted, known_rows("train"))
    unknown_fit, _, _ = batched_features(unfitted, synthetic_rows("fit", audit, seen))
    combined = np.concatenate((known_fit, unknown_fit))
    targets = np.repeat([1, 0], [len(known_fit), len(unknown_fit)])
    scaler = StandardScaler()
    classifier = LogisticRegression(C=1, class_weight="balanced", solver="lbfgs", max_iter=1000)
    classifier.fit(scaler.fit_transform(combined), targets)
    if classifier.n_iter_[0] >= classifier.max_iter:
        raise RuntimeError("The frozen fit failed to converge")
    parameters = {"version": VERSION, "checkpointSha256": checkpoint_hash,
                  "mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(),
                  "coefficients": classifier.coef_[0].tolist(), "intercept": float(classifier.intercept_[0])}
    gate = OodGate(model, parameters)
    calibration, _, labels = batched_features(gate, synthetic_rows("calibration", audit, seen))
    calibration_scores = gate.scores(calibration)
    best_of_group = defaultdict(dict)
    for score, (family, group) in zip(calibration_scores, labels, strict=True):
        best_of_group[family][group] = max(float(score), best_of_group[family].get(group, -np.inf))
    parameters["threshold"] = max(sorted(groups.values(), reverse=True)[5] for groups in best_of_group.values())
    out.mkdir()
    save(out / "gate.json", parameters)
    restored = OodGate(CameraClassifier.load(exposed.MODEL, "cpu"), json.loads((out / "gate.json").read_text()))
    if not np.array_equal(restored.scores(calibration), calibration_scores):
        raise AssertionError("The restored CPU gate did not reproduce its calibration scores")
    threshold = restored.parameters["threshold"]
    calibration_result = unknown_metrics(calibration_scores, labels, threshold)

    features, indices, labels = batched_features(restored, known_rows("validation"))
    validation = known_metrics(restored.scores(features), indices, labels, restored)
    features, _, labels = batched_features(restored, synthetic_rows("development", audit, seen))
    development = unknown_metrics(restored.scores(features), labels, threshold)
    features, _, labels = batched_features(restored, regression_rows())
    regression = unknown_metrics(restored.scores(features), labels, threshold)
    examples = [(images / known["validation"][0]["file"]).read_bytes(),
                png(generated_image("sensor", np.random.default_rng([SEED, 0, 350])))]
    predictions = []
    for payload in examples:
        prediction = restored.predict(payload)
        if prediction != gate.predict(payload) or model.predict(payload).label is not None:
            raise AssertionError("CPU byte inference or default abstention check failed")
        predictions.append({"label": prediction.label, "outcome": prediction.outcome,
                            "requiresConfirmation": prediction.requires_confirmation})
    totals = validation["totals"]
    checks = {"knownCoverageAboveOld": totals["accepted"] > 360,
              "acceptedAccuracyAtLeast99Percent": (totals["acceptedAccuracy"] or 0) >= 0.99,
              "newFamiliesAtMostFiveGroups": all(row["acceptedGroups"] <= 5 for row in development.values()),
              "exposedProbeBelowOld": sum(row["acceptedImages"] for row in regression.values()) < 275,
              "exposedNoiseAtMostFive": regression["pixel noise"]["acceptedImages"] <= 5}
    report = {"version": VERSION, "status": "DEVELOPMENT_ONLY", "developmentScreenPassed": all(checks.values()),
              "screen": checks, "knownManifest": evidence, "proceduralData": audit, "fitIterations": int(classifier.n_iter_[0]),
              "threshold": threshold, "checkpointSha256": checkpoint_hash,
              "gateSha256": hashlib.sha256((out / "gate.json").read_bytes()).hexdigest(),
              "knownValidation": validation, "unknownCalibration": calibration_result,
              "unknownDevelopment": development, "exposedRegression": regression,
              "priorExposedAccepted": 275, "priorExposedNoiseAccepted": 100,
              "cpuByteInference": predictions, "defaultGuardStillAbstains": True,
              "protectedKnownTestScored": False, "protectedOodScored": False, "reservedGroupsGenerated": False,
              "elapsedSeconds": round(time.perf_counter() - start, 2), "device": "cpu", "torchThreads": 2,
              "environment": {"python": platform.python_version(), "torch": torch.__version__,
                              "numpy": np.__version__, "scikitLearn": sklearn.__version__}}
    save(out / "report.json", report)
    print(json.dumps({"known": totals, "development": development, "regression": regression, "screen": checks}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("partition", "images", "out"):
        parser.add_argument("--" + argument, type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new output directory")
    run(args.partition, args.images, args.out)


if __name__ == "__main__":
    main()
