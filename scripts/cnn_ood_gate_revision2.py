"""Replay the fixed revision-2 confidence floor on exposed development data."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch

from cnn_ood_gate_development import (
    OodGate, CameraClassifier, decode, exposed, generated_image, known_metrics, load,
    png, regression_rows, save, synthetic_rows, unknown_metrics, ROOT, SEED,
)

VERSION = "cog-006-ood-gate-v2"
CONFIDENCE_FLOOR = 0.995
FROZEN_GATE = "61061cbd78c61ec5a1f4a65abd0ec0f2661636393f66b2e7da311c9017935896"


def replay(gate, rows):
    scores, indices, labels = [], [], []
    batch = []

    def append_batch():
        features, top, confidence = gate.features(torch.stack(batch))
        scores.extend(np.where(confidence >= CONFIDENCE_FLOOR, gate.scores(features), -np.inf))
        indices.extend(top)

    for tensor, label in rows:
        batch.append(tensor)
        labels.append(label)
        if len(batch) == 64:
            append_batch()
            batch.clear()
    if batch:
        append_batch()
    return scores, indices, labels


def run(partition, images, out):
    start = time.perf_counter()
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    base = ROOT / "docs/evaluation/images/cnn-mendeley-known-v1"
    gate_bytes = (base / "ood-gate-v1.json").read_bytes()
    if hashlib.sha256(gate_bytes).hexdigest() != FROZEN_GATE:
        raise ValueError("Frozen development gate changed")
    parameters = json.loads(gate_bytes)
    model = CameraClassifier.load(exposed.MODEL, "cpu")
    if hashlib.sha256((exposed.MODEL / "cnn.pt").read_bytes()).hexdigest() != parameters["checkpointSha256"]:
        raise ValueError("Frozen CNN checkpoint changed")
    gate = OodGate(model, {**parameters, "version": VERSION, "confidenceFloor": CONFIDENCE_FLOOR})
    known, evidence, _ = load(partition, images)
    results = replay(gate, ((decode((images / row["file"]).read_bytes()), row["label"]) for row in known["validation"]))
    validation = known_metrics(*results, gate)
    audit = {}
    scores, _, labels = replay(gate, synthetic_rows("development", audit, set()))
    threshold = gate.parameters["threshold"]
    development = unknown_metrics(scores, labels, threshold)
    scores, _, labels = replay(gate, regression_rows())
    regression = unknown_metrics(scores, labels, threshold)
    known_scores, _, _ = results
    example_index = next((i for i, score in enumerate(known_scores) if score > threshold), None)
    if example_index is None:
        example_index = 0
    accepted_previously = known_scores[example_index] > threshold
    known_payload = (images / known["validation"][example_index]["file"]).read_bytes()
    unknown_payload = png(generated_image("sensor", np.random.default_rng([SEED, 0, 350])))

    known_prediction, unknown_prediction = (gate.predict(payload) for payload in (known_payload, unknown_payload))
    if ((known_prediction.label is not None) != accepted_previously or unknown_prediction.label is not None
            or any(model.predict(payload).label is not None for payload in (known_payload, unknown_payload))):
        raise AssertionError("CPU byte inference did not preserve the replay or default guard")
    totals = validation["totals"]
    check = {
        "knownCoverageAboveOld": totals["accepted"] > 360,
        "knownAcceptedAccuracyAtLeast99Percent": (totals["acceptedAccuracy"] or 0) >= 0.99,
        "eachProceduralFamilyAtMostFiveGroups": all(row["acceptedGroups"] <= 5 for row in development.values()),
        "exposedProbeBelowOld": sum(row["acceptedImages"] for row in regression.values()) < 275,
        "exposedNoiseAtMostFive": regression["pixel noise"]["acceptedImages"] <= 5,
    }
    report = {
        "version": VERSION, "status": "EXPOSED_DEVELOPMENT_REPLAY", "developmentScreenPassed": all(check.values()),
        "screen": check, "confidenceFloor": CONFIDENCE_FLOOR, "frozenGateSha256": FROZEN_GATE,
        "checkpointSha256": parameters["checkpointSha256"], "knownManifest": evidence,
        "knownValidation": validation, "proceduralData": audit, "unknownDevelopment": development,
        "exposedRegression": regression, "defaultGuardStillAbstains": True,
        "cpuByteInference": {"known": known_prediction.outcome, "unknown": unknown_prediction.outcome},
        "protectedKnownTestScored": False, "protectedOodScored": False,
        "elapsedSeconds": round(time.perf_counter() - start, 2),
    }
    save(out, report)
    print(json.dumps({"known": totals, "development": development, "regression": regression, "screen": check}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("partition", "images", "out"):
        parser.add_argument("--" + argument, type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new output file")
    run(args.partition, args.images, args.out)
