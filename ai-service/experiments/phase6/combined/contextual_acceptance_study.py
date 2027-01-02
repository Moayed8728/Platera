"""Fit and evaluate frozen-head acceptance policies on the bundled development controls."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import binomtest
from threadpoolctl import threadpool_limits
import torch

from acceptance_policy import acceptance_score, decide, proposal
from combined_data import digest, write
from combined_features import Encoder, Engine
from combined_labels import output_csv
from combined_train import raw_predictions, targets, title_guards
from contextual_acceptance import accepted, calibrated, choose_threshold, features, fit_score, risks
from matching_boundary import MatchingBoundary, recovered_decision
from matching_recovery_study import development_overlap, read_fixture, summarize, verified
from recall_study import FAMILIES, reliability
from resource_guard import Guard
from rules import unpack


HERE = Path(__file__).parent
PARTITIONS = ("calibration", "evaluation")
INPUTS = [*(HERE / f"acceptance-{part}.psv" for part in PARTITIONS), HERE / "acceptance-ambiguity.psv",
          HERE / "contextual_acceptance.py", Path(__file__)]


def read_cards(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter="|"))


def controls(part):
    cards = read_cards(HERE / f"acceptance-{part}.psv")
    if len(cards) < 90 or len({r["concept"] for r in cards}) != len(cards):
        raise ValueError("Expected one independent authored card per ingredient and at least 90 cards")
    rows = []
    for row in cards:
        for key, label in (("supported title", "MATCH"), ("unsupported near neighbour", "NO_MATCH"),
                           ("unsupported carrier", "NO_MATCH")):
            rows.append({"group": row["concept"], "concept": row["concept"] if label == "MATCH" else "",
                         "decision": label, "language": row["language"], "subset": key, "text": row[key].strip()})
    for i, row in enumerate(read_cards(HERE / "acceptance-ambiguity.psv")):
        if row["partition"] == part:
            rows.append({"group": f"ask-{i}", "concept": "", "decision": "ASK", "language": row["language"],
                         "subset": "ambiguity control", "text": row["title"]})
    return rows


def audit(base):
    rows = [row for part in PARTITIONS for row in controls(part)]
    titles = {unpack(row["text"]) for row in rows}
    _, exposed = read_fixture()
    concepts = [{row["concept"] for row in controls(part) if row["decision"] == "MATCH"} for part in PARTITIONS]
    if len(titles) != len(rows) or "" in titles or concepts[0] & concepts[1] or titles & exposed:
        raise ValueError("Overlap or invalid title across authored development partitions")
    return {"authored_rows": len(titles), "exposed_comparison_rows": len(exposed),
            "shared_concepts_across_partitions": 0, "normalized_title_overlap": 0,
            "earlier_development": development_overlap(base, titles)}


def fold(group):
    hashed = hashlib.blake2b(group.encode(), digest_size=4, person=b"ctx-gate").digest()
    return "fit" if int.from_bytes(hashed, "little") % 10 < 6 else "select"


def prepare(args):
    bundle, config, policy, identity = verified(args.base, args.policy)
    identity |= {"input_sha256": {path.name: digest(path) for path in INPUTS}, "device": args.device}
    args.out.mkdir()
    return bundle, config, policy, identity


def infer(args, part, bundle, config, policy):
    rows = controls(part)
    titles = [row["text"] for row in rows]
    with Guard(args.out / "resource.jsonl", None, None, args.device == "cuda", platform_mode=True) as guard:
        engine = Engine(json.loads((bundle / "ontology.json").read_bytes()),
                        Encoder(bundle / "encoder", config["encoder"], args.device, 8), guard)
        lex = engine.lex
        data = engine.batch(titles, engine.encoder.encode(titles, guard))
        gold = targets(rows, data, lex)[0]
        size = len(lex.items)
        groups = np.asarray([row["group"] for row in rows])
        guards = title_guards(rows, lex)
        boundary = MatchingBoundary(lex)
        proof = [boundary.analyze(title) for title in titles]
        hard = np.array([evidence.override is not None for evidence in proof])
        for name in FAMILIES:
            head = config["models"][name]
            parameters = head["parameters"]
            candidate = policy["candidates"][name]
            profile = candidate["operating_points"][candidate["selected_budget"]]
            ranks, logits, _ = raw_predictions(bundle / head["weights"], head["architecture"], data, args.device, guard)
            observation = proposal(ranks, logits, data, parameters["temperature"])
            ids = observation["cid"]
            scorer = profile["method"]
            score = acceptance_score(scorer, candidate["fitted_models"][scorer], observation,
                                     [item["hierarchy"] for item in lex.items])
            fallback = decide(observation, score, observation["margin"], guards, profile, size,
                              parameters["ask_threshold"])
            baseline = np.array([recovered_decision(old, cid, evidence, size, "verified-identity")
                                 for old, cid, evidence in zip(fallback, ids, proof, strict=True)])
            conflict = np.array([evidence.identity is not None and evidence.identity != cid
                                 for cid, evidence in zip(ids, proof, strict=True)])
            allowed = ~hard & ~conflict & (fallback != size + 1) & (baseline != size + 1)
            values = features(data, observation, score, titles, lex)
            parents = np.array([lex.items[cid]["hierarchy"][0] for cid in ids])
            yield name, rows, gold, groups, size, ids, baseline, fallback, allowed, values, parents, score


def scores(specs, values, parents, original):
    return {"original-score": original, "bounded-title-proof": values[:, 7], **{
        name: calibrated(spec, values, parents) for name, spec in specs.items()}}


def evaluate(pred, base, ids, gold, groups, size):
    known = gold < size
    if np.any((pred == size + 1) != (base == size + 1)):
        raise ValueError("The acceptance policy altered an ASK outcome")
    if np.any((pred < size) & (pred != ids)):
        raise ValueError("The acceptance policy altered a ranked identity")
    gains = int((known & (base != gold) & (pred == gold)).sum())
    losses = int((known & (base == gold) & (pred != gold)).sum())
    wrong = known & (pred < size) & (pred != gold)
    previously_wrong = known & (base < size) & (base != gold)
    pair_p = binomtest(gains, gains + losses).pvalue if gains + losses else None
    return summarize(pred, gold, size) | risks(pred, gold, groups, size) | {
        "correct_proposals": int((known & (ids == gold)).sum()),
        "correct_proposals_rejected": int((known & (ids == gold) & (pred >= size)).sum()),
        "rescued_correct": gains, "lost_correct": losses,
        "new_wrong_id": int((wrong & ~previously_wrong).sum()), "recall_mcnemar_p": pair_p}


def freeze(args):
    bundle, config, policy, identity = prepare(args)
    overlap = audit(args.base)
    results = {}
    for name, _, gold, groups, size, ids, base, _, allowed, values, parents, original in infer(
            args, "calibration", bundle, config, policy):
        fit = np.array([fold(group) == "fit" for group in groups])
        select = ~fit
        to_fit = fit & allowed & (gold != size + 1)
        specs = {label: fit_score(values, parents, ids == gold, to_fit, pooled) for label, pooled in (
            ("context-global", False), ("context-pooled", True))}
        old = evaluate(base[select], base[select], ids[select], gold[select], groups[select], size)
        candidates = {}
        for label, score in scores(specs, values, parents, original).items():
            for mode in ("rescue", "regate"):
                if label == "bounded-title-proof" and mode == "regate":
                    continue
                cutoff = choose_threshold(score[select], base[select], ids[select], allowed[select],
                                          gold[select], groups[select], size, mode)
                if cutoff is None:
                    continue
                pred = accepted(base, ids, allowed, score, cutoff, size, mode)
                evidence = evaluate(pred[select], base[select], ids[select], gold[select], groups[select], size)
                candidates[f"{label}/{mode}"] = {"scorer": label, "mode": mode, "threshold": cutoff,
                                                "selection": evidence}
        feasible = {key: value["selection"] for key, value in candidates.items()
                    if value["selection"]["supported_correct"] > old["supported_correct"]}
        chosen = max(feasible, key=lambda k: (feasible[k]["supported_correct"], -feasible[k]["lost_correct"],
                                             -feasible[k]["false_groups"], -feasible[k]["false_rows"]),
                     default="previous-contextual")
        results[name] = {"fitted_score_parameters": specs, "calibration_fit_rows": int(to_fit.sum()),
                         "fit_groups": len(set(groups[fit])), "select_groups": len(set(groups[select])),
                         "selected": chosen, "previous_contextual": old, "candidates": candidates}
    write(args.out / "freeze.json", identity | {"audit": overlap, "models": results,
          "selection_rule": "At most 2.5% unsupported row and group FAR, zero newly wrong supported IDs, "
          "then maximize supported recall. Break ties by fewer lost matches and fewer false accepts. "
          "Selection uses calibration selection groups only."})


def check(args):
    bundle, config, policy, identity = prepare(args)
    receipt = json.loads(args.freeze.read_bytes())
    if any(receipt.get(key) != value for key, value in identity.items()):
        raise ValueError("Receipt does not bind the executable, frozen models, controls, and device")
    results, records = {}, []
    for name, rows, gold, groups, size, ids, base, fallback, allowed, values, parents, original in infer(
            args, "evaluation", bundle, config, policy):
        head = receipt["models"][name]
        score = scores(head["fitted_score_parameters"], values, parents, original)
        predictions = {key: accepted(base, ids, allowed, score[op["scorer"]], op["threshold"], size, op["mode"])
                       for key, op in head["candidates"].items()}
        predictions["previous-contextual"] = base
        selected = head["selected"]
        results[name] = {"selected": selected, "policies": {}, "by_language": {}, "score_reliability": {
            k: reliability(v[allowed], (ids == gold)[allowed]) for k, v in score.items() if k != "bounded-title-proof"
        }, "original_optimized_fallback": summarize(fallback, gold, size)}
        for variant, pred in predictions.items():
            measured = evaluate(pred, base, ids, gold, groups, size)
            results[name]["policies"][variant] = measured
            records.append({"model": name, "variant": variant, "selected": variant == selected, **measured})
        results[name]["meets_development_risk_check"] = (
            results[name]["policies"][selected]["group_upper_95"] < .05
            and results[name]["policies"][selected]["far"] < .05
            and results[name]["policies"][selected]["new_wrong_id"] == 0)
        language = np.array([row["language"] for row in rows])
        for key in sorted(set(language)):
            mask = language == key
            results[name]["by_language"][key] = {label: summarize(pred[mask], gold[mask], size)
                for label, pred in (("previous-contextual", base), ("selected", predictions[selected]))}
    write(args.out / "metrics.json", {"scope": "authored development controls", "freeze_sha256": digest(args.freeze),
                                     "models": results})
    output_csv(args.out / "comparison.csv", list(records[0]), records)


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
    options = parser.parse_args()
    torch.set_num_threads(4)
    with threadpool_limits(limits=4):
        options.action(options)
