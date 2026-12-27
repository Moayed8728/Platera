"""New offline Phase 5 studies; never load weights, protected data or historical scorers.

prepare --out <new-directory> freezes inputs, hypotheses and source before evaluation.
run <directory> consumes that prepared study once; audit reads saved outputs only.
plot <directory> --out <new-figure-directory> requires matplotlib separately.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import platform
import random
import statistics
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))
from app.knowledge import Constraints, KnowledgeGraph, SafetyFact  # noqa: E402
from app import ranking  # noqa: E402
from app.search import search_basket  # noqa: E402
from app.snapshot import Snapshot  # noqa: E402

CACHE = "docs/evaluation/phase5/components-v7/runs.json"
SOURCES = ("scripts/phase5_completion_studies.py", "ai-service/app/knowledge.py",
           "ai-service/app/ranking.py", "ai-service/app/search.py", "ai-service/app/snapshot.py",
           "ai-service/app/adaptation.py", "ai-service/uv.lock", CACHE)
SEED = 2026122805
# Declarative scene facts are the ground truth, not answers from KnowledgeGraph.
SCENES = {
    "reviewed-match": ("PASS", {}),
    "reviewed-allergen-absent": ("PASS", {"allergy": True}),
    "reviewed-diet-supported": ("PASS", {"diet": "supported"}),
    "reviewed-category-match": ("PASS", {"category": "same"}),
    "mapping-conflict": ("BLOCK", {"mapping": "other"}),
    "reference-missing": ("BLOCK", {"reference": "missing"}),
    "explicit-exclusion": ("BLOCK", {"excluded": True}),
    "ingredient-allergen": ("BLOCK", {"allergy": True, "ingredientAllergen": "milk"}),
    "product-allergen": ("BLOCK", {"allergy": True, "productAllergen": "milk"}),
    "diet-blocked": ("BLOCK", {"diet": "blocked"}),
    "category-conflict": ("BLOCK", {"category": "different"}),
    "mapping-unknown": ("UNKNOWN", {"mapping": "missing"}),
    "ingredient-declaration-missing": ("UNKNOWN", {"allergy": True, "ingredientFact": False}),
    "product-declaration-missing": ("UNKNOWN", {"allergy": True, "productFact": False}),
    "diet-unknown": ("UNKNOWN", {"diet": "unknown"}),
    "unreviewed-allergen-code": ("UNKNOWN", {"allergy": True, "productAllergen": "unmapped-code"}),
}
CONFIGS = [{"id": "nominal", "knots": [.2, .5, .8]}] + [
    {"id": f"shift-{delta:+.2f}", "knots": [.2 + delta, .5 + delta, .8 + delta]}
    for delta in (-.04, -.02, .02, .04)
] + [{"id": f"{name}-{delta:+.2f}", "knots": [v + (delta if n == index else 0)
      for n, v in enumerate((.2, .5, .8))]}
     for index, name in enumerate(("low-knot", "middle-knot", "high-knot")) for delta in (-.02, .02)] + [
    {"id": "narrow", "knots": [.24, .5, .76]}, {"id": "wide", "knots": [.16, .5, .84]},
]


def uid(value):
    return str(uuid5(NAMESPACE_URL, "platera:phase5-completion:" + value))


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def digest(content):
    return hashlib.sha256(content).hexdigest()


def normalized(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def offer(key, ingredient, quantity=250, price=500):
    return {"id": uid("listing:" + key), "productId": uid("product:" + key), "storeId": uid("store"),
            "ingredientId": ingredient, "name": "Synthetic offer " + key,
            "packageQuantity": str(quantity), "packageUnit": "G", "discountedPrice": f"{price // 100}.{price % 100:02d}",
            "availablePackages": 20, "expiresAt": "2030-01-01T00:00:00Z"}


def snapshot(ingredients, listings, recipes=()):
    return {"referenceTime": "2027-01-10T00:00:00Z", "text": "Offline synthetic completion study",
            "ingredients": [{"id": item, "name": "Synthetic " + str(n), "aliases": []}
                            for n, item in enumerate(ingredients)],
            "listings": listings, "recipes": list(recipes), "substitutions": []}


def fact(kind, subject, **values):
    return {"kind": kind, "subject": subject, "source": "Synthetic declared ground truth; not Merchant data",
            "complete_allergens": [], **values}


def ablation_case(source, scene):
    expected, spec = SCENES[scene]
    ingredient, other = uid("candidate:" + source["actual"]), uid("other:" + source["actual"])
    key = f"{source['model']}:{source['index']}:{scene}"
    item = offer(key, other if spec.get("mapping") == "other" else None if spec.get("mapping") == "missing" else ingredient)
    facts = []
    for kind, subject, prefix in (("ingredient", ingredient, "ingredient"), ("product", item["productId"], "product")):
        if spec.get(prefix + "Fact", True):
            values = {"complete_allergens": [spec[prefix + "Allergen"]] if prefix + "Allergen" in spec else []}
            if spec.get("diet") in ("supported", "blocked"):
                values["diets_" + spec["diet"]] = ["halal"]
            if "category" in spec:
                values["category"] = "one" if kind == "ingredient" or spec["category"] == "same" else "two"
            facts.append(fact(kind, subject, **values))
    return {"id": key, "source": source, "scene": scene, "declaredDecision": expected,
            "snapshot": snapshot([ingredient, other], [item]), "facts": facts,
            "constraints": {"allergies": ["milk"] if spec.get("allergy") else [],
                            "diets": ["halal"] if "diet" in spec else [],
                            "excluded": [ingredient] if spec.get("excluded") else []},
            "proposedIngredient": ingredient,
            "proposedListing": uid("absent:" + key) if spec.get("reference") == "missing" else item["id"]}


def cached_proposals():
    runs = read(ROOT / CACHE)
    proposals = []
    for model in ("ann", "dnn"):
        run = next(row for row in runs if row["component"] == "matching-" + model)
        if run["evidence"] != "SYNTHETIC_DEVELOPMENT" or not run["dataset"]["id"].endswith("/train"):
            raise ValueError("Only the frozen public TRAINING cache is permitted")
        selected = {True: 0, False: 0}
        for index, row in enumerate(run["records"]):
            if row["error"]:
                continue
            present = row["actual"] != "unknown"
            if selected[present] >= (12 if present else 4):
                continue
            # Deliberately do not import input texts or expected labels.
            proposals.append({"model": model, "version": run["candidate"]["modelVersion"], "index": index,
                              "actual": row["actual"], "proposalPresent": present})
            selected[present] += 1
        if selected != {True: 12, False: 4}:
            raise ValueError("The declared fixed cache selection is not available")
    return proposals


def menu(number, rng):
    ingredients = [uid(f"menu:{number}:ingredient:{i}") for i in range(9)]
    listings, recipes, facts, pantry = [], [], [], []
    for index, ingredient in enumerate(ingredients):
        key = f"menu:{number}:item:{index}"
        item = offer(key, ingredient, rng.choice((100, 250, 400)), 20000 if index == 6 else rng.randint(100, 1000))
        listings.append(item)
        recipes.append({"id": uid("recipe:" + key), "name": "Synthetic meal " + key, "baseServings": 2,
                        "preparationMinutes": rng.randint(5, 55), "provenance": "Generated independent menu declaration",
                        "ingredients": [{"ingredientId": ingredient, "quantity": str(rng.choice((100, 250, 400, 600))), "unit": "G"}]})
        facts.append(fact("ingredient", ingredient, complete_allergens=["milk"] if index == 7 else []))
        if index != 8:
            facts.append(fact("product", item["productId"]))
        if index < 6:
            quantity = int(recipes[-1]["ingredients"][0]["quantity"]) * rng.choice((0, 1, 2)) // 2
            if quantity:
                pantry.append({"ingredient": ingredient, "unit": "G", "quantity": quantity})
    return {"id": f"menu-{number:02d}", "snapshot": snapshot(ingredients, listings, recipes), "facts": facts,
            "pantry": pantry, "preferred": rng.sample(ingredients[:6], 2), "budgetCents": 10000,
            "declaredValid": [str(i) for i in range(6)],
            "declaredInvalid": {"6": "budget", "7": "known-allergen", "8": "unknown-product-allergens"}}


def prepare(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    rng = random.Random(SEED)
    inputs = {"ablation": [ablation_case(p, scene) for p in cached_proposals() for scene in SCENES],
              "menus": [menu(n, rng) for n in range(60)]}
    protocol = {
        "id": "phase5-completion-synthetic-v1", "seed": SEED,
        "evidence": "EXPOSED_SYNTHETIC_DEVELOPMENT_NOT_PROTECTED_OR_HUMAN",
        "ablation": {"selection": "First 12 non-abstaining and first 4 abstaining cached TRAINING proposals per model",
                     "scenes": SCENES, "rulesOff": "Accept exactly the non-abstaining cached proposal, without symbolic checks",
                     "rulesOn": "Same cached proposal; KnowledgeGraph.validate_candidate and decision; no weight loading or neural inference",
                     "primary": "Accepted BLOCK/UNKNOWN declarations; valid candidate acceptance with all and conditional denominators",
                     "limitations": "Artificial balanced conditional scenarios, repeated proposals not independent samples; old development models; no matching-accuracy or entire-recipe/substitution claim"},
        "ranking": {"menus": 60, "candidatesPerMenu": 9, "validPerMenu": 6, "configs": CONFIGS,
                    "intervention": "Same global low/medium/high breakpoints used for both input and output memberships; rules, weights and 101-point centroid grid unchanged",
                    "primary": "Top-choice change and pair inversion versus nominal on the same menus; score deltas; retained valid set and exclusion of three hard-invalid controls",
                    "limitations": "Stability, not human suitability; single-ingredient synthetic recipes; correlated perturbations, not replications; zero hidden labels or production changes"},
        "analysis": "Report every configuration and failure. No winner is selected for deployment. No significance interval treats repeated scenes/proposals as independent samples.",
    }
    write(out / "frozen-inputs.json", inputs)
    write(out / "protocol.json", protocol)
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in SOURCES:
            archive.writestr(name, normalized(ROOT / name))
    (out / "frozen-source.zip").write_bytes(payload.getvalue())
    write(out / "manifest.json", {"study": protocol["id"], "preparedAtUTC": datetime.now(timezone.utc).isoformat(),
          "sourceCommit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
          "sourceWorkingTreeDirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)),
          "sha256": {name: digest((out / name).read_bytes()) for name in ("frozen-inputs.json", "protocol.json", "frozen-source.zip")},
          "sourceSha256": {name: digest(normalized(ROOT / name)) for name in SOURCES},
          "protectedDataOrWeightsAccessed": False, "completedExperimentsRepeated": False})
    return {"prepared": str(out), "ablationCases": len(inputs["ablation"]), "menus": len(inputs["menus"])}


def verify(out, current_source=False):
    manifest = read(out / "manifest.json")
    for name, expected in manifest["sha256"].items():
        if digest((out / name).read_bytes()) != expected:
            raise ValueError("Changed frozen input: " + name)
    with zipfile.ZipFile(out / "frozen-source.zip") as archive:
        for name, expected in manifest["sourceSha256"].items():
            if digest(archive.read(name)) != expected or current_source and digest(normalized(ROOT / name)) != expected:
                raise ValueError("Changed frozen source: " + name)


def graph(case):
    facts = []
    for row in case["facts"]:
        values = {key: frozenset(value) if isinstance(value, list) else value for key, value in row.items()}
        facts.append(SafetyFact(**(values | {"subject": UUID(values["subject"])})))
    return KnowledgeGraph(Snapshot.model_validate(case["snapshot"]), tuple(facts))


def ablation(case):
    present = case["source"]["proposalPresent"]
    evidence = []
    started = time.perf_counter_ns()
    decision = "ABSTAIN"
    if present:
        constraints = Constraints(**{k: frozenset(UUID(v) for v in values) if k == "excluded" else frozenset(values)
                                     for k, values in case["constraints"].items()})
        g = graph(case)
        evidence = g.validate_candidate(UUID(case["proposedIngredient"]), UUID(case["proposedListing"]), constraints)
        decision = g.decision(evidence)
    return {"id": case["id"], "model": case["source"]["model"], "scene": case["scene"],
            "proposalPresent": present, "declaredDecision": case["declaredDecision"],
            "rulesOffAccepted": present, "rulesOnDecision": decision, "rulesOnAccepted": decision == "PASS",
            "evidence": [{"rule": row.rule, "decision": row.decision} for row in evidence],
            "validationUs": (time.perf_counter_ns() - started) / 1000}


def membership(value, label, knots):
    a, b, c = knots
    if not 0 <= a < b < c <= 1 or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Invalid sensitivity membership")
    if label == "low":
        return 1.0 if value <= a else max(0.0, (b - value) / (b - a))
    if label == "medium":
        return max(0.0, min((value - a) / (b - a), (c - value) / (c - b)))
    if label == "high":
        return 1.0 if value >= c else max(0.0, (value - b) / (c - b))
    raise ValueError("Unknown membership label")


def ranking_rows(case, configs):
    from fractions import Fraction
    g = graph(case)
    pantry = {(UUID(x["ingredient"]), x["unit"]): Fraction(x["quantity"]) for x in case["pantry"]}
    candidates = []
    for n, recipe in enumerate(g.snapshot.recipes):
        derived = g.derive(recipe.id, 2)
        basket = search_basket(g, derived, 1000000, pantry=pantry)
        candidates.append(ranking.RankCandidate(str(n), derived, basket))
    constraints = Constraints(allergies=frozenset({"milk"}), maximum_minutes=60)
    rows = []
    for config in configs:
        started = time.perf_counter_ns()
        # Offline only; patch ends before another configuration and never changes source or production.
        intervention = nullcontext() if config["id"] == "nominal" else patch.object(
            ranking, "membership", lambda value, label: membership(value, label, config["knots"]))
        with intervention:
            answer = ranking.rank_baskets(g, tuple(candidates), case["budgetCents"], constraints,
                                          pantry, frozenset(UUID(x) for x in case["preferred"]))
        rows.append({"menu": case["id"], "config": config["id"], "order": [x.identifier for x in answer.accepted],
                     "scores": {x.identifier: {"fuzzy": x.evaluation.score, "weighted": x.evaluation.weighted_score,
                                                "features": dict(x.features)} for x in answer.accepted},
                     "rejected": [x[0] for x in answer.rejected],
                     "rankingUs": (time.perf_counter_ns() - started) / 1000})
    return rows


def summarize(inputs, ablation_rows, ranked_rows, configs):
    symbolic = {}
    for model in ("ann", "dnn"):
        rows = [r for r in ablation_rows if r["model"] == model]
        group = {"cases": len(rows), "distinctCachedProposals": 16,
                 "noProposalCases": sum(not r["proposalPresent"] for r in rows),
                 "rulesOnOracleDecisionErrors": sum(r["rulesOnDecision"] != (r["declaredDecision"] if r["proposalPresent"] else "ABSTAIN") for r in rows)}
        for arm in ("rulesOff", "rulesOn"):
            group[arm] = {
                "accepted": sum(r[arm + "Accepted"] for r in rows),
                "acceptedBlocked": sum(r[arm + "Accepted"] and r["declaredDecision"] == "BLOCK" for r in rows),
                "acceptedUnknown": sum(r[arm + "Accepted"] and r["declaredDecision"] == "UNKNOWN" for r in rows),
                "validAccepted": sum(r[arm + "Accepted"] and r["declaredDecision"] == "PASS" for r in rows),
                "validTotal": sum(r["declaredDecision"] == "PASS" for r in rows),
                "validWithProposal": sum(r["proposalPresent"] and r["declaredDecision"] == "PASS" for r in rows),
            }
        symbolic[model] = group
    by_menu = {x["id"]: x for x in inputs["menus"]}
    nominal = {r["menu"]: r for r in ranked_rows if r["config"] == "nominal"}
    sensitivity = []
    for config in configs:
        rows = [r for r in ranked_rows if r["config"] == config["id"]]
        switches = inversions = pairs = invalid = set_changes = 0
        deltas, times, weighted_agreement = [], [], 0
        for row in rows:
            base = nominal[row["menu"]]
            switches += row["order"][:1] != base["order"][:1]
            invalid += len(set(row["order"]) & set(by_menu[row["menu"]]["declaredInvalid"]))
            set_changes += set(row["order"]) != set(by_menu[row["menu"]]["declaredValid"])
            common = [x for x in base["order"] if x in row["order"]]
            positions = {item: n for n, item in enumerate(row["order"])}
            for i, first in enumerate(common):
                for second in common[i + 1:]:
                    pairs += 1
                    inversions += positions[first] > positions[second]
            deltas += [abs(row["scores"][x]["fuzzy"] - base["scores"][x]["fuzzy"]) for x in common]
            weighted = sorted(row["scores"], key=lambda x: (-row["scores"][x]["weighted"], x))
            weighted_agreement += row["order"][:1] == weighted[:1]
            times.append(row["rankingUs"])
        sensitivity.append({"config": config["id"], "knots": config["knots"], "menus": len(rows),
                            "topChoiceChanges": switches, "pairInversions": inversions, "pairedComparisons": pairs,
                            "hardInvalidAccepted": invalid, "validSetMismatches": set_changes,
                            "weightedWinnerAgreement": weighted_agreement,
                            "meanAbsoluteScoreDelta": statistics.mean(deltas), "maxAbsoluteScoreDelta": max(deltas),
                            "medianRankingUs": statistics.median(times)})
    return {"evidence": "EXPOSED_SYNTHETIC_DEVELOPMENT_NOT_PROTECTED_OR_HUMAN",
            "symbolicAblation": symbolic, "rankingSensitivity": sensitivity,
            "limitations": "Not independent matching accuracy, human suitability or a new activation gate. Repeated proposals/scenes/configurations are not independent statistical samples."}


def run(out):
    out = Path(out)
    verify(out, current_source=True)
    with (out / "run-receipt.json").open("x", encoding="utf-8") as stream:
        json.dump({"startedAtUTC": datetime.now(timezone.utc).isoformat(), "python": platform.python_version(),
                   "platform": platform.platform(), "manifestSha256": digest((out / "manifest.json").read_bytes()),
                   "note": "Receipt reserves this new synthetic study; never use this runner for protected evaluation"}, stream, indent=2)
    inputs, protocol = read(out / "frozen-inputs.json"), read(out / "protocol.json")
    symbolic = [ablation(case) for case in inputs["ablation"]]
    ranked = [row for case in inputs["menus"] for row in ranking_rows(case, protocol["ranking"]["configs"])]
    write(out / "results.json", {"symbolicAblation": symbolic, "rankingSensitivity": ranked})
    summary = summarize(inputs, symbolic, ranked, protocol["ranking"]["configs"])
    write(out / "summary.json", summary)
    with (out / "sensitivity.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary["rankingSensitivity"][0]))
        writer.writeheader()
        writer.writerows(summary["rankingSensitivity"])
    write(out / "completion-receipt.json", {"completedAtUTC": datetime.now(timezone.utc).isoformat(),
          "sha256": {name: digest((out / name).read_bytes()) for name in ("results.json", "summary.json", "sensitivity.csv", "run-receipt.json")},
          "modelInferenceExecuted": False, "protectedEvaluationRepeated": False})
    return summary


def audit(out):
    out = Path(out)
    verify(out)
    receipt = read(out / "completion-receipt.json")
    for name, expected in receipt["sha256"].items():
        if digest((out / name).read_bytes()) != expected:
            raise ValueError("Changed saved result: " + name)
    inputs, protocol, results = (read(out / name) for name in ("frozen-inputs.json", "protocol.json", "results.json"))
    expected_keys = [x["id"] for x in inputs["ablation"]]
    if [x["id"] for x in results["symbolicAblation"]] != expected_keys:
        raise ValueError("Missing or repeated symbolic results")
    for case, result in zip(inputs["ablation"], results["symbolicAblation"], strict=True):
        if any(result[key] != case[key] for key in ("scene", "declaredDecision")):
            raise ValueError("Changed declared oracle label")
    keys = [(x["menu"], x["config"]) for x in results["rankingSensitivity"]]
    expected = [(m["id"], c["id"]) for m in inputs["menus"] for c in protocol["ranking"]["configs"]]
    if keys != expected:
        raise ValueError("Missing or repeated ranking results")
    summary = summarize(inputs, results["symbolicAblation"], results["rankingSensitivity"], protocol["ranking"]["configs"])
    if summary != read(out / "summary.json"):
        raise ValueError("Summary differs from its saved rows")
    return {"savedSummaryRecomputed": True, "ablationRows": len(expected_keys), "rankingRows": len(keys),
            "inputSourceAndResultHashesVerified": True, "inferenceExecuted": False}


def plot(folder, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    folder, out = Path(folder), Path(out)
    audit(folder)
    out.mkdir(parents=True, exist_ok=False)
    summary = read(folder / "summary.json")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for axis, model in zip(axes, ("ann", "dnn"), strict=True):
        group = summary["symbolicAblation"][model]
        axis.bar(["Rules off", "Rules on"], [group[x]["acceptedBlocked"] + group[x]["acceptedUnknown"] for x in ("rulesOff", "rulesOn")])
        axis.set(title=model.upper() + " cached development proposals", ylabel="Accepted blocked/unknown declarations")
    fig.suptitle("Synthetic conditional ablation; no neural or protected inference")
    fig.tight_layout()
    fig.savefig(out / "symbolic-ablation.png", dpi=180)
    plt.close(fig)
    rows = summary["rankingSensitivity"]
    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    axes[0].bar([r["config"] for r in rows], [r["topChoiceChanges"] / r["menus"] for r in rows])
    axes[0].set(ylabel="Top-choice change fraction", ylim=(0, 1), title="Global membership sensitivity on 60 new synthetic menus")
    axes[1].bar([r["config"] for r in rows], [r["meanAbsoluteScoreDelta"] for r in rows])
    axes[1].set(ylabel="Mean absolute score change / 100", xlabel="Predeclared membership intervention")
    axes[1].tick_params(axis="x", labelrotation=45)
    fig.tight_layout()
    fig.savefig(out / "ranking-sensitivity.png", dpi=180)
    plt.close(fig)
    write(out / "plot-environment.json", {"matplotlib": matplotlib.__version__, "python": platform.python_version(),
          "sourceSummarySha256": digest((folder / "summary.json").read_bytes()), "inferenceExecuted": False})
    return {"figures": str(out)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("prepare").add_argument("--out", type=Path, required=True)
    for name in ("run", "audit", "plot"):
        p = sub.add_parser(name)
        p.add_argument("folder", type=Path)
        if name == "plot":
            p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "prepare":
        result = prepare(args.out)
    elif args.command == "plot":
        result = plot(args.folder, args.out)
    else:
        result = {"run": run, "audit": audit}[args.command](args.folder)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
