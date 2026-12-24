"""Fit only a validation rejection threshold after a recorded review of the unknown pool."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import torch

from cnn import CameraClassifier
from mendeley_development import APPROVED_SPLITS, CLASSES, load
from train_cnn import probabilities


def choose_threshold(known, unknown_groups, max_group_false_acceptance):
    """Maximize correct accepts under an empirical source-group false-acceptance cap."""
    if not known or not unknown_groups or not 0 <= max_group_false_acceptance <= 1:
        raise ValueError("Nonempty validation inputs and a bounded acceptance cap are required")
    scores = [score for score, _ in known] + list(unknown_groups.values())
    if any(not math.isfinite(score) or not 0 <= score <= 1 for score in scores):
        raise ValueError("Invalid confidence")
    # The value immediately above each observed score represents every possible acceptance set.
    candidates = sorted({0.0, 1.0, *(math.nextafter(score, math.inf) for score in scores if score < 1)})
    feasible = []
    for threshold in candidates:
        falsely_accepted = sum(score >= threshold for score in unknown_groups.values())
        if falsely_accepted / len(unknown_groups) <= max_group_false_acceptance:
            correct = sum(score >= threshold and matches for score, matches in known)
            incorrect = sum(score >= threshold and not matches for score, matches in known)
            feasible.append((correct, -incorrect, threshold, falsely_accepted))
    if not feasible:
        return {"threshold": None, "outcome": "ABSTAIN_ALL", "unknownGroups": len(unknown_groups)}
    correct, negative_errors, threshold, falsely_accepted = max(feasible)
    return {"threshold": threshold, "outcome": "CALIBRATED_VALIDATION_CANDIDATE", "knownExamples": len(known),
            "knownCorrectAccepted": correct, "knownIncorrectAccepted": -negative_errors,
            "unknownGroups": len(unknown_groups), "unknownGroupsAccepted": falsely_accepted,
            "empiricalGroupFalseAcceptance": falsely_accepted / len(unknown_groups)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("known-manifest", "known-images", "unknown", "model", "approval", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Refusing to overwrite calibration evidence")
    unknown = json.loads((args.unknown / "membership.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(json.dumps(unknown, sort_keys=True).encode()).hexdigest()
    approval = json.loads(args.approval.read_text(encoding="utf-8"))
    checkpoint = hashlib.sha256((args.model / "cnn.pt").read_bytes()).hexdigest()
    if (approval.get("purpose") != "KNOWN_UNKNOWN_VALIDATION_ONLY" or not approval.get("reviewRecord")
            or approval.get("unknownManifestSha256") != digest or approval.get("checkpointSha256") != checkpoint
            or approval.get("knownValidationSha256") != APPROVED_SPLITS["validation"][1]):
        raise ValueError("Approval must identify the reviewed validation data and checkpoint")
    cap = approval.get("maxGroupFalseAcceptance")
    if type(cap) not in (int, float) or not 0 <= cap <= 1:
        raise ValueError("Approval must specify the empirical group false-acceptance cap")
    if not unknown:
        raise ValueError("Unknown validation pool is empty")
    unknown_ids = set()
    for row in unknown:
        key = row["sha256"]
        path = (args.unknown / row["file"]).resolve()
        if (not path.is_relative_to(args.unknown.resolve()) or path.stat().st_size > 5 * 1024 * 1024
                or row["label"] != "unknown" or key in unknown_ids or not row.get("provisionalGroup")
                or hashlib.sha256(path.read_bytes()).hexdigest() != key):
            raise ValueError("Unknown validation file or group differs from the reviewed manifest")
        unknown_ids.add(key)
    known, _, _ = load(args.known_manifest, args.known_images)
    if unknown_ids & {r["imageId"] for split in ("train", "validation") for r in known[split]}:
        raise ValueError("Unknown validation pool overlaps known images")
    model = CameraClassifier.load(args.model, "cpu")
    if model.classes != CLASSES or not model.rejection_pending:
        raise ValueError("Expected the approved six-class checkpoint with pending rejection")
    torch.set_num_threads(2)
    known_prob = probabilities(model.model, known["validation"], args.known_images, CLASSES, "cpu", 16, model.temperature)
    unknown_prob = probabilities(model.model, unknown, args.unknown, CLASSES, "cpu", 16, model.temperature)
    known_scores = [(max(scores), CLASSES[max(range(len(scores)), key=scores.__getitem__)] == row["label"])
                    for row, scores in zip(known["validation"], known_prob, strict=True)]
    groups = {}
    for row, scores in zip(unknown, unknown_prob, strict=True):
        group = row["provisionalGroup"]
        groups[group] = max(groups.get(group, 0), max(scores))
    report = {**choose_threshold(known_scores, groups, cap), "checkpointSha256": checkpoint,
              "unknownManifestSha256": digest, "unknownExamples": len(unknown),
              "knownValidationSha256": APPROVED_SPLITS["validation"][1], "testScored": False,
              "oodScored": False, "reviewRecord": approval["reviewRecord"], "maxGroupFalseAcceptance": cap}
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
