"""Paired full-catalog DEVELOPMENT comparison with frozen E5 and regularized custom heads."""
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
import numpy as np
import torch
from rapidfuzz import fuzz
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_fscore_support, confusion_matrix
from sklearn.preprocessing import StandardScaler

from data import normalize, validate, write
from head import VerifiedHead

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ai-service"))
from app.matching import pair_features  # noqa: E402

CONFIG = {"seeds": [20261228, 20261229], "epochs": 80, "patience": 10, "batchSize": 256,
          "learningRate": .002, "weightDecay": .002, "dropout": .2,
          "architectures": {"ann": [64], "dnn": [128, 64]},
          "selection": "Validation name accuracy, then false matches, then fewer parameters; development only"}
FEATURE_VERSION = "phase6-e5-lexical-v1"


def mentions(scores, threshold, margin):
    order = np.argsort(-scores, axis=1, kind="stable")
    best = scores[np.arange(len(scores)), order[:, 0]]
    gap = best - scores[np.arange(len(scores)), order[:, 1]]
    return np.where((best >= threshold) & (gap >= margin), order[:, 0], -1)


def calibrate(scores, labels):
    choices = []
    for threshold in [step / 40 for step in range(1, 40)] + [.99, .999]:
        for margin in (0, .025, .05, .10):
            found = mentions(scores, threshold, margin)
            choices.append((float(np.mean(found == labels)), -int(np.sum((found >= 0) & (found != labels))),
                            threshold, margin))
    _, _, threshold, margin = max(choices)
    return threshold, margin


def metrics(scores, labels, threshold, margin, rows):
    found = mentions(scores, threshold, margin)
    y = (np.arange(scores.shape[1])[None, :] == labels[:, None]).astype(int)
    yp = (scores >= threshold).astype(int)
    precision, recall, f1, _ = precision_recall_fscore_support(y.ravel(), yp.ravel(), average="binary", zero_division=0)
    known, unknown = labels >= 0, labels < 0
    return {"namesCorrect": int(np.sum(found == labels)), "names": len(labels), "nameAccuracy": float(np.mean(found == labels)),
            "pairPrecision": float(precision), "pairRecall": float(recall), "pairF1": float(f1),
            "pairConfusionTN_FP_FN_TP": confusion_matrix(y.ravel(), yp.ravel(), labels=[0, 1]).ravel().tolist(),
            "pairCount": int(y.size), "coverage": float(np.mean(found >= 0)),
            "unknownAccepted": int(np.sum(unknown & (found >= 0))), "unknownTotal": int(unknown.sum()),
            "knownWrongMatch": int(np.sum(known & (found >= 0) & (found != labels))),
            "knownCorrect": int(np.sum(known & (found == labels))), "knownTotal": int(known.sum()),
            "threshold": threshold, "margin": margin,
            "slices": {key: {"correct": int(sum(found[i] == labels[i] for i, r in enumerate(rows) if r["language"] == key)),
                              "total": sum(r["language"] == key for r in rows)} for key in ("en", "ms", "mixed")}}


def feature_matrix(rows, catalog, q, c):
    features = []
    lexical = []
    alias = []
    for index, row in enumerate(rows):
        ls, als, fs = [], [], []
        text = normalize(row["text"])
        decoy = float(any(word in text.split() for word in ("flavoured", "berperisa", "flavour")))
        for j, item in enumerate(catalog):
            variants = [item["name"], *item["aliases"]]
            best = max(variants, key=lambda name: fuzz.WRatio(text, normalize(name)))
            hit = float(any(" " + normalize(v) + " " in " " + text + " " for v in variants))
            lex = max(fuzz.WRatio(text, normalize(v)) for v in variants) / 100
            # IDs, split, family, labels and language tags never enter features.
            fs.append(np.concatenate((np.asarray(pair_features(row["text"], best)[:11]),
                      [float(q[index] @ c[j]), hit, decoy], np.abs(q[index] - c[j]), q[index] * c[j])))
            ls.append(lex)
            als.append(hit * max(len(normalize(v)) for v in variants) / 100)
        features.append(fs)
        lexical.append(ls)
        alias.append(als)
    return np.asarray(features, dtype=np.float32), np.asarray(lexical), np.asarray(alias)


