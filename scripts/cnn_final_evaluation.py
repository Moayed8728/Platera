"""Score the frozen CNN once on the known-class test and the unknown-image set (EVAL-002, protocol EVAL-1).

Refuses to open either set while final_test_gate.py reports an open condition. Runs on a CPU where the images are:

    uv --directory ai-service/training run --locked python ../../scripts/cnn_final_evaluation.py \
        --known-manifest <split folder> --known-images <image folder> --ood <folder written by ood_data.py>

It fits only the comparison baselines, on training images. It never changes the CNN, its threshold or the protocol.

Before signing, add --check-inputs. It compares hashes, opens every photo and looks for near-duplicates between the two
sets, but loads no model and predicts nothing. It works while the gate is closed, and with only one of the two sets.
"""
import argparse
import hashlib
import json
import platform
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import final_test_gate as gate  # noqa: E402
import image_baselines as baseline  # noqa: E402
from image_data import NEAR_DUPLICATE_BITS, UNKNOWN, dhash, hamming  # noqa: E402
from verify_model_evidence import wilson  # noqa: E402


def rate(count, total):
    return {"count": count, "of": total, "rate": count / total if total else None,
            "wilson95": wilson(count, total) if total else None}


def known_rows(manifest, images, approved):
    membership = json.loads((manifest / "memberships.json").read_text(encoding="utf-8"))
    rows = {}
    for split, sealed in approved.items():
        if hashlib.sha256(json.dumps(membership[split], sort_keys=True).encode()).hexdigest() != sealed:
            raise ValueError(f"{split} differs from the approved membership")
        rows[split] = [(verified(images / f"{row['sha256']}.jpg", row["sha256"]), row["label"]) for row in membership[split]]
    return rows


def verified(path, expected):
    if gate.sha(path) != expected:
        raise ValueError(f"{path.name} does not match its checksum")
    return path


def answers(function, payloads):
    """Labels in order, and how many photos the model could not read. Those stay in the denominator as unknown."""
    labels, unreadable = [], 0
    for payload in payloads:
        try:
            labels.append(function(payload) or UNKNOWN)
        except ValueError:
            labels.append(UNKNOWN)
            unreadable += 1
    return labels, unreadable


def score_known(rows, classes, predict, argmax):
    gold = [label for _, label in rows]
    payloads = [path.read_bytes() for path, _ in rows]
    forced, unreadable = answers(argmax, payloads)
    shown, _ = answers(predict, payloads)
    withheld = baseline.metrics(gold, shown, classes)
    accepted = [(g, p) for g, p in zip(gold, shown) if p != UNKNOWN]
    return {"unreadable": unreadable, "withoutRejection": {**baseline.metrics(gold, forced, classes),
                                 "correct": rate(sum(map(str.__eq__, gold, forced)), len(gold))},
            "withRejection": {"accepted": rate(len(accepted), len(gold)),
                              "correctWhenAccepted": rate(sum(g == p for g, p in accepted), len(accepted)),
                              "acceptedPerClass": {name: rate(sum(g == name for g, _ in accepted), gold.count(name))
                                                   for name in classes},
                              "correctOfAll": rate(sum(g == p for g, p in accepted), len(gold)),
                              "macroF1CountingUnknownAsWrong": withheld["macroF1"], "perClass": withheld["perClass"],
                              "confusion": withheld["confusion"]},
            "latencyPerImage": baseline.latency(predict, payloads[:100])}


def score_unknown(folder, members, predict):
    """A scene counts as accepted if any of its photos is, the rule already used for calibration."""
    scenes, labels, unreadable = {}, Counter(), 0
    for row in members:
        (label,), failed = answers(predict, [verified(folder / row["file"], row["sha256"]).read_bytes()])
        label = None if label == UNKNOWN else label
        unreadable += failed
        entry = scenes.setdefault(row["scene"], [row["category"], False])
        entry[1] |= label is not None
        if label:
            labels[label] += 1
    categories = sorted({category for category, _ in scenes.values()})
    return {"photos": len(members), "unreadable": unreadable, "photosAccepted": sum(labels.values()), "acceptedAs": dict(labels.most_common()),
            "scenesAccepted": rate(sum(hit for _, hit in scenes.values()), len(scenes)),
            "perCategory": {name: rate(sum(hit for category, hit in scenes.values() if category == name),
                                       sum(category == name for category, _ in scenes.values())) for name in categories},
            "acceptedScenes": sorted(name for name, (_, hit) in scenes.items() if hit)}


