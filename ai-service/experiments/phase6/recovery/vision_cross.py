"""DINOv2 and EfficientNet on an author-disjoint cross-source photo pilot."""
import argparse
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch
from safetensors.torch import load_file, save_file

from infer import load_vision
from splits import SPLITS, counts, group_split, hash_file, validate, write_json
from vision import (CLASSES, MEAN, SEED, STD, UNKNOWN, Photos, calibrate, collect,
                    evaluate, fit, gate_signals, gates, photo_identity)

DINO_REPO = "timm/vit_small_patch14_dinov2.lvd142m"
DINO_REVISION = "4610ca143709d58a633b6397a74412c2c3842454"
IMAGE_SIZE = 224


class DinoVision(torch.nn.Module):
    def __init__(self, path=None):
        super().__init__()
        import timm
        self.transfer = True
        self.backbone = timm.create_model("vit_small_patch14_dinov2.lvd142m",
                                          pretrained=False, num_classes=0, dynamic_img_size=True)
        if path is not None:
            self.backbone.load_state_dict(load_file(str(path)), strict=True)
        self.backbone.requires_grad_(False)
        self.head = torch.nn.Linear(self.backbone.num_features, UNKNOWN + 1)

    def unfreeze_last(self):
        self.backbone.blocks[-1].requires_grad_(True)
        self.backbone.norm.requires_grad_(True)

    def forward(self, images):
        values = self.backbone(images)
        return self.head(values), torch.nn.functional.normalize(values, dim=1)


def photo_rows(commons, previous, new_sources):
    old = json.loads(previous.read_bytes())
    if old["sourceManifestSha256"] != hash_file(commons / "manifest.json"):
        raise ValueError("Previous photo manifest mismatch")
    rows, group_parts, seen, fingerprints, retired_authors = [], {}, set(), [], set()
    for row in old["rows"]:
        author = " ".join(row["author"].casefold().split())
        group_parts[author] = row["split"]
        seen.add(row["sha256"])
        fingerprints.append(int(row["identity"], 16))
        if row["split"] != "benchmark":
            path = checked_photo(commons, row)
            rows.append(row | {"file": str(path), "group": author})
        else:
            retired_authors.add(author)
    # All new photos are screened against the entire previous public pilot.
    # Former holdout authors stay retired, even if they appear under another source.
    for folder in new_sources:
        manifest = json.loads((folder / "manifest.json").read_bytes())
        for item in manifest["files"]:
            author = " ".join(item["author"].casefold().split())
            if not author or item["sha256"] in seen or author in retired_authors:
                continue
            path = checked_photo(folder, item)
            identity = photo_identity(path)
            if any((identity ^ value).bit_count() <= 6 for value in fingerprints):
                continue
            part = group_parts.setdefault(author, group_split("cross-source:" + author))
            rows.append(item | {"file": str(path), "group": author, "split": part, "identity": f"{identity:016x}",
                                "target": CLASSES.index(item["label"]) if item["label"] in CLASSES else UNKNOWN})
            seen.add(item["sha256"])
            fingerprints.append(identity)
    validate(rows)
    return rows


def checked_photo(source, row):
    path = (source / row["file"]).resolve()
    if not path.is_relative_to(source.resolve()) or hash_file(path) != row["sha256"]:
        raise ValueError("Dataset photo digest mismatch")
    return path


