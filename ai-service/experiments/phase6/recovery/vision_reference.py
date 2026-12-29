"""Compare frozen Phase 6 references on the new public pilot partition."""
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import torch

from splits import hash_file, write_json
from vision import CLASSES, UNKNOWN, evaluate
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from predict import verified_bundle, vision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--partition", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(4)
    partition = json.loads(args.partition.read_bytes())
    if partition["sourceManifestSha256"] != hash_file(args.source / "manifest.json"):
        raise ValueError("Pilot partition/source mismatch")
    rows = [row for row in partition["rows"] if row["split"] == "benchmark"]
    verified_bundle(args.bundle)
    labels = {name: index for index, name in enumerate(CLASSES)}
    paths = []
    for row in rows:
        path = (args.source / row["file"]).resolve()
        if not path.is_relative_to(args.source.resolve()) or hash_file(path) != row["sha256"]:
            raise ValueError("Pilot photo mismatch")
        paths.append(path)
    report = {}
    for method in ("colour-texture", "custom-improved", "mobilenetv3", "efficientnet-b0"):
        runner = vision(SimpleNamespace(method=method, device="cpu"), args.bundle)
        answers = [runner({"file": path}) for path in paths]
        report[method] = evaluate(np.array([labels.get(item["forced"], UNKNOWN) for item in answers]),
                                  np.array([item["answer"] in labels for item in answers]),
                                  np.array([row["target"] for row in rows]))
        print(method, report[method], flush=True)
    write_json(args.out, {"scope": "Public weak-label pilot only; preserved Phase 6 decision thresholds",
                          "partitionSha256": hash_file(args.partition), "references": report})


if __name__ == "__main__":
    main()
