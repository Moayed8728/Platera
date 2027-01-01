"""Score only the owner-authorized external V2 archive as a non-acceptance diagnostic."""

import argparse
from collections import Counter
import hashlib
import importlib.metadata
import json
from pathlib import Path
import time
from zipfile import ZipFile

import numpy as np
from scipy.special import softmax
from scipy.stats import binomtest
from threadpoolctl import threadpool_limits
import torch

from acceptance_policy import acceptance_score, decide, proposal
from combined_data import digest, write
from combined_features import Encoder, Engine, Lexicon
from combined_labels import output_csv
from combined_train import AdaptiveRanker, apply_policy, baseline_evidence, title_guards
from resource_guard import Guard
from review_combined import DEMO, checked_bundle
from rules import Labeler


ARCHIVE_SHA256 = "e0eafdf3af17840188a33d3e68f6a251f4b4a9c4eeee16c81234de7558148ed9"
METHODS = ("ann", "dnn", "hybrid")
OUTCOMES = ("MATCH", "NO_MATCH", "ASK")
COUNTS = {"MATCH": 350, "NO_MATCH": 306, "ASK": 136}
SCALAR_FIELDS = ("rows", "exact_correct", "exact_accuracy", "outcome_accuracy", "macro_precision",
                 "macro_recall", "macro_f1", "weighted_f1", "macro_exact_label_f1", "supported",
                 "supported_correct", "exact_ingredient_recall", "unsupported", "unsupported_accepted",
                 "unsupported_false_acceptance", "ask_reference", "ask_correct", "ask_outputs",
                 "ask_precision", "ask_recall", "accepted_supported_id_accuracy", "native_outcome_log_loss")


def sha_bytes(body):
    return hashlib.sha256(body).hexdigest()


def verify_archive(path):
    if digest(path) != ARCHIVE_SHA256:
        raise ValueError("Only the owner-authorized external diagnostic V2 archive is supported")
    with ZipFile(path) as zip:
        entries = [line.split(maxsplit=1) for line in
                   zip.read("SHA256SUMS.txt").decode("utf-8-sig").splitlines() if line.strip()]
        checks = {name: expected for expected, name in entries}
        if (len(entries) != len(checks) or len(zip.infolist()) != len(checks) + 1
                or set(zip.namelist()) != set(checks) | {"SHA256SUMS.txt"}):
            raise ValueError("Archive membership does not match its checksum manifest")
        for name, expected in checks.items():
            if sha_bytes(zip.read(name)) != expected:
                raise ValueError(f"Archive checksum mismatch: {name}")
        frozen = json.loads(zip.read("freeze_manifest.json"))
        if frozen["files_sha256"] != {name: expected for name, expected in checks.items() if name != "freeze_manifest.json"}:
            raise ValueError("The two checksum manifests disagree")
        if (frozen["rows"] != sum(COUNTS.values()) or frozen["decisions"] != COUNTS
                or not frozen["population_and_references_locked_in_this_snapshot"]
                or frozen["confirmed_independent_acceptance"]
                or frozen["authorization_status"] != "NOT_AUTHORIZED_FOR_INFERENCE"):
            raise ValueError("The archive is not the expected locked diagnostic roster")
        if frozen["frozen_bindings_sha256"]["label_spec_sha256"] != checks["LABELING-SPEC.md"]:
            raise ValueError("Label specification hash mismatch")
        data = [json.loads(line) for line in zip.read("external_inputs.jsonl").splitlines() if line.strip()]
        references = [json.loads(line) for line in zip.read("external_reference.jsonl").splitlines() if line.strip()]
        summary = json.loads(zip.read("review_summary.json"))
    return frozen, checks, data, references, summary


