"""Replay the validation candidate through single-image CPU inference, with test sealed."""

import argparse
import hashlib
import json
from pathlib import Path

import torch

from cnn import CameraClassifier
from mendeley_development import APPROVED_SPLITS, CLASSES, load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("known-manifest", "known-images", "unknown", "model", "calibration", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    candidate_path = args.model / "validation-manifest.json"
    if args.out.exists() or candidate_path.exists():
        parser.error("Choose fresh output paths")
    evidence = json.loads(args.calibration.read_text(encoding="utf-8"))
    unknown = json.loads((args.unknown / "membership.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(json.dumps(unknown, sort_keys=True).encode()).hexdigest()
    base = json.loads((args.model / "manifest.json").read_text(encoding="utf-8"))
    if (evidence.get("outcome") != "CALIBRATED_VALIDATION_CANDIDATE" or evidence.get("testScored") is not False
            or evidence.get("oodScored") is not False or evidence.get("unknownManifestSha256") != digest
            or evidence.get("knownValidationSha256") != APPROVED_SPLITS["validation"][1]
            or evidence.get("checkpointSha256") != base["checkpointSha256"]):
        raise ValueError("Calibration evidence does not match the approved validation inputs")
    torch.set_num_threads(2)
    frozen = CameraClassifier.load(args.model, "cpu")
    if frozen.classes != CLASSES or not frozen.rejection_pending:
        raise ValueError("Expected the original frozen uncalibrated checkpoint")
    known, _, _ = load(args.known_manifest, args.known_images)
    version = "mendeley-v1-validation-candidate-v1"
    model = CameraClassifier(frozen.model, frozen.classes, evidence["threshold"], version, "cpu", frozen.temperature)
    correct = wrong = unknown_accepted = 0
    for row in known["validation"]:
        result = model.predict((args.known_images / row["file"]).read_bytes())
        if result.label is not None:
            if not result.requires_confirmation:
                raise ValueError("A prediction must require confirmation")
            correct += result.label == row["label"]
            wrong += result.label != row["label"]
    root = args.unknown.resolve()
    seen, all_groups, accepted_groups = set(), set(), set()
    for row in unknown:
        path = (root / row["file"]).resolve()
        key, group = row["sha256"], row["provisionalGroup"]
        if (not path.is_relative_to(root) or path.stat().st_size > 5 * 1024 * 1024 or row["label"] != "unknown"
                or key in seen or not group):
            raise ValueError("Unknown membership changed")
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != key:
            raise ValueError("Unknown image failed checksum verification")
        seen.add(key)
        all_groups.add(group)
        result = model.predict(payload)
        if result.label is not None:
            if not result.requires_confirmation:
                raise ValueError("A prediction must require confirmation")
            accepted_groups.add(group)
            unknown_accepted += 1
    group_rate = len(accepted_groups) / len(all_groups)
    report = {"modelVersion": version, "threshold": model.threshold, "knownImages": len(known["validation"]),
              "knownCorrectAccepted": correct, "knownIncorrectAccepted": wrong, "unknownImages": len(seen),
              "unknownImagesAccepted": unknown_accepted, "unknownGroups": len(all_groups),
              "unknownGroupsAccepted": len(accepted_groups), "empiricalGroupFalseAcceptance": group_rate,
              "maxGroupFalseAcceptance": evidence["maxGroupFalseAcceptance"], "testScored": False, "oodScored": False,
              "cpuSingleImageReplay": True, "passedCap": group_rate <= evidence["maxGroupFalseAcceptance"]}
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))
    if not report["passedCap"]:
        raise ValueError("Single-image CPU replay exceeds the approved cap; no candidate manifest written")
    candidate = {**base, "modelVersion": version, "threshold": model.threshold,
                 "rejectionCalibration": "VALIDATION_CANDIDATE", "productionActivation": "WITHHELD",
                 "calibrationEvidenceSha256": hashlib.sha256(args.calibration.read_bytes()).hexdigest(),
                 "cpuReplayEvidenceSha256": hashlib.sha256(args.out.read_bytes()).hexdigest()}
    candidate_path.write_text(json.dumps(candidate, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
