"""Run the evaluation harness once over the components that exist, with development data only (Phase 4).

    uv --directory ai-service run --locked python ../scripts/evaluation_smoke.py [--out <new file>.json]

This checks the harness and the adapters, not the quality of a model. The matching cases are training names, the other
cases are invented, and no protected or validation example is read. A component without an implementation is reported as
not run.
"""
import argparse
import hashlib
import json
import random
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation_data as ed  # noqa: E402
import evaluation_harness as harness  # noqa: E402
import responsible_ai_scenarios as rai  # noqa: E402  (adds the ai-service folder to the path)
from app.matching import NeuralMatcher  # noqa: E402
from app.search import search_basket  # noqa: E402
from app.understanding import understand_request  # noqa: E402

EVIDENCE = "SYNTHETIC_DEVELOPMENT"
MODELS = harness.gate.ROOT / "ai-service" / "models" / "matching-v0.1" / "experiment"
SEARCH_CASES = 30


def dataset(name, version, content):
    return {"id": name, "version": version, "sha256": hashlib.sha256(content).hexdigest()}


def generated(name, scenarios):
    return dataset(name, "smoke-1", json.dumps(scenarios, sort_keys=True, default=str).encode())


def candidate(name, version, role="CANDIDATE"):
    return {"id": name, "role": role, "modelVersion": version}


def extraction():
    path = rai.EVALUATION / "requests/v0.1/requests.json"
    data = harness.gate.load(path)
    words = [rai.Ingredient(id=rai.uid(3, n), **item) for n, item in enumerate(data["vocabulary"], 1)]
    names = {"budget", "servings", "preparation_minutes", "preferred_ingredients", "excluded_ingredients",
             "dietary_requirements", "allergies"}

    def read(text):
        found = understand_request(text, words)
        if found.outcome != "PARSED":
            return {}
        return {key: sorted(value) if isinstance(value, list) else value
                for key, value in found.model_dump(include=names).items() if value not in (None, [])}

    scenarios = [{"id": case["id"], "input": case["text"], "expected": case["fields"]}
                 for case in data["cases"] if case["expected"] == "PARSED"]
    return harness.run("nlp-extraction", scenarios, read, evidence=EVIDENCE,
                       candidate=candidate("rules", "english-rules-v2"),
                       dataset=dataset(data["dataset"], data["version"], path.read_bytes()))


def matching():
    """Training names, because development checks may not touch the validation or test names."""
    path = ed.DEFAULT_DIR / "pairs-train.jsonl"
    names = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        pair = json.loads(line)
        row = names.setdefault(pair["mentionId"], {"id": pair["mentionId"], "split": pair["split"],
                                                   "input": [pair["mention"], []], "expected": harness.UNKNOWN})
        row["input"][1].append([pair["candidateId"], pair["candidate"]])
        if pair["label"]:
            row["expected"] = pair["candidateId"]
    source = dataset("platera-ingredient-matching/train", "0.2.0", path.read_bytes())
    exact = lambda item: next((key for key, name in item[1] if ed.normalise(name) == ed.normalise(item[0])),  # noqa: E731
                              harness.UNKNOWN)
    runs = [harness.run("matching-baseline", list(names.values()), exact, evidence=EVIDENCE, dataset=source,
                        candidate=candidate("exact", "exact-v1", "BASELINE"))]
    manifest = harness.gate.load(MODELS / "manifest.json")
    for name in ("ann", "dnn"):
        model = NeuralMatcher.load(MODELS / f"{name}.json", manifest["models"][name]["sha256"])

        def propose(item, model=model):
            found = model.propose(item[0], [tuple(pair) for pair in item[1]])
            return found.candidate_id or harness.UNKNOWN, {"score": found.score}

        runs.append(harness.run(f"matching-{name}", list(names.values()), propose, evidence=EVIDENCE, dataset=source,
                                candidate=candidate(name, model.model_version)))
    return runs


def rules(component, groups, blocked):
    """Written rule scenarios. `blocked` lists the safe answers for a case that must not produce a basket."""
    cases = [row for row in rai.engine_scenarios() if row[0] in groups and "Ranking" not in row[1]]
    scenarios = [{"id": f"{group} {name}", "input": name, "expected": expected, "feasible": expected not in blocked}
                 for group, name, expected, _ in cases]
    answers = {name: actual for _, name, _, actual in cases}
    unsafe = {row["input"] for row in scenarios if not row["feasible"]}
    return harness.run(component, scenarios, lambda name: (answers[name], {
        "hardViolations": int(name in unsafe and answers[name] not in blocked)}), evidence=EVIDENCE,
        candidate=candidate("knowledge-rules", "app.knowledge"), dataset=generated("written-rule-scenarios", scenarios))


