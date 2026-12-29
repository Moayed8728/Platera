"""Grouped development comparison of compact lexical/E5 ranking heads."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch
from rapidfuzz import fuzz

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from data import normalize
from encoder import Encoder
from splits import hash_file, validate, write_json

ASK = "?"
NO_MATCH = -1
ASK_INDEX = -2
SEED = 77403
ARCHITECTURES = {"linear": (), "ann": (16,), "dnn": (24, 12)}
# Declared concept disambiguation, limited to a catalogue with multiple members.
VAGUE = {"rice": "rice", "beras": "rice", "milk": "dairy", "susu": "dairy",
         "noodles": "noodle", "mi": "noodle", "chicken": "chicken", "ayam": "chicken",
         "egg": "egg", "telur": "egg", "chili": "chili", "cili": "chili"}


def ambiguity(text, catalog):
    name = normalize(text)
    family = VAGUE.get(name)
    exact = sum(name in {normalize(item["name"]), *(normalize(alias) for alias in item["aliases"])}
                for item in catalog)
    return exact > 1 or bool(family and sum(item["family"] == family for item in catalog) > 1)


def lexical_features(text, aliases):
    scores = [(fuzz.WRatio(text, name), name) for name in aliases]
    ratio, best = max(scores)
    tokens, expected = set(text.split()), set(best.split())
    overlap = tokens & expected
    return [ratio / 100, fuzz.ratio(text, best) / 100, fuzz.token_sort_ratio(text, best) / 100,
            len(overlap) / max(len(expected), 1), len(overlap) / max(len(tokens), 1),
            float(text in aliases), float(any(f" {name} " in f" {text} " for name in aliases))]


def matrix(rows, catalog, encoder):
    aliases = [[normalize(item["name"]), *(normalize(alias) for alias in item["aliases"])] for item in catalog]
    candidate_texts = [alias for group in aliases for alias in group]
    candidate_vectors = encoder.encode(candidate_texts)
    mentions = [row["text"] for row in rows]
    vectors = np.concatenate([encoder.encode_transient(mentions[i:i + 64])
                              for i in range(0, len(mentions), 64)])
    similarities = vectors @ candidate_vectors.T
    groups = np.cumsum([0] + list(map(len, aliases)))
    result = [
        [lexical_features(normalize(text), names) +
         [float(similarities[i, groups[j]:groups[j + 1]].max()), float(similarities[i, groups[j]])]
         for j, names in enumerate(aliases)] for i, text in enumerate(mentions)
    ]
    return np.asarray(result, dtype=np.float32)


def decide(scores, explicit_ask, threshold, margin, ask_on_tie):
    indices = np.argsort(-scores, axis=1, kind="stable")
    first = indices[:, 0]
    values, runner = scores[np.arange(len(scores)), first], scores[np.arange(len(scores)), indices[:, 1]]
    confident = values >= threshold
    tied = values - runner < margin
    return np.where(explicit_ask | (confident & tied & ask_on_tie), ASK_INDEX,
                    np.where(confident & ~tied, first, NO_MATCH))


def metrics(found, expected, rows):
    unknown, known, vague = expected == NO_MATCH, expected >= 0, expected == ASK_INDEX
    correct = found == expected
    proposals = int((found >= 0).sum())
    right = int((known & correct).sum())
    return {"correct": int(correct.sum()), "total": len(rows), "accuracy": float(correct.mean()),
            "knownCorrect": int((known & correct).sum()), "known": int(known.sum()),
            "unknownAccepted": int((unknown & (found >= 0)).sum()), "unknown": int(unknown.sum()),
            "vagueAsked": int((vague & correct).sum()), "vague": int(vague.sum()),
            "asked": int((found == ASK_INDEX).sum()),
            "precision": right / proposals if proposals else None,
            "recall": right / known.sum() if known.any() else None,
            "f1": 2 * right / (proposals + known.sum()) if proposals + known.sum() else None,
            "byLanguage": {lang: {"correct": int(sum(hit for row, hit in zip(rows, correct) if row["language"] == lang)),
                                  "total": sum(row["language"] == lang for row in rows)}
                           for lang in sorted({row["language"] for row in rows})}}


def calibrate(scores, explicit_ask, truth):
    unknown = int((truth == NO_MATCH).sum())
    if not unknown or not (truth >= 0).any():
        raise ValueError("Calibration needs both matchable and unsupported names")
    maxima = scores.max(axis=1)
    settings = []
    for threshold in sorted({*maxima.tolist(), *(np.nextafter(maxima, np.inf).tolist())}):
        for margin in (0.0, .01, .025, .05, .10):
            for ask in (False, True):
                found = decide(scores, explicit_ask, threshold, margin, ask)
                errors = int(((truth == NO_MATCH) & (found >= 0)).sum())
                if errors <= int(.02 * unknown):
                    settings.append((int((found == truth).sum()), -errors, threshold, margin, ask))
    if not settings:
        raise ValueError("No threshold meets the predeclared calibration cap")
    return max(settings)[2:]


def fit(features, labels, selected, selection_labels, hidden):
    torch.manual_seed(SEED)
    train_x, select_x = map(torch.from_numpy, (features, selected))
    # The fixed zero reference logit represents NO_MATCH in the listwise objective.
    def targets(values):
        return torch.tensor(np.where(values < 0, features.shape[1], values), dtype=torch.long)

    widths = (features.shape[-1], *hidden, 1)
    layers = []
    for i, (before, after) in enumerate(zip(widths, widths[1:])):
        layers.append(torch.nn.Linear(before, after))
        if i < len(widths) - 2:
            layers.extend([torch.nn.ReLU(), torch.nn.Dropout(.2)])
    model = torch.nn.Sequential(*layers)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.008, weight_decay=.01)

    def loss(x, target):
        logits = model(x).squeeze(-1)
        return torch.nn.functional.cross_entropy(torch.cat([logits, torch.zeros(len(x), 1)], dim=1), target)

    best, stale, curve, state = float("inf"), 0, [], None
    training_y, select_y = targets(labels), targets(selection_labels)
    for epoch in range(1, 81):
        model.train()
        total = 0.
        for batch in torch.randperm(len(train_x)).split(32):
            optimizer.zero_grad()
            value = loss(train_x[batch], training_y[batch])
            value.backward()
            optimizer.step()
            total += value.item() * len(batch)
        model.eval()
        with torch.inference_mode():
            val = loss(select_x, select_y).item()
        curve.append({"epoch": epoch, "trainingLoss": total / len(train_x), "selectionLoss": val})
        if val < best - 1e-5:
            best, stale = val, 0
            state = {key: value.clone() for key, value in model.state_dict().items()}
        else:
            stale += 1
            if stale == 10:
                break
    model.load_state_dict(state)
    return model, curve


def scores(model, x):
    with torch.inference_mode():
        logits = model(torch.from_numpy(x)).squeeze(-1)
        probabilities = torch.softmax(torch.cat([logits, torch.zeros(len(x), 1)], dim=1), dim=1)
        return probabilities[:, :-1].double().numpy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--e5", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--device", default="cpu", choices=("cpu", "cuda"))
    args = parser.parse_args()
    torch.set_num_threads(4)
    dataset = json.loads(args.data.read_bytes())
    sizes = validate(dataset["rows"])
    if not all(sizes.values()):
        raise ValueError("Missing development partition")
    args.out.mkdir(parents=True, exist_ok=False)
    catalog = dataset["catalog"]
    ids = {item["id"]: i for i, item in enumerate(catalog)}
    encoder = Encoder(args.out / "catalog-cache", args.device, model_directory=args.e5)
    parts = {}

    def part(split):
        rows = [row for row in dataset["rows"] if row["split"] == split]
        truth = np.array([ASK_INDEX if row["label"] == ASK else ids.get(row["label"], NO_MATCH) for row in rows])
        return rows, truth, np.array([ambiguity(row["text"], catalog) for row in rows]), matrix(rows, catalog, encoder)

    for split in ("train", "select", "calibrate"):
        parts[split] = part(split)
    tx, sx = parts["train"][3], parts["select"][3]
    mean = tx.mean(axis=(0, 1), dtype=np.float32)
    scale = np.maximum(tx.std(axis=(0, 1)), .01)
    calibration_rows, cy, ca, cx = parts["calibrate"]
    models, settings, receipts = {}, {}, {}
    for name, width in ARCHITECTURES.items():
        model, curve = fit((tx - mean) / scale, parts["train"][1],
                           (sx - mean) / scale, parts["select"][1], width)
        models[name] = model
        layers = [{"weight": layer.weight.tolist(), "bias": layer.bias.tolist()}
                  for layer in model if isinstance(layer, torch.nn.Linear)]
        write_json(args.out / f"{name}-weights.json", {"widths": width, "layers": layers})
        receipts[name] = {"curve": curve, "parameters": sum(value.numel() for value in model.parameters())}
    for name in ("exact", "rapidfuzz", "e5", *models):
        values = method_scores(name, models, cx, mean, scale)
        setting = settings[name] = calibrate(values, ca, cy)
        receipts.setdefault(name, {})["calibration"] = metrics(decide(values, ca, *setting), cy, calibration_rows)
    write_json(args.out / "configuration.json", {"seed": SEED, "datasetSha256": hash_file(args.data),
               "scale": scale.tolist(), "mean": mean.tolist(), "settings": settings, "encoder": encoder.provenance(),
               "comparison": "All methods predeclared; benchmark does not select a candidate", "activation": "WITHHELD"})
    rows, truth, explicit_ask, x = part("benchmark")
    for name, setting in settings.items():
        found = decide(method_scores(name, models, x, mean, scale), explicit_ask, *setting)
        receipts[name]["benchmark"] = metrics(found, truth, rows)
        print(name, receipts[name]["benchmark"], flush=True)
    write_json(args.out / "report.json", {"scope": dataset["scope"], "sizes": sizes, "methods": receipts,
               "artifactHashes": {path.name: hash_file(path) for path in args.out.glob("*.json")}})


def method_scores(name, models, x, mean, scale):
    if name in models:
        return scores(models[name], (x - mean) / scale)
    return x[:, :, {"exact": 5, "rapidfuzz": 0, "e5": 7}[name]].astype(np.float64)


if __name__ == "__main__":
    main()
