"""Calibrate, freeze and (only after authorization) score multiclass candidates."""

import argparse
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
import shutil
from time import perf_counter

import numpy as np
from safetensors.torch import load_file
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp, softmax
from scipy.stats import binomtest
import torch

from multiclass_corpus import (
    EXTENSIONS, HashIndex, SIZE, SUPPORTED, checked_path, decode, fingerprint,
    hash_bytes, hash_file, label, model_pixels, read_json, write_json,
)
from multiclass_train import Classifier, collect, evaluate, pixels_to_tensor


MIN_ACCURACY, MIN_COVERAGE, MAX_FALSE_ACCEPTANCE = .95, .70, .05
SCORES = ("softmax", "energy", "prototype")


def rate(numerator, denominator):
    return {"count": int(numerator), "of": int(denominator),
            "rate": numerator / denominator if denominator else None}


def reliability(logits, targets, temperature):
    probabilities = softmax(logits / temperature, axis=1)
    probability = probabilities.max(1)
    correct = probabilities.argmax(1) == targets
    bins = np.minimum((probability * 15).astype(int), 14)
    calibration_error = sum(abs(probability[bins == b].sum() - correct[bins == b].sum())
                            for b in range(15)) / len(correct)
    return {"crossEntropy": float(np.mean(logsumexp(logits / temperature, axis=1)
                                          - logits[np.arange(len(targets)), targets] / temperature)),
            "expectedCalibrationError15Bins": float(calibration_error)}


def prototypes(features, labels, fit, class_count):
    values = np.zeros((class_count, features.shape[1]), dtype=np.float32)
    for i in range(class_count):
        members = features[fit & (labels == i)]
        if len(members):
            value = members.mean(0)
            values[i] = value / max(np.linalg.norm(value), 1e-8)
    return values


def scores(logits, features, temperature, reference):
    predicted = logits.argmax(1)
    return predicted, {
        "softmax": softmax(logits / temperature, axis=1).max(1),
        "energy": temperature * logsumexp(logits / temperature, axis=1),
        "prototype": (features * reference[predicted]).sum(1),
    }


def summary(target, predicted, accepted, classes):
    supported_ids = [i for i, name in enumerate(classes) if name in SUPPORTED]
    known = np.isin(target, supported_ids)
    unsupported = (target >= 0) & ~known
    unknown = target < 0
    accepted_known = accepted & known
    correct = accepted_known & (target == predicted)
    false_unsupported, false_unknown = accepted & unsupported, accepted & unknown
    result = {
        "acceptedAccuracy": rate(correct.sum(), accepted_known.sum()),
        "coverage": rate(accepted_known.sum(), known.sum()),
        "knownCorrectOfAll": rate(correct.sum(), known.sum()),
        "trainedUnsupportedFalseAcceptance": rate(false_unsupported.sum(), unsupported.sum()),
        "unfamiliarFalseAcceptance": rate(false_unknown.sum(), unknown.sum()),
        "falseAcceptanceCombined": rate((false_unsupported | false_unknown).sum(), (~known).sum()),
        "byApplicationClass": {
            classes[i]: {"coverage": rate((accepted & (target == i)).sum(), (target == i).sum()),
                         "correctOfAll": rate((correct & (target == i)).sum(), (target == i).sum())}
            for i in supported_ids
        },
    }
    application_decision_correct = correct | (~accepted & ~known)
    return result, application_decision_correct


