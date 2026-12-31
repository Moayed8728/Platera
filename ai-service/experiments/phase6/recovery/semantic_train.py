"""Train local E5 matching heads with monitored, resumable development runs."""

import argparse
import json
import os
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import save_file
from scipy.optimize import minimize_scalar
from scipy.special import softmax
import torch
from torch.nn import functional as F

from matching import ambiguity, normalize
from resource_guard import Guard, ResourceStop
from semantic_data import SCOPE
from semantic_ranker import (WIDTHS, Ranker, calibrate, decide, decision_metrics, features, label_indices,
                             lexical_bank, negatives, paired, ranking_loss)
from splits import SPLITS, hash_file, validate, write_json

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from encoder import Encoder, MODEL, REVISION, WEIGHTS_SHA256
from semantic_encoder import LocalEncoder, encoder_spec


def atomic_checkpoint(path, state):
    part = path.with_suffix(".part")
    torch.save(state, part)
    os.replace(part, path)


def compatible_manifest(path):
    data = json.loads(path.read_bytes())
    if data.get("scope") != SCOPE or validate(data["rows"]) != data["sizes"]:
        raise ValueError("Use the public development corpus built by semantic_data.py")
    return data


def cached_features(rows, catalog, args, guard, spec):
    normal = [normalize(r["text"]) for r in rows]
    aliases = [normalize(name) for item in catalog for name in (item["name"], *item["aliases"])]
    feature_path = args.out / "features-v1.npz"
    if feature_path.exists():
        with np.load(feature_path, allow_pickle=False) as ready:
            return tuple(ready[key] for key in ("pair", "context")), {
                key: ready[key] for key in ("dense", "sparse", "rapidfuzz", "aliases")}
    cache = args.data.parent / f"embeddings-{spec['revision'][:8]}-{args.device}-{'amp' if args.device == 'cuda' else 'fp32'}"
    cache.mkdir(exist_ok=True)
    encoder = (Encoder(cache, device=args.device, batch_size=min(args.batch, 16), model_directory=args.e5)
               if spec["model"] == MODEL else LocalEncoder(args.e5, spec, args.device, min(args.batch, 16)))
    chunks = []
    inputs = normal + aliases
    cursor = 0
    size = encoder.batch_size
    while cursor < len(inputs):
        guard.check()
        batch = inputs[cursor:cursor + size]
        embeddings = [cache / (encoder.key(text) + ".npy") for text in batch]
        pending, cached = {}, {}
        for text, entry in zip(batch, embeddings, strict=True):
            vector = None
            if entry.exists():
                try:
                    vector = np.load(entry, allow_pickle=False)
                except (ValueError, OSError):
                    pass
            if isinstance(vector, np.ndarray) and vector.shape == (spec["dimension"],) and np.isfinite(vector).all():
                cached[text] = vector
            else:
                if isinstance(vector, np.lib.npyio.NpzFile):
                    vector.close()
                pending[text] = entry
        try:
            encoder.batch_size = size
            if pending:
                with torch.autocast("cuda", enabled=args.device == "cuda", dtype=torch.float16):
                    result = encoder.encode_transient(list(pending))
                for (text, entry), vector in zip(pending.items(), result, strict=True):
                    part = entry.with_suffix(".part")
                    with part.open("wb") as stream:
                        np.save(stream, vector, allow_pickle=False)
                    os.replace(part, entry)
                    cached[text] = vector
        except torch.cuda.OutOfMemoryError:
            if size == 1:
                raise ResourceStop("CUDA ran out of memory at batch size 1; cache and checkpoints are preserved") from None
            size = max(1, size // 2)
            torch.cuda.empty_cache()
            continue
        chunks.append(np.stack([cached[text] for text in batch]))
        cursor += len(batch)
    values = np.concatenate(chunks)
    if (values.shape != (len(inputs), spec["dimension"]) or not np.isfinite(values).all()
            or not np.allclose(np.linalg.norm(values, axis=1), 1., atol=1e-4)):
        raise ValueError("The local E5 cache contains an invalid embedding")
    pair, context, retrieval = features([r["text"] for r in rows], catalog, values[:len(rows)], values[len(rows):])
    part = feature_path.with_suffix(".part")
    with part.open("wb") as stream:
        np.savez_compressed(stream, pair=pair, context=context, **retrieval)
    os.replace(part, feature_path)
    return (pair, context), retrieval


def fit_one(name, arrays, targets, mined, setup, args, guard):
    train, select = setup
    pair, context = (torch.from_numpy(x) for x in arrays)
    gold = torch.from_numpy(targets)
    model = Ranker(pair.shape[-1], context.shape[-1], name).to(args.device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.002, weight_decay=.02)
    scaler = torch.amp.GradScaler("cuda", enabled=args.device == "cuda")
    counts = np.bincount(targets[train], minlength=pair.shape[1] + 2)
    weights = torch.from_numpy((np.maximum(counts, 1.) ** -.28).astype(np.float32)).to(args.device)
    weights /= weights.mean()
    negatives_cpu = torch.from_numpy(mined)
    checkpoint = args.out / f"{name}-resume.pt"
    curve, best, best_loss, failures = [], None, float("inf"), 0
    if checkpoint.is_file():
        previous = torch.load(checkpoint, map_location="cpu", weights_only=True)
        model.load_state_dict(previous["state"])
        optimizer.load_state_dict(previous["optimizer"])
        scaler.load_state_dict(previous["scaler"])
        curve, best, best_loss, failures = (previous[key] for key in ("curve", "best", "bestLoss", "failures"))
    for epoch in range(len(curve) + 1, args.epochs + 1) if failures < args.patience else ():
        generator = torch.Generator().manual_seed(args.seed + epoch)
        torch.manual_seed(args.seed + epoch)
        indices = torch.as_tensor(train)[torch.randperm(len(train), generator=generator)]
        model.train()
        train_loss = 0.
        train_correct = 0
        steps = list(indices.split(args.batch))
        optimizer.zero_grad(set_to_none=True)
        for step, batch in enumerate(steps):
            guard.check()
            features, ctx, truth = (tensor[batch].to(args.device) for tensor in (pair, context, gold))
            with torch.autocast("cuda", enabled=args.device == "cuda", dtype=torch.float16):
                logits = model(features, ctx)
                if name == "linear":
                    cost = F.cross_entropy(logits, truth, weight=weights)
                else:
                    cost = ranking_loss(logits, truth, negatives_cpu[batch].to(args.device), weights)
            accumulation = min(args.accumulate, len(steps) - (step // args.accumulate) * args.accumulate)
            scaler.scale(cost / accumulation).backward()
            if (step + 1) % args.accumulate == 0 or step == len(steps) - 1:
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 2.)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
            train_loss += float(cost.detach()) * len(batch)
            train_correct += int((logits.argmax(1) == truth).sum())
        probabilities = predict(model, pair, context, select, args, guard)
        target = targets[select]
        val_loss = float(-np.log(np.maximum(probabilities[np.arange(len(target)), target], 1e-20)).mean())
        curve.append({"epoch": epoch, "trainingObjective": train_loss / len(train), "validationCrossEntropy": val_loss,
                      "trainingTopDecisionAccuracy": train_correct / len(train),
                      "validationTopDecisionAccuracy": float((probabilities.argmax(1) == target).mean())})
        if val_loss < best_loss - 1e-6:
            best_loss, failures = val_loss, 0
            best = {key: tensor.detach().cpu().clone() for key, tensor in model.state_dict().items()}
        else:
            failures += 1
        atomic_checkpoint(checkpoint, {"state": model.state_dict(), "optimizer": optimizer.state_dict(),
                                       "scaler": scaler.state_dict(), "curve": curve, "best": best,
                                       "bestLoss": best_loss, "failures": failures})
        if failures >= args.patience:
            break
    if best is None:
        raise RuntimeError("No complete training epoch")
    model.load_state_dict(best)
    return model, curve, best_loss


def predict(model, pair, context, indices, args, guard):
    results = []
    model.eval()
    with torch.inference_mode():
        for chunk in np.array_split(indices, max(1, (len(indices) + args.batch - 1) // args.batch)):
            guard.check()
            with torch.autocast("cuda", enabled=args.device == "cuda", dtype=torch.float16):
                logits = model(pair[chunk].to(args.device), context[chunk].to(args.device))
            results.append(logits.float().softmax(1).cpu().numpy())
    return np.concatenate(results)


def lexical_predict(method, retrieval, texts, catalog):
    classes = len(catalog)
    if method == "exact":
        names = np.array([normalize(item["name"]) for item in catalog])
        values = (np.array([normalize(text) for text in texts])[:, None] == names).astype(np.float32)
    else:
        values = retrieval[method].copy()
    if method == "sparse":
        values = values / (1. + values)
    elif method == "dense":
        values = np.clip((values + 1) / 2, 0., 1.)
    output = np.column_stack((values, np.zeros((len(values), 2), dtype=np.float32)))
    explicit = [ambiguity(text, catalog) for text in texts]
    output[explicit, classes+1] = 1.01
    return output


def compare(data, params, probs, retrieval, selections):
    catalog, rows = data["catalog"], data["rows"]
    k = len(catalog)
    truth = label_indices(rows, catalog)
    cal, test = (selections[name] for name in ("calibrate", "benchmark"))
    for method in ("exact", "aliases", "rapidfuzz", "sparse", "dense"):
        if method == "exact" or method in retrieval:
            probs[method] = lexical_predict(method, retrieval, [r["text"] for r in rows], catalog)
    result, decisions = {}, {}
    for name, score in probs.items():
        temperature = None
        if name in WIDTHS:
            logits = np.log(np.maximum(score, 1e-20))
            def calibration_loss(value):
                values = softmax(logits[cal] / value, axis=1)
                return float(-np.log(np.maximum(values[np.arange(len(cal)), truth[cal]], 1e-20)).mean())

            temperature = float(minimize_scalar(calibration_loss, bounds=(.25, 5.), method="bounded").x)
            score = softmax(logits / temperature, axis=1)
        threshold, margin = calibrate(score[cal], truth[cal], k)
        final = decide(score[test], k, threshold, margin)
        decisions[name] = final
        result[name] = {"threshold": threshold, "margin": margin, "temperature": temperature,
                        "benchmark": decision_metrics(final, truth[test], k),
                        "byLanguage": {}, "bySource": {}, "byKind": {}}
        for field, dest in (("language", "byLanguage"), ("origin", "bySource"), ("kind", "byKind")):
            groups = np.array([rows[index][field] for index in test])
            for value in sorted(set(groups)):
                mask = groups == value
                result[name][dest][value] = decision_metrics(final[mask], truth[test][mask], k)
        if name in WIDTHS:
            ranking = np.argsort(-score[test, :k], axis=1, kind="stable")
            known = truth[test] < k
            ranks = np.where(ranking[known] == truth[test][known, None])[1] + 1
            result[name]["retrieval"] = {"top1": float((ranks <= 1).mean()), "top3": float((ranks <= 3).mean()),
                                         "mrr": float((1 / ranks).mean()), "supportedRows": len(ranks)}
            result[name]["benchmarkCrossEntropy"] = float(
                -np.log(np.maximum(score[test, truth[test]], 1e-20)).mean())
            confidence = score[test].max(axis=1)
            top = score[test].argmax(axis=1) == truth[test]
            bins = np.minimum((confidence * 10).astype(int), 9)
            result[name]["reliability10Bins"] = [
                {"count": int(len(p)), "meanConfidence": float(p.mean()), "rawTopAnswerAccuracy": float(hit.mean())}
                if len(p) else {"count": 0, "meanConfidence": None, "rawTopAnswerAccuracy": None}
                for index in range(10)
                for p, hit in [(confidence[bins == index], top[bins == index])]
            ]
            result[name]["ece10RawTopAnswer"] = float(sum(
                row["count"] * abs(row["meanConfidence"] - row["rawTopAnswerAccuracy"])
                for row in result[name]["reliability10Bins"] if row["count"]) / len(test))
    for name in WIDTHS.keys() & decisions.keys():
        result[name]["pairedBaselines"] = {other: paired(decisions[name], decisions[other], truth[test])
                                           for other in ("exact", "aliases", "rapidfuzz", "sparse", "dense", "linear")
                                           if other in decisions}
    return {"scope": SCOPE, "configuration": params, "methods": result, "activation": "WITHHELD"}


def main(args):
    torch.set_num_threads(2 if args.platform_thermal else 4)
    data = compatible_manifest(args.data)
    spec = encoder_spec(args.e5, args.encoder_receipt)
    args.out.mkdir(parents=True, exist_ok=True)
    state = args.out / "run-configuration.json"
    config = {"datasetSha256": hash_file(args.data), "architectures": args.architectures,
              **{key: getattr(args, key) for key in ("seed", "device", "batch", "accumulate", "epochs", "patience")},
              "thermalMode": "ACPI_PLATFORM" if args.platform_thermal else "CPU_PACKAGE",
              "encoder": spec | {"weightsSha256": spec["files"]["model.safetensors"],
                                 "pooling": "L2-normalized masked mean", "prefixes": "query for symmetric similarity"}}
    if state.exists():
        if json.loads(state.read_bytes()) != config:
            raise ValueError("Use a new run directory for changed model, data, seed or optimization settings")
        if (args.out / "report.json").is_file():
            raise ValueError("The completed run evidence is immutable")
    else:
        write_json(state, config)
    indices = {s: np.array([i for i, row in enumerate(data["rows"]) if row["split"] == s]) for s in SPLITS}
    with Guard(args.out / "resource.jsonl", args.cpu_log, args.cpu_column, args.device == "cuda", args.platform_thermal) as guard:
        arrays, retrieval = cached_features(data["rows"], data["catalog"], args, guard, spec)
        target = label_indices(data["rows"], data["catalog"])
        train, val = indices["train"], indices["select"]
        train_retrieval = {key: values[train] for key, values in retrieval.items()}
        mined = np.zeros((len(target), len(data["catalog"])), dtype=bool)
        mined[train] = negatives(train_retrieval, target[train], data["catalog"])
        records, scores = {}, {}
        for name in args.architectures:
            torch.manual_seed(args.seed)
            try:
                model, history, loss = fit_one(name, arrays, target, mined, (train, val), args, guard)
            except torch.cuda.OutOfMemoryError as error:
                raise ResourceStop("CUDA head training stopped after OOM. Restart with a smaller batch in a new run directory.") from error
            scores[name] = predict(model, *(torch.from_numpy(a) for a in arrays), np.arange(len(target)), args, guard)
            path = args.out / f"{name}.safetensors"
            save_file({key: tensor.detach().cpu().contiguous() for key, tensor in model.state_dict().items()}, path)
            records[name] = {"history": history, "selectedValidationCrossEntropy": loss, "weightsSha256": hash_file(path),
                             "parameters": sum(p.numel() for p in model.parameters()), "weightsBytes": path.stat().st_size}
        chosen = {label: min((name for name in records if name.startswith(label)),
                             key=lambda n: records[n]["selectedValidationCrossEntropy"], default=None) for label in ("ann-", "dnn-")}
        report = compare(data, config, scores, retrieval, indices)
        write_json(args.out / "report.json", report | {"training": records, "selectedByValidationLoss": chosen})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "e5", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    thermal = parser.add_mutually_exclusive_group(required=True)
    thermal.add_argument("--cpu-log", type=Path)
    thermal.add_argument("--platform-thermal", action="store_true")
    parser.add_argument("--cpu-column")
    parser.add_argument("--encoder-receipt", type=Path)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--architectures", nargs="+", choices=tuple(WIDTHS), default=list(WIDTHS))
    parser.add_argument("--seed", type=int, default=60117)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--accumulate", type=int, default=4)
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--patience", type=int, default=10)
    args = parser.parse_args()
    if args.cpu_log and not args.cpu_column:
        parser.error("Select the exact verified CPU package-temperature column")
    if args.platform_thermal and args.batch > 16:
        parser.error("Keep the fallback microbatch at 16 or fewer samples")
    if not 1 <= args.batch <= 32 or min(args.accumulate, args.epochs, args.patience) < 1:
        parser.error("Use positive training settings and a batch size of 1–32")
    try:
        main(args)
    except ResourceStop as error:
        parser.exit(2, f"{error}\n")
