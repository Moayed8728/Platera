"""Compare encoders on training allocation, then cache features and seal weak labels."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch

from combined_data import digest, write
from combined_labels import FIELDS, count, output_csv
from combined_features import Encoder, Engine, seal_spec
from resource_guard import Guard


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def priority(row):
    return hashlib.sha256(("encoder-pilot-v1:" + row["id"]).encode()).digest()[:8]


def pilot(data, ontology, args, guard):
    selection = [r for r in data if r["role"] == "selection" and r["decision"] == "MATCH"]
    by_locale = {}
    for row in selection:
        if row["language"] in {"ms","ms-en","id"}:
            by_locale.setdefault(row["id"], row)
    representative = sorted(selection, key=priority)[:1000]
    roster = list({r["id"]:r for r in [*representative, *by_locale.values()]}.values())
    if not roster:
        raise ValueError("The fitting allocation needs supported selection groups")
    results = {}
    for name,directory,receipt in [("small",args.small,None),("base",args.base,args.base_receipt)]:
        specification = seal_spec(directory, receipt)
        encoder = Encoder(directory, specification, args.device, args.batch)
        engine = Engine(ontology, encoder, guard)
        recovered, first, latencies = [], [], []
        stage_start = time.perf_counter()
        for offset in range(0,len(roster),128):
            rows = roster[offset:offset+128]
            texts = [row["text"] for row in rows]
            start = time.perf_counter()
            data = engine.batch(texts, encoder.encode(texts,guard))
            latencies.append((time.perf_counter()-start)*1000/len(rows))
            targets = np.array([engine.lex.ids[row["concept"]] for row in rows])
            recovered.extend((data["ids"]==targets[:,None]).any(1).tolist())
            first.extend((data["dense_best"][:,0]==targets).tolist())
        results[name] = {"retrieved_at_12": sum(recovered), "dense_top1": sum(first), "support": len(roster),
                         "seconds": time.perf_counter()-stage_start, "median_batched_ms_per_title": float(np.median(latencies)),
                         "encoder_spec": specification}
        print(f"Training-only encoder pilot {name} {sum(recovered)}/{len(roster)} retrieved, "
              f"{sum(first)}/{len(roster)} dense top one", flush=True)
        del engine, encoder
        if args.device == "cuda":
            torch.cuda.empty_cache()
    selected = max(results, key=lambda name: (results[name]["retrieved_at_12"], results[name]["dense_top1"],
                                               -results[name]["median_batched_ms_per_title"]))
    return {"selection_rule":"training-selection shortlist recall, dense top one, then latency",
            "selected": selected, "comparisons": results,
            "pilot_roster_ids_sha256": hashlib.sha256("\n".join(r["id"] for r in roster).encode()).hexdigest()}


def cached(role, rows, engine, folder, guard):
    target = folder/f"{role}-cache"
    target.mkdir(exist_ok=True)
    selected = [r for r in rows if r["decision"] != "QUARANTINE"]
    output = []
    for start in range(0,len(selected),256):
        path = target/f"{start:08d}.npz"
        chunk = selected[start:start+256]
        ids = np.array([r["id"] for r in chunk])
        if path.is_file():
            with np.load(path,allow_pickle=False) as data:
                if not np.array_equal(ids, data["record_ids"]):
                    raise ValueError("Cached feature roster changed")
        else:
            texts = [row["text"] for row in chunk]
            q = engine.encoder.encode(texts, guard)
            fields = engine.batch(texts,q)
            partial = path.with_suffix(".partial")
            with partial.open("wb") as stream:
                np.savez(stream, **fields, record_ids=ids)
            partial.replace(path)
        output.append(path)
        if start and start% (256*24) == 0:
            print(f"{role}: cached {start:,}/{len(selected):,} eligible titles", flush=True)
    return selected, output


def fetch_blocks(paths):
    blocks = {}
    for path in paths:
        with np.load(path,allow_pickle=False) as data:
            for name,value in data.items():
                blocks.setdefault(name,[]).append(value)
    return {name: np.concatenate(values) for name,values in blocks.items()}


def evidence_gate(rows, features, lex):
    positive = np.array([row["decision"]=="MATCH" and row["role"]=="fit" and row["origin"]=="observed"
                         for row in rows])
    gold = np.array([lex.ids.get(row["concept"],-1) for row in rows])
    aligned = positive & (features["dense_best"][:,0]==gold)
    score = features["dense_leaders"][:,0]
    margin = score-features["dense_leaders"][:,1]
    if aligned.sum()<50:
        raise ValueError("Insufficient observed fit matches to freeze the semantic labeling screen")
    return {"minimum_cosine": max(.78,float(np.quantile(score[aligned],.10))),
            "minimum_margin": max(.012,float(np.quantile(margin[aligned],.10))), "fit_reference_rows": int(aligned.sum()),
            "requires": "specific taxonomy, a corroborating generic/translated product name, and first semantic candidate"}


def apply_gate(rows, features, lex, gate):
    allowed = set()
    weak = Counter()
    for n,row in enumerate(rows):
        if row["decision"]=="VERIFY":
            score,alternate = features["dense_leaders"][n]
            if (features["dense_best"][n,0]==lex.ids[row["concept"]] and score>=gate["minimum_cosine"]
                    and score-alternate>=gate["minimum_margin"]):
                row.update(decision="MATCH", evidence="category-secondary-name-and-frozen-semantic-verification")
                weak["accepted"] += 1
            else:
                row.update(decision="QUARANTINE", concept="", evidence="semantic-verification-inconclusive")
                weak["quarantined"] += 1
        if row["decision"]!="QUARANTINE":
            allowed.add(row["id"])
    return np.array([i for i,row in enumerate(rows) if row["id"] in allowed]), dict(weak)


def build(args):
    args.out.mkdir(exist_ok=True)
    stage = {p:args.labels/f"{p}-stage.csv" for p in ("train","validation")}
    ontology_path = args.labels/"ontology.json"
    ontology = json.loads(ontology_path.read_bytes())
    expected = json.loads((args.labels/"label-stage.json").read_bytes())
    if digest(ontology_path)!=expected["ontology_sha256"] or any(
            digest(path)!=expected["stage_sha256"][path.name] for path in stage.values()):
        raise ValueError("Frozen weak-label stage changed")
    train = read_csv(stage["train"])
    pilot_file = args.out/"encoder-pilot.json"
    marker = args.out/"cache-policy.json"
    policy = {"label_stage": digest(args.labels/"label-stage.json"), "device": args.device, "batch": args.batch,
              "feature_code": digest(Path(__file__).with_name("combined_features.py")),
              "known_encoders": {"small":seal_spec(args.small), "base":seal_spec(args.base,args.base_receipt)}}
    if marker.exists() and json.loads(marker.read_bytes())!=policy:
        raise ValueError("Use a fresh output after dataset or feature policy changes")
    write(marker, policy)
    with Guard(args.out/"resource.jsonl",None,None,args.device=="cuda",platform_mode=True) as guard:
        experiment = json.loads(pilot_file.read_bytes()) if pilot_file.exists() else pilot(train,ontology,args,guard)
        write(pilot_file, experiment)
        selected = experiment["selected"]
        spec = experiment["comparisons"][selected]["encoder_spec"]
        engine = Engine(ontology, Encoder(args.small if selected=="small" else args.base,spec,args.device,args.batch),guard)
        results = {}
        for part in ("train","validation"):
            rows = train if part=="train" else read_csv(stage[part])
            roster, blocks = cached(part, rows, engine,args.out,guard)
            features = fetch_blocks(blocks)
            if part=="train":
                gate = evidence_gate(roster,features,engine.lex)
                write(args.out/"semantic-label-gate.json",gate)
            indices, weak = apply_gate(roster,features,engine.lex,gate)
            eligible = [roster[i] for i in indices]
            output_csv(args.out/f"{part}-labeled.csv",FIELDS,eligible)
            output_csv(args.out/f"{part}-quarantine.csv",FIELDS,(row for row in rows if row["decision"]=="QUARANTINE"))
            target = args.out/f"{part}-features.npz"
            with target.with_suffix(".partial").open("wb") as stream:
                np.savez(stream, **{name:value[indices] for name,value in features.items()})
            target.with_suffix(".partial").replace(target)
            results[part] = count(rows) | {"semantic_verification": weak, "eligible_rows": len(eligible)}
            print(f"{part}: {len(eligible):,} frozen labels, semantic verification {weak}",flush=True)
        write(args.out/"dataset-manifest.json", {"ontology_sha256": digest(ontology_path),
              "validation_labels_frozen_before_head_training": True, "results": results,
              "semantic_gate": gate, "encoder": spec, "encoder_selection": selected,
              "files": {p.name:digest(p) for p in args.out.iterdir() if p.is_file() and
                        (p.suffix in {".csv",".npz"} or p.name in {"semantic-label-gate.json","encoder-pilot.json"})}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--small", type=Path, required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--base-receipt", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu","cuda"),default="cuda")
    parser.add_argument("--batch", type=int, default=40)
    torch.set_num_threads(4)
    build(parser.parse_args())