def check_roster(inputs, refs, frozen, lex):
    if len(inputs) != sum(COUNTS.values()) or len(refs) != len(inputs):
        raise ValueError("Roster length mismatch")
    seen = set()
    for row in inputs:
        if (set(row) != {"id", "text"} or not isinstance(row["id"], str) or not row["id"]
                or not isinstance(row["text"], str) or not row["text"].strip()
                or len(row["text"]) > frozen["title_character_limit"] or row["id"] in seen):
            raise ValueError("Invalid or nonunique inference record")
        seen.add(row["id"])
    by_id = {r["id"]: r for r in refs}
    if len(by_id) != len(refs) or set(by_id) != seen:
        raise ValueError("Archive inputs and references are not aligned")
    if Counter(r["decision"] for r in refs) != frozen["decisions"]:
        raise ValueError("Reference class counts changed")
    if Counter(r["language"] for r in refs) != frozen["languages"]:
        raise ValueError("Reference language counts changed")
    families = {r["analysis_family_id"] for r in refs}
    if len(families) != frozen["analysis_families"] or not all(families):
        raise ValueError("The analysis-family roster changed")
    matches = {r["concept"] for r in refs if r["decision"] == "MATCH"}
    if (not matches <= lex.ids.keys() or len(matches) != frozen["match_ingredient_count"]
            or any(r["concept"] for r in refs if r["decision"] != "MATCH")):
        raise ValueError("Reference concept is inconsistent with the frozen ontology")
    return [by_id[row["id"]] for row in inputs]


def verify_assets(bundle, policy_path, frozen):
    ties = frozen["frozen_bindings_sha256"]
    if checked_bundle(bundle) != ties["candidate_manifest_sha256"] or digest(policy_path) != ties["acceptance_policy_sha256"]:
        raise ValueError("The diagnostic does not bind to these candidate assets")
    path = bundle/"ontology.json"
    if digest(path) != ties["ontology_sha256"]:
        raise ValueError("Frozen ontology digest mismatch")
    policy = json.loads(policy_path.read_bytes())
    config = json.loads((bundle/"inference.json").read_bytes())
    implementation = Path(__file__).resolve().parent
    if digest(implementation/"acceptance_policy.py") != policy["runtime_policy_sha256"]:
        raise ValueError("Acceptance implementation differs from the frozen extension")
    if policy["fallback_manifest_sha256"] != ties["candidate_manifest_sha256"]:
        raise ValueError("Acceptance extension is bound to a different fallback bundle")
    for name in ("combined_features.py", "combined_train.py"):
        if digest(implementation/name) != digest(bundle/"runtime/combined"/name):
            raise ValueError(f"Frozen scoring implementation differs: {name}")
    if digest(implementation.parent/"ontology/rules.py") != digest(bundle/"runtime/ontology/rules.py"):
        raise ValueError("Frozen guard rules differ")
    for name in ("ann", "dnn"):
        current = policy["candidates"][name]
        selected = current["operating_points"][current["selected_budget"]]
        if (current["selected_budget"], selected["method"], selected["ambiguity"]) != ("0.04", "class_logistic", "guard"):
            raise ValueError("Expected the selected nominal 4% class-aware profile")
        if digest(bundle/config["models"][name]["weights"]) != current["original_weights_sha256"]:
            raise ValueError("Head checksum mismatch")
    return json.loads(path.read_bytes()), config, policy


def guard_for_title(labeler, text, size):
    result = labeler.decide({"product_name": text})
    if result.outcome == "NO_MATCH" and result.reason == "explicit-nonfood-product-role":
        return size
    if result.outcome == "ASK" and len(result.alternatives) >= 2:
        return size + 1
    return -1


