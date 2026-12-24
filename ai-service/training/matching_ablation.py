"""Validation-only v0.2 ablation. Original checkpoints stay in their own directory."""

import argparse
import hashlib
import json
from pathlib import Path
import platform

import torch

from train_matching import ARCHITECTURES, CONFIG, ROOT, SEED, ensure_disjoint, load_split, matrix, metrics, train_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data = ROOT / "docs/evaluation/matching/v0.2"
    manifest = json.loads((data / "splits.json").read_text(encoding="utf-8"))
    train, validation = (load_split(data, manifest, split) for split in ("train", "validation"))
    ensure_disjoint(train, validation)
    args.out.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(CONFIG["threads"])
    train_values, validation_values = matrix(train), matrix(validation)
    mean, scale = train_values.mean(axis=0), train_values.std(axis=0)
    scale[scale < 1e-6] = 1.0
    train_values, validation_values = (torch.tensor((values - mean) / scale)
                                       for values in (train_values, validation_values))
    y_train, y_validation = (torch.tensor([row["label"] for row in rows], dtype=torch.float32)
                             for rows in (train, validation))
    variants = (("reference", False, CONFIG["weightDecay"]), ("relational-only", True, CONFIG["weightDecay"]),
                ("stronger-l2", False, .01))
    report = {"protocol": "matching-v0.2-preliminary-ablation-v1", "testScored": False,
              "platform": platform.platform(), "torch": torch.__version__, "config": CONFIG,
              "variantDefinition": "Relational-only zeroes the 512 standardized hashed-token features; architecture held fixed.",
              "splitHashes": {split: manifest["splits"][split]["sha256"] for split in ("train", "validation")},
              "sourceHashes": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in (Path(__file__), Path(__file__).with_name("train_matching.py"),
                                            ROOT / "ai-service/app/matching.py")}, "runs": []}
    for variant, mask, decay in variants:
        x_train, x_validation = train_values.clone(), validation_values.clone()
        if mask:
            x_train[:, 11:] = 0
            x_validation[:, 11:] = 0
        for seed in (SEED, SEED + 1, SEED + 2):
            for model, hidden in ARCHITECTURES.items():
                name = f"{variant}-{seed}-{model}"
                _, details, scores = train_model(name, hidden, x_train, y_train, x_validation, y_validation,
                                                  args.out, seed=seed, weight_decay=decay)
                pair = metrics(validation, scores, details["threshold"])["pair"]
                report["runs"].append({"variant": variant, "seed": seed, "model": model, "weightDecay": decay,
                                       "validationPair": pair, **details})
                print(f"{name}: F1={pair['f1']:.4f}", flush=True)
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
