"""Isolated six-class vision development: frozen transfer, custom CNN and OOD trade-offs."""
import argparse
import copy
import hashlib
import json
import os
import platform
import random
import sys
import time
from pathlib import Path

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
import numpy as np
import torch
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from data import SEED, write
from vision_data import CLASSES, development_rows, prepare_arrays

ROOT = Path(__file__).resolve().parents[3]
# Keep Phase 6 adapters ahead of identically named original training modules.
sys.path.append(str(ROOT / "ai-service/training"))
from cnn import IngredientCNN

PRETRAINED = {
    "mobilenetv3": ("mobilenetv3_small_100", "timm/mobilenetv3_small_100.lamb_in1k", "76b303ec28c466e9df37f4745dfb7aef20ab87ae"),
    "efficientnet-b0": ("efficientnet_b0", "timm/efficientnet_b0.ra_in1k", "1b5383e5f79cc0f7fc067e372f8f26a5fa73f26a"),
}
CONFIG = {"seed": SEED, "customEpochs": 30, "headEpochs": 100, "patience": 8, "batchSize": 24,
          "featureBatchSize": 16, "customResolution": 128, "transferResolution": 224,
          "outlierExposureWeight": .15, "optimizer": "AdamW", "weightDecay": .001,
          "oodMethods": ["max-softmax", "energy", "feature-distance"], "developmentFalseAcceptanceCaps": [.05, .02]}


class ImprovedCNN(torch.nn.Module):
    def __init__(self):
        super().__init__()
        layers, channels = [], 3
        for width in (32, 64, 128):
            layers += [torch.nn.Conv2d(channels, width, 3, padding=1, bias=False), torch.nn.BatchNorm2d(width),
                       torch.nn.ReLU(), torch.nn.MaxPool2d(2)]
            channels = width
        self.features = torch.nn.Sequential(*layers, torch.nn.AvgPool2d(16))
        self.classifier = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Dropout(.25), torch.nn.Linear(128, 6))

    def forward(self, x):
        return self.classifier(self.features(x))


def image_batch(array, indices, device, size, augment=False):
    from torchvision.transforms import v2
    x = torch.tensor(array[indices], device=device).float() / 255
    if size != 224:
        x = torch.nn.functional.interpolate(x, size=(size, size), mode="bilinear", align_corners=False)
    if augment:
        x = v2.Compose([v2.RandomHorizontalFlip(), v2.RandomRotation(12),
                        v2.RandomResizedCrop((size, size), scale=(.75, 1), antialias=True),
                        v2.ColorJitter(brightness=.2, contrast=.2, saturation=.1)])(x)
    if size == 128:
        return x * 2 - 1
    mean = torch.tensor((.485, .456, .406), device=device)[None, :, None, None]
    std = torch.tensor((.229, .224, .225), device=device)[None, :, None, None]
    return (x - mean) / std


def custom_train(arrays, labels, out, device):
    model = ImprovedCNN().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001, weight_decay=CONFIG["weightDecay"])
    amp = torch.amp.GradScaler("cuda", enabled=device == "cuda")
    best, stale, curve = float("inf"), 0, []
    path = out / "custom-improved.pt"
    for epoch in range(CONFIG["customEpochs"]):
        model.train()
        total = 0
        permutation = np.random.permutation(len(labels["train"]))
        for offset in range(0, len(permutation), CONFIG["batchSize"]):
            indices = permutation[offset:offset + CONFIG["batchSize"]]
            x = image_batch(arrays["train"], indices, device, 128, True)
            y = torch.tensor(labels["train"][indices], device=device)
            unknown = np.random.choice(len(arrays["unknown-train"]), len(indices))
            u = image_batch(arrays["unknown-train"], unknown, device, 128, True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type=device, enabled=device == "cuda"):
                logits = model(x)
                u_logits = model(u).float()
                exposure = -torch.nn.functional.log_softmax(u_logits, 1).mean(1).mean()
                loss = torch.nn.functional.cross_entropy(logits, y) + CONFIG["outlierExposureWeight"] * exposure
            amp.scale(loss).backward()
            amp.step(optimizer)
            amp.update()
            total += float(loss.item()) * len(indices)
        model.eval()
        losses = []
        with torch.inference_mode():
            for offset in range(0, len(labels["validation"]), 32):
                ids = np.arange(offset, min(offset + 32, len(labels["validation"])))
                x = image_batch(arrays["validation"], ids, device, 128)
                losses.append((float(torch.nn.functional.cross_entropy(model(x), torch.tensor(labels["validation"][ids], device=device))), len(ids)))
        value = sum(loss * n for loss, n in losses) / len(labels["validation"])
        curve.append({"epoch": epoch + 1, "trainLossIncludingOutlierExposure": total / len(permutation), "knownValidationLoss": value})
        print("custom epoch", epoch + 1, "validation loss", round(value, 4), flush=True)
        if value < best - 1e-4:
            best, stale = value, 0
            torch.save({k: v.cpu() for k, v in model.state_dict().items()}, path)
        else:
            stale += 1
        if stale >= CONFIG["patience"]:
            break
    model.load_state_dict(torch.load(path, weights_only=True, map_location=device))
    return model.eval(), curve