class DiagnosticRunner:
    def __init__(self, bundle, catalogue, config, policy, device, guard):
        self.config, self.policy, self.device = config, policy, device
        self.runtime = Engine(catalogue, Encoder(bundle/"encoder", config["encoder"], device, 32), guard)
        self.size = len(self.runtime.lex.items)
        self.hierarchy = [item["hierarchy"] for item in self.runtime.lex.items]
        self.labeler = Labeler({item["id"]: item for item in self.runtime.lex.items})
        self.heads = {}
        for name in ("ann", "dnn"):
            candidate = config["models"][name]
            net = AdaptiveRanker(candidate["architecture"]).to(device).eval()
            net.load_state_dict(torch.load(bundle/candidate["weights"], map_location=device, weights_only=True))
            self.heads[name] = net

    @torch.inference_mode()
    def one(self, text):
        start = time.perf_counter()
        data = self.runtime.batch([text], self.runtime.encoder.encode([text]))
        guards = np.array([guard_for_title(self.labeler, text, self.size)])
        common = (time.perf_counter() - start) * 1000
        answers = {}
        for name in METHODS:
            start = time.perf_counter()
            if name == "hybrid":
                p = self.config["baseline_policies"]["hybrid"]
                answer = apply_policy(baseline_evidence("hybrid", data), p["match_threshold"],
                                      p["ask_threshold"], self.size, guards if p["use_title_guards"] else None)
                probabilities = None
            else:
                f = self.config["models"][name]["parameters"]
                cfg = self.policy["candidates"][name]
                p = cfg["operating_points"][cfg["selected_budget"]]
                ranks, logits = self.heads[name](torch.as_tensor(data["pairs"], device=self.device),
                                                 torch.as_tensor(data["contexts"], device=self.device))
                ranks, logits = ranks.cpu().numpy(), logits.cpu().numpy()
                observation = proposal(ranks, logits, data, f["temperature"])
                score = acceptance_score(p["method"], cfg["fitted_models"][p["method"]], observation, self.hierarchy)
                answer = decide(observation, score, observation["margin"], guards, p, self.size,
                                f["ask_threshold"], p["ambiguity"])
                probabilities = softmax(logits[0].astype(np.float64) / f["temperature"])
            answers[name] = int(answer[0]), probabilities, common + (time.perf_counter() - start) * 1000
        return answers

    def predict(self, inputs, guard):
        # Warm assets with the same public synthetic smoke fixtures as the frozen runner.
        for row in DEMO:
            self.one(row["text"])
        results = {name: [] for name in METHODS}
        for i, row in enumerate(inputs, 1):
            guard.check()
            result = self.one(row["text"])
            for name, value in result.items():
                results[name].append(value)
            if i % 200 == 0:
                print(f"Scored all three frozen methods on {i} titles", flush=True)
        return results


def outcome(ids, size):
    return np.where(ids < size, 0, ids - size + 1)


def division(numerator, denominator):
    return float(numerator / denominator) if denominator else None


def mean_defined(values):
    defined = [value for value in values if value is not None]
    return float(np.mean(defined)) if defined else None


def metrics(gold, pred, probabilities, size):
    t, p = outcome(gold, size), outcome(pred, size)
    confusion = np.bincount(3 * t + p, minlength=9).reshape(3, 3)
    classes = {}
    for i, name in enumerate(OUTCOMES):
        tp, found, support = confusion[i, i], confusion[:, i].sum(), confusion[i].sum()
        classes[name] = {"true_positive": int(tp), "predicted": int(found), "support": int(support),
                         "precision": division(tp, found), "recall": division(tp, support),
                         "f1": division(2 * tp, found + support)}
    present = [v for v in classes.values() if v["support"]]
    known, unknown, correct = gold < size, gold == size, pred == gold
    ask = classes["ASK"]
    exact_f1 = [division(2 * ((gold == label) & (pred == label)).sum(),
                         (gold == label).sum() + (pred == label).sum()) for label in np.unique(gold)]
    native_loss = (None if probabilities is None else
                   -float(np.log(np.clip(probabilities[np.arange(len(t)), t], 1.e-15, 1)).mean()))
    return {"rows": len(gold), "exact_correct": int(correct.sum()), "exact_accuracy": division(correct.sum(), len(gold)),
            "outcome_accuracy": division(np.trace(confusion), len(gold)),
            "macro_precision": mean_defined(v["precision"] for v in present),
            "macro_recall": mean_defined(v["recall"] for v in present),
            "macro_f1": mean_defined(v["f1"] for v in present),
            "weighted_f1": division(sum(v["f1"] * v["support"] for v in present), len(gold)),
            "macro_exact_label_f1": mean_defined(exact_f1), "supported": int(known.sum()),
            "supported_correct": int((correct & known).sum()), "exact_ingredient_recall": division((correct & known).sum(), known.sum()),
            "unsupported": int(unknown.sum()), "unsupported_accepted": int((unknown & (pred < size)).sum()),
            "unsupported_false_acceptance": division((unknown & (pred < size)).sum(), unknown.sum()),
            "ask_reference": ask["support"], "ask_correct": ask["true_positive"], "ask_outputs": ask["predicted"],
            "ask_precision": ask["precision"], "ask_recall": ask["recall"],
            "accepted_supported_id_accuracy": division((correct & known).sum(), (known & (pred < size)).sum()),
            "native_outcome_log_loss": native_loss, "confusion": confusion.tolist(), "outcomes": classes}


