"""Preliminary COG-005 training: never reads test rows without --final.

Run from the repository with uv --directory ai-service/training run --locked
python train_matching.py --out <new-artifact-directory>.
"""

import argparse
import copy
import hashlib
import json
import platform
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ai-service"))
sys.path.insert(0, str(ROOT / "scripts"))
from app.matching import FEATURE_COUNT, FEATURE_VERSION, NeuralMatcher, pair_features
from hardware import peak_ram_bytes
import matching_baselines as baseline


PROTOCOL = "cog-005-preliminary-family-v1"
SEED = 20261225
CONFIG = {"seed": SEED, "epochs": 300, "batchSize": 32, "learningRate": 0.001,
          "weightDecay": 0.0001, "patience": 20, "minDelta": 0.00001,
          "threads": 2, "minimumMargin": 0.05, "device": "cpu"}
ARCHITECTURES = {"ann": [32], "dnn": [64, 32, 16]}


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def load_split(directory, manifest, split):
    """Verify frozen mention hash and pair semantics without reading another split."""
    rows = [json.loads(line) for line in (directory / f"pairs-{split}.jsonl").read_text(encoding="utf-8").splitlines()]
    mentions, pair_ids = {}, set()
    for row in rows:
        if row["split"] != split or row["pairId"] in pair_ids or type(row["label"]) is not int or row["label"] not in (0, 1):
            raise ValueError("Invalid split/pair/label")
        pair_ids.add(row["pairId"])
        item = mentions.setdefault(row["mentionId"], {"text": row["mention"], "label": None, "positives": 0})
        if item["text"] != row["mention"]:
            raise ValueError("Contradictory mention")
        if row["label"]:
            item["label"] = row["candidateId"]
            item["positives"] += 1
        if item["positives"] > 1:
            raise ValueError("Duplicate positive candidate")
    expected = manifest["splits"][split]
    canonical = [[key, value["text"], value["label"]] for key, value in sorted(mentions.items())]
    if sorted(mentions) != expected["mentionIds"] or digest(canonical) != expected["sha256"]:
        raise ValueError("Frozen mention split hash mismatch")
    if len({row["candidateId"] + "|" + row["mentionId"] for row in rows}) != len(rows):
        raise ValueError("Repeated candidate pair")
    return rows


def ensure_disjoint(first, second):
    for key in ("mentionId", "candidateId"):
        if {row[key] for row in first} & {row[key] for row in second}:
            raise ValueError("Grouped identity leakage across splits")


def matrix(rows):
    return np.asarray([pair_features(row["mention"], row["candidate"]) for row in rows], dtype=np.float32)


def choose_threshold(labels, scores):
    return max((step / 100 for step in range(1, 101)), key=lambda threshold: (
        baseline.binary_metrics(labels, [score >= threshold for score in scores])["f1"], threshold))


def metrics(rows, scores, threshold):
    predicted = [score >= threshold for score in scores]
    mention, details = baseline.mention_level(rows, scores, threshold)
    negative_types = sorted({row["negativeType"] or "positive" for row in rows})
    breakdown = {}
    for kind in negative_types:
        members = [(row["label"], decision) for row, decision in zip(rows, predicted, strict=True)
                   if (row["negativeType"] or "positive") == kind]
        breakdown[kind] = baseline.binary_metrics([row[0] for row in members], [row[1] for row in members])
    return {"pair": baseline.binary_metrics([row["label"] for row in rows], predicted),
            "mention": mention, "breakdown": breakdown,
            "failures": [{"pairId": row["pairId"], "label": row["label"], "predicted": int(decision),
                          "score": score, "negativeType": row["negativeType"]}
                         for row, score, decision in zip(rows, scores, predicted, strict=True) if row["label"] != decision],
            "wrongMentions": [row for row in details if not row["correct"]]}


