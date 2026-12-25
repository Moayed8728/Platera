"""Verify the committed ANN/DNN and CNN evidence without training, images or the held-out test (EVAL-002).

Standard library only. Recomputes checksums, split hashes, metrics from confusion counts and rejection rates, and checks
that every report says the protected sets were not scored.

    python scripts/verify_model_evidence.py [--out <new file>.json]
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation_data as ed  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "ai-service" / "models"
REVIEW = ROOT / "ai-service" / "review" / "evidence"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(first, second):
    return math.isclose(first, second, abs_tol=1e-9)


def wilson(successes, total, z=1.959963984540054):
    rate = successes / total
    centre = (rate + z * z / (2 * total)) / (1 + z * z / total)
    margin = z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return [centre - margin, centre + margin]


def class_metrics(confusion, classes):
    """Accuracy and macro F1 from {gold: {predicted: count}}."""
    total = sum(sum(row.values()) for row in confusion.values())
    scores = []
    for label in classes:
        hit = confusion[label][label]
        predicted = sum(row[label] for row in confusion.values())
        support = sum(confusion[label].values())
        scores.append(2 * hit / (predicted + support) if predicted + support else 0.0)
    return sum(confusion[label][label] for label in classes) / total, sum(scores) / len(scores)


def matching_checks():
    folder = MODELS / "matching-v0.1" / "experiment"
    manifest, report = load(folder / "manifest.json"), load(folder / "report.json")
    splits = load(ed.DEFAULT_DIR / "splits.json")["splits"]
    yield "matching: report checksum", sha(folder / "report.json") == manifest["reportSha256"]
    for name, entry in manifest["models"].items():
        yield f"matching: {name} export checksum", sha(folder / entry["json"]) == entry["sha256"]
        yield f"matching: {name} checkpoint checksum", sha(folder / entry["checkpoint"]) == entry["checkpointSha256"]
    yield "matching: trained on the frozen v0.2 splits", report["splitSha256"] == {
        name: splits[name]["sha256"] for name in ed.SPLITS}
    yield "matching: train and validation pair files unchanged", all(
        sha(ed.DEFAULT_DIR / f"pairs-{name}.jsonl") == value for name, value in report["pairFileSha256"].items())
    yield "matching: test pairs were not a training input", set(report["pairFileSha256"]) == {"train", "validation"}
    yield "matching: test not scored", report["testScored"] is False
    yield "matching: production withheld", manifest["productionActivation"].startswith("WITHHELD")


def cnn_checks():
    folder = MODELS / "cnn-mendeley-known-v1"
    names = ("manifest", "validation-manifest", "report", "rejection-approval", "rejection-validation",
             "rejection-cpu-replay", "inference", "known-baselines")
    base, candidate, report, approval, calibration, replay, inference, baselines = (
        load(folder / f"{name}.json") for name in names)
    audit = load(REVIEW / "cnn-local-audit-v1.json")["partitionProposal"]["splits"]
    unknown = load(REVIEW / "cnn-unknown-validation-review-v1.json")
    classes = base["classes"]
    weights = sha(folder / "cnn.pt")
    yield "cnn: one checkpoint in every record", {weights} == {
        row["checkpointSha256"] for row in (base, candidate, approval, calibration, inference)}
    yield "cnn: candidate names the committed calibration", (
        sha(folder / "rejection-validation.json") == candidate["calibrationEvidenceSha256"])
    yield "cnn: candidate names the committed CPU replay", (
        sha(folder / "rejection-cpu-replay.json") == candidate["cpuReplayEvidenceSha256"])
    yield "cnn: splits match the audited proposal", all(
        report["splitSha256"][name] == audit[name]["sha256"]
        and report["splitClassCounts"][name] == audit[name]["byClass"] for name in ed.SPLITS)
    yield "cnn: approval, calibration and audit name the same known validation set", {
        audit["validation"]["sha256"]} == {approval["knownValidationSha256"], calibration["knownValidationSha256"]}
    yield "cnn: approval, calibration and audit name the same unknown pool", {
        unknown["manifestSha256"]} == {approval["unknownManifestSha256"], calibration["unknownManifestSha256"]}
    metrics = report["metrics"]["validation"]
    accuracy, macro = class_metrics(metrics["confusion"], classes)
    yield "cnn: accuracy and macro F1 follow from the confusion matrix", (
        close(accuracy, metrics["accuracy"]) and close(macro, metrics["macroF1"]))
    yield "cnn: confusion rows match the validation class counts", all(
        sum(metrics["confusion"][label].values()) == audit["validation"]["byClass"][label] for label in classes)
    yield "cnn: best epoch has the lowest validation loss", report["bestEpoch"] == min(
        report["trainingCurve"], key=lambda row: row["validationLoss"])["epoch"]
    yield "cnn: baselines used the same train and validation sets", all(
        baselines["hashes"][name] == audit[name]["sha256"] for name in ("train", "validation"))
    same = ("threshold", "knownCorrectAccepted", "knownIncorrectAccepted", "unknownGroups", "unknownGroupsAccepted")
    yield "cnn: CPU replay equals the calibration", all(calibration[key] == replay[key] for key in same)
    yield "cnn: rejection rate is within the approved cap", (
        close(calibration["unknownGroupsAccepted"] / calibration["unknownGroups"],
              calibration["empiricalGroupFalseAcceptance"])
        and calibration["empiricalGroupFalseAcceptance"] <= approval["maxGroupFalseAcceptance"])
    yield "cnn: protected test and OOD sets not scored", all(
        row["testScored"] is False and row["oodScored"] is False
        for row in (report, calibration, replay, inference, baselines))
    yield "cnn: production withheld", all(row["productionActivation"].startswith("WITHHELD") for row in (base, candidate))


def analysis():
    calibration = load(MODELS / "cnn-mendeley-known-v1" / "rejection-validation.json")
    accepted, groups = calibration["unknownGroupsAccepted"], calibration["unknownGroups"]
    known, total = calibration["knownCorrectAccepted"], calibration["knownExamples"]
    return {"unknownGroupFalseAcceptance": {"accepted": accepted, "groups": groups, "rate": accepted / groups,
                                            "wilson95": wilson(accepted, groups)},
            "knownAccepted": {"accepted": known, "images": total, "rate": known / total, "wilson95": wilson(known, total)},
            "caution": "The threshold was chosen on these same images, so both intervals are optimistic."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.out and args.out.exists():
        parser.error("Refusing to overwrite evidence")
    checks = {name: bool(passed) for group in (matching_checks, cnn_checks) for name, passed in group()}
    result = {"protocol": "eval-002-model-evidence-check-v1", "passed": sum(checks.values()), "total": len(checks),
              "checks": checks, "analysis": analysis(),
              "notVerified": "Image files and split membership lists are outside Git, so image checksums, grouping and the "
                             "calibration scores themselves were not recomputed."}
    text = ed.render(result)
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