def pair_accuracy(gold, head, hybrid, family):
    a, b = head == gold, hybrid == gold
    wins, losses = int((a & ~b).sum()), int((b & ~a).sum())
    _, groups = np.unique(family, return_inverse=True)
    rows = np.bincount(groups)
    signed = np.bincount(groups, weights=a.astype(int) - b.astype(int))
    rng = np.random.default_rng(20270101)
    indices = rng.integers(len(rows), size=(4000, len(rows)))
    deltas = signed[indices].sum(axis=1) / rows[indices].sum(axis=1)
    return {"wins": wins, "losses": losses, "both_correct": int((a & b).sum()), "both_wrong": int((~a & ~b).sum()),
            "absolute_accuracy_delta": (wins - losses) / len(gold),
            "cluster_bootstrap_95": np.quantile(deltas, [.025, .975]).tolist(),
            "analysis_families": len(rows),
            "exact_two_sided_p": float(binomtest(wins, wins+losses).pvalue) if wins+losses else 1.}


def holm(comparisons):
    names = sorted(comparisons, key=lambda name: comparisons[name]["exact_two_sided_p"])
    previous = 0.
    for i, name in enumerate(names):
        p = comparisons[name]["exact_two_sided_p"]
        previous = min(1., max(previous, (len(names)-i) * p))
        comparisons[name]["holm_adjusted_p"] = previous


def history(base, prior):
    initial = json.loads((base/"evaluation/development-results.json").read_bytes())
    optimized = json.loads(prior.read_bytes())
    out = {}
    for name in METHODS:
        m = initial["method_results"][name]
        out[name] = {"previous_validation_original_policy": {
            "n": m["total"], "exact_accuracy": m["accuracy"],
            "exact_recall": m["supportedCorrect"]/m["supported"],
            "far": m["unsupportedAccepted"]/m["unsupported"], "ask_recall": m["askCorrect"]/m["ask"]}}
        if name in optimized["models"]:
            v = optimized["models"][name]
            s = v["operating_points"][v["selected_budget"]]
            out[name]["exposed_heldout_optimized_policy"] = {
                "n": s["rows"], "exact_accuracy": s["exact_accuracy"], "exact_recall": s["exact_supported_recall"],
                "far": s["unsupported_far"], "ask_recall": s["ask_correct"]/s["asks"]}
    out["hybrid"]["exposed_heldout_optimized_policy"] = out["hybrid"]["previous_validation_original_policy"]
    return out