def extract(model, arrays, device, transfer=False):
    result = {}
    model.eval()
    with torch.inference_mode():
        for split, array in arrays.items():
            features = []
            for offset in range(0, len(array), CONFIG["featureBatchSize"]):
                indices = np.arange(offset, min(offset + CONFIG["featureBatchSize"], len(array)))
                x = image_batch(array, indices, device, 224 if transfer else 128)
                if transfer:
                    f = torch.nn.functional.adaptive_avg_pool2d(model.forward_features(x), 1).flatten(1)
                else:
                    f = model.features(x).flatten(1)
                features.append(f.float().cpu().numpy())
            result[split] = np.concatenate(features)
    return result


def fit_head(features, labels, out, name, device):
    mean = features["train"].mean(0)
    std = np.maximum(features["train"].std(0), .1)
    f = {key: torch.tensor((value - mean) / std, device=device) for key, value in features.items()}
    head = torch.nn.Linear(f["train"].shape[1], 6).to(device)
    optimizer = torch.optim.AdamW(head.parameters(), lr=.005, weight_decay=.01)
    y, vy = (torch.tensor(labels[key], device=device) for key in ("train", "validation"))
    best, stale, curve, state = float("inf"), 0, [], None
    for epoch in range(CONFIG["headEpochs"]):
        head.train()
        total = 0
        for batch in torch.randperm(len(y), device=device).split(128):
            u = torch.randint(len(f["unknown-train"]), (len(batch),), device=device)
            optimizer.zero_grad(set_to_none=True)
            loss = torch.nn.functional.cross_entropy(head(f["train"][batch]), y[batch])
            loss += CONFIG["outlierExposureWeight"] * -torch.nn.functional.log_softmax(head(f["unknown-train"][u]), 1).mean()
            loss.backward()
            optimizer.step()
            total += float(loss.item()) * len(batch)
        head.eval()
        with torch.inference_mode():
            value = float(torch.nn.functional.cross_entropy(head(f["validation"]), vy))
        curve.append({"epoch": epoch + 1, "trainLossIncludingOutlierExposure": total / len(y), "knownValidationLoss": value})
        if value < best - 1e-5:
            best, stale = value, 0
            state = copy.deepcopy(head.state_dict())
            torch.save({k: v.cpu() for k, v in state.items()}, out / f"{name}-head.pt")
        else:
            stale += 1
        if stale >= CONFIG["patience"]:
            break
    head.load_state_dict(state)
    with torch.inference_mode():
        logits = {key: head(values).cpu().numpy() for key, values in f.items() if key in ("validation", "unknown-validation")}
    write(out / f"{name}-head.json", {"mean": mean.tolist(), "scale": std.tolist(), "weight": head.weight.detach().cpu().tolist(),
          "bias": head.bias.detach().cpu().tolist(), "productionActivation": "WITHHELD"})
    return logits, curve


