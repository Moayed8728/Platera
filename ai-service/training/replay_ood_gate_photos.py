"""Replay frozen CNN v2 on the previously approved onion/chilli validation pool."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import torch

from ood_gate_review import load_review_gate

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "ai-service/models/cnn-mendeley-known-v1"
REVIEW = ROOT / "docs/evaluation/images/cnn-mendeley-known-v1"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unknown", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new report path")
    approval = json.loads((MODEL / "rejection-approval.json").read_bytes())
    rows = json.loads((args.unknown / "membership.json").read_bytes())
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    groups = {row["provisionalGroup"] for row in rows}
    if (digest != approval["unknownManifestSha256"] or len(rows) != 1771 or len(groups) != 1333
            or len({row["sha256"] for row in rows}) != len(rows)
            or {row["sourceClass"] for row in rows} != {"Onion", "Chilli"}):
        raise ValueError("The approved validation membership changed")
    torch.set_num_threads(2)
    model = load_review_gate(REVIEW, MODEL)
    root = args.unknown.resolve()
    accepted_groups, accepted_classes = set(), Counter()
    for row in rows:
        path = (root / row["file"]).resolve()
        if not path.is_relative_to(root) or path.stat().st_size > 5 * 1024 * 1024 or row["label"] != "unknown":
            raise ValueError("Invalid approved image metadata")
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != row["sha256"]:
            raise ValueError("Image checksum changed")
        result = model.predict(payload)
        if result.label is not None:
            accepted_groups.add(row["provisionalGroup"])
            accepted_classes[row["sourceClass"]] += 1
    rate = len(accepted_groups) / len(groups)
    cap = approval["maxGroupFalseAcceptance"]
    report = {
        "status": "EXPOSED_VALIDATION_REPLAY", "modelVersion": model.parameters["version"],
        "checkpointSha256": model.parameters["checkpointSha256"], "unknownManifestSha256": digest,
        "images": len(rows), "acceptedImages": sum(accepted_classes.values()),
        "acceptedImagesBySource": dict(accepted_classes), "groups": len(groups),
        "acceptedGroups": len(accepted_groups), "groupFalseAcceptance": rate, "cap": cap,
        "passedCap": rate <= cap, "protectedKnownTestScored": False, "protectedOodScored": False,
        "thresholdChanged": False, "device": "cpu",
    }
    output = json.dumps(report, indent=2) + "\n"
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(output)
    print(output, end="")


if __name__ == "__main__":
    main()