def score(args):
    frozen, checks, inputs, reference, summary = verify_archive(args.archive)
    bundle = args.base/"reviewer-package"
    catalogue, config, policy = verify_assets(bundle, args.policy, frozen)
    lex = Lexicon(catalogue)
    refs = check_roster(inputs, reference, frozen, lex)
    if len(lex.items) != frozen["active_frozen_ingredient_count"]:
        raise ValueError("Active ontology size changed")
    archived = history(args.base, args.prior)
    args.out.mkdir(parents=True)
    with Guard(args.out/"resource.jsonl", None, None, args.device == "cuda", platform_mode=True) as guard:
        runner = DiagnosticRunner(bundle, catalogue, config, policy, args.device, guard)
        if not np.array_equal(title_guards(inputs, runner.runtime.lex),
                              [guard_for_title(runner.labeler, r["text"], runner.size) for r in inputs]):
            raise RuntimeError("The timed title guards diverge from the frozen implementation")
        predictions = runner.predict(inputs, guard)
    size = len(lex.items)
    gold = np.array([lex.ids[r["concept"]] if r["decision"] == "MATCH" else size+(r["decision"] == "ASK")
                     for r in refs])
    ids, reports, breakdown = {}, {}, []
    for method, results in predictions.items():
        pred = np.array([r[0] for r in results])
        if len(pred) != len(gold):
            raise ValueError("Inference did not preserve the complete roster")
        probs = None if method == "hybrid" else np.stack([r[1] for r in results])
        latency = np.array([r[2] for r in results])
        ids[method] = pred
        reports[method] = metrics(gold, pred, probs, size) | {
            "latency": {"count": len(latency), "p50_ms": float(np.median(latency)),
                        "p95_ms": float(np.percentile(latency, 95)), "mean_ms": float(latency.mean())}}
        for field in ("language", "provenance_type", "source", "difficulty"):
            values = np.array([r[field] for r in refs])
            for key in sorted(set(values)):
                selected = values == key
                breakdown.append({"method": method, "slice": field, "value": key} | metrics(
                    gold[selected], pred[selected], None if probs is None else probs[selected], size))
        print(method, reports[method]["exact_correct"], "/", len(gold), flush=True)
    comparisons = {name: pair_accuracy(gold, ids[name], ids["hybrid"], [r["analysis_family_id"] for r in refs])
                   for name in ("ann", "dnn")}
    holm(comparisons)
    concept_rows = [{"method": name, "concept": lex.items[c]["id"], "reference": int((gold == c).sum()),
                     "correct": int(((gold == c) & (ids[name] == c)).sum())}
                    for name in METHODS for c in sorted(set(gold[gold < size]))]
    result = {"scope": "owner-requested external diagnostic only", "independent_acceptance": False,
              "archive_sha256": ARCHIVE_SHA256, "archive_member_sha256": checks,
              "asset_sha256": frozen["frozen_bindings_sha256"], "rows": len(gold), "outcomes": COUNTS,
              "labels": summary, "exposure": frozen["historical_windows_exposure"],
              "metrics": reports, "paired_vs_hybrid": comparisons, "slices": breakdown, "historical": archived,
              "historical_note": "The original-policy validation and optimized-policy diagnostic used the same exposed 13,733 rows.",
              "device": args.device, "dependencies": {name: importlib.metadata.version(name)
                         for name in ("torch", "transformers", "numpy", "scipy", "rapidfuzz")},
              "log_loss_definition": "Native frozen temperature-scaled outcome softmax before threshold and title guards. Hybrid has no outcome probability distribution.",
              "latency_definition": "Warm single title. Shared encode, retrieval and title guard measured once on each of 792 titles, plus each method's own head and decision time.",
              "scoring_script_sha256": digest(Path(__file__))}
    write(args.out/"external-results.json", result)
    output_csv(args.out/"summary.csv", ("method", *SCALAR_FIELDS, "p50_ms", "p95_ms"),
               ({"method": name, **{k: m[k] for k in SCALAR_FIELDS}, "p50_ms": m["latency"]["p50_ms"],
                 "p95_ms": m["latency"]["p95_ms"]} for name, m in reports.items()))
    output_csv(args.out/"slices.csv", ("method", "slice", "value", *SCALAR_FIELDS),
               ({k: m[k] for k in ("method", "slice", "value", *SCALAR_FIELDS)} for m in breakdown))
    output_csv(args.out/"confusions.csv", ("method", "truth", "prediction", "rows"),
               ({"method": name, "truth": truth, "prediction": pred, "rows": m["confusion"][i][j]}
                for name, m in reports.items() for i, truth in enumerate(OUTCOMES) for j, pred in enumerate(OUTCOMES)))
    output_csv(args.out/"outcomes.csv", ("method", "outcome", "support", "predicted", "true_positive", "precision", "recall", "f1"),
               ({"method": name, "outcome": label, **m} for name, v in reports.items() for label, m in v["outcomes"].items()))
    output_csv(args.out/"ingredients.csv", ("method", "concept", "reference", "correct"), concept_rows)
    output_csv(args.out/"paired.csv", ("method", "wins", "losses", "exact_two_sided_p", "holm_adjusted_p",
               "absolute_accuracy_delta", "delta_lo", "delta_hi", "analysis_families"),
               ({"method": name, **{k: v for k, v in m.items() if k not in {"both_correct", "both_wrong", "cluster_bootstrap_95"}},
                 "delta_lo": m["cluster_bootstrap_95"][0], "delta_hi": m["cluster_bootstrap_95"][1]}
                for name, m in comparisons.items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "base", "policy", "prior", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    torch.set_num_threads(4)
    with threadpool_limits(limits=4):
        score(parser.parse_args())
