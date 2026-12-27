# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "numpy>=2.1,<3",
#     "rapidfuzz==3.14.5",
#     "scikit-learn>=1.6,<2",
# ]
# ///
"""Conventional ingredient-matching baselines over the frozen EVAL-002 splits.

Runs exact, keyword, RapidFuzz and logistic-regression baselines on the same
mention/candidate pairs. Thresholds and hyperparameters are chosen on the
validation split only. The held-out test split is scored only with --final, once
per declared protocol, after the configuration is frozen.

    uv run --script scripts/matching_baselines.py                # validation only
    uv run --script scripts/matching_baselines.py --final --out docs/evaluation/matching/v0.2/results/baselines.json

Frozen COG-005 models can be checked with the same evaluator, on validation only:

    uv run --script scripts/matching_baselines.py --neural <checkout>/ai-service --out <file>.json

Neural models, and any dataset after v0.2, are scored on the test split only when final_test_gate.py reports no open
condition. The pinned environment is in matching_baselines.py.lock (not the ai-service lock).
"""
import argparse
import hashlib
import json
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation_data as ed  # noqa: E402
import final_test_gate as gate  # noqa: E402
from verify_model_evidence import wilson  # noqa: E402

PROTOCOL = "eval-002-matching-baselines-v1"
NEURAL_PROTOCOL = "eval-002-neural-validation-check-v1"
SEED = 20261224
THRESHOLDS = [round(step / 100, 2) for step in range(0, 101)]
FUZZY_SCORERS = ("ratio", "partial_ratio", "token_sort_ratio", "token_set_ratio", "WRatio")
LOGISTIC_ALPHA = (100.0, 10.0, 1.0, 0.1, 0.01)  # alpha = 1/C in scikit-learn >= 1.10
HASH_BUCKETS = 512
LATENCY_REPEATS = 5


def tokens(text):
    return ed.normalise(text).split()


# ---------------------------------------------------------------- scorers

def exact_score(mention, candidate):
    return 1.0 if ed.normalise(mention) == ed.normalise(candidate) else 0.0


def keyword_score(mention, candidate):
    """Share of the candidate's keywords that appear in the mention (a basic keyword search)."""
    wanted = set(tokens(candidate))
    return len(wanted & set(tokens(mention))) / len(wanted) if wanted else 0.0


def fuzzy_score(mention, candidate, scorer):
    from rapidfuzz import fuzz
    return getattr(fuzz, scorer)(ed.normalise(mention), ed.normalise(candidate)) / 100.0


def pair_features(mention, candidate):
    """Relational features only: identities never enter, so unseen ingredients can be scored.

    The hashed 'extra token' block lets the model learn that words such as 'crackers' or
    'flavoured' left over after the candidate's words signal a different product.
    """
    from rapidfuzz import fuzz
    m, c = ed.normalise(mention), ed.normalise(candidate)
    mt, ct = set(m.split()), set(c.split())
    shared = mt & ct
    dense = [
        exact_score(mention, candidate),
        keyword_score(mention, candidate),
        len(shared) / len(mt | ct) if mt | ct else 0.0,
        fuzz.ratio(m, c) / 100, fuzz.partial_ratio(m, c) / 100,
        fuzz.token_sort_ratio(m, c) / 100, fuzz.token_set_ratio(m, c) / 100,
        len(mt - ct) / max(len(mt), 1), len(ct - mt) / max(len(ct), 1),
        abs(len(m) - len(c)) / max(len(m), len(c), 1),
        1.0 if any(ch.isdigit() for ch in mention) else 0.0,
    ]
    extra = [0.0] * HASH_BUCKETS
    for token in mt - ct:
        extra[int(hashlib.sha256(token.encode()).hexdigest(), 16) % HASH_BUCKETS] = 1.0
    return dense + extra


# ---------------------------------------------------------------- metrics

def confusion(labels, predictions):
    tp = sum(1 for y, p in zip(labels, predictions) if y and p)
    fp = sum(1 for y, p in zip(labels, predictions) if not y and p)
    fn = sum(1 for y, p in zip(labels, predictions) if y and not p)
    tn = len(labels) - tp - fp - fn
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def binary_metrics(labels, predictions):
    cm = confusion(labels, predictions)
    precision = cm["tp"] / (cm["tp"] + cm["fp"]) if cm["tp"] + cm["fp"] else 0.0
    recall = cm["tp"] / (cm["tp"] + cm["fn"]) if cm["tp"] + cm["fn"] else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"pairs": len(labels), "accuracy": (cm["tp"] + cm["tn"]) / len(labels) if labels else 0.0,
            "precision": precision, "recall": recall, "f1": f1, "confusion": cm}


