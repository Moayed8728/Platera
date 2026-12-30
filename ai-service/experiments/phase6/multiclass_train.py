"""Train and compare offline multiclass candidates on one development manifest."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import random
import subprocess
from time import perf_counter

import numpy as np
from safetensors.torch import load_file, save_file
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
import torch
from torch import nn
from torch.nn import functional as F
import timm

from multiclass_corpus import SIZE, SUPPORTED, hash_file, read_json, write_json


MODEL_INFO = {
    "custom-cnn": (None, 112, False),
    "custom-improved": (None, 112, False),
    "mobilenetv3": ("mobilenetv3_small_100.lamb_in1k", 160, True),
    "efficientnet-b0": ("efficientnet_b0.ra_in1k", 160, True),
    "dino-frozen": ("vit_small_patch14_dinov2.lvd142m", 140, False),
    "dino-adapted": ("vit_small_patch14_dinov2.lvd142m", 140, True),
}
PRETRAINED = {
    "mobilenetv3": ("timm/mobilenetv3_small_100.lamb_in1k", "76b303ec28c466e9df37f4745dfb7aef20ab87ae"),
    "efficientnet-b0": ("timm/efficientnet_b0.ra_in1k", "1b5383e5f79cc0f7fc067e372f8f26a5fa73f26a"),
    "dino": ("timm/vit_small_patch14_dinov2.lvd142m", "4610ca143709d58a633b6397a74412c2c3842454"),
}
MEAN, STD = (.485, .456, .406), (.229, .224, .225)


class CustomBackbone(nn.Sequential):
    def __init__(self, improved):
        widths = (24, 48, 96, 128) if improved else (16, 32, 64)
        layers, channels = [], 3
        for index, width in enumerate(widths):
            layers += [nn.Conv2d(channels, width, 3, stride=2 if index == 0 else 1, padding=1, bias=False),
                       nn.BatchNorm2d(width), nn.SiLU()]
            if improved:
                layers += [nn.Conv2d(width, width, 3, padding=1, groups=width, bias=False),
                           nn.Conv2d(width, width, 1, bias=False), nn.BatchNorm2d(width), nn.SiLU()]
            layers.append(nn.MaxPool2d(2))
            channels = width
        super().__init__(*layers, nn.AdaptiveAvgPool2d(1), nn.Flatten())
        self.num_features = channels


class Classifier(nn.Module):
    def __init__(self, name, classes, pretrained=None):
        super().__init__()
        architecture, self.size, _ = MODEL_INFO[name]
        self.name = name
        if architecture is None:
            self.backbone = CustomBackbone(name == "custom-improved")
            features = self.backbone.num_features
        else:
            options = {"dynamic_img_size": True} if name.startswith("dino") else {}
            self.backbone = timm.create_model(architecture, pretrained=False, num_classes=0 if options else 1000,
                                              **options)
            if pretrained is not None:
                self.backbone.load_state_dict(load_file(str(pretrained)), strict=True)
            features = self.backbone.num_features if options else self.backbone.get_classifier().in_features
            if not options:
                self.backbone.reset_classifier(0)
        self.head = nn.Sequential(nn.Dropout(.2), nn.Linear(features, classes))

    def forward(self, x):
        features = self.backbone(x)
        return self.head(features), features

    def configure(self, mode):
        self.backbone.requires_grad_(mode == "full")
        if mode == "partial":
            if self.name.startswith("dino"):
                layers = (self.backbone.blocks[-1], self.backbone.norm)
            else:
                layers = (self.backbone.blocks[-1], self.backbone.conv_head)
            for layer in layers:
                layer.requires_grad_(True)


def pixels_to_tensor(images, device, size, augment=False):
    x = torch.from_numpy(images).to(device).permute(0, 3, 1, 2).float().div_(255)
    if augment:
        # Per-image horizontal flip, modest scale/position jitter and illumination.
        n = len(x)
        u = torch.rand((n, 6), device=device)
        theta = torch.zeros((n, 2, 3), device=device)
        scale = .85 + .15 * u[:, 0]
        theta[:, 0, 0] = torch.where(u[:, 1] > .5, scale, -scale)
        theta[:, 1, 1] = scale
        theta[:, :, 2] = (u[:, 2:4] - .5) * .12
        grid = F.affine_grid(theta, (n, 3, size, size), align_corners=False)
        x = F.grid_sample(x, grid, padding_mode="reflection", align_corners=False)
        x = (x * (.84 + .32 * u[:, 4, None, None, None]) + (u[:, 5, None, None, None] - .5) * .10).clamp_(0, 1)
    elif size != SIZE:
        x = F.interpolate(x, (size, size), mode="bilinear", align_corners=False, antialias=True)
    mean = x.new_tensor(MEAN)[None, :, None, None]
    std = x.new_tensor(STD)[None, :, None, None]
    return ((x - mean) / std).contiguous(memory_format=torch.channels_last)


def batches(indices, batch):
    for i in range(0, len(indices), batch):
        yield indices[i:i + batch]


def metrics(target, predicted, classes):
    ids = np.arange(len(classes))
    matrix = confusion_matrix(target, predicted, labels=ids)
    precision, recall, f1, count = precision_recall_fscore_support(
        target, predicted, labels=ids, average=None, zero_division=0)
    populated = count > 0
    return {
        "count": int(len(target)), "accuracy": float(np.mean(target == predicted)),
        "balancedAccuracy": float(recall[populated].mean()),
        "macroF1": float(f1[populated].mean()),
        "weightedF1": float(np.average(f1, weights=count)),
        "macroPrecision": float(precision[populated].mean()), "macroRecall": float(recall[populated].mean()),
        "perClass": {name: {"count": int(n), "accuracy": float(r) if n else None,
                            "precision": float(p), "recall": float(r), "f1": float(f)}
                     for name, n, r, p, f in zip(classes, count, recall, precision, f1)},
        "confusion": matrix.tolist(),
    }


def evaluate(prob_logits, targets, sources, classes):
    predicted = prob_logits.argmax(axis=1)
    result = metrics(targets, predicted, classes)
    result["loss"] = float(F.cross_entropy(torch.from_numpy(prob_logits), torch.from_numpy(targets)))
    result["bySource"] = {name: metrics(targets[sources == name], predicted[sources == name], classes)
                          for name in sorted(set(sources))}
    return result


@torch.inference_mode()
def collect(model, array, indices, batch, device):
    model.eval()
    logits, features = [], []
    for ids in batches(indices, batch):
        x = pixels_to_tensor(array[ids], device, model.size)
        with torch.autocast(device.type, enabled=device.type == "cuda"):
            pred, embedded = model(x)
        logits.append(pred.float().cpu().numpy())
        features.append(F.normalize(embedded.float(), dim=1).cpu().numpy())
    return np.concatenate(logits), np.concatenate(features)


def feature_cache(model, array, order, batch, device, out, rows, previous):
    """Only the frozen backbone is reused between head epochs."""
    model.eval()
    pending, positions = order, np.arange(len(order))
    result = np.empty((len(order), model.head[-1].in_features), dtype=np.float32)
    if previous is not None:
        old_manifest, old_cache = previous
        current_digests = {r["index"]: r["sha256"] for r in rows}
        old_digests = {r["index"]: r["sha256"] for r in old_manifest["rows"]}
        if old_manifest["imageSize"] != SIZE:
            raise ValueError("Prior feature cache has different preprocessing dimensions")
        with np.load(old_cache) as packed:
            old_values = packed["values"]
            position = {old_digests[idx]: i for i, idx in enumerate(packed["indices"])}
            reused = np.array([position.get(current_digests[idx], -1) for idx in order])
            found = reused >= 0
            result[found] = old_values[reused[found]]
            pending, positions = order[~found], positions[~found]
        print(f"  reused {int(found.sum()):,} embeddings for unchanged input SHA-256 values", flush=True)
    with torch.inference_mode():
        for i, (ids, destination) in enumerate(zip(batches(pending, batch), batches(positions, batch), strict=True)):
            x = pixels_to_tensor(array[ids], device, model.size)
            with torch.autocast(device.type, enabled=device.type == "cuda"):
                features = model.backbone(x)
            result[destination] = features.float().cpu().numpy()
            if i % 200 == 0:
                print(f"  frozen features {min((i + 1) * batch, len(pending)):,}/{len(pending):,}", flush=True)
    path = out / "frozen-features.npz"
    np.savez(path, indices=order, values=result)
    return path


def fit_epoch(model, array, order, labels, weights, optimizer, scaler, batch, device, *,
              cache=None, mode="full", smoothing=.05):
    model.train()
    if mode != "full":
        for layer in model.backbone.modules():
            if isinstance(layer, nn.modules.batchnorm._BatchNorm) and not any(p.requires_grad for p in layer.parameters()):
                layer.eval()
    total, correct = 0., 0
    for ids in batches(order, batch if cache is None else 512):
        target = torch.as_tensor(labels[ids], device=device)
        optimizer.zero_grad(set_to_none=True)
        with torch.autocast(device.type, enabled=device.type == "cuda"):
            if cache is None:
                x = pixels_to_tensor(array[ids], device, model.size, augment=True)
                logits, _ = model(x)
            else:
                logits = model.head(torch.as_tensor(cache[ids], device=device))
            losses = F.cross_entropy(logits, target, reduction="none", label_smoothing=smoothing)
            loss_value = (losses * torch.as_tensor(weights[ids], device=device)).mean()
        scaler.scale(loss_value).backward()
        scaler.step(optimizer)
        scaler.update()
        total += float(loss_value.detach()) * len(ids)
        correct += int((logits.detach().argmax(1) == target).sum())
    return total / len(order), correct / len(order)


def save_weights(model, path):
    temporary = path.with_suffix(".part")
    save_file({k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()}, str(temporary))
    temporary.replace(path)


def balanced_loss_weights(train, labels, sources, size):
    classes = Counter(labels[train])
    pairs = Counter(zip(labels[train], sources[train]))
    # Every image is visited once. Tempered weighting prevents a dominant
    # source from drowning rare classes without discarding majority examples.
    raw = np.array([classes[labels[i]] ** -.35 * (pairs[labels[i], sources[i]] /
                    classes[labels[i]]) ** -.25 for i in train], dtype=np.float32)
    values = np.ones(size, dtype=np.float32)
    values[train] = (raw / raw.mean()).clip(.25, 5)
    return values


def train(args, name, info, array):
    path = args.out / name
    path.mkdir()
    t0 = perf_counter()
    device = torch.device(args.device)
    random.seed(args.seed)
    rng = np.random.default_rng(args.seed)
    torch.manual_seed(args.seed)
    classes, rows = info["classes"], info["rows"]
    ids = {k: np.array([r["index"] for r in rows if r["split"] == k]) for k in ("train", "validation", "calibration")}
    if args.holdout_source:
        training_rows = [r for r in rows if r["split"] == "train"
                         and args.holdout_source not in r["groupSources"]]
        ids["train"] = np.array([r["index"] for r in training_rows])
        train_labels = {r["label"] for r in training_rows}
        ids["validation"] = np.array([r["index"] for r in rows if r["split"] == "validation"
                                      and r["source"] == args.holdout_source and r["label"] in train_labels])
        ids["calibration"] = np.array([], dtype=int)
    for split in ("train", "validation"):
        if len(ids[split]) == 0:
            raise ValueError(f"No {split} examples")
    labels = np.full(len(array), -1, dtype=np.int64)
    sources = np.full(len(array), "", dtype="U16")
    mapping = {k: i for i, k in enumerate(classes)}
    for row in rows:
        labels[row["index"]] = mapping[row["label"]]
        sources[row["index"]] = row["source"]
    weights = balanced_loss_weights(ids["train"], labels, sources, len(array))
    pretrained_key = "dino" if name.startswith("dino") else name
    pretrained = getattr(args, pretrained_key.replace("-", "_"), None)
    if MODEL_INFO[name][0] and not pretrained:
        raise ValueError(f"Supply the pinned pretrained weights for {name}")
    model = Classifier(name, len(classes), pretrained).to(device)
    if not name.startswith("dino"):
        model.to(memory_format=torch.channels_last)
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)
    batch = min(args.batch, 32) if name.startswith("dino") else args.batch
    history, best, best_epoch = [], -1, None
    phases = [("full", args.epochs)] if pretrained is None else [("head", args.head_epochs)]
    if pretrained is not None and MODEL_INFO[name][2] and args.finetune_epochs:
        phases.append(("partial", args.finetune_epochs))
    candidate = path / "checkpoint.safetensors"
    for mode, epochs in phases:
        if mode == "partial" and name == "dino-adapted":
            # The comparison requires a genuinely updated DINO model even if
            # validation favors the separately trained frozen candidate.
            best = -1
        model.configure(mode)
        cache = None
        if mode == "head":
            cache_order = np.sort(np.concatenate((ids["train"], ids["validation"])))
            digest = hash_file(pretrained)
            cache_path = args.out / f"features-{pretrained_key}-{digest[:12]}"
            if cache_path.exists():
                packed = np.load(cache_path / "frozen-features.npz")
            else:
                cache_path.mkdir()
                previous = None
                if args.reuse_frozen_from:
                    old_corpus, old_training = args.reuse_frozen_from
                    old_cache = old_training / cache_path.name / "frozen-features.npz"
                    if old_cache.is_file():
                        previous = read_json(old_corpus / "manifest.json"), old_cache
                packed = np.load(feature_cache(model, array, cache_order, batch, device, cache_path, rows, previous))
            with packed:
                if not np.array_equal(packed["indices"], cache_order):
                    raise ValueError("Frozen feature cache indices differ")
                values = packed["values"]
                cache = np.empty((len(array), values.shape[1]), dtype=np.float32)
                cache[cache_order] = values
        lr = {"head": .003, "partial": .00025, "full": .0015}[mode]
        optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=lr, weight_decay=.02)
        schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, epochs, eta_min=lr * .1)
        stale = 0
        for _ in range(epochs):
            start = perf_counter()
            order = rng.permutation(ids["train"])
            train_loss, train_accuracy = fit_epoch(
                model, array, order, labels, weights, optimizer, scaler, batch, device, cache=cache, mode=mode)
            if cache is None:
                logits, _ = collect(model, array, ids["validation"], batch, device)
            else:
                model.eval()
                with torch.inference_mode():
                    logits = model.head(torch.as_tensor(cache[ids["validation"]], device=device)).cpu().numpy()
            val = evaluate(logits, labels[ids["validation"]], sources[ids["validation"]], classes)
            epoch = len(history) + 1
            row = {"epoch": epoch, "stage": mode, "trainLoss": train_loss, "trainAccuracy": train_accuracy,
                   "validationLoss": val["loss"], "validationAccuracy": val["accuracy"],
                   "validationMacroF1": val["macroF1"], "seconds": perf_counter() - start}
            history.append(row)
            if val["macroF1"] > best + .0002:
                best, best_epoch, stale = val["macroF1"], epoch, 0
                save_weights(model, candidate)
            else:
                stale += 1
            write_json(path / "training-progress.json", {"history": history, "bestEpoch": best_epoch})
            print(f"{name} {mode} e{epoch}: val acc {val['accuracy']:.2%}, macro F1 {val['macroF1']:.4f}, "
                  f"train {train_accuracy:.2%}, {row['seconds']:.1f}s", flush=True)
            schedule.step()
            if stale >= args.patience:
                break
        model.load_state_dict(load_file(str(candidate)))
        del cache
    validation, _ = collect(model, array, ids["validation"], batch, device)
    evaluation = {"validation": evaluate(validation, labels[ids["validation"]], sources[ids["validation"]], classes)}
    if len(ids["calibration"]):
        calibration, features = collect(model, array, ids["calibration"], batch, device)
        evaluation["calibration"] = evaluate(calibration, labels[ids["calibration"]], sources[ids["calibration"]], classes)
        np.savez_compressed(path / "calibration-logits.npz", logits=calibration, features=features,
                            labels=labels[ids["calibration"]], indices=ids["calibration"])
    sample = pixels_to_tensor(array[ids["validation"][:1]], device, model.size)
    with torch.inference_mode(), torch.autocast(device.type, enabled=use_amp):
        sync = torch.cuda.synchronize if use_amp else lambda: None
        for _ in range(10):
            model(sample)
        timings = []
        for _ in range(41):
            sync()
            start = perf_counter()
            model(sample)
            sync()
            timings.append(1000 * (perf_counter() - start))
    report = {
        "activation": "WITHHELD", "candidate": name, "classes": classes, "applicationClasses": list(SUPPORTED),
        "pretrainedOrigin": PRETRAINED.get(pretrained_key),
        "pretrainedSha256": hash_file(pretrained) if pretrained else None,
        "weightsSha256": hash_file(candidate), "manifestSha256": hash_file(args.corpus / "manifest.json"),
        "sourceCommit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "sourceSha256": {Path(__file__).name: hash_file(Path(__file__)),
                         "multiclass_corpus.py": hash_file(Path(__file__).with_name("multiclass_corpus.py"))},
        "timestamp": datetime.now(timezone.utc).isoformat(), "seed": args.seed, "size": model.size,
        "torch": torch.__version__, "timm": timm.__version__, "device": str(device),
        "gpu": torch.cuda.get_device_name(device) if use_amp else None,
        "torchDeterministicAlgorithms": torch.are_deterministic_algorithms_enabled(),
        "counts": {k: len(v) for k, v in ids.items()}, "holdoutSource": args.holdout_source,
        "parameterCount": sum(v.numel() for v in model.parameters()),
        "history": history, "bestEpoch": best_epoch, "epochsRun": len(history),
        "trainingDurationSeconds": perf_counter() - t0, "latencyModelOnlyMs": {
            "p50": float(np.percentile(timings, 50)), "p95": float(np.percentile(timings, 95))},
        "settings": {"phases": phases, "batch": batch, "patience": args.patience, "mean": MEAN, "std": STD,
                     "optimizer": "AdamW; cosine annealing", "loss": "weighted smoothed CE training; plain CE validation",
                     "selection": "validation macro F1, min gain .0002; DINO-adapted selects within partial stage",
                     "dropout": .2, "labelSmoothing": .05},
        "metrics": evaluation,
    }
    write_json(path / "report.json", report)
    print(f"{name} recorded in {path}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models", choices=MODEL_INFO, nargs="+", default=list(MODEL_INFO))
    parser.add_argument("--mobilenetv3", type=Path)
    parser.add_argument("--efficientnet-b0", type=Path)
    parser.add_argument("--dino", type=Path)
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--head-epochs", type=int, default=16)
    parser.add_argument("--finetune-epochs", type=int, default=3)
    parser.add_argument("--patience", type=int, default=4)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--seed", type=int, default=260630)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--skip-completed", action="store_true")
    parser.add_argument("--reuse-frozen-from", type=Path, nargs=2, metavar=("CORPUS", "TRAINING"),
                        help="Reuse a local cache from identical image preprocessing, backbone and compute precision")
    parser.add_argument("--holdout-source", choices=("mendeley", "final_dataset", "archive50"))
    args = parser.parse_args()
    if min(args.epochs, args.head_epochs, args.patience, args.batch) < 1 or args.finetune_epochs < 0:
        parser.error("Epochs, patience and batch must be positive. Fine-tuning may be zero.")
    torch.set_num_threads(4)
    torch.set_float32_matmul_precision("high")
    info = read_json(args.corpus / "manifest.json")
    audit = read_json(args.corpus / "audit.json")
    if (hash_file(args.corpus / "manifest.json") != audit["manifestSha256"]
            or hash_file(args.corpus / "images.npy") != audit["pixelsSha256"]):
        raise ValueError("Development corpus integrity check failed")
    args.out.mkdir(parents=True, exist_ok=True)
    array = np.load(args.corpus / "images.npy", mmap_mode="r")
    for name in dict.fromkeys(args.models):
        previous = args.out / name / "report.json"
        if args.skip_completed and previous.exists():
            record = read_json(previous)
            if (record["manifestSha256"] != audit["manifestSha256"]
                    or record["weightsSha256"] != hash_file(previous.with_name("checkpoint.safetensors"))
                    or record["holdoutSource"] != args.holdout_source):
                raise ValueError(f"Existing candidate integrity check failed for {name}")
            print(f"Keeping completed candidate {name}", flush=True)
            continue
        train(args, name, info, array)
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
