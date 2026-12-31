"""Fit recall policies on reserved calibration groups and score an exposed diagnostic once."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.stats import binom
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
import torch

from acceptance_policy import acceptance_score, decide, matrix, probability, proposal
from combined_data import digest, write
from combined_evaluation import grouped_interval
from combined_features import Encoder, Engine, Lexicon
from combined_labels import output_csv
from combined_train import (apply_policy, model_evidence, raw_predictions, read_frozen,
                            subset, targets, title_guards)
from resource_guard import Guard
from review_combined import DEMO, checked_bundle


BUDGETS = (.02, .03, .04, .05)
MARGINS = (0., .025, .07, .15)
WRONG_ACCEPT_CAP = .01
SCREEN_ALPHA = .05
MIN_RECALL = .80
ORIGINAL = "2b654a357bb6e3afa3e44aa1fb82d07f2762f5afbfd3dbc1b13a8e1f08555c47"
FAMILIES = ("ann", "dnn")


def subfold(group):
    # A group has one role, including when it contains both supported and unsupported titles.
    number = int.from_bytes(hashlib.blake2b(
        group.encode(), digest_size=8, person=b"recall-policy-v1").digest(), "little") % 100
    return "fit" if number < 50 else "select" if number < 75 else "screen"


def rates(pred, gold, size):
    known, unknown, ask = gold < size, gold == size, gold == size + 1
    accepted = pred < size
    hits = pred == gold
    matched = int((known & accepted).sum())
    wrong = int((known & accepted & ~hits).sum())
    return {
        "rows": len(gold), "exact_correct": int(hits.sum()), "exact_accuracy": float(hits.mean()),
        "supported": int(known.sum()), "supported_correct": int((known & hits).sum()),
        "exact_supported_recall": float((known & hits).sum() / max(known.sum(), 1)),
        "supported_rejected": int((known & ~accepted).sum()), "supported_wrong_id": wrong,
        "supported_accepted": matched, "conditional_identity_accuracy": 1 - wrong / matched if matched else None,
        "unsupported": int(unknown.sum()), "unsupported_accepted": int((unknown & accepted).sum()),
        "unsupported_far": float((unknown & accepted).sum() / max(unknown.sum(), 1)),
        "unsupported_asked": int((unknown & (pred == size + 1)).sum()),
        "asks": int(ask.sum()), "ask_correct": int((ask & hits).sum()),
        "ask_outputs": int((pred == size + 1).sum()),
    }


def reliability(chance, correct):
    bins = []
    for i in range(10):
        eligible = (chance >= i / 10) & ((chance < (i + 1) / 10) if i < 9 else (chance <= 1))
        if eligible.any():
            p, observed = chance[eligible].mean(), correct[eligible].mean()
            bins.append({"rows": int(eligible.sum()), "prediction": float(p), "observed": float(observed)})
    return {"bins": bins, "brier": float(np.mean((chance - correct) ** 2)),
            "ece": sum(b["rows"] * abs(b["prediction"] - b["observed"]) for b in bins) / len(chance)}


def fit_logistic(kind, observed, fit, exact, catalogue):
    spec = {}
    if kind == "class_logistic":
        counts = Counter(observed["cid"][fit].tolist())
        parents = {tuple(catalogue[i][:2]) for i in counts}
        spec.update(parents=[list(parent) for parent in sorted(parents)],
                    ids=sorted(i for i, count in counts.items() if count >= 35), strength=.25)
    x = matrix(kind, subset(observed, fit), spec, catalogue)
    scaler = StandardScaler().fit(x)
    if kind == "class_logistic":
        # Preserve the small indicator amplitudes through the standardization step.
        start = observed["features"].shape[1]
        scaler.scale_[start:] = 1
    fitted = LogisticRegression(C=.25, max_iter=500).fit(scaler.transform(x), exact[fit])
    if fitted.n_iter_.max() >= fitted.max_iter:
        raise RuntimeError("Calibration optimizer did not converge")
    return spec | {"mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(),
                   "coef": fitted.coef_[0].tolist(), "bias": float(fitted.intercept_[0])}


def fit_targeted(observed, fit, exact):
    # Train only a small acceptance verifier. Encoder, retrieval, ranking and heads stay frozen.
    x, y = observed["features"][fit], exact[fit]
    tree = GradientBoostingClassifier(
        n_estimators=85, learning_rate=.055, max_depth=2, min_samples_leaf=35,
        subsample=.80, random_state=63021,
    ).fit(x, y)
    leaves = [member[0].tree_ for member in tree.estimators_]
    prior = float(tree.init_.class_prior_[1])
    return {"initial_log_odds": math.log(prior / (1 - prior)), "step": tree.learning_rate,
            "trees": [{"left": t.children_left.tolist(), "right": t.children_right.tolist(),
                       "feature": t.feature.tolist(), "threshold": t.threshold.tolist(),
                       "leaf": t.value[:, 0, 0].tolist()} for t in leaves]}


def nonmatch_blocks(score, margins, guards, gold, group, size, margin):
    unknown = gold == size
    choices = np.where((margins >= margin) & (guards < size), score, -np.inf)
    _, block = np.unique(group[unknown], return_inverse=True)
    maxima = np.full(block.max() + 1, -np.inf)
    np.maximum.at(maxima, block, choices[unknown])
    return choices[unknown], maxima


def limit(scores, allowed):
    ranked = np.sort(scores)[::-1]
    if allowed >= len(ranked) or not np.isfinite(ranked[allowed]):
        return 0.
    return math.nextafter(float(ranked[allowed]), math.inf)


def safe_group_allowance(groups, risk, alpha=SCREEN_ALPHA):
    # The order-statistic index depends on n and the target, never on the scores.
    indices = np.flatnonzero(binom.cdf(np.arange(groups), groups, risk) <= alpha)
    return int(indices[-1]) if len(indices) else -1


def objective(metrics):
    # Favour exact recall, then reliable rejection at the same recall.
    return (metrics["supported_correct"], -metrics["supported_wrong_id"],
            -metrics["unsupported_accepted"], metrics["ask_correct"])


def choose_candidate(scores, observed, gold, guards, group, size, select, ask_threshold, nominal):
    local = subset(observed, select)
    truth, gate, families = gold[select], guards[select], group[select]
    best_key, winner = None, None
    for kind, all_values in scores.items():
        values = all_values[select]
        for margin in MARGINS:
            negatives, blocks = nonmatch_blocks(values, local["margin"], gate, truth, families, size, margin)
            floor = max(limit(negatives, int(nominal * len(negatives))), limit(blocks, int(nominal * len(blocks))))
            # Increasing this floor can recover conditional precision when the best ranks are flat.
            candidates = np.unique(np.r_[floor, np.quantile(values, np.linspace(.65, 1, 36)),
                                         math.nextafter(float(values.max()), math.inf)])
            for cut in candidates[candidates >= floor]:
                proposed = {"threshold": float(cut), "rank_margin": margin}
                answers = decide(local, values, local["margin"], gate, proposed, size, ask_threshold)
                m = rates(answers, truth, size)
                if m["unsupported_far"] > nominal or m["supported_wrong_id"] > WRONG_ACCEPT_CAP * m["supported_accepted"]:
                    continue
                key = objective(m) + (-float(cut),)
                if best_key is None or key > best_key:
                    best_key, winner = key, proposed | {"method": kind, "selection": m}
    if winner is None:
        raise ValueError("At least a rejection-only policy must be feasible")
    return winner


def finalize_screen(choice, scores, observed, gold, guards, groups, size, screen, ask_threshold, budget):
    local = subset(observed, screen)
    score, truth, gate = scores[choice["method"]][screen], gold[screen], guards[screen]
    row, cluster = nonmatch_blocks(score, local["margin"], gate, truth, groups[screen],
                                   size, choice["rank_margin"])
    maxima = safe_group_allowance(len(cluster), budget)
    threshold = (1.000001 if maxima < 0 else max(
        limit(cluster, maxima), limit(row, math.floor(budget * len(row)))))
    policy = {"target": budget, "method": choice["method"], "rank_margin": choice["rank_margin"],
              "threshold": threshold, "ambiguity": "guard", "unsupported_groups": int(len(cluster)),
              "allowed_unsupported_groups": maxima, "screen_group_accepts": int((cluster >= threshold).sum()),
              "selection": choice["selection"], "selection_threshold": choice["threshold"]}
    found = decide(local, score, local["margin"], gate, policy, size, ask_threshold)
    policy["screen"] = rates(found, truth, size)
    return policy


def old_policy(info, ranks, logits, data, guards, size):
    pars = info["parameters"]
    e = model_evidence(ranks, logits, data["ids"], pars["temperature"])
    return apply_policy(e, pars["match_threshold"], pars["ask_threshold"], size,
                        guards if pars["use_title_guards"] else None)


def rejected_analysis(found, gold, guards, obs, rows, lex):
    known = gold < len(lex.items)
    rejected = known & (found >= len(lex.items))
    correct = obs["cid"] == gold
    def quantiles(x):
        return np.quantile(x, [.10, .50, .90]).tolist() if len(x) else []
    accepted = known & ~rejected
    by_ingredient, by_language = defaultdict(Counter), defaultdict(Counter)
    for index in np.flatnonzero(known):
        key = "rejected" if rejected[index] else "accepted"
        by_ingredient[lex.items[gold[index]]["id"]][key] += 1
        by_language[rows[index]["language"]][key] += 1
    return {
        "rejected": int(rejected.sum()), "correct_proposal_among_rejected": int((rejected & correct).sum()),
        "incorrect_proposal_among_rejected": int((rejected & ~correct).sum()),
        "rejected_by_title_guard": int((rejected & (guards >= len(lex.items))).sum()),
        "rejected_as_ask": int((rejected & (found == len(lex.items) + 1)).sum()),
        "supported_ungated_top1": float((known & correct).sum() / known.sum()),
        "rejected_confidence_p10_p50_p90": quantiles(obs["legacy_score"][rejected]),
        "accepted_confidence_p10_p50_p90": quantiles(obs["legacy_score"][accepted]),
        "rejected_rank_gap_p10_p50_p90": quantiles(obs["margin"][rejected]),
        "accepted_rank_gap_p10_p50_p90": quantiles(obs["margin"][accepted]),
        "by_concept": dict(by_ingredient), "by_language": dict(by_language),
    }


def inputs(base, part, expected_bundle=ORIGINAL):
    bundle = base/"reviewer-package"
    if checked_bundle(bundle) != expected_bundle:
        raise ValueError("Unexpected original frozen reviewer package")
    cfg = json.loads((bundle/"inference.json").read_bytes())
    ontology = bundle/"ontology.json"
    catalogue = json.loads(ontology.read_bytes())
    rows, data, manifest = read_frozen(base/"features", ontology, part)
    if part == "train":
        selected = np.array([r["role"] == "calibration" and r["origin"] == "observed" for r in rows])
        rows = [row for row, take in zip(rows, selected, strict=True) if take]
        data = subset(data, selected)
    lex = Lexicon(catalogue)
    gold = targets(rows, data, lex)[0]
    guards = title_guards(rows, lex)
    return bundle, cfg, rows, data, lex, gold, guards, manifest


def fit_family(bundle, cfg, rows, data, lex, gold, guards, name, device, guard):
    info = cfg["models"][name]
    spec = info["parameters"]
    ranks, logits, _ = raw_predictions(bundle/info["weights"], info["architecture"], data, device, guard)
    observed = proposal(ranks, logits, data, spec["temperature"])
    groups = np.asarray([row["group"] for row in rows])
    roles = np.asarray([subfold(group) for group in groups])
    fit, select, screen = (np.flatnonzero(roles == key) for key in ("fit", "select", "screen"))
    size = len(lex.items)
    exact = (observed["cid"] == gold) & (gold < size)
    hierarchy = [item["hierarchy"] for item in lex.items]
    global_iso = IsotonicRegression(out_of_bounds="clip").fit(observed["legacy_score"][fit], exact[fit])
    models = {"global": {"reliability": [global_iso.X_thresholds_.tolist(), global_iso.y_thresholds_.tolist()]}}
    for kind in ("logistic", "class_logistic"):
        models[kind] = fit_logistic(kind, observed, fit, exact, hierarchy)
    scores = {kind: acceptance_score(kind, obj, observed, hierarchy) for kind,obj in models.items()}
    pure = {str(b): choose_candidate(scores, observed, gold, guards, groups, size, select,
                                     spec["ask_threshold"], b) for b in BUDGETS}
    if pure[str(.04)]["selection"]["exact_supported_recall"] < MIN_RECALL:
        models["targeted_rejection"] = fit_targeted(observed, fit, exact)
        scores["targeted_rejection"] = acceptance_score("targeted_rejection", models["targeted_rejection"],
                                                         observed, hierarchy)
    choices, sensitivity = {}, {}
    for b in BUDGETS:
        by_method = {kind: choose_candidate({kind: score}, observed, gold, guards, groups, size,
                                            select, spec["ask_threshold"], b) for kind, score in scores.items()}
        best = max(by_method.values(), key=lambda chosen: objective(chosen["selection"]))
        choices[str(b)] = finalize_screen(best, scores, observed, gold, guards, groups,
                                          size, screen, spec["ask_threshold"], b)
        sensitivity[str(b)] = {kind: choice["selection"] for kind,choice in by_method.items()}
    # The 4% deployable-confidence profile leaves a nominal margin below the official 5% ceiling.
    # Use a tighter point only if its pre-screen selection already reached 80% recall.
    selected = next((str(b) for b in BUDGETS[:-1] if choices[str(b)]["selection"]["exact_supported_recall"] >= MIN_RECALL),
                    str(.04))
    origin = old_policy(info, ranks, logits, data, guards, size)
    p = choices[selected]
    alternative = decide(observed, scores[p["method"]], observed["margin"], guards, p, size,
                         spec["ask_threshold"], "frozen_ask")
    declared = decide(observed, scores[p["method"]], observed["margin"], guards, p, size, spec["ask_threshold"])
    return {"candidate": info["candidate"], "original_weights_sha256": digest(bundle/info["weights"]),
            "selected_budget": selected, "fitted_models": models, "operating_points": choices,
            "selection_ablation": sensitivity, "calibration_only_at_4_percent": pure[str(.04)]["selection"],
            "targeted_verifier_fitted": "targeted_rejection" in models,
            "fallback_baseline": rates(origin, gold, size),
            "rejected_supported": rejected_analysis(origin, gold, guards, observed, rows, lex),
            "screen_reliability": {
                kind: reliability(probability(kind, obj, subset(observed, screen), hierarchy), exact[screen])
                for kind, obj in models.items()
            },
            "ambiguity_ablation": {"guards_only": rates(declared[screen], gold[screen], size),
                                   "frozen_ask_on_rejected": rates(alternative[screen], gold[screen], size)},
            "allocation": {key: {"rows": int((roles==key).sum()),
                                 "groups": len(set(groups[roles==key])),
                                 "outcomes": dict(Counter(rows[i]["decision"] for i in np.flatnonzero(roles==key)))}
                           for key in ("fit","select","screen")}}


def build(args):
    args.out.mkdir(parents=True)
    bundle,cfg,rows,data,lex,gold,guards,manifest = inputs(args.base, "train")
    models = {}
    with Guard(args.out/"fit-resource.jsonl",None,None,args.device=="cuda",platform_mode=True) as guard:
        for name in FAMILIES:
            models[name] = fit_family(bundle,cfg,rows,data,lex,gold,guards,name,args.device,guard)
            m = models[name]
            print(name, "selected", m["selected_budget"], "targeted verifier", m["targeted_verifier_fitted"],
                  "calibration screen", {k: (round(v["screen"]["exact_supported_recall"],4),
                                               round(v["screen"]["unsupported_far"],4), v["method"])
                                          for k,v in m["operating_points"].items()}, flush=True)
    package = {"version": "combined-recall-v1", "scope": "reserved training-allocation calibration groups only",
               "fallback_manifest_sha256": ORIGINAL,
               "frozen_ontology_sha256": manifest["ontology_sha256"],
               "train_cache_sha256": manifest["files"]["train-features.npz"],
               "calibration_roster_sha256": hashlib.sha256("\n".join(r["id"] for r in rows).encode()).hexdigest(),
               "screen_alpha": SCREEN_ALPHA, "wrong_accept_selection_limit": WRONG_ACCEPT_CAP,
               "selected_before_exposed_diagnostic": True,
               "runtime_policy_sha256": digest(Path(__file__).with_name("acceptance_policy.py")),
               "candidates": models}
    write(args.out/"frozen-recall-policy.json", package)
    print("Frozen policy SHA-256", digest(args.out/"frozen-recall-policy.json"), flush=True)


def curve(scores, margin, local, gold, gate, size, ask):
    return [{"threshold": float(cut), **rates(
        decide(local, scores, local["margin"], gate, {"threshold": float(cut), "rank_margin": margin}, size, ask),
        gold, size)} for cut in np.unique(np.r_[np.quantile(scores, np.linspace(0, 1, 151)), 1.000001])]


def audit_family(bundle,cfg,rows,data,lex,gold,guards,name,package,device,guard):
    head = cfg["models"][name]
    spec = head["parameters"]
    frozen = package["candidates"][name]
    if digest(bundle/head["weights"]) != frozen["original_weights_sha256"]:
        raise ValueError("The frozen head changed since policy selection")
    ranks, logits, _ = raw_predictions(bundle/head["weights"],head["architecture"],data,device,guard)
    obs = proposal(ranks,logits,data,spec["temperature"])
    hierarchy, size = [item["hierarchy"] for item in lex.items], len(lex.items)
    raw = old_policy(head,ranks,logits,data,guards,size)
    choices, curves, reliability_points = {}, {}, {}
    best = frozen["selected_budget"]
    exact = (obs["cid"] == gold) & (gold < size)
    for key, profile in frozen["operating_points"].items():
        kind = profile["method"]
        obj = frozen["fitted_models"][kind]
        score = acceptance_score(kind,obj,obs,hierarchy)
        found = decide(obs,score,obs["margin"],guards,profile,size,spec["ask_threshold"])
        m = rates(found,gold,size)
        m["grouped_uncertainty"] = grouped_interval(rows,gold,found,size)
        choices[key] = m
        if key == best:
            curves["selected"] = curve(score,profile["rank_margin"],obs,gold,guards,size,spec["ask_threshold"])
            guarded = found
            second = decide(obs,score,obs["margin"],guards,profile,size,spec["ask_threshold"],"frozen_ask")
            curves["original_joint_score"] = curve(obs["legacy_score"],0.,obs,gold,guards,size,spec["ask_threshold"])
            reliability_points = {"original_isotonic": reliability(probability(
                "global",frozen["fitted_models"]["global"],obs,hierarchy),exact),
                "selected": reliability(probability(kind,obj,obs,hierarchy),exact)}
    mistakes = rejected_analysis(raw,gold,guards,obs,rows,lex)
    actual = rejected_analysis(guarded,gold,guards,obs,rows,lex)
    return {"fallback": rates(raw,gold,size), "operating_points": choices, "selected_budget": best,
            "fallback_rejection_analysis": mistakes, "selected_rejection_analysis": actual,
            "operating_curves": curves,"reliability": reliability_points,
            "ambiguity_ablation": {"guards_only": rates(guarded,gold,size),
                                   "frozen_ask_on_rejected": rates(second,gold,size)}}


def evaluate(args):
    if args.policy.name != "frozen-recall-policy.json":
        raise ValueError("An already frozen study receipt is required")
    package = json.loads(args.policy.read_bytes())
    if (package["fallback_manifest_sha256"] != ORIGINAL or not package["selected_before_exposed_diagnostic"]
            or digest(Path(__file__).with_name("acceptance_policy.py")) != package["runtime_policy_sha256"]):
        raise ValueError("Policy integrity check failed")
    args.out.mkdir()
    bundle,cfg,rows,data,lex,gold,guards,manifest = inputs(args.base,"validation")
    if manifest["ontology_sha256"] != package["frozen_ontology_sha256"]:
        raise ValueError("The diagnostic uses another ontology")
    results = {}
    with Guard(args.out/"audit-resource.jsonl",None,None,args.device=="cuda",platform_mode=True) as guard:
        for name in FAMILIES:
            results[name] = audit_family(bundle,cfg,rows,data,lex,gold,guards,name,package,args.device,guard)
    write(args.out/"exposed-diagnostic.json", {"scope":"previously scored development labels, no independent claim",
          "rows":len(rows),"outcomes":dict(Counter(row["decision"] for row in rows)),
          "frozen_policy_sha256":digest(args.policy),"diagnostic_labels_sha256":manifest["files"]["validation-labeled.csv"],
          "models":results})
    fields = ("model","target","profile","exact_accuracy","exact_supported_recall","unsupported_far",
              "supported_correct","supported","unsupported_accepted","unsupported","supported_wrong_id",
              "conditional_identity_accuracy","ask_correct","asks")
    results_rows=[]
    for name,m in results.items():
        for key,metrics in {"fallback":m["fallback"],**m["operating_points"]}.items():
            results_rows.append({k:metrics[k] for k in fields if k in metrics} | {
                "model":name,"target":key,"profile":"selected" if key==m["selected_budget"] else key})
    output_csv(args.out/"operating-points.csv",fields,results_rows)
    output_csv(args.out/"rejection-by-concept.csv",("model","policy","concept","accepted","rejected"),(
        {"model":name,"policy":policy,"concept":key,"accepted":counts.get("accepted",0),
         "rejected":counts.get("rejected",0)} for name,m in results.items() for policy in ("fallback","selected")
        for key,counts in sorted(m[f"{policy}_rejection_analysis"]["by_concept"].items())))
    for name,r in results.items():
        print(name,{key:(round(v["exact_supported_recall"],4),round(v["unsupported_far"],4))
                    for key,v in r["operating_points"].items()},flush=True)


def demo(args):
    policy = json.loads(args.policy.read_bytes())
    bundle = args.base/"reviewer-package"
    if checked_bundle(bundle) != policy["fallback_manifest_sha256"] or digest(
            Path(__file__).with_name("acceptance_policy.py")) != policy["runtime_policy_sha256"]:
        raise ValueError("The runtime must match its frozen policy and fallback package")
    cfg = json.loads((bundle/"inference.json").read_bytes())
    ontology = json.loads((bundle/"ontology.json").read_bytes())
    args.out.mkdir()
    result = {}
    with Guard(args.out/"demo-resource.jsonl",None,None,args.device=="cuda",platform_mode=True) as guard:
        runtime = Engine(ontology,Encoder(bundle/"encoder",cfg["encoder"],args.device,8),guard)
        texts = [row["text"] for row in DEMO]
        data = runtime.batch(texts,runtime.encoder.encode(texts,guard))
        lex = runtime.lex
        hierarchy, size = [item["hierarchy"] for item in lex.items], len(lex.items)
        gates = title_guards(DEMO,lex)
        for name in FAMILIES:
            head = cfg["models"][name]
            receipt = policy["candidates"][name]
            trial = receipt["operating_points"][receipt["selected_budget"]]
            if receipt["original_weights_sha256"] != digest(bundle/head["weights"]):
                raise ValueError("The demo head changed")
            r, q, _ = raw_predictions(bundle/head["weights"],head["architecture"],data,args.device,guard)
            observation = proposal(r,q,data,head["parameters"]["temperature"])
            score = acceptance_score(trial["method"],receipt["fitted_models"][trial["method"]],observation,hierarchy)
            labels = decide(observation,score,observation["margin"],gates,trial,size,head["parameters"]["ask_threshold"])
            result[name] = [
                {"id": row["id"], "decision": ("MATCH" if k < size else "NO_MATCH" if k == size else "ASK"),
                 "concept": lex.items[k]["id"] if k < size else None}
                for row,k in zip(DEMO,labels,strict=True)
            ]
    write(args.out/"synthetic-demo.json",{"scope":"bundled synthetic titles only",
          "frozen_policy_sha256":digest(args.policy),"outputs":result})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for action, function in (("fit",build),("audit",evaluate),("demo",demo)):
        cmd = commands.add_parser(action)
        cmd.add_argument("--base",type=Path,required=True)
        cmd.add_argument("--out",type=Path,required=True)
        cmd.add_argument("--device",choices=("cpu","cuda"),default="cuda")
        if action!="fit":
            cmd.add_argument("--policy",type=Path,required=True)
        cmd.set_defaults(run=function)
    torch.set_num_threads(4)
    args=parser.parse_args()
    with threadpool_limits(limits=4):
        args.run(args)