def choose_threshold(labels, scores):
    """Highest validation F1; ties go to the higher (more conservative) threshold."""
    best = max(THRESHOLDS, key=lambda t: (binary_metrics(labels, [s >= t for s in scores])["f1"], t))
    return best


def mention_level(pairs, scores, threshold):
    """Top-scoring candidate if it clears the threshold, else 'no match'. Compared with the mention label."""
    by_mention = {}
    for pair, score in zip(pairs, scores):
        entry = by_mention.setdefault(pair["mentionId"], {"gold": None, "best": None, "score": -1.0,
                                                          "mention": pair["mention"]})
        if pair["label"]:
            entry["gold"] = pair["candidateId"]
        if score > entry["score"]:
            entry["best"], entry["score"] = pair["candidateId"], score
    correct, rows = 0, []
    for mention_id, entry in sorted(by_mention.items()):
        predicted = entry["best"] if entry["score"] >= threshold else None
        ok = predicted == entry["gold"]
        correct += ok
        rows.append({"mentionId": mention_id, "mention": entry["mention"], "gold": entry["gold"],
                     "predicted": predicted, "score": round(entry["score"], 4), "correct": ok})
    return {"mentions": len(rows), "correct": correct, "accuracy": correct / len(rows) if rows else 0.0}, rows


def breakdown(pairs, predictions, kinds):
    """Pair accuracy by negative type and mention kind, with denominators."""
    groups = {}
    for pair, predicted in zip(pairs, predictions):
        for key in (f"negativeType={pair['negativeType'] or 'positive'}", f"mentionKind={kinds[pair['mentionId']]}"):
            total, right = groups.get(key, (0, 0))
            groups[key] = (total + 1, right + (bool(predicted) == bool(pair["label"])))
    return {key: {"pairs": total, "accuracy": right / total} for key, (total, right) in sorted(groups.items())}


def latency(function, pairs):
    """Per-pair wall time in microseconds over repeated passes (p50/p95), single process, CPU."""
    samples = []
    for _ in range(LATENCY_REPEATS):
        for pair in pairs:
            start = time.perf_counter_ns()
            function(pair)
            samples.append((time.perf_counter_ns() - start) / 1000)
    samples.sort()
    return {"p50_us": round(statistics.median(samples), 2),
            "p95_us": round(samples[int(0.95 * (len(samples) - 1))], 2), "samples": len(samples)}


# ---------------------------------------------------------------- methods

def string_method(name, score_of, train, validation):
    del train  # string baselines have no fitted parameters; only the threshold is tuned
    labels = [p["label"] for p in validation]
    scores = [score_of(p["mention"], p["candidate"]) for p in validation]
    threshold = 1.0 if name == "exact" else choose_threshold(labels, scores)
    return {"name": name, "threshold": threshold, "config": {},
            "score": lambda pair: score_of(pair["mention"], pair["candidate"])}


def fuzzy_method(train, validation):
    labels = [p["label"] for p in validation]
    best = None
    for scorer in FUZZY_SCORERS:
        scores = [fuzzy_score(p["mention"], p["candidate"], scorer) for p in validation]
        threshold = choose_threshold(labels, scores)
        f1 = binary_metrics(labels, [s >= threshold for s in scores])["f1"]
        if best is None or f1 > best[0]:
            best = (f1, scorer, threshold)
    _, scorer, threshold = best
    return {"name": "rapidfuzz", "threshold": threshold, "config": {"scorer": scorer, "searched": list(FUZZY_SCORERS)},
            "score": lambda pair: fuzzy_score(pair["mention"], pair["candidate"], scorer)}