def train(name, hidden, seed, x, y, vx, vy, out, device):
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)
    layers, width = [], x.shape[1]
    for h in hidden:
        layers += [torch.nn.Linear(width, h), torch.nn.ReLU(), torch.nn.Dropout(CONFIG["dropout"])]
        width = h
    layers.append(torch.nn.Linear(width, 1))
    model = torch.nn.Sequential(*layers).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=CONFIG["learningRate"], weight_decay=CONFIG["weightDecay"])
    positive_weight = (len(y) - y.sum()) / y.sum()
    loss_fn = torch.nn.BCEWithLogitsLoss(pos_weight=positive_weight)
    best, stale, curve, best_epoch = float("inf"), 0, [], 0
    checkpoint = out / f"{name}-{seed}.pt"
    for epoch in range(1, CONFIG["epochs"] + 1):
        model.train()
        total = 0
        for indices in torch.randperm(len(x), device=device).split(CONFIG["batchSize"]):
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(x[indices]).squeeze(1), y[indices])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5)
            optimizer.step()
            total += loss.item() * len(indices)
        model.eval()
        with torch.inference_mode():
            val_loss = float(loss_fn(model(vx).squeeze(1), vy).item())
        curve.append({"epoch": epoch, "weightedTrainLoss": total / len(x), "weightedValidationLoss": val_loss})
        if val_loss < best - 1e-5:
            best, stale, best_epoch = val_loss, 0, epoch
            torch.save({k: v.cpu() for k, v in model.state_dict().items()}, checkpoint)
        else:
            stale += 1
        if stale >= CONFIG["patience"]:
            break
    model.load_state_dict(torch.load(checkpoint, weights_only=True, map_location=device))
    model.eval()
    with torch.inference_mode():
        scores = torch.sigmoid(model(vx)).squeeze(1).cpu().numpy()
    return model, scores, {"seed": seed, "hidden": hidden, "bestEpoch": best_epoch, "curve": curve,
                           "parameters": sum(p.numel() for p in model.parameters()), "bestWeightedValidationLoss": best}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--embeddings", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raw = args.data.read_bytes()
    data, metadata = json.loads(raw), json.loads((args.embeddings / "manifest.json").read_text())
    validate(data)
    if hashlib.sha256(raw).hexdigest() != metadata["datasetSha256"] or hashlib.sha256((args.embeddings / "embeddings.npz").read_bytes()).hexdigest() != metadata["embeddingsSha256"]:
        raise ValueError("Untrusted dataset/embedding cache")
    args.out.mkdir(parents=True, exist_ok=False)
    write(args.out / "protocol.json", CONFIG | {"datasetSha256": metadata["datasetSha256"], "encoder": metadata["encoder"]["revision"],
          "heldOutTestAccess": False, "academicApproval": "UNCONFIRMED; isolated experiments authorized", "productionActivation": "WITHHELD"})
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    e = np.load(args.embeddings / "embeddings.npz", allow_pickle=False)
    rows, catalog = data["rows"], data["catalog"]
    ids = [c["id"] for c in catalog]
    labels = np.asarray([ids.index(r["label"]) if r["label"] is not None else -1 for r in rows])
    train_ids = np.asarray([i for i, r in enumerate(rows) if r["split"] == "train"])
    val_ids = np.asarray([i for i, r in enumerate(rows) if r["split"] == "validation"])
    print("Building paired lexical/embedding features", flush=True)
    x, lexical, aliases = feature_matrix(rows, catalog, e["mentions"], e["candidates"])
    candidate_train = np.asarray([j for j, c in enumerate(catalog) if c["family"] not in data["validationTargetFamilies"]])
    # Hard negatives and all other candidates in the training target families; no validation-family label fitting.
    tx = x[train_ids][:, candidate_train].reshape(-1, x.shape[-1])
    ty = (labels[train_ids, None] == candidate_train[None, :]).astype(np.float32).ravel()
    vx = x[val_ids].reshape(-1, x.shape[-1])
    vy = (labels[val_ids, None] == np.arange(len(catalog))[None, :]).astype(np.float32).ravel()
    scaler = StandardScaler().fit(tx)
    tx, vx = scaler.transform(tx).astype(np.float32), scaler.transform(vx).astype(np.float32)
    truth, val_rows = labels[val_ids], [rows[i] for i in val_ids]
    report, predictions = {}, {}

    def record(name, scores, extra=None):
        threshold, margin = calibrate(scores, truth)
        report[name] = metrics(scores, truth, threshold, margin, val_rows) | (extra or {})
        predictions[name] = mentions(scores, threshold, margin).tolist()
        print(name, report[name]["namesCorrect"], "/", len(truth), flush=True)

    exact = np.asarray([[float(normalize(r["text"]) == normalize(c["name"])) for c in catalog] for r in val_rows])
    record("exact", exact)
    record("alias", aliases[val_ids])
    record("rapidfuzz", lexical[val_ids])
    record("embedding", e["mentions"][val_ids] @ e["candidates"].T)
    start = time.perf_counter()
    logistic = LogisticRegression(C=1, class_weight="balanced", max_iter=300, random_state=CONFIG["seeds"][0]).fit(tx, ty)
    record("logistic", logistic.predict_proba(vx)[:, 1].reshape(len(truth), len(catalog)),
           {"trainingSeconds": time.perf_counter() - start})
    write(args.out / "logistic.json", {"featureVersion": FEATURE_VERSION, "mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(),
          "coef": logistic.coef_.tolist(), "intercept": logistic.intercept_.tolist(), "productionActivation": "WITHHELD"})
    gpu = [torch.tensor(a, device=device) for a in (tx, ty, vx, vy)]
    for name, hidden in CONFIG["architectures"].items():
        for seed in CONFIG["seeds"]:
            start = time.perf_counter()
            model, scores, details = train(name, hidden, seed, *gpu, args.out, device)
            key = f"{name}-{seed}"
            record(key, scores.reshape(len(truth), len(catalog)), details | {"trainingSeconds": time.perf_counter() - start})
            layers = [{"weight": m.weight.detach().cpu().tolist(), "bias": m.bias.detach().cpu().tolist()}
                      for m in model if isinstance(m, torch.nn.Linear)]
            artifact = args.out / f"{key}.json"
            write(artifact, {"featureVersion": FEATURE_VERSION, "productionActivation": "WITHHELD", "modelVersion": key,
                  "mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(), "layers": layers,
                  "threshold": report[key]["threshold"], "minimumMargin": report[key]["margin"],
                  "encoderRevision": metadata["encoder"]["revision"]})
            verified = VerifiedHead(artifact, hashlib.sha256(artifact.read_bytes()).hexdigest())
            unscaled = x[val_ids].reshape(-1, x.shape[-1])
            indices = (0, len(unscaled) // 2, len(unscaled) - 1)
            if max(abs(verified.score(unscaled[i].tolist()) - float(scores[i])) for i in indices) > 1e-4:
                raise ValueError("Numeric export replay mismatch")
            del model
    winner = max(report, key=lambda k: (report[k]["nameAccuracy"], -report[k]["unknownAccepted"], -report[k].get("parameters", 0)))
    write(args.out / "predictions.json", {"validationIds": [r["id"] for r in val_rows], "expected": truth.tolist(), "predicted": predictions})
    write(args.out / "report.json", {"scope": "AI-assisted synthetic DEVELOPMENT; thresholds/early stopping selected on this validation; not independent acceptance",
          "catalogSize": len(catalog), "datasetSha256": metadata["datasetSha256"], "featureVersion": FEATURE_VERSION,
          "features": x.shape[-1], "trainPairCount": len(tx), "validationPairCount": len(vx), "methods": report,
          "developmentWinner": winner, "environment": {"python": platform.python_version(), "torch": torch.__version__,
          "device": device, "gpu": torch.cuda.get_device_name() if device == "cuda" else None,
          "peakCudaBytes": torch.cuda.max_memory_allocated() if device == "cuda" else 0},
          "productionActivation": "WITHHELD", "protectedDataUsed": False})
    write(args.out / "manifest.json", {"productionActivation": "WITHHELD", "files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
          for p in sorted(args.out.iterdir()) if p.is_file()}, "freshIndependentEvaluation": "REQUIRED", "academicApproval": "UNCONFIRMED"})


if __name__ == "__main__":
    main()