def ood_report(features, logits, labels):
    known, unknown = logits["validation"], logits["unknown-validation"]
    temperatures = (.5, .75, 1, 1.5, 2, 3)
    def nll(t):
        return float(torch.nn.functional.cross_entropy(torch.tensor(known / t), torch.tensor(labels["validation"])))
    temperature = min(temperatures, key=nll)
    probs = {k: torch.softmax(torch.tensor(v / temperature), 1).numpy() for k, v in logits.items()}
    centroids = np.stack([features["train"][labels["train"] == index].mean(0) for index in range(6)])
    variance = np.maximum(features["train"].var(0), .05)
    distance = {key: -(((features[key][:, None, :] - centroids[None, :, :]) ** 2) / variance).mean(2).min(1)
                for key in ("validation", "unknown-validation")}
    scores = {"max-softmax": {k: v.max(1) for k, v in probs.items()},
              "energy": {k: torch.logsumexp(torch.tensor(v / temperature), 1).numpy() for k, v in logits.items()},
              "feature-distance": distance}
    decisions = []
    for method, values in scores.items():
        u, k = values["unknown-validation"], values["validation"]
        for cap in CONFIG["developmentFalseAcceptanceCaps"]:
            allowed = int(np.floor(cap * len(u)))
            # Strictly beyond the next excluded unknown score; ties cannot leak over the cap.
            threshold = float(np.nextafter(np.sort(u)[::-1][allowed], np.inf))
            accepted = k >= threshold
            decisions.append({"method": method, "cap": cap, "threshold": threshold,
                              "unknownAccepted": int((u >= threshold).sum()), "unknownTotal": len(u),
                              "knownAccepted": int(accepted.sum()), "knownTotal": len(k), "knownCoverage": float(accepted.mean()),
                              "correctWhenAccepted": int(np.sum(accepted & (known.argmax(1) == labels["validation"])))})
    return {"knownAccuracy": float(accuracy_score(labels["validation"], known.argmax(1))),
            "knownMacroF1": float(f1_score(labels["validation"], known.argmax(1), average="macro")),
            "knownConfusion": confusion_matrix(labels["validation"], known.argmax(1), labels=list(range(6))).tolist(),
            "temperature": temperature, "rejectionComparisons": decisions}, {
            "centroids": centroids.tolist(), "diagonalVariance": variance.tolist(), "temperature": temperature,
            "scores": {method: {k: v.tolist() for k, v in values.items()} for method, values in scores.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--known-membership", type=Path, required=True)
    parser.add_argument("--known-images", type=Path, required=True)
    parser.add_argument("--unknown-membership", type=Path, required=True)
    parser.add_argument("--unknown-images", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    write(args.out / "protocol.json", CONFIG | {"academicApproval": "UNCONFIRMED; isolated research authorized",
          "productionActivation": "WITHHELD", "protectedPhase5InputsAccessed": False,
          "developmentOnly": True, "pretrained": PRETRAINED})
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    random.seed(SEED)
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    rows = development_rows(args.known_membership, args.unknown_membership)
    write(args.out / "data-manifest.json", {"splitCounts": {key: len(value) for key, value in rows.items()},
          "splitHashes": {key: hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest() for key, value in rows.items()},
          "proceduralUnknownsPerSplit": 96, "source": "https://data.mendeley.com/datasets/chv7dmvtfm/1", "license": "CC BY 4.0",
          "captureSessionsVerified": False, "unknownScope": "Onion/Chilli plus disclosed procedural objects/backgrounds, not representative real OOD"})
    print("Loading only development images", {key: len(value) for key, value in rows.items()}, flush=True)
    arrays = prepare_arrays(rows, args.known_images, args.unknown_images)
    labels = {split: np.asarray([CLASSES.index(r["label"]) for r in rows[split]]) for split in ("train", "validation")}
    device = "cuda" if torch.cuda.is_available() else "cpu"
    models = []
    original = IngredientCNN(classes=6)
    original.load_state_dict(torch.load(ROOT / "ai-service/models/cnn-mendeley-known-v1/cnn.pt", weights_only=True, map_location="cpu"))
    # Original checkpoint is not modified. New heads/centroids are separate development candidates.
    models.append(("custom-original", original.to(device), False, []))
    improved, curve = custom_train(arrays, labels, args.out, device)
    models.append(("custom-improved", improved, False, curve))
    report = {}
    for name, model, transfer, training_curve in models:
        print("Extracting", name, flush=True)
        features = extract(model, arrays, device, transfer)
        if name == "custom-original":
            with torch.inference_mode():
                logits = {key: model.classifier(torch.tensor(features[key], device=device)).cpu().numpy()
                          for key in ("validation", "unknown-validation")}
            head_curve = []
        else:
            logits, head_curve = fit_head(features, labels, args.out, name, device)
        result, calibration = ood_report(features, logits, labels)
        report[name] = result | {"customTrainingCurve": training_curve, "headTrainingCurve": head_curve}
        write(args.out / f"{name}-calibration.json", calibration)
        del features, logits
        model.cpu()
        torch.cuda.empty_cache()
        write(args.out / "partial-results.json", report)
    from huggingface_hub import hf_hub_download
    from safetensors.torch import load_file
    import timm
    for name, (architecture, repo, revision) in PRETRAINED.items():
        print("Loading pinned transfer model", name, flush=True)
        path = hf_hub_download(repo, "model.safetensors", revision=revision, token=False)
        model = timm.create_model(architecture, pretrained=False, num_classes=1000)
        model.load_state_dict(load_file(path))
        model.reset_classifier(0)
        model.to(device).eval()
        started = time.perf_counter()
        features = extract(model, arrays, device, True)
        logits, head_curve = fit_head(features, labels, args.out, name, device)
        result, calibration = ood_report(features, logits, labels)
        report[name] = result | {"headTrainingCurve": head_curve, "backboneFrozen": True, "pretrainedLicense": "Apache-2.0 (publisher card)",
            "pretrainedSource": "https://huggingface.co/" + repo, "pretrainedRevision": revision,
            "pretrainedWeightsSha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            "developmentSeconds": time.perf_counter() - started}
        write(args.out / f"{name}-calibration.json", calibration)
        model.cpu()
        torch.cuda.empty_cache()
        write(args.out / "partial-results.json", report)
    write(args.out / "report.json", {"methods": report, "productionActivation": "WITHHELD", "classes": CLASSES,
          "scope": "Development comparison/calibration only; same development validation selects temperature/thresholds, no independent gate or lecturer acceptance",
          "environment": {"python": platform.python_version(), "torch": torch.__version__, "device": device,
          "gpu": torch.cuda.get_device_name() if device == "cuda" else None,
          "peakCudaBytes": torch.cuda.max_memory_allocated() if device == "cuda" else 0}})
    write(args.out / "manifest.json", {"productionActivation": "WITHHELD", "freshIndependentEvaluation": "REQUIRED", "academicApproval": "UNCONFIRMED",
          "files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(args.out.iterdir()) if p.is_file()}})


if __name__ == "__main__":
    main()