def logistic_method(train, validation):
    import numpy as np
    from sklearn.linear_model import LogisticRegression

    def matrix(rows):
        return np.array([pair_features(p["mention"], p["candidate"]) for p in rows])

    x_train, y_train = matrix(train), np.array([p["label"] for p in train])
    x_val, y_val = matrix(validation), [p["label"] for p in validation]
    best = None
    for alpha in LOGISTIC_ALPHA:
        model = LogisticRegression(alpha=alpha, class_weight="balanced", max_iter=5000, random_state=SEED)
        model.fit(x_train, y_train)
        scores = model.predict_proba(x_val)[:, 1].tolist()
        threshold = choose_threshold(y_val, scores)
        f1 = binary_metrics(y_val, [s >= threshold for s in scores])["f1"]
        if best is None or f1 > best[0]:
            best = (f1, alpha, threshold, model)
    _, alpha, threshold, model = best
    return {"name": "logistic_regression", "threshold": threshold,
            "config": {"alpha": alpha, "searched_alpha": list(LOGISTIC_ALPHA), "class_weight": "balanced", "solver": "lbfgs",
                       "max_iter": 5000, "random_state": SEED, "features": f"11 relational + {HASH_BUCKETS} hashed extra-token",
                       "fitted_on": "train only"},
            "score": lambda pair: float(model.predict_proba(np.array([pair_features(pair["mention"], pair["candidate"])]))[0, 1])}


def neural_methods(service, folder=None):
    """Moayed's frozen exports with their own thresholds. Nothing is fitted or tuned here."""
    sys.path.insert(0, str(service.resolve()))
    from app.matching import NeuralMatcher
    folder = folder or service / "models" / "matching-v0.1" / "experiment"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    methods = []
    for name in ("ann", "dnn"):
        checksum = manifest["models"][name]["sha256"]
        model = NeuralMatcher.load(folder / f"{name}.json", checksum)
        methods.append({"name": name, "threshold": model.threshold, "model": model,
                        "config": {"modelVersion": model.model_version, "sha256": checksum,
                                   "minimumMargin": model.minimum_margin},
                        "score": lambda pair, model=model: model.score(pair["mention"], pair["candidate"])})
    return methods


def proposals(model, pairs, kinds):
    """What the application would do per mention: propose the right item, a wrong one, or ask."""
    mentions = {}
    for pair in pairs:
        row = mentions.setdefault(pair["mentionId"], {"mention": pair["mention"], "gold": None, "candidates": []})
        row["candidates"].append((pair["candidateId"], pair["candidate"]))
        if pair["label"]:
            row["gold"] = pair["candidateId"]
    counts, wrong = {}, []
    for mention_id, row in sorted(mentions.items()):
        chosen = model.propose(row["mention"], row["candidates"]).candidate_id
        outcome = ("asked" if chosen is None else "right" if chosen == row["gold"] else "wrong")
        group = counts.setdefault(kinds[mention_id], {"right": 0, "wrong": 0, "asked": 0, "hasMatch": 0})
        group[outcome] += 1
        group["hasMatch"] += row["gold"] is not None
        if outcome == "wrong":
            wrong.append({"mention": row["mention"], "proposed": chosen, "gold": row["gold"]})
    return {"byKind": counts, "wrong": wrong}


def share(count, total):
    return {"count": count, "of": total, "rate": count / total if total else None,
            "wilson95": wilson(count, total) if total else None}


def mention_slices(rows, kinds, uncertain):
    """Names answered correctly by kind of name, and for the names a reviewer marked uncertain."""
    groups = {}
    for row in rows:
        for key in [kinds[row["mentionId"]]] + ["marked uncertain"] * (row["mentionId"] in uncertain):
            groups.setdefault(key, []).append(row["correct"])
    return {key: share(sum(found), len(found)) for key, found in sorted(groups.items())}


def evaluate(method, pairs, kinds, uncertain=frozenset()):
    scores = [method["score"](pair) for pair in pairs]
    predictions = [s >= method["threshold"] for s in scores]
    summary, rows = mention_level(pairs, scores, method["threshold"])
    false_positives = [{"mention": p["mention"], "candidate": p["candidate"], "negativeType": p["negativeType"],
                        "score": round(s, 4)} for p, s, y in zip(pairs, scores, predictions) if y and not p["label"]]
    false_negatives = [{"mention": p["mention"], "candidate": p["candidate"], "score": round(s, 4)}
                       for p, s, y in zip(pairs, scores, predictions) if not y and p["label"]]
    pair = binary_metrics([p["label"] for p in pairs], predictions)
    counts = pair["confusion"]
    return {"pair": pair, "errorRates": {"falsePositive": share(counts["fp"], counts["fp"] + counts["tn"]),
                                         "falseNegative": share(counts["fn"], counts["fn"] + counts["tp"])},
            "mention": {**summary, "wilson95": wilson(summary["correct"], summary["mentions"])},
            "mentionSlices": mention_slices(rows, kinds, uncertain), "breakdown": breakdown(pairs, predictions, kinds),
            "latencyPerPair": latency(method["score"], pairs),
            "failures": {"falsePositives": false_positives, "falseNegatives": false_negatives,
                         "wrongMentions": [row for row in rows if not row["correct"]]}}


