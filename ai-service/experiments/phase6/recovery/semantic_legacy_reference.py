"""Compare frozen Phase 6 matching heads on the public development benchmark."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import torch

from resource_guard import Guard
from semantic_ranker import decision_metrics, label_indices
from semantic_train import compatible_manifest
from splits import hash_file, write_json
from candidates import checked_json, head_scores
from cache_embeddings import description
from encoder import Encoder
from train_matching import feature_matrix


PHASE6_HEADS = ("ann-20261229-risk2-v1", "dnn-20261228-risk2-v1")
ROOT = Path(__file__).resolve().parents[4]


def frozen_comparison(args):
    data = compatible_manifest(args.data)
    published = json.loads((args.bundle / "catalog.json").read_bytes())
    catalog = published if isinstance(published, list) else published["catalog"]
    if {row["id"] for row in catalog} != {row["id"] for row in data["catalog"]}:
        raise ValueError("Archived and recovery matching taxonomies differ")
    held = [row for row in data["rows"] if row["split"] == "benchmark"]
    expected = label_indices(held, catalog)
    size = len(catalog)
    protocol = json.loads((ROOT / "docs/evaluation/phase6/protocol.json").read_bytes())
    matching = protocol["studies"]["matching"]
    fingerprints = {entry["name"]: entry["artifactSha256"] for entry in matching["candidates"]
                    if entry["name"] in PHASE6_HEADS or entry["name"] == "logistic"}
    heads = {}
    for name in (*PHASE6_HEADS, "logistic"):
        file = f"matching/{name}.json" if name == "logistic" else f"calibration/{name}.json"
        heads[name] = checked_json(args.bundle / file, fingerprints[name][file])
    for file in ("catalog.json", "matching/report.json"):
        if hash_file(args.bundle/file) != fingerprints["logistic"][file]:
            raise ValueError(f"Archived matching baseline artifact changed: {file}")
    training = json.loads((args.bundle / "matching/report.json").read_bytes())
    logistic = training["methods"]["logistic"]
    settings = {name: (head["threshold"], head["minimumMargin"]) for name, head in heads.items() if name != "logistic"}
    settings["logistic"] = (logistic["threshold"], logistic["margin"])
    outputs = {name: [] for name in heads}
    args.out.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(2)
    timings = []
    with Guard(args.out / "resource.jsonl", None, None, True, platform_mode=True) as guard:
        encoder = Encoder(args.out / "catalog-cache", device="cuda", batch_size=8,
                          model_directory=args.bundle / "pretrained/e5")
        passages = []
        titles = [description(item) for item in catalog]
        for offset in range(0, len(titles), 8):
            guard.check()
            passages.extend(encoder.encode(titles[offset:offset + 8]))
        for offset in range(0, len(held), 8):
            guard.check()
            rows = held[offset:offset+8]
            started = perf_counter()
            queries = encoder.encode_transient([row["text"] for row in rows])
            features, _, _ = feature_matrix(rows, catalog, queries, np.asarray(passages))
            for name, head in heads.items():
                if name == "logistic":
                    z = ((features - head["mean"]) / head["scale"]) @ np.array(head["coef"])[0] + head["intercept"][0]
                    scores = np.exp(-np.logaddexp(0, -z))
                else:
                    scores = head_scores(head, features.reshape(-1, features.shape[-1])).reshape(len(rows), size)
                cut, gap = settings[name]
                for row in scores:
                    order = sorted(range(size), key=lambda i: (-row[i], catalog[i]["id"]))
                    best, second = order[:2]
                    outputs[name].append(best if row[best] >= cut and row[best]-row[second] >= gap else size)
            timings.append((perf_counter() - started) * 1000 / len(rows))
    results = {}
    for name, labels in outputs.items():
        guesses = np.array(labels)
        source = {}
        for key in sorted({row["origin"] for row in held}):
            mask = np.array([row["origin"] == key for row in held])
            source[key] = decision_metrics(guesses[mask], expected[mask], size)
        results[name] = {"benchmark": decision_metrics(guesses, expected, size),
                         "bySource": source, "threshold": settings[name][0], "margin": settings[name][1]}
    write_json(args.out / "report.json", {"scope": "Frozen development comparisons only", "datasetSha256": hash_file(args.data),
                                         "methods": results, "activation": "WITHHELD",
                                         "sharedBatchPipelineMsPerRowP50": float(np.median(timings))})
    development_index = {item["id"]: i for i, item in enumerate(data["catalog"])}
    mapping = [development_index[item["id"]] for item in catalog] + [size]
    write_json(args.out / "private-decisions.json", {key: [mapping[p] for p in values] for key,values in outputs.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "bundle", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    frozen_comparison(parser.parse_args())