def partition_loaders(rows):
    result = {}
    for split in (*SPLITS, "prototypes"):
        members = [row for row in rows if row["split"] == ("train" if split == "prototypes" else split)]
        dataset = Photos(Path(), members, train=split == "train", size=IMAGE_SIZE)
        sampler = None
        if split == "train":
            frequency = Counter(row["target"] for row in members)
            if set(frequency) != set(range(UNKNOWN + 1)):
                raise ValueError("Training requires all six ingredients and unknowns")
            sampler = torch.utils.data.WeightedRandomSampler(
                [1 / frequency[row["target"]] for row in members], len(members))
        result[split] = torch.utils.data.DataLoader(dataset, batch_size=8, sampler=sampler)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--commons", type=Path, required=True)
    p.add_argument("--previous", type=Path, required=True)
    p.add_argument("--new-sources", type=Path, nargs="+", required=True)
    p.add_argument("--dino", type=Path, required=True)
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--pretrained", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--epochs", type=int, default=4, choices=range(3, 9))
    args = p.parse_args()
    torch.set_num_threads(4)
    rows = photo_rows(args.commons, args.previous, args.new_sources)
    families = counts(rows, "label")
    print(families, counts(rows, "source"), flush=True)
    benchmark_rows = [row for row in rows if row["split"] == "benchmark"]
    if not benchmark_rows or {row["target"] == UNKNOWN for row in benchmark_rows} != {True, False}:
        raise ValueError("Cross-source benchmark needs known and unknown photos")
    args.out.mkdir(exist_ok=False, parents=True)
    write_json(args.out / "partition.json", {"rows": rows, "byLabel": families, "bySource": counts(rows, "source"),
               "previousPartitionSha256": hash_file(args.previous),
               "sourceDigests": {source.name: hash_file(source / "manifest.json") for source in [args.commons, *args.new_sources]}})
    loaders = partition_loaders(rows)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    report, saved = {}, {}
    for name, fine_tune in (("dino-frozen", False), ("dino-adapted", True)):
        torch.manual_seed(SEED)
        candidate, curve = fit(DinoVision(args.dino), loaders, device, args.epochs, fine_tune=fine_tune)
        _, vectors, targets = collect(candidate, loaders["prototypes"], device)
        prototypes = torch.nn.functional.normalize(
            torch.stack([vectors[targets == cls].mean(0) for cls in range(UNKNOWN)]), dim=1)
        logits, vectors, labels = collect(candidate, loaders["calibrate"], device)
        guess, signals = gate_signals(logits, vectors, prototypes)
        settings = calibrate(guess, signals, labels.numpy())
        checkpoint = args.out / f"{name}.safetensors"
        save_file({key: value.cpu().contiguous() for key, value in candidate.state_dict().items()}, str(checkpoint))
        report[name] = {"weightsSha256": hash_file(checkpoint), "settings": settings, "curve": curve,
                        "calibration": gates(guess, signals, labels.numpy(), settings)}
        saved[name] = candidate.cpu(), prototypes
    write_json(args.out / "configuration.json", {"architecture": "dinov2-small", "imageSize": IMAGE_SIZE,
               "normalization": [MEAN, STD], "seed": SEED, "device": device, "epochs": args.epochs,
               "pretrained": {"repo": DINO_REPO, "revision": DINO_REVISION, "weightsSha256": hash_file(args.dino)},
               "methods": report, "prototypes": {name: value[1].tolist() for name, value in saved.items()},
               "activation": "WITHHELD"})
    for name, (model, prototypes) in saved.items():
        logits, vectors, targets = collect(model.to(device), loaders["benchmark"], device)
        guess, signals = gate_signals(logits, vectors, prototypes)
        report[name]["benchmark"] = gates(guess, signals, targets.numpy(), report[name]["settings"])
        model.cpu()
        print(name, report[name]["benchmark"], flush=True)
    reference = load_vision(SimpleNamespace(run=args.reference, pretrained=args.pretrained,
                                           method="efficientnet-b0", gate="energy+prototype"))
    result = [reference(Path(row["file"]).read_bytes()) for row in benchmark_rows]
    report["effnet-recovery-reference"] = {"benchmark": {"energy+prototype": evaluate(
        np.array([CLASSES.index(item["forced"]) for item in result]),
        np.array([item["outcome"] != "UNKNOWN" for item in result]),
        np.array([row["target"] for row in benchmark_rows]))}}
    print("effnet-recovery-reference", report["effnet-recovery-reference"], flush=True)
    write_json(args.out / "report.json", {"scope": "Weak-label cross-source comparison; incomplete known-class coverage",
              "counts": families, "bySource": counts(rows, "source"), "methods": report,
              "configurationSha256": hash_file(args.out / "configuration.json")})


if __name__ == "__main__":
    main()