def train_model(name, hidden, x_train, y_train, x_val, y_val, out, *, seed=SEED, weight_decay=None):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    modules = []
    size = FEATURE_COUNT
    for width in hidden:
        modules.extend([torch.nn.Linear(size, width), torch.nn.ReLU()])
        size = width
    modules.append(torch.nn.Linear(size, 1))
    model = torch.nn.Sequential(*modules)
    optimizer = torch.optim.Adam(model.parameters(), lr=CONFIG["learningRate"],
                                 weight_decay=CONFIG["weightDecay"] if weight_decay is None else weight_decay)
    positive = y_train.sum()
    criterion = torch.nn.BCEWithLogitsLoss(pos_weight=(len(y_train) - positive) / positive)
    best_loss, best_epoch, stale, curve = float("inf"), 0, 0, []
    started = time.perf_counter()
    best_state = None
    for epoch in range(1, CONFIG["epochs"] + 1):
        model.train()
        indices = torch.randperm(len(x_train))
        total = 0.0
        for batch in indices.split(CONFIG["batchSize"]):
            optimizer.zero_grad()
            loss = criterion(model(x_train[batch]).squeeze(1), y_train[batch])
            loss.backward()
            optimizer.step()
            total += loss.item() * len(batch)
        model.eval()
        with torch.no_grad():
            validation_loss = torch.nn.functional.binary_cross_entropy_with_logits(model(x_val).squeeze(1), y_val).item()
        curve.append({"epoch": epoch, "weightedTrainLoss": total / len(x_train), "validationLoss": validation_loss})
        if validation_loss < best_loss - CONFIG["minDelta"]:
            best_loss, best_epoch, stale = validation_loss, epoch, 0
            best_state = copy.deepcopy(model.state_dict())
            # Checkpoint on improvement, not only on clean process termination.
            torch.save(best_state, out / f"{name}.pt")
        else:
            stale += 1
        if stale >= CONFIG["patience"]:
            break
    model.load_state_dict(torch.load(out / f"{name}.pt", map_location="cpu", weights_only=True))
    model.eval()
    with torch.no_grad():
        scores = torch.sigmoid(model(x_val)).squeeze(1).tolist()
    threshold = choose_threshold(y_val.tolist(), scores)
    return model, {"architecture": [FEATURE_COUNT, *hidden, 1], "activation": "ReLU; sigmoid after final logit",
        "loss": "BCEWithLogitsLoss; train positive weight = negatives / positives; unweighted validation BCE",
        "trainingCurve": curve, "bestEpoch": best_epoch, "bestValidationLoss": best_loss,
        "trainingDurationSeconds": time.perf_counter() - started, "threshold": threshold,
        "parameterCount": sum(parameter.numel() for parameter in model.parameters())}, scores


def export(model, name, mean, scale, threshold, out):
    layers = [{"weight": module.weight.detach().tolist(), "bias": module.bias.detach().tolist()}
              for module in model if isinstance(module, torch.nn.Linear)]
    path = out / f"{name}.json"
    write_json(path, {"formatVersion": 1, "featureVersion": FEATURE_VERSION,
        "modelVersion": f"{PROTOCOL}-{name}", "threshold": threshold,
        "minimumMargin": CONFIG["minimumMargin"], "mean": mean.tolist(), "scale": scale.tolist(), "layers": layers})
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    return NeuralMatcher.load(path, checksum), checksum