def score_baselines(rows, classes, alphas):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    gold = {split: [label for _, label in rows[split]] for split in rows}
    majority = max(sorted(set(gold["train"])), key=gold["train"].count)
    results = {"majority": {"test": baseline.metrics(gold["test"], [majority] * len(gold["test"]), classes)}}
    for name, feature in baseline.FEATURES.items():
        data = {split: np.array([feature(baseline.load(path)) for path, _ in rows[split]]) for split in rows}
        fitted = [(alpha, LogisticRegression(alpha=alpha, max_iter=5000, random_state=baseline.SEED)
                   .fit(data["train"], gold["train"])) for alpha in alphas]
        scores = [baseline.metrics(gold["validation"], model.predict(data["validation"]).tolist(), classes)["macroF1"]
                  for _, model in fitted]
        alpha, model = fitted[scores.index(max(scores))]
        results[name] = {"alpha": alpha, "validationMacroF1": dict(zip(map(str, alphas), scores)),
                         "test": baseline.metrics(gold["test"], model.predict(data["test"]).tolist(), classes)}
    return results


def input_problems(paths):
    """Photos the model would refuse, by reason. The limits are those of cnn.py, restated so that no model is needed."""
    from PIL import Image
    problems = Counter()
    for path in paths:
        try:
            with Image.open(path) as image:
                if path.stat().st_size > 5 * 1024 * 1024 or image.width * image.height > 16_000_000:
                    problems["too large"] += 1
                elif image.format not in ("JPEG", "PNG"):
                    problems["not JPEG or PNG"] += 1
                image.convert("RGB")
        except OSError:
            problems["unreadable"] += 1
    return dict(problems)


def check_inputs(protocol, known_manifest, known_images, ood, root=ROOT):
    """Counts only: no file name, label or prediction is reported."""
    study, report, unknown, rows = protocol["image"], {}, [], {}
    if ood:
        members = gate.load(root / study["oodManifest"])["members"]
        unknown = [verified(ood / row["file"], row["sha256"]) for row in members]
        report["unknown"] = {"photos": len(unknown), "scenes": len({row["scene"] for row in members}),
                             "hashesMatch": True, "refusedByTheModel": input_problems(unknown)}
    if known_manifest and known_images:
        rows = known_rows(known_manifest, known_images, study["knownSplitSha256"])
        report["known"] = {split: {"photos": len(found), "hashesMatch": True, "refusedByTheModel": input_problems(
            [path for path, _ in found])} for split, found in rows.items()}
    if unknown and rows:
        hashes = [dhash(path) for path in unknown]
        report["unknownPhotosThatLookLikeAKnownOne"] = {split: sum(any(
            hamming(first, second) <= NEAR_DUPLICATE_BITS for second in seen) for first in hashes)
            for split, seen in ((split, [dhash(path) for path, _ in found]) for split, found in rows.items())}
    return report