def environment():
    def version(module):
        try:
            return __import__(module).__version__
        except ImportError:
            return None
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = None, None
    return {"python": platform.python_version(), "platform": platform.platform(), "processor": platform.processor(),
            "numpy": version("numpy"), "scikit-learn": version("sklearn"), "rapidfuzz": version("rapidfuzz"),
            "commit": commit, "workingTreeDirty": dirty}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=ed.DEFAULT_DIR)
    parser.add_argument("--final", action="store_true", help="also score the held-out test split (declared final run)")
    parser.add_argument("--neural", type=Path, help="ai-service checkout with frozen COG-005 models")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    dataset, manifest, pairs, _ = ed.outputs(args.dir)
    declared = None
    if args.final and (args.neural or dataset["version"] != "0.2.0"):
        protocol = gate.load(gate.PROTOCOL)
        problems = gate.matching_conditions(protocol)
        declared = protocol["matching"]
        if not problems and (args.dir.resolve() != (gate.ROOT / declared["datasetDirectory"]).resolve() or not args.neural
                             or not args.out or args.out.resolve() != (gate.ROOT / declared["resultFile"]).resolve()):
            problems = ["run it with the declared dataset, result file and neural models"]
        if problems:
            parser.error("The final matching test is closed: " + "; ".join(problems))
    errors, _ = ed.audit(dataset, manifest, pairs)
    if errors:
        parser.error("Dataset audit failed; run evaluation_data.py check")
    kinds = {row["id"]: row["kind"] for row in ed.items(dataset)}
    uncertain = {row["id"] for row in ed.items(dataset) if row.get("uncertain")}
    train, validation = pairs["train"], pairs["validation"]
    methods = [string_method("exact", exact_score, train, validation),
               string_method("keyword", keyword_score, train, validation),
               fuzzy_method(train, validation), logistic_method(train, validation)]
    if args.neural:
        methods += neural_methods(args.neural, gate.ROOT / declared["neuralDirectory"] if declared else None)
    if declared:
        # The held-out names are opened from here on. An unfinished run leaves this file, so it cannot be repeated unnoticed.
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.open("x", encoding="utf-8").close()
    report = {"protocol": gate.load(gate.PROTOCOL)["protocol"] if declared else NEURAL_PROTOCOL if args.neural else PROTOCOL, "dataset": dataset["dataset"], "datasetVersion": dataset["version"],
              "splitSha256": {s: manifest["splits"][s]["sha256"] for s in ed.SPLITS},
              "selection": "Thresholds (max validation F1, ties to higher threshold) and hyperparameters chosen on validation only; "
                           "logistic regression fitted on train only; test scored once with frozen configuration.",
              "environment": environment(), "testScored": args.final, "methods": {}}
    for method in methods:
        entry = {"threshold": method["threshold"], "config": method["config"],
                 "validation": evaluate(method, validation, kinds, uncertain)}
        if "model" in method:
            entry["proposals"] = proposals(method["model"], validation, kinds)
        if args.final:
            entry["test"] = evaluate(method, pairs["test"], kinds, uncertain)
            if "model" in method:
                entry["testProposals"] = proposals(method["model"], pairs["test"], kinds)
        report["methods"][method["name"]] = entry
        split = "test" if args.final else "validation"
        r = entry[split]
        print(f"{method['name']:20s} {split:10s} thr={method['threshold']:.2f} acc={r['pair']['accuracy']:.3f} "
              f"P={r['pair']['precision']:.3f} R={r['pair']['recall']:.3f} F1={r['pair']['f1']:.3f} "
              f"mentionAcc={r['mention']['accuracy']:.3f} p50={r['latencyPerPair']['p50_us']}us")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