def threshold_search(target, predicted, score, classes):
    supported = np.isin(predicted, [i for i, name in enumerate(classes) if name in SUPPORTED])
    candidates = np.flatnonzero(supported)
    order = candidates[np.argsort(-score[candidates], kind="stable")]
    thresholds = score[order]
    endpoints = np.flatnonzero(np.r_[thresholds[1:] != thresholds[:-1], True]) if len(order) else []
    known = np.isin(target, [i for i, name in enumerate(classes) if name in SUPPORTED])
    n_known, n_unfamiliar, n_unsupported = known.sum(), (target < 0).sum(), ((target >= 0) & ~known).sum()
    n_accepted = np.cumsum(known[order])
    n_correct = np.cumsum(known[order] & (target[order] == predicted[order]))
    far_unfamiliar = np.cumsum(target[order] < 0) / max(1, n_unfamiliar)
    far_unsupported = np.cumsum((target[order] >= 0) & ~known[order]) / max(1, n_unsupported)
    coverage = n_accepted / max(1, n_known)
    accuracy = n_correct / np.maximum(1, n_accepted)
    result = None
    for i in endpoints:
        meets = (coverage[i] >= MIN_COVERAGE and accuracy[i] >= MIN_ACCURACY
                 and max(far_unfamiliar[i], far_unsupported[i]) <= MAX_FALSE_ACCEPTANCE)
        attainment = min(1., coverage[i] / MIN_COVERAGE, accuracy[i] / MIN_ACCURACY,
                         MAX_FALSE_ACCEPTANCE / max(MAX_FALSE_ACCEPTANCE, far_unfamiliar[i], far_unsupported[i]))
        key = bool(meets), float(attainment), int(n_correct[i]), -float(far_unfamiliar[i] + far_unsupported[i])
        if result is None or key > result[0]:
            result = key, float(thresholds[i])
    return result or ((False, 0., 0, 0.), None)


def application_acceptance(predicted, signal, classes, threshold):
    supported = np.isin(predicted, [i for i, name in enumerate(classes) if name in SUPPORTED])
    return supported & (signal >= threshold) if threshold is not None else np.zeros(len(predicted), dtype=bool)


