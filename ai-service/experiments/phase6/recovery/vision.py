"""Photo-category pilot with custom CNN, selective transfer and learned OOD."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps
from torchvision import transforms

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from train_vision import ImprovedCNN, PRETRAINED
from vision_data import CLASSES
from splits import SPLITS, counts, hash_file, validate, write_json

SEED = 48301
UNKNOWN = len(CLASSES)
SIZE = 128
MEAN, STD = (.485, .456, .406), (.229, .224, .225)


def photo_identity(path):
    with Image.open(path) as original:
        image = ImageOps.exif_transpose(original).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        pixels = np.asarray(image)
    fingerprint = 0
    for bit in (pixels[:, 1:] > pixels[:, :-1]).ravel():
        fingerprint = (fingerprint << 1) | int(bit)
    return fingerprint


def partition(source):
    rows, seen_bytes, seen_visual = [], set(), []
    manifest = json.loads((source / "manifest.json").read_bytes())
    for row in sorted(manifest["files"], key=lambda item: str(item["sourceId"])):
        file = (source / row["file"]).resolve()
        if not file.is_relative_to(source.resolve()) or hash_file(file) != row["sha256"]:
            raise ValueError("Source image path or checksum mismatch")
        identity = photo_identity(file)
        if row["sha256"] in seen_bytes or any((identity ^ other).bit_count() <= 6 for other in seen_visual):
            continue
        seen_bytes.add(row["sha256"])
        seen_visual.append(identity)
        # An author is held in one partition across known and unknown categories.
        group = "commons-author:" + " ".join(row["author"].casefold().split())
        rows.append(row | {"group": group, "identity": f"{identity:016x}",
                           "target": CLASSES.index(row["label"]) if row["label"] in CLASSES else UNKNOWN})
    assign_groups(rows)
    validate(rows)
    return rows


def assign_groups(rows):
    """Balance label coverage using source metadata, before any fitted predictions."""
    groups = sorted({row["group"] for row in rows})
    group_ids = {name: index for index, name in enumerate(groups)}
    summary = np.zeros((len(groups), UNKNOWN + 1))
    for row in rows:
        summary[group_ids[row["group"]], row["target"]] += 1
    expected = np.array([.55, .15, .15, .15])[:, None] * summary.sum(0)
    rng = np.random.default_rng(SEED)
    best = float("inf")
    for _ in range(512):
        assignment = rng.choice(4, size=len(groups), p=(.55, .15, .15, .15))
        actual = np.stack([summary[assignment == i].sum(0) for i in range(4)])
        penalty = float(((actual - expected) ** 2 / (expected + 1.) ** 2).sum()) + 100 * (actual == 0).sum()
        if penalty < best:
            best, chosen = penalty, assignment
    for row in rows:
        row["split"] = SPLITS[chosen[group_ids[row["group"]]]]


class Photos(torch.utils.data.Dataset):
    def __init__(self, source, rows, train, size=SIZE):
        self.source, self.rows = source, rows
        if train:
            operations = [
                transforms.RandomResizedCrop(size, scale=(.7, 1.), ratio=(.8, 1.25),
                                             interpolation=transforms.InterpolationMode.BICUBIC),
                transforms.RandomHorizontalFlip(), transforms.RandomRotation(12),
                transforms.ColorJitter(.25, .25, .15, .03),
                transforms.RandomApply([transforms.GaussianBlur(3)], .1),
            ]
        else:
            operations = [transforms.Resize(size, interpolation=transforms.InterpolationMode.BICUBIC),
                          transforms.CenterCrop(size)]
        self.transform = transforms.Compose([*operations, transforms.ToTensor(), transforms.Normalize(MEAN, STD)])

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        with Image.open(self.source / row["file"]) as image:
            return self.transform(ImageOps.exif_transpose(image).convert("RGB")), row["target"]


class RecoveryVision(torch.nn.Module):
    def __init__(self, name, bundle, image_size=SIZE):
        super().__init__()
        self.transfer = name != "custom"
        if self.transfer:
            import timm
            from safetensors.torch import load_file
            architecture = PRETRAINED[name][0]
            self.backbone = timm.create_model(architecture, pretrained=False, num_classes=1000)
            self.backbone.load_state_dict(load_file(str(bundle / name / "model.safetensors")))
            self.backbone.reset_classifier(0)
            self.head = torch.nn.Linear(self.backbone.num_features, UNKNOWN + 1)
            self.backbone.requires_grad_(False)
        else:
            self.backbone = ImprovedCNN().features
            if image_size != SIZE:
                self.backbone[-1] = torch.nn.AdaptiveAvgPool2d(1)
            self.head = torch.nn.Sequential(torch.nn.Dropout(.2), torch.nn.Linear(128, UNKNOWN + 1))

    def unfreeze_last(self):
        self.backbone.blocks[-1].requires_grad_(True)
        self.backbone.conv_head.requires_grad_(True)

    def forward(self, images):
        if self.transfer:
            values = self.backbone.forward_features(images).mean(dim=(-1, -2))
        else:
            values = self.backbone(images).flatten(1)
        return self.head(values), torch.nn.functional.normalize(values, dim=1)


def collect(model, loader, device):
    model.eval()
    logits, vectors, targets = [], [], []
    with torch.inference_mode():
        for x, y in loader:
            z, features = model(x.to(device))
            logits.append(z.cpu())
            vectors.append(features.cpu())
            targets.append(y)
    return torch.cat(logits), torch.cat(vectors), torch.cat(targets)


def fit(model, loaders, device, epochs, *, fine_tune=True):
    model.to(device)
    optimizer = torch.optim.AdamW([{"params": model.head.parameters(), "lr": .003},
                                   {"params": model.backbone.parameters(), "lr": .0003 if model.transfer else .002}],
                                  weight_decay=.002)
    amp = torch.amp.GradScaler("cuda", enabled=device == "cuda")
    best, state, curve = float("inf"), None, []
    for epoch in range(epochs):
        if model.transfer and fine_tune and epoch == 2:
            model.unfreeze_last()
        model.train()
        if model.transfer:
            model.backbone.eval()  # Preserve pretrained batch-normalization statistics.
        total, n = 0., 0
        for images, targets in loaders["train"]:
            optimizer.zero_grad()
            images, targets = images.to(device), targets.to(device)
            with torch.autocast(device_type=device, enabled=device == "cuda"):
                logits, _ = model(images)
                loss = torch.nn.functional.cross_entropy(logits, targets, label_smoothing=.02)
            amp.scale(loss).backward()
            amp.step(optimizer)
            amp.update()
            total += loss.item() * len(targets)
            n += len(targets)
        logits, _, targets = collect(model, loaders["select"], device)
        losses = torch.nn.functional.cross_entropy(logits, targets, reduction="none")
        loss = float(torch.stack([losses[targets == cls].mean() for cls in targets.unique()]).mean())
        curve.append({"epoch": epoch + 1, "trainLoss": total / n, "classBalancedSelectionLoss": loss,
                      "backboneUpdated": not model.transfer or (fine_tune and epoch >= 2)})
        if loss < best:
            best = loss
            state = {key: value.cpu().clone() for key, value in model.state_dict().items()}
        print(curve[-1], flush=True)
    model.load_state_dict(state)
    return model, curve


def gate_signals(logits, vectors, prototypes):
    logits64 = logits.double()
    known = logits64[:, :UNKNOWN]
    guess = known.argmax(dim=1)
    probs = logits64.softmax(dim=1)
    max_known = probs[:, :UNKNOWN].max(dim=1).values
    energy = known.logsumexp(dim=1) - logits64[:, UNKNOWN]
    similarity = (vectors @ prototypes.T).gather(1, guess[:, None]).squeeze(1)
    return guess.numpy(), {"softmax": max_known.numpy(), "energy-vs-unknown": energy.numpy(),
                           "prototype": similarity.double().numpy()}


def evaluate(guess, accepted, labels):
    known, unknown = labels != UNKNOWN, labels == UNKNOWN
    correct = guess == labels
    return {"known": int(known.sum()), "knownCorrect": int((known & correct).sum()),
            "knownAccepted": int((known & accepted).sum()),
            "knownAcceptedCorrect": int((known & accepted & correct).sum()),
            "unknown": int(unknown.sum()), "unknownAccepted": int((unknown & accepted).sum())}


def calibrate(guess, signals, labels):
    unknown = labels == UNKNOWN
    if not unknown.any() or unknown.all():
        raise ValueError("Vision calibration requires known and unknown photos")
    cap = int(unknown.sum() * .02)
    result = {}
    for method, values in signals.items():
        threshold = float(np.nextafter(np.sort(values[unknown])[::-1][cap], np.inf))
        result[method] = {method: threshold}
    # Predeclared two-signal comparison. Search only on calibration data.
    values, distance = signals["energy-vs-unknown"], signals["prototype"]
    choices = []
    for first in np.r_[np.min(values), np.quantile(values, np.linspace(0, 1, 31)), np.nextafter(values.max(), np.inf)]:
        for second in np.r_[np.min(distance), np.quantile(distance, np.linspace(0, 1, 31))]:
            metric = evaluate(guess, (values >= first) & (distance >= second), labels)
            if metric["unknownAccepted"] <= cap:
                choices.append((metric["knownAcceptedCorrect"], -metric["knownAccepted"],
                                -metric["unknownAccepted"], float(first), float(second)))
    _, _, _, first, second = max(choices)
    result["energy+prototype"] = {"energy-vs-unknown": first, "prototype": second}
    return result


def gates(guess, signals, labels, settings):
    return {name: evaluate(guess, np.logical_and.reduce([signals[key] >= threshold for key, threshold in gate.items()]), labels)
            for name, gate in settings.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--epochs", type=int, default=6, choices=range(3, 31))
    parser.add_argument("--image-size", type=int, default=SIZE, choices=(128, 224))
    parser.add_argument("--selection-only", action="store_true", help="Do not score an exposed benchmark again")
    args = parser.parse_args()
    torch.manual_seed(SEED)
    torch.set_num_threads(4)
    rows = partition(args.source)
    label_counts = counts(rows, "target")
    print(label_counts, flush=True)
    if any(set(label_counts[split]) != set(range(UNKNOWN + 1)) for split in SPLITS):
        raise ValueError("Each development partition needs all supported classes and unknowns")
    args.out.mkdir(parents=True, exist_ok=False)
    write_json(args.out / "partition.json", {"sourceManifestSha256": hash_file(args.source / "manifest.json"),
                                           "counts": label_counts, "rows": rows})
    loaders = {}
    for split in (*SPLITS, "prototypes"):
        if split == "benchmark" and args.selection_only:
            continue
        members = [row for row in rows if row["split"] == ("train" if split == "prototypes" else split)]
        dataset = Photos(args.source, members, train=split == "train", size=args.image_size)
        sampler = None
        if split == "train":
            n = Counter(row["target"] for row in members)
            sampler = torch.utils.data.WeightedRandomSampler([1 / n[row["target"]] for row in members], len(members))
        loaders[split] = torch.utils.data.DataLoader(dataset, batch_size=8 if args.image_size == 224 else 12,
                                                   sampler=sampler)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    comparison, configured = {}, {}
    for name in ("custom", "mobilenetv3", "efficientnet-b0"):
        torch.manual_seed(SEED)
        model, curve = fit(RecoveryVision(name, args.bundle, args.image_size), loaders, device, args.epochs)
        _, vectors, targets = collect(model, loaders["prototypes"], device)
        prototypes = torch.nn.functional.normalize(torch.stack([vectors[targets == k].mean(0) for k in range(UNKNOWN)]), dim=1)
        logits, vectors, targets = collect(model, loaders["calibrate"], device)
        guess, signals = gate_signals(logits, vectors, prototypes)
        settings = calibrate(guess, signals, targets.numpy())
        weight_path = args.out / f"{name}.safetensors"
        from safetensors.torch import save_file
        save_file({key: value.cpu().contiguous() for key, value in model.state_dict().items()}, str(weight_path))
        comparison[name] = {"curve": curve, "settings": settings, "weightsSha256": hash_file(weight_path),
                            "calibration": gates(guess, signals, targets.numpy(), settings)}
        configured[name] = (model.cpu(), prototypes, settings)
    write_json(args.out / "configuration.json", {"seed": SEED, "imageSize": args.image_size, "normalization": [MEAN, STD],
        "epochs": args.epochs, "device": device, "bundleWeights": {
            name: hash_file(args.bundle / name / "model.safetensors") for name in PRETRAINED},
        "benchmarkEnabled": not args.selection_only, "finalizedBeforeBenchmark": not args.selection_only,
        "methods": comparison,
        "prototypes": {name: item[1].tolist() for name, item in configured.items()}})
    for name, (model, prototypes, settings) in configured.items():
        if args.selection_only:
            break
        logits, vectors, targets = collect(model.to(device), loaders["benchmark"], device)
        guess, signals = gate_signals(logits, vectors, prototypes)
        comparison[name]["benchmark"] = gates(guess, signals, targets.numpy(), settings)
        print(name, comparison[name]["benchmark"], flush=True)
        model.cpu()
    write_json(args.out / "report.json", {"scope": "Source-category weak labels; no acceptance",
               "counts": label_counts, "methods": comparison, "configurationSha256": hash_file(args.out / "configuration.json")})


if __name__ == "__main__":
    main()