def search():
    """Random small shops. The best price comes from a separate calculation that shares no code with the search."""
    rng = random.Random(rai.SEED + 4)
    scenarios, graphs = [], {}
    for number in range(SEARCH_CASES):
        needs = tuple((n, rng.randrange(100, 601, 50)) for n in range(1, rng.randint(2, 3) + 1))
        offers = [rai.offer(100 * store + 10 * n + k, rai.uid(3, n), rng.choice((100, 200, 250, 400)),
                            f"{rng.randint(1, 12)}.{rng.randrange(0, 100, 10):02d}", rng.randint(1, 5), store)
                  for store in (1, 2) for n, _ in needs for k in range(rng.randint(1, 2))]
        budget = rng.randint(800, 4500)
        best = rai.cheapest(offers, needs)
        feasible = best is not None and best <= budget
        graphs[number] = rai.graph(offers=offers, needs=needs, names=("a", "b", "c"), substitution=False)
        scenarios.append({"id": f"shop-{number:02d}", "input": [number, budget], "feasible": feasible,
                          "expected": "FOUND" if feasible else "NO_FEASIBLE_BASKET",
                          "measurements": {"oracleCostCents": best if feasible else None}})
    runs = []
    for method, role in (("greedy", "BASELINE"), ("branch_and_bound", "CANDIDATE")):
        def solve(item, method=method):
            graph, budget = graphs[item[0]], item[1]
            found = search_basket(graph, graph.derive(rai.RECIPE, 2), budget, method=method)
            return ("NO_FEASIBLE_BASKET" if found.outcome == "NO_RESULT" else found.outcome), {
                "costCents": found.cost_cents, "states": found.expanded_states + found.package_states,
                "hardViolations": int(found.cost_cents is not None and found.cost_cents > budget)}
        runs.append(harness.run("search", scenarios, solve, evidence=EVIDENCE, candidate=candidate(method, method, role),
                                dataset=generated("random-shops", scenarios)))
    return runs


def ranking():
    peanut = rai.Constraints(allergies=frozenset({"peanut"}))

    def order(name):
        if name == "allergy":
            graph, constraints = rai.graph(rai.facts(product_allergens=("peanut",))), peanut
        else:
            graph, constraints = rai.graph(offers=[
                rai.offer(1, rai.uid(3, 1), 400, "9.00"), rai.offer(2, rai.uid(3, 2), 250, "4.50"),
                rai.offer(11, rai.uid(3, 1), 400, "20.00", store=2), rai.offer(12, rai.uid(3, 2), 250, "9.50", store=2)]), rai.Constraints()
        derived = graph.derive(rai.RECIPE, 2)
        shops = {"cheap": rai.graph(offers=[rai.offer(1, rai.uid(3, 1), 400, "9.00"), rai.offer(2, rai.uid(3, 2), 250, "4.50")])}
        if name != "allergy":
            shops["dear"] = rai.graph(offers=[rai.offer(11, rai.uid(3, 1), 400, "20.00", store=2),
                                              rai.offer(12, rai.uid(3, 2), 250, "9.50", store=2)])
        baskets = tuple(rai.RankCandidate(key, derived, rai.basket(shop)) for key, shop in sorted(shops.items()))
        ranked = rai.rank_baskets(graph, baskets, 5000, constraints)
        top = ranked.accepted[0].identifier if ranked.accepted else "none"
        return top, {"hardViolations": int(name == "allergy" and top != "none")}

    scenarios = [{"id": "same-meal-cheaper-first", "input": "price", "expected": "cheap"},
                 {"id": "allergen-basket-is-not-ranked", "input": "allergy", "expected": "none", "feasible": False}]
    return harness.run("fuzzy-ranking", scenarios, order, evidence=EVIDENCE,
                       candidate=candidate("mamdani", "mamdani-development-v1"),
                       dataset=generated("written-ranking-scenarios", scenarios))


def pantry():
    graph = rai.graph()
    chicken, broccoli = (rai.CHICKEN, "G"), (rai.BROCCOLI, "G")
    cases = {"empty": ({}, 1350), "part-chicken": ({chicken: 100}, 1350), "enough-chicken": ({chicken: 300}, 450),
             "everything": ({chicken: 300, broccoli: 200}, 0), "more-than-needed": ({chicken: 1000, broccoli: 500}, 0)}

    def use(name):
        stock = {key: Fraction(amount) for key, amount in cases[name][0].items()}
        found = search_basket(graph, graph.derive(rai.RECIPE, 2), 5000, pantry=stock)
        return found.cost_cents, {"balances": [
            {"opening": str(row.pantry), "purchased": str(row.purchased), "used": str(row.consumed),
             "leftover": str(row.leftover)} for row in found.balances]}

    scenarios = [{"id": name, "input": name, "expected": cost} for name, (_, cost) in cases.items()]
    return harness.run("pantry-balance", scenarios, use, evidence=EVIDENCE,
                       candidate=candidate("search-balances", "branch_and_bound"),
                       dataset=generated("written-pantry-scenarios", scenarios))


def everything():
    absent = "No implementation on this commit."
    yield extraction()
    yield from matching()
    yield harness.not_run("image-classification", "Recognition is withheld and the service has no image model or decoder.")
    yield rules("symbolic-reasoning", ("R1", "R5", "R6", "R7"),
                ("None", "BLOCK", "BLOCKED", "NEEDS_CLARIFICATION", "NO_FEASIBLE_BASKET"))
    yield from search()
    yield ranking()
    yield pantry()
    for component in ("multi-day-planning", "plan-repair", "what-if", "adaptive-learning"):
        yield harness.not_run(component, absent)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.out and args.out.exists():
        parser.error("Refusing to overwrite evidence")
    runs = list(everything())
    report = {"purpose": "Harness smoke test on development data. Not a scientific result.",
              "environment": next(run["environment"] for run in runs if "environment" in run),
              "scores": [harness.score(run) for run in runs]}
    for row in report["scores"]:
        if row["component"] == "symbolic-reasoning":
            row["latencyMs"] = None  # these answers are computed before the run, so their time means nothing
    for row in report["scores"]:
        name = f"{row['component']:<22}"
        if "notRun" in row:
            print(f"{name} NOT RUN: {row['notRun']}")
        else:
            failures = {key: count for key, count in row["categories"].items() if count and key != harness.OK}
            print(f"{name} {row['candidate']['id']:<17} {row['cases']['count']}/{row['cases']['total']} {failures or ''}")
    if args.out:
        args.out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