def synthetic_controls(seed, quantity):
    # Non-food procedural diagnostics. Real unfamiliar-object generalization
    # requires fresh, independently supplied photographs.
    rng = np.random.default_rng(seed)
    from PIL import Image, ImageDraw
    for position in range(quantity):
        bright = tuple(int(x) for x in rng.integers(15, 242, size=3))
        if position % 3 == 0:
            shape = np.repeat(rng.integers(20, 235, (8, 8, 3), dtype=np.uint8), SIZE // 8, axis=0)
            yield np.repeat(shape, SIZE // 8, axis=1)
            continue
        image = Image.new("RGB", (SIZE, SIZE), bright)
        draw = ImageDraw.Draw(image)
        for _ in range(int(rng.integers(5, 18))):
            x, y, width, height = (int(x) for x in rng.integers(0, 150, size=4))
            colour = tuple(int(x) for x in rng.integers(0, 255, size=3))
            if position % 3 == 1:
                draw.line((x, y, width, height), fill=colour, width=3)
            else:
                draw.rectangle((x, y, min(SIZE, x + width), min(SIZE, y + height)), outline=colour, width=2)
        yield model_pixels(image)


def model_from(weights, report, device):
    model = Classifier(report["candidate"], len(report["classes"]))
    model.load_state_dict(load_file(str(weights)), strict=True)
    model.to(device)
    if not report["candidate"].startswith("dino"):
        model.to(memory_format=torch.channels_last)
    return model.eval()


def calibrate(args):
    candidate, corpus = args.candidate, args.corpus
    report = read_json(candidate / "report.json")
    device = torch.device(args.device)
    if (report["activation"] != "WITHHELD" or report["holdoutSource"] is not None
            or hash_file(candidate / "checkpoint.safetensors") != report["weightsSha256"]
            or hash_file(corpus / "manifest.json") != report["manifestSha256"]
            or torch.device(report["device"]).type != device.type):
        raise ValueError("Only a complete, matching unified-development candidate can be calibrated")
    rows = {r["index"]: r for r in read_json(corpus / "manifest.json")["rows"] if r["split"] == "calibration"}
    with np.load(candidate / "calibration-logits.npz") as data:
        logits, features, targets, indices = (data[k] for k in ("logits", "features", "labels", "indices"))
    if set(indices) != set(rows):
        raise ValueError("Calibration data do not match the disjoint manifest subset")
    fit = np.array([int(hash_bytes(rows[i]["group"].encode())[:8], 16) % 2 == 0 for i in indices])
    if not fit.any() or fit.all():
        raise ValueError("Both calibration blocks must be populated")
    best_temp = minimize_scalar(lambda t: reliability(logits[fit], targets[fit], t)["crossEntropy"],
                                bounds=(.25, 8.), method="bounded")
    if not best_temp.success:
        raise ValueError("Temperature fit did not converge")
    temperature = float(best_temp.x)
    classes = report["classes"]
    reference = prototypes(features, targets, fit, len(classes))
    controls = np.stack(list(synthetic_controls(260731, 384)))
    model = model_from(candidate / "checkpoint.safetensors", report, device)
    ood_logits, ood_features = collect(model, controls, np.arange(len(controls)), 32, device)
    all_target = np.r_[targets, np.full(len(controls), -1, dtype=np.int64)]
    predicted, signals = scores(np.concatenate((logits, ood_logits)), np.concatenate((features, ood_features)),
                               temperature, reference)
    settings, comparison = {}, {}
    fit_and_control = np.r_[fit, np.arange(len(controls)) < len(controls) // 2]
    for method, signal in signals.items():
        key, threshold = threshold_search(all_target[fit_and_control], predicted[fit_and_control],
                                          signal[fit_and_control], classes)
        accepted = application_acceptance(predicted, signal, classes, threshold)
        comparison[method] = {
            "rank": list(key), "threshold": threshold,
            "fit": summary(all_target[fit_and_control], predicted[fit_and_control], accepted[fit_and_control], classes)[0],
            "check": summary(all_target[~fit_and_control], predicted[~fit_and_control], accepted[~fit_and_control], classes)[0],
        }
        settings[method] = key, threshold
    winner = max(SCORES, key=lambda method: settings[method][0])
    config = {
        "activation": "WITHHELD", "classes": classes, "applicationLabels": {
            name: "brinjal" if name == "eggplant" else name for name in SUPPORTED},
        "candidate": report["candidate"], "weightsSha256": report["weightsSha256"],
        "manifestSha256": report["manifestSha256"], "score": winner, "temperature": temperature,
        "calibrationLogitsSha256": hash_file(candidate / "calibration-logits.npz"),
        "inferenceDeviceType": device.type, "autocast": "float16" if device.type == "cuda" else "disabled",
        "threshold": settings[winner][1], "prototypes": reference.tolist(),
        "fitKnownAndUnsupported": int(fit.sum()), "checkKnownAndUnsupported": int((~fit).sum()),
        "calibrationReliabilityCheck": {"before": reliability(logits[~fit], targets[~fit], 1.),
                                        "after": reliability(logits[~fit], targets[~fit], temperature)},
        "comparison": comparison,
        "unfamiliarEvidence": "Generated controls, 192 per block. No real-photo generalization claim.",
        "runtime": {key: version(key) for key in ("torch", "timm", "numpy", "pillow", "safetensors", "scipy", "scikit-learn")},
    }
    if (candidate / "calibration.json").exists():
        raise ValueError("Calibration already recorded. Create a separately versioned run for changes.")
    write_json(candidate / "calibration.json", config)
    result = comparison[winner]["check"]
    print(json.dumps({"candidate": report["candidate"], "temperature": temperature, "score": winner,
                      "accuracy": result["acceptedAccuracy"], "coverage": result["coverage"],
                      "unsupported": result["trainedUnsupportedFalseAcceptance"],
                      "unfamiliarControls": result["unfamiliarFalseAcceptance"]}), flush=True)


def freeze(args):
    candidate, output = args.candidate, args.out
    report = read_json(candidate / "report.json")
    config = read_json(candidate / "calibration.json")
    if (config["activation"] != "WITHHELD" or config["candidate"] != report["candidate"]
            or config["weightsSha256"] != hash_file(candidate / "checkpoint.safetensors")
            or config["manifestSha256"] != report["manifestSha256"]):
        raise ValueError("Candidate files disagree")
    output.mkdir(parents=True, exist_ok=False)
    for filename in ("report.json", "calibration.json", "checkpoint.safetensors"):
        shutil.copyfile(candidate / filename, output / filename)
    files = Path(__file__).parent
    for filename in ("multiclass_corpus.py", "multiclass_train.py", "multiclass_evaluate.py", "uv.lock", "pyproject.toml"):
        shutil.copyfile(files / filename, output / filename)
    write_json(output / "receipt.json", {
        "activation": "WITHHELD", "selectedModel": report["candidate"], "classes": report["classes"],
        "corpusSha256": report["manifestSha256"], "sourceCommit": report["sourceCommit"],
        "files": {p.name: hash_file(p) for p in sorted(output.iterdir())},
    })
    print(f"{output.resolve()} receipt SHA-256 {hash_file(output / 'receipt.json')}")


def protected_manifest(args):
    """Run only when the evaluator has been explicitly authorized for both folders."""
    manifest = read_json(args.development_manifest)
    development = manifest["rows"]
    quarantine = read_json(args.development_manifest.with_name("quarantine.json"))
    development = development + [r for r in quarantine if "sha256" in r]
    exact = {r["sha256"] for r in development}
    pixels = {r["pixel"] for r in development}
    index = HashIndex()
    for i, row in enumerate(development):
        index.add(row["dhash"], i)
    withheld = []
    seen, seen_pixels, seen_hashes = {}, {}, HashIndex()
    duplicate_links, leakage = Counter(), Counter()
    for source, folder in (("dataset-1", args.dataset_1), ("dataset-2", args.dataset_2)):
        root = folder.resolve(strict=True)
        for directory in sorted(root.iterdir()):
            if not directory.is_dir() or directory.is_symlink():
                continue
            for path in sorted(directory.iterdir()):
                if not path.is_file() or path.suffix.casefold() not in EXTENSIONS:
                    continue
                data = checked_path(path, root).read_bytes()
                digest, facts = hash_bytes(data), fingerprint(decode(data))
                crop_hits = index.matches(facts["dhash"]) | index.matches(facts["mirror"])
                similar = any(max(abs(a-b) for a, b in zip(facts["colour"], development[j]["colour"])) <= 18
                              for j in crop_hits)
                if digest in exact or facts["pixel"] in pixels or similar:
                    leakage[source] += 1
                    continue
                if digest in seen or facts["pixel"] in seen_pixels:
                    duplicate_links["exactOrPixel"] += 1
                    prior = seen.get(digest, seen_pixels.get(facts["pixel"]))
                    if withheld[prior]["label"] != label(directory.name):
                        duplicate_links["conflictingLabel"] += 1
                    continue
                related = seen_hashes.matches(facts["dhash"]) | seen_hashes.matches(facts["mirror"])
                if any(max(abs(a-b) for a, b in zip(facts["colour"], withheld[j]["colour"])) <= 18 for j in related):
                    duplicate_links["perceptualReview"] += 1
                seen[digest] = seen_pixels[facts["pixel"]] = len(withheld)
                seen_hashes.add(facts["dhash"], len(withheld))
                withheld.append({"file": path.relative_to(root).as_posix(), "source": source,
                                 "sha256": digest, "label": label(directory.name), "colour": facts["colour"]})
    counts = Counter(r["source"] for r in withheld)
    if not all(counts.get(key) for key in ("dataset-1", "dataset-2")):
        raise ValueError("Both protected source manifests must contain readable, eligible images")
    write_json(args.out, {"status": "REVIEW_REQUIRED" if leakage or duplicate_links else "READY",
                          "developmentManifestSha256": hash_file(args.development_manifest), "counts": counts,
                          "developmentOverlap": leakage, "testDuplicateLinks": duplicate_links, "rows": withheld})
    print(json.dumps({"counts": counts, "developmentOverlap": leakage, "testDuplicateLinks": duplicate_links,
                      "manifestSha256": hash_file(args.out)}))


def read_reviewed_test(path, digest, corpus_digest, *, dataset1_only=False):
    data = read_json(path)
    if (hash_file(path) != digest or data.get("status") != "READY"
            or data.get("developmentManifestSha256") != corpus_digest):
        raise ValueError("A reviewed, leakage-cleared manifest for this corpus is required")
    if dataset1_only:
        review = data.get("review", {})
        counts = Counter(r["source"] for r in data["rows"])
        if (set(counts) != {"dataset-1"} or counts != data.get("counts")
                or review.get("reviewer") != "Omar Elnamla" or not review.get("approvalRecord")
                or not review.get("approvedProposalSha256")):
            raise ValueError("Dataset 1 scoring requires Omar Elnamla's recorded review and a Dataset 1-only manifest")
    return data


def read_paired_baseline(path, digest, count):
    baseline = read_json(path)
    if (baseline["testManifestSha256"] != digest or len(baseline["applicationCorrect"]) != count
            or any(type(flag) is not bool for flag in baseline["applicationCorrect"])):
        raise ValueError("Approved paired baseline must agree with the audited test manifest")
    return baseline.get("method", "baseline"), np.array(baseline["applicationCorrect"], dtype=bool)


def paired_result(correct, peer, known):
    wins = int((known & correct & ~peer).sum())
    losses = int((known & peer & ~correct).sum())
    p_value = float(binomtest(wins, wins + losses).pvalue) if wins + losses else 1.
    return {"scope": "same supported known photos", "n": int(known.sum()),
            "baselineKnownCorrect": int((known & peer).sum()),
            "wins": wins, "losses": losses, "twoSidedMcNemarExactP": p_value,
            "significantImprovement": wins > losses and p_value < .05}


def score_protected(args):
    receipt = read_json(args.bundle / "receipt.json")
    if hash_file(args.bundle / "receipt.json") != args.receipt_sha256:
        raise ValueError("Frozen receipt checksum differs")
    for filename, digest in receipt["files"].items():
        if hash_file(args.bundle / filename) != digest:
            raise ValueError(f"Frozen file mismatch: {filename}")
    config = read_json(args.bundle / "calibration.json")
    report = read_json(args.bundle / "report.json")
    device = torch.device(args.device)
    if (config["inferenceDeviceType"] != device.type
            or any(version(key) != expected for key, expected in config["runtime"].items())):
        raise ValueError("Protected scoring must use the frozen package versions and inference precision")
    dataset1_only = args.dataset_2 is None
    data = read_reviewed_test(args.test_manifest, args.test_manifest_sha256, receipt["corpusSha256"],
                              dataset1_only=dataset1_only)
    folders = {"dataset-1": args.dataset_1.resolve(strict=True)}
    if not dataset1_only:
        folders["dataset-2"] = args.dataset_2.resolve(strict=True)
    classes = report["classes"]
    mapping = {name: i for i, name in enumerate(classes)}
    targets, logits, features, timings = [], [], [], []
    source_ids = []
    rows = data["rows"]
    baseline_paths = ([args.baseline_predictions] if args.baseline_predictions else []) + list(
        getattr(args, "additional_baselines", ()))
    baselines = dict(read_paired_baseline(path, args.test_manifest_sha256, len(rows)) for path in baseline_paths)
    if len(baseline_paths) != len(baselines):
        raise ValueError("Paired baseline methods must be distinct")
    if dataset1_only and set(baselines) != {"phase5-cnn-gate-v3", "colour-texture"}:
        raise ValueError("This benchmark requires the two approved Phase 6 paired baselines")
    model = model_from(args.bundle / "checkpoint.safetensors", report, device)
    with torch.inference_mode():
        sync = torch.cuda.synchronize if device.type == "cuda" else lambda: None
        # End-to-end timing includes decoding and preprocessing, without disk I/O.
        for row in rows:
            root = folders[row["source"]]
            blob = checked_path(root / row["file"], root).read_bytes()
            if hash_bytes(blob) != row["sha256"]:
                raise ValueError("Protected bytes differ from the reviewed manifest")
            sync()
            start = perf_counter()
            x = pixels_to_tensor(model_pixels(decode(blob))[None].copy(), device, model.size)
            with torch.autocast(device.type, enabled=device.type == "cuda"):
                p, f = model(x)
            logits.append(p[0].float().cpu().numpy())
            features.append(torch.nn.functional.normalize(f.float(), dim=1)[0].cpu().numpy())
            sync()
            timings.append((perf_counter() - start) * 1000)
            targets.append(mapping.get(row["label"], -1))
            source_ids.append(row["source"])
    targets, logits, features, source_ids, timings = map(np.array, (targets, logits, features, source_ids, timings))
    predicted, confidence = scores(logits, features, config["temperature"], np.asarray(config["prototypes"]))
    accepted = application_acceptance(predicted, confidence[config["score"]], classes, config["threshold"])
    results = {}
    scopes = tuple(folders) if dataset1_only else (*folders, "combined")
    supported = [i for i, name in enumerate(classes) if name in SUPPORTED]
    for source in scopes:
        part = np.ones(len(rows), dtype=bool) if source == "combined" else source_ids == source
        closed = part & (targets >= 0)
        supported_rows = part & np.isin(targets, supported)
        operational, correct = summary(targets[part], predicted[part], accepted[part], classes)
        duration = timings[part]
        result = {
            "multiclass": evaluate(logits[closed], targets[closed], source_ids[closed], classes) if closed.any() else None,
            "application": operational, "unseenLabels": Counter(row["label"] for row, keep, t in zip(rows, part, targets)
                                                                if keep and t < 0),
            "p50Ms": float(np.percentile(duration, 50)), "p95Ms": float(np.percentile(duration, 95)),
            "sixClassForcedRecognition": rate((supported_rows & (targets == predicted)).sum(), supported_rows.sum()),
        }
        if baselines:
            comparisons = {name: paired_result(correct, peer[part], supported_rows[part])
                           for name, peer in baselines.items()}
            if len(comparisons) == 1:
                result["pairedBaseline"] = next(iter(comparisons.values()))
            else:
                highest = max(value["baselineKnownCorrect"] for value in comparisons.values())
                best = [name for name, value in comparisons.items() if value["baselineKnownCorrect"] == highest]
                result["pairedBaselines"] = comparisons
                result["bestSimpleMethods"] = best
                result["significantImprovementOverBestSimple"] = all(comparisons[name]["significantImprovement"]
                                                                      for name in best)
        results[source] = result
    write_json(args.out, {"activation": "WITHHELD", "candidate": config["candidate"],
                          "candidateWeightsSha256": report["weightsSha256"],
                          "testManifestSha256": args.test_manifest_sha256, "results": results})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    calibration = commands.add_parser("calibrate")
    calibration.add_argument("--candidate", type=Path, required=True)
    calibration.add_argument("--corpus", type=Path, required=True)
    calibration.add_argument("--device", default="cuda")
    calibration.set_defaults(function=calibrate)
    freezing = commands.add_parser("freeze")
    freezing.add_argument("--candidate", type=Path, required=True)
    freezing.add_argument("--out", type=Path, required=True)
    freezing.set_defaults(function=freeze)
    audit = commands.add_parser("audit-protected")
    audit.add_argument("--development-manifest", type=Path, required=True)
    audit.set_defaults(function=protected_manifest)
    score = commands.add_parser("score-protected")
    score.add_argument("--bundle", type=Path, required=True)
    score.add_argument("--receipt-sha256", required=True)
    score.add_argument("--test-manifest", type=Path, required=True)
    score.add_argument("--test-manifest-sha256", required=True)
    score.add_argument("--baseline-predictions", type=Path)
    score.add_argument("--additional-baseline", dest="additional_baselines", action="append", type=Path, default=[])
    score.add_argument("--device", default="cuda")
    score.set_defaults(function=score_protected)
    for command in (audit, score):
        command.add_argument("--authorized", action="store_true", required=True)
        command.add_argument("--dataset-1", type=Path, required=True)
        command.add_argument("--dataset-2", type=Path, required=command is audit)
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if hasattr(args, "out") and args.out.exists():
        parser.error("Use a new output path to preserve the existing receipt")
    if (args.command in {"audit-protected", "score-protected"} and args.dataset_2
            and args.dataset_1.resolve() == args.dataset_2.resolve()):
        parser.error("Supply two distinct protected datasets")
    torch.set_num_threads(4)
    args.function(args)


if __name__ == "__main__":
    main()