def load_model(directory, study):
    sys.path.insert(0, str(ROOT / "ai-service" / "training"))
    import torch
    from cnn import CameraClassifier
    from ood_gate_review import REVIEW_MANIFEST, load_review_gate

    torch.set_num_threads(2)
    if study["manifestFile"] == REVIEW_MANIFEST:
        candidate = load_review_gate(directory, ROOT / "ai-service" / "models" / "cnn-mendeley-known-v1")
        raw_model = candidate.model
        argmax = CameraClassifier(raw_model.model, raw_model.classes, 0.0, candidate.parameters["version"],
                                  "cpu", raw_model.temperature)
        return argmax, lambda payload: candidate.predict(payload).label, lambda payload: argmax.predict(payload).label
    if study["manifestFile"] == "ood-gate-v3-review-manifest.json":
        from ood_gate_v3_review import load_photo_calibrated_gate
        candidate = load_photo_calibrated_gate(directory)
        raw_model = candidate.model
        argmax = CameraClassifier(raw_model.model, raw_model.classes, 0.0, candidate.parameters["version"],
                                  "cpu", raw_model.temperature)
        return argmax, lambda payload: candidate.predict(payload).label, lambda payload: argmax.predict(payload).label
    model = CameraClassifier.load(directory, "cpu", validation_candidate=study["manifestFile"] == "validation-manifest.json")
    if model.rejection_pending:
        raise ValueError("The declared model has no calibrated rejection")
    forced = CameraClassifier(model.model, model.classes, 0.0, model.version, "cpu", model.temperature)
    return model, lambda payload: model.predict(payload).label, lambda payload: forced.predict(payload).label


def evaluate(protocol, known_manifest, known_images, ood, root=ROOT, loader=load_model, opened=False):
    """`opened` is set by main, which has checked the gate and then created the result file itself."""
    problems = [] if opened else gate.image_conditions(protocol, root)
    if problems:
        raise ValueError("The final image test is closed: " + "; ".join(problems))
    study = protocol["image"]
    model, predict, argmax = loader(root / study["modelDirectory"], study)
    frozen = gate.load(root / study["oodManifest"])
    rows = known_rows(known_manifest, known_images, study["knownSplitSha256"])
    for row in frozen["members"]:
        verified(ood / row["file"], row["sha256"])
    classes = list(model.classes)
    rejection = {"threshold": model.threshold}
    if study["manifestFile"] in ("ood-gate-v2-review-manifest.json", "ood-gate-v3-review-manifest.json"):
        directory = root / study["modelDirectory"]
        metadata = gate.load(directory / study["manifestFile"])
        gate_file = "gate.json" if study["manifestFile"] == "ood-gate-v3-review-manifest.json" else "ood-gate-v1.json"
        parameters = gate.load(directory / gate_file)
        rejection = {"gateThreshold": parameters["threshold"], "confidenceFloor": metadata["confidenceFloor"]}
    return {"protocol": protocol["protocol"], "protocolSha256": gate.digest(protocol, "image"),
            "modelVersion": model.version, **rejection, "manifestSha256": study["manifestSha256"],
            "oodManifestSha256": study["oodManifestSha256"], "testScored": True, "oodScored": True,
            "knownTest": score_known(rows["test"], classes, predict, argmax),
            "unknown": score_unknown(ood, frozen["members"], predict),
            "baselinesWithoutRejection": score_baselines(rows, classes, study["baselineAlphas"]),
            "environment": {"python": platform.python_version(), "platform": platform.platform(), "device": "cpu, 2 threads"}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("known-manifest", "known-images", "ood"):
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--check-inputs", action="store_true", help="check the photos without loading a model")
    args = parser.parse_args(argv)
    protocol = gate.load(gate.PROTOCOL)
    if args.check_inputs:
        try:
            print(json.dumps(check_inputs(protocol, args.known_manifest, args.known_images, args.ood), indent=2))
        except (OSError, ValueError) as problem:
            print(f"ERROR {problem}", file=sys.stderr)
            return 1
        return 0
    if not (args.known_manifest and args.known_images and args.ood):
        parser.error("The final run needs --known-manifest, --known-images and --ood")
    problems = gate.image_conditions(protocol)
    if problems:
        print("ERROR The final image test is closed: " + "; ".join(problems), file=sys.stderr)
        return 1
    # Everything that can fail without a prediction is tried first. An unfinished run then leaves the result file behind.
    check_inputs(protocol, args.known_manifest, args.known_images, args.ood)
    import sklearn  # noqa: F401
    load_model(ROOT / protocol["image"]["modelDirectory"], protocol["image"])
    out = ROOT / protocol["image"]["resultFile"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8", newline="\n") as stream:
        report = evaluate(protocol, args.known_manifest, args.known_images, args.ood, opened=True)
        stream.write(json.dumps(report, indent=2) + "\n")
    print(f"Wrote {out}. This test must not be scored again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
