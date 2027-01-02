"""Freeze and check offline contextual matching variants on development data only."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits
import torch

from acceptance_policy import acceptance_score, decide, proposal
from combined_data import digest, write
from combined_features import Encoder, Engine
from combined_labels import output_csv
from combined_train import apply_policy, baseline_evidence, raw_predictions, subset, targets, title_guards
from matching_boundary import MatchingBoundary, recovered_decision
from recall_study import FAMILIES, ORIGINAL, inputs, rates, reliability, subfold
from resource_guard import Guard
from review_combined import checked_bundle
from rules import unpack


POLICY_SHA256 = "f86766d0b98d4145d03dabedd7c0eed042237fdcb6f9555cc5d62d80b050aa35"
VARIANTS = ("fallback", "context-guard", "verified-identity")
METHODS = (*FAMILIES, "hybrid")
FIXTURE = Path(__file__).with_name("recovery-development.tsv")
SOURCE = tuple(Path(__file__).with_name(name) for name in (
    "matching_boundary.py", "matching_recovery_study.py", "acceptance_policy.py",
    "combined_features.py", "combined_train.py", "recall_study.py"
))


def read_fixture():
    with FIXTURE.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file, delimiter="\t"))
    titles = {unpack(row["text"]) for row in rows}
    if (len(titles) != len(rows) or "" in titles or len({row["id"] for row in rows}) != len(rows)
            or Counter(row["decision"] for row in rows) != {"MATCH": 48, "NO_MATCH": 48, "ASK": 48}):
        raise ValueError("Unexpected authored development fixture")
    return rows, titles


def development_overlap(base, titles):
    audit = {}
    for name in ("train-stage.csv", "validation-stage.csv"):
        source = base / "labels" / name
        with source.open(encoding="utf-8-sig", newline="") as file:
            checks = [unpack(row["text"]) in titles for row in csv.DictReader(file)]
        audit[name] = {"rows": len(checks), "matches": sum(checks), "sha256": digest(source)}
    if any(entry["matches"] for entry in audit.values()):
        raise ValueError(f"Exact normalized overlap with older development material: {audit}")
    return audit


def verified(base, policy_path):
    bundle = base / "reviewer-package"
    if checked_bundle(bundle) != ORIGINAL or digest(policy_path) != POLICY_SHA256:
        raise ValueError("A frozen input has changed")
    policy = json.loads(policy_path.read_bytes())
    config = json.loads((bundle / "inference.json").read_bytes())
    if policy["fallback_manifest_sha256"] != ORIGINAL or digest(SOURCE[2]) != policy["runtime_policy_sha256"]:
        raise ValueError("Incompatible policy and runner")
    weights = {name: digest(bundle / config["models"][name]["weights"]) for name in FAMILIES}
    for name in FAMILIES:
        candidate = policy["candidates"][name]
        if (candidate["original_weights_sha256"] != weights[name]
                or candidate["selected_budget"] != "0.04"
                or candidate["operating_points"]["0.04"]["method"] != "class_logistic"):
            raise ValueError("Expected optimized 4 percent class-aware policy with original head")
    identity = {"fallback_manifest_sha256": ORIGINAL, "policy_sha256": POLICY_SHA256,
                "weights_sha256": weights, "fixture_sha256": digest(FIXTURE),
                "source_sha256": {path.name: digest(path) for path in SOURCE}}
    return bundle, config, policy, identity


def apply_variants(old, ids, evidence, size):
    return {variant: np.array([recovered_decision(answer, cid, proof, size, variant)
                               for answer, cid, proof in zip(old, ids, evidence, strict=True)])
            for variant in VARIANTS}


def methods(bundle, config, policy, data, rows, lex, device, guard):
    size = len(lex.items)
    guards = title_guards(rows, lex)
    boundary = MatchingBoundary(lex)
    evidence = [boundary.analyze(row["text"]) for row in rows]
    for name in FAMILIES:
        head = config["models"][name]
        parameters = head["parameters"]
        candidate = policy["candidates"][name]
        profile = candidate["operating_points"][candidate["selected_budget"]]
        rank, logits, _ = raw_predictions(bundle / head["weights"], head["architecture"], data, device, guard)
        observed = proposal(rank, logits, data, parameters["temperature"])
        kind = profile["method"]
        score = acceptance_score(kind, candidate["fitted_models"][kind], observed,
                                 [item["hierarchy"] for item in lex.items])
        old = decide(observed, score, observed["margin"], guards, profile, size, parameters["ask_threshold"])
        yield name, observed["cid"], score, apply_variants(old, observed["cid"], evidence, size)
    hybrid = baseline_evidence("hybrid", data)
    profile = config["baseline_policies"]["hybrid"]
    old = apply_policy(hybrid, profile["match_threshold"], profile["ask_threshold"], size,
                       guards if profile["use_title_guards"] else None)
    yield "hybrid", hybrid[0], hybrid[1], apply_variants(old, hybrid[0], evidence, size)


def selection_key(metrics):
    return metrics["ask_correct"], metrics["supported_correct"], -metrics["unsupported_accepted"]


def safe(metrics, old):
    return (metrics["unsupported_accepted"] <= old["unsupported_accepted"]
            and metrics["unsupported_far"] <= .05
            and metrics["supported_correct"] >= old["supported_correct"] - int(.01 * old["supported"])
            and metrics["ask_correct"] >= old["ask_correct"]
            and metrics["supported_wrong_id"] <= old["supported_wrong_id"])


def choose(selection, safety_screen):
    # Only selection ranks variants. The screen may veto the chosen variant or preserve fallback.
    best = max((name for name in VARIANTS if safe(selection[name], selection["fallback"])),
               key=lambda name: selection_key(selection[name]), default="fallback")
    return best, best if safe(safety_screen[best], safety_screen["fallback"]) else "fallback"


def summarize(pred, gold, size):
    result = rates(pred, gold, size)
    result["ask_precision"] = result["ask_correct"] / result["ask_outputs"] if result["ask_outputs"] else None
    result["ask_recall"] = result["ask_correct"] / result["asks"] if result["asks"] else None
    return result


def confidence(score, cid, gold, size, name):
    unsupported = gold == size
    exact = (cid == gold) & (gold < size)
    quantiles = [.1, .5, .9]
    result = {"unsupported_p10_p50_p90": np.quantile(score[unsupported], quantiles).tolist(),
              "correct_top_id_p10_p50_p90": np.quantile(score[exact], quantiles).tolist()}
    if name in FAMILIES:
        result.update(reliability(score, exact))
    return result


def evaluate_group(predictions, gold, size, mask):
    return {variant: summarize(result[mask], gold[mask], size) for variant, result in predictions.items()}


def freeze(args):
    bundle, config, policy, identity = verified(args.base, args.policy)
    _, titles = read_fixture()
    overlap = development_overlap(args.base, titles)
    _, _, rows, data, lex, gold, _, manifest = inputs(args.base, "train")
    folds = np.array([subfold(row["group"]) for row in rows])
    chosen = np.isin(folds, ("select", "screen"))
    rows = [row for row, keep in zip(rows, chosen, strict=True) if keep]
    data, gold, folds = subset(data, chosen), gold[chosen], folds[chosen]
    parts = {part: folds == part for part in ("select", "screen")}
    size = len(lex.items)
    args.out.mkdir()
    models = {}
    with Guard(args.out / "freeze-resource.jsonl", None, None, args.device == "cuda", platform_mode=True) as guard:
        for name, ids, score, predictions in methods(bundle, config, policy, data, rows, lex, args.device, guard):
            result = {part: evaluate_group(predictions, gold, size, mask) for part, mask in parts.items()}
            proposed, selected = choose(result["select"], result["screen"])
            models[name] = result | {"proposed": proposed, "selected": selected, "confidence": {
                part: confidence(score[mask], ids[mask], gold[mask], size, name) for part, mask in parts.items()
            }}
    write(args.out / "freeze.json", identity | {"development_overlap": overlap, "device": args.device,
          "feature_manifest": manifest["files"], "models": models,
          "selection_rule": "Maximize ASK hits then exact recall; no FAR or wrong-ID increase, FAR at most 5%, "
          "recall loss at most 1 pp. Screen vetoes the selected variant. Authored controls are excluded from selection."})


def funnel(data, cid, predictions, gold, size):
    known = gold < size
    sites = (data["ids"] == gold[:, None]).any(1)
    top = cid == gold
    misses = known & ~sites
    ranks = known & sites & ~top
    counts = {"supported": int(known.sum()), "dense_top1": int((known & (data["dense_best"][:, 0] == gold)).sum()),
              "hybrid_top12": int((known & sites).sum()), "ungated_top1": int((known & top).sum()),
              "retrieval_miss": int(misses.sum()), "ranking_miss_within_shortlist": int(ranks.sum())}
    return counts | {"by_variant": {variant: {"correct_top_id_rejected": int((known & top & (pred >= size)).sum()),
                                             "final_correct": int((known & (pred == gold)).sum())}
                                    for variant, pred in predictions.items()}}


def check(args):
    bundle, config, policy, identity = verified(args.base, args.policy)
    receipt = json.loads(args.freeze.read_bytes())
    if any(receipt[key] != value for key, value in identity.items()) or receipt["device"] != args.device:
        raise ValueError("The fixture, runner, device, or model differs from the pre-scoring receipt")
    rows, _ = read_fixture()
    texts = [row["text"] for row in rows]
    languages = np.array([row["language"] for row in rows])
    categories = np.array([row["subset"] for row in rows])
    args.out.mkdir()
    models, summary = {}, []
    with Guard(args.out / "check-resource.jsonl", None, None, args.device == "cuda", platform_mode=True) as guard:
        engine = Engine(json.loads((bundle / "ontology.json").read_bytes()),
                        Encoder(bundle / "encoder", config["encoder"], args.device, 8), guard)
        data = engine.batch(texts, engine.encoder.encode(texts, guard))
        gold, _, _ = targets(rows, data, engine.lex)
        size = len(engine.lex.items)
        for name, ids, score, predictions in methods(bundle, config, policy, data, rows, engine.lex, args.device, guard):
            overall = {variant: summarize(pred, gold, size) for variant, pred in predictions.items()}
            selected = receipt["models"][name]["selected"]
            models[name] = {"selected": selected, "overall": overall, "funnel": funnel(data, ids, predictions, gold, size),
                            "confidence": confidence(score, ids, gold, size, name), "by_language": {
                                key: evaluate_group(predictions, gold, size, languages == key)
                                for key in sorted(set(languages))}, "by_subset": {
                                key: evaluate_group(predictions, gold, size, categories == key)
                                for key in sorted(set(categories))}}
            summary.extend({"model": name, "variant": variant, "selected": variant == selected, **overall[variant]}
                           for variant in VARIANTS)
    write(args.out / "metrics.json", {"scope": "authored development controls only", "freeze_sha256": digest(args.freeze),
                                     "fixture_sha256": identity["fixture_sha256"], "models": models})
    output_csv(args.out / "comparison.csv", list(summary[0]), summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    for action in (freeze, check):
        cmd = sub.add_parser(action.__name__)
        cmd.add_argument("--base", type=Path, required=True)
        cmd.add_argument("--policy", type=Path, required=True)
        cmd.add_argument("--out", type=Path, required=True)
        cmd.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
        if action is check:
            cmd.add_argument("--freeze", type=Path, required=True)
        cmd.set_defaults(action=action)
    args = parser.parse_args()
    torch.set_num_threads(4)
    with threadpool_limits(limits=4):
        args.action(args)
