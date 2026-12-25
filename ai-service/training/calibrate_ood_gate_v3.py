"""One frozen photo-calibration operation for CNN gate revision 3."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from cnn_ood_gate_development import known_metrics, load, png, generated_image, regression_rows, save, synthetic_rows, unknown_metrics, SEED
from cnn import decode
from ood_gate import OodGate
from ood_gate_review import load_review_gate

REVIEW = ROOT / "docs/evaluation/images/cnn-mendeley-known-v1"
MODEL = ROOT / "ai-service/models/cnn-mendeley-known-v1"
VERSION = "cog-006-ood-gate-v3"


def calibrate_floor(group_scores, cap=0.05):
    values = sorted(group_scores, reverse=True)
    if not values or not all(math.isfinite(value) and -1 <= value <= 1 for value in values):
        raise ValueError("Bounded nonempty calibration scores required")
    allowed = math.floor(len(values) * cap)
    if not 0 <= allowed < len(values):
        raise ValueError("Invalid calibration cap")
    floor = float(np.nextafter(np.float32(values[allowed]), np.float32(math.inf)))
    return max(0.995, floor)


def image_features(gate, tensor):
    features, top, confidence = gate.features(tensor.unsqueeze(0))
    return float(gate.scores(features)[0]), int(top[0]), float(confidence[0])


def replay(gate, rows):
    scores, top, labels = [], [], []
    for tensor, label in rows:
        score, index, confidence = image_features(gate, tensor)
        accepted = confidence >= gate.parameters["confidenceFloor"]
        scores.append(score if accepted else -math.inf)
        top.append(index)
        labels.append(label)
    return scores, top, labels


def run(args):
    start = time.perf_counter()
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    old = load_review_gate(REVIEW, MODEL)
    approval = json.loads((MODEL / "rejection-approval.json").read_bytes())
    rows = json.loads((args.unknown / "membership.json").read_bytes())
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    groups = defaultdict(lambda: -1.0)
    root, seen = args.unknown.resolve(), set()
    if digest != approval["unknownManifestSha256"] or len(rows) != 1771:
        raise ValueError("The approved calibration membership changed")
    scores_and_labels = []
    for row in rows:
        path = (root / row["file"]).resolve()
        if (not path.is_relative_to(root) or path.stat().st_size > 5 * 1024 * 1024
                or row["sha256"] in seen or row["label"] != "unknown"
                or row["sourceClass"] not in {"Onion", "Chilli"} or not row["provisionalGroup"]):
            raise ValueError("Invalid calibration member")
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != row["sha256"]:
            raise ValueError("Calibration image checksum changed")
        seen.add(row["sha256"])
        structural_score, _, probability = image_features(old, decode(payload))
        effective = probability if structural_score > old.parameters["threshold"] else -1.0
        groups[row["provisionalGroup"]] = max(groups[row["provisionalGroup"]], effective)
        scores_and_labels.append((effective, row["sourceClass"]))
    if len(groups) != 1333:
        raise ValueError("Calibration group count changed")
    floor = calibrate_floor(list(groups.values()), approval["maxGroupFalseAcceptance"])
    parameters = {**old.parameters, "version": VERSION, "confidenceFloor": floor}
    args.out.mkdir()
    save(args.out / "gate.json", parameters)
    gate = OodGate(old.model, json.loads((args.out / "gate.json").read_bytes()))
    accepted_groups = sum(score >= floor for score in groups.values())
    known, metadata, _ = load(args.partition, args.images)
    if seen & {row["imageId"] for split in ("train", "validation") for row in known[split]}:
        raise ValueError("Known and calibration files overlap")
    results = replay(gate, ((decode((args.images / row["file"]).read_bytes()), row["label"])
                            for row in known["validation"]))
    validation = known_metrics(*results, gate)
    audit = {}
    scores, _, labels = replay(gate, synthetic_rows("development", audit, set()))
    development = unknown_metrics(scores, labels, gate.parameters["threshold"])
    scores, _, labels = replay(gate, regression_rows())
    regression = unknown_metrics(scores, labels, gate.parameters["threshold"])
    totals = validation["totals"]
    screen = {
        "knownCoverageAboveOld": totals["accepted"] > 360,
        "knownAcceptedAccuracyAtLeast99Percent": (totals["acceptedAccuracy"] or 0) >= 0.99,
        "photographicCalibrationWithinCap": accepted_groups / len(groups) <= approval["maxGroupFalseAcceptance"],
        "eachProceduralFamilyAtMostFiveGroups": all(row["acceptedGroups"] <= 5 for row in development.values()),
        "exposedProbeBelowOld": sum(row["acceptedImages"] for row in regression.values()) < 275,
        "exposedNoiseAtMostFive": regression["pixel noise"]["acceptedImages"] <= 5,
    }
    index = next((i for i, score in enumerate(results[0]) if score > gate.parameters["threshold"]), 0)
    known_payload = (args.images / known["validation"][index]["file"]).read_bytes()
    unknown_payload = png(generated_image("sensor", np.random.default_rng([SEED, 0, 350])))
    outcomes = [gate.predict(payload) for payload in (known_payload, unknown_payload)]
    if ((outcomes[0].label is not None) != (results[0][index] > gate.parameters["threshold"])
            or outcomes[1].label is not None
            or any(old.model.predict(payload).label is not None for payload in (known_payload, unknown_payload))):
        raise AssertionError("CPU inference and default abstention checks failed")
    report = {
        "version": VERSION, "status": "EXPOSED_VALIDATION_CALIBRATION", "developmentScreenPassed": all(screen.values()),
        "screen": screen, "confidenceFloor": floor, "knownValidation": validation,
        "unknownCalibration": {"images": len(rows), "groups": len(groups), "acceptedGroups": accepted_groups,
                               "groupFalseAcceptance": accepted_groups / len(groups),
                               "acceptedImages": sum(score >= floor for score, _ in scores_and_labels)},
        "unknownDevelopment": development, "exposedRegression": regression, "proceduralData": audit,
        "knownManifest": metadata, "unknownManifestSha256": digest,
        "checkpointSha256": parameters["checkpointSha256"],
        "gateSha256": hashlib.sha256((args.out / "gate.json").read_bytes()).hexdigest(),
        "v2ReviewManifestSha256": hashlib.sha256((REVIEW / "ood-gate-v2-review-manifest.json").read_bytes()).hexdigest(),
        "cpuByteInference": [item.outcome for item in outcomes],
        "defaultGuardStillAbstains": True, "protectedKnownTestScored": False, "protectedOodScored": False,
        "productionActivation": "WITHHELD", "elapsedSeconds": round(time.perf_counter() - start, 2),
        "environment": {"torch": torch.__version__, "numpy": np.__version__, "device": "cpu", "threads": 2},
    }
    save(args.out / "report.json", report)
    print(json.dumps({"known": totals, "calibration": report["unknownCalibration"], "floor": floor, "screen": screen}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("unknown", "partition", "images", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a fresh output directory")
    run(args)
