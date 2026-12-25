"""Benchmark the approved development artifact on CPU validation images only."""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import torch

from cnn import CameraClassifier
from mendeley_development import load
from train_cnn import probabilities


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "images", "model", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Refusing to overwrite existing inference evidence")
    torch.set_num_threads(2)
    grouped, _, classes = load(args.manifest, args.images)
    classifier = CameraClassifier.load(args.model, "cpu")
    if not classifier.rejection_pending or classifier.classes != classes:
        raise ValueError("Expected the uncalibrated six-class development checkpoint")
    sample = grouped["validation"][::24]
    raw_scores = probabilities(classifier.model, sample, args.images, classes, "cpu", 16, classifier.temperature)
    timings, outcomes = [], []
    payloads = [(args.images / row["file"]).read_bytes() for row in sample]
    for payload in payloads[:5]:
        classifier.predict(payload)
    for payload in payloads:
        start = perf_counter_ns()
        response = classifier.predict(payload)
        timings.append((perf_counter_ns() - start) / 1_000_000)
        outcomes.append(response.outcome)
        if response.label is not None or not response.requires_confirmation:
            raise ValueError("Uncalibrated checkpoint must abstain and require confirmation")
    try:
        classifier.predict(b"malformed image")
    except ValueError:
        pass
    else:
        raise ValueError("Malformed image was accepted")
    order = sorted(timings)
    report = {"modelVersion": classifier.version, "validationImages": len(sample), "testScored": False,
              "oodScored": False, "allPendingOutputsUnknown": set(outcomes) == {"UNKNOWN"},
              "malformedRejected": True, "cpuThreads": 2, "cpuP50Ms": median(order),
              "cpuP95Ms": order[int((len(order) - 1) * .95)],
              "maxRawConfidence": max(max(scores) for scores in raw_scores),
              "developmentArgmaxCorrect": sum(classes[max(range(len(scores)), key=scores.__getitem__)] == row["label"]
                                              for row, scores in zip(sample, raw_scores, strict=True)),
              "checkpointSha256": hashlib.sha256((args.model / "cnn.pt").read_bytes()).hexdigest()}
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