def latency(model, rows):
    times = []
    for row in rows:
        start = time.perf_counter_ns()
        model.score(row["mention"], row["candidate"])
        times.append((time.perf_counter_ns() - start) / 1000)
    return {"p50_us": statistics.median(times), "p95_us": sorted(times)[int((len(times) - 1) * 0.95)],
            "samples": len(times), "backend": "dependency-light Python CPU JSON export"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "docs/evaluation/matching/v0.2")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--final", action="store_true", help="score test once AFTER fixed configuration/model selection")
    parser.add_argument("--adjudicated-preview", action="store_true",
                        help="fit on lead-approved v0.3.0-rc.1 train/validation only")
    args = parser.parse_args(argv)
    if args.adjudicated_preview and args.final:
        parser.error("Adjudicated preview cannot open the held-out test partition")
    if args.out.exists():
        parser.error("Output directory already exists; refusing to overwrite experiment evidence")
    manifest = json.loads((args.data / "splits.json").read_text(encoding="utf-8"))
    expected_version = "0.3.0-rc.1" if args.adjudicated_preview else "0.2.0"
    if manifest["version"] != expected_version:
        parser.error(f"This mode requires dataset version {expected_version}")
    protocol = f"{PROTOCOL}-adjudicated-preview" if args.adjudicated_preview else PROTOCOL
    approval = ("Moayed personally approved all 40 AI-assisted adjudication recommendations. "
                "Garrah and Qaid personal attestations and final protocol freeze remain pending."
                if args.adjudicated_preview else
                "Moayed authorized v0.2 family splits for preliminary training on 25 December 2026; independent labels pending")
    train, validation = (load_split(args.data, manifest, split) for split in ("train", "validation"))
    ensure_disjoint(train, validation)
    args.out.mkdir(parents=True)
    torch.set_num_threads(CONFIG["threads"])
    features = matrix(train)
    mean, scale = features.mean(axis=0), features.std(axis=0)
    scale[scale < 1e-6] = 1.0
    x_train = torch.tensor((features - mean) / scale)
    x_val = torch.tensor((matrix(validation) - mean) / scale)
    y_train, y_val = (torch.tensor([row["label"] for row in rows], dtype=torch.float32) for rows in (train, validation))
    report = {"protocol": protocol, "preliminary": True,
        "approval": approval,
        "datasetVersion": manifest["version"], "splitSha256": {key: value["sha256"] for key, value in manifest["splits"].items()},
        "pairFileSha256": {split: hashlib.sha256((args.data / f"pairs-{split}.jsonl").read_bytes()).hexdigest()
                           for split in ("train", "validation")},
        "config": CONFIG, "testScored": args.final, "featureVersion": FEATURE_VERSION,
        "environment": {"python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__,
            "platform": platform.platform(), "gitHead": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "workingTreeDirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()),
            "sourceSha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                             for path in (Path(__file__), ROOT / "ai-service/app/matching.py")}},
        "models": {}, "baselines": {}}
    exports = {}
    for name, hidden in ARCHITECTURES.items():
        model, details, tensor_scores = train_model(name, hidden, x_train, y_train, x_val, y_val, args.out)
        exported, checksum = export(model, name, mean, scale, details["threshold"], args.out)
        scores = [exported.score(row["mention"], row["candidate"]) for row in validation]
        error = max(abs(first - second) for first, second in zip(tensor_scores, scores, strict=True))
        if error > 0.00001:
            raise ValueError("JSON inference does not reproduce the trained network")
        details.update({"validation": metrics(validation, scores, details["threshold"]), "jsonSha256": checksum,
            "checkpointSha256": hashlib.sha256((args.out / f"{name}.pt").read_bytes()).hexdigest(),
            "maxExportProbabilityError": error, "latencyPerPair": latency(exported, validation)})
        report["models"][name] = details
        exports[name] = exported
        del model
    # Baselines retain their existing fixed search spaces and train-only features.
    methods = [baseline.string_method("exact", baseline.exact_score, train, validation),
               baseline.string_method("keyword", baseline.keyword_score, train, validation),
               baseline.fuzzy_method(train, validation), baseline.logistic_method(train, validation)]
    for method in methods:
        scores = [method["score"](row) for row in validation]
        report["baselines"][method["name"]] = {"threshold": method["threshold"], "config": method["config"],
            "validation": metrics(validation, scores, method["threshold"])}
    # Selection is immutable before optional test-file opening; ties prefer smaller ANN.
    selected = max(ARCHITECTURES, key=lambda name: (report["models"][name]["validation"]["pair"]["f1"],
        -report["models"][name]["parameterCount"]))
    report["selectedNeuralModel"] = selected
    best_baseline = max(report["baselines"], key=lambda name: report["baselines"][name]["validation"]["pair"]["f1"])
    report["bestConventionalBaseline"] = best_baseline
    report["neuralBeatsBestBaseline"] = report["models"][selected]["validation"]["pair"]["f1"] > report["baselines"][best_baseline]["validation"]["pair"]["f1"]
    report["productionActivation"] = "WITHHELD: preliminary labels, independent review and symbolic safety gate pending"
    if args.final:
        test = load_split(args.data, manifest, "test")
        ensure_disjoint(train, test)
        ensure_disjoint(validation, test)
        for name, exported in exports.items():
            report["models"][name]["test"] = metrics(test, [exported.score(row["mention"], row["candidate"]) for row in test], exported.threshold)
        for method in methods:
            report["baselines"][method["name"]]["test"] = metrics(test, [method["score"](row) for row in test], method["threshold"])
    report["peakProcessRamBytes"] = peak_ram_bytes()
    write_json(args.out / "report.json", report)
    write_json(args.out / "manifest.json", {"protocol": protocol, "selected": selected,
        "productionActivation": report["productionActivation"], "featureVersion": FEATURE_VERSION,
        "models": {name: {"json": f"{name}.json", "sha256": details["jsonSha256"], "checkpoint": f"{name}.pt",
                           "checkpointSha256": details["checkpointSha256"]} for name, details in report["models"].items()},
        "reportSha256": hashlib.sha256((args.out / "report.json").read_bytes()).hexdigest()})
    for name, details in report["models"].items():
        print(name, "epochs", len(details["trainingCurve"]), "best", details["bestEpoch"],
              "threshold", details["threshold"], "validation", details["validation"]["pair"])
    print("Selected neural model:", selected, "Best baseline:", best_baseline, "Activation withheld")


if __name__ == "__main__":
    main()
