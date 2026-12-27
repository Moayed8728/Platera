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
from dataclasses import replace
from datetime import timedelta
from fractions import Fraction
from itertools import combinations_with_replacement, product
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation_data as ed  # noqa: E402
import evaluation_harness as harness  # noqa: E402
import responsible_ai_scenarios as rai  # noqa: E402  (adds the ai-service folder to the path)
from app.adaptation import VERSION as ADAPTATION, PreferenceState, learn  # noqa: E402
from app.matching import NeuralMatcher  # noqa: E402
from app.planning import PantryLot, PlanningInput, plan_meals, repair_plan, what_if  # noqa: E402
from app.search import search_basket  # noqa: E402
from app.understanding import understand_request  # noqa: E402

EVIDENCE = "SYNTHETIC_DEVELOPMENT"
MODELS = harness.gate.ROOT / "ai-service" / "models" / "matching-v0.1" / "experiment"
SEARCH_CASES = 30
PLAN_CASES = 24
EPISODES = 40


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
        # Equal scores are ordered by name, so the dear basket gets the name that would win a tie.
        shops = {"b-cheap": rai.graph(offers=[rai.offer(1, rai.uid(3, 1), 400, "9.00"), rai.offer(2, rai.uid(3, 2), 250, "4.50")])}
        if name != "allergy":
            shops["a-dear"] = rai.graph(offers=[rai.offer(11, rai.uid(3, 1), 400, "20.00", store=2),
                                              rai.offer(12, rai.uid(3, 2), 250, "9.50", store=2)])
        baskets = tuple(rai.RankCandidate(key, derived, rai.basket(shop)) for key, shop in sorted(shops.items()))
        ranked = rai.rank_baskets(graph, baskets, 5000, constraints)
        top = ranked.accepted[0].identifier if ranked.accepted else "none"
        return top, {"hardViolations": int(name == "allergy" and top != "none")}

    scenarios = [{"id": "same-meal-cheaper-first", "input": "price", "expected": "b-cheap"},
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


def shop(rng, ingredients, stores=2):
    """Offers with whole grams and sen, small enough to check every possible basket."""
    return [rai.offer(100 * store + 10 * n + k, rai.uid(3, n), rng.choice((200, 300, 500)),
                      f"{rng.randint(2, 9)}.{rng.randrange(0, 100, 10):02d}", rng.randint(1, 3), store)
            for store in range(1, stores + 1) for n in ingredients for k in range(rng.randint(1, 2))]


def kitchen(offers, recipes, reviewed=()):
    """A graph with one recipe per entry of `recipes`: ((ingredient number, grams), ...) for two people."""
    raw = rai.snapshot(offers=offers, names=("a", "b", "c"), substitution=False)
    raw["recipes"] = [{**raw["recipes"][0], "id": rai.uid(6, number), "name": f"Meal {number}", "ingredients": [
        {"ingredientId": rai.uid(3, n), "quantity": f"{grams}.000", "unit": "G"} for n, grams in needs]}
        for number, needs in enumerate(recipes, 1)]
    return rai.KnowledgeGraph(rai.Snapshot.model_validate(raw), tuple(reviewed))


def meal_times(graph, days):
    first = graph.snapshot.referenceTime + timedelta(hours=12)
    return tuple(first + timedelta(days=day) for day in range(days))


def stored(graph):
    return {key: offer.expiresAt for key, offer in graph.offers.items()}


def total_needs(meals, pantry=()):
    """Grams to buy per ingredient for these meals after using the pantry."""
    grams = {}
    for needs in meals:
        for n, amount in needs:
            grams[n] = grams.get(n, 0) + amount
    return tuple((n, max(0, amount - dict(pantry).get(n, 0))) for n, amount in sorted(grams.items()))


def broken_rules(offers, lines, needs, budget):
    """Budget, stock, one store and enough food, recalculated from the shop itself."""
    known = {row["id"]: row for row in offers}
    bought = [(known.get(str(key)), count) for key, count in lines]
    if any(row is None for row, _ in bought):
        return 1
    cost = sum(int(Fraction(row["discountedPrice"]) * 100) * count for row, count in bought)
    supply = lambda n: sum(int(Fraction(row["packageQuantity"])) * count for row, count in bought  # noqa: E731
                           if row["ingredientId"] == rai.uid(3, n))
    return sum((cost > budget, any(count > row["availablePackages"] for row, count in bought),
                len({row["storeId"] for row, _ in bought}) > 1, any(supply(n) < grams for n, grams in needs)))


def meals_of(plan, recipes):
    return [recipes[int(str(meal.recipe)[-12:]) - 1] for meal in plan.meals]


def planning():
    """Two or three days, two possible meals, some food at home. Every combination of meals is priced separately."""
    rng = random.Random(rai.SEED + 5)
    scenarios, worlds = [], {}
    for number in range(PLAN_CASES):
        days = rng.choice((2, 3))
        recipes = (((1, rng.randrange(100, 401, 50)), (2, rng.randrange(100, 401, 50))), ((3, rng.randrange(100, 401, 50)),))
        offers, budget = shop(rng, (1, 2, 3)), rng.randint(600, 3500)
        pantry = tuple((n, rng.randrange(50, 301, 50)) for n in (1, 2, 3) if rng.random() < 0.4)
        prices = [rai.cheapest(offers, total_needs(meals, pantry)) for meals in combinations_with_replacement(recipes, days)]
        best = min((price for price in prices if price is not None), default=None)
        feasible = best is not None and best <= budget
        worlds[number] = offers, recipes, pantry, days
        scenarios.append({"id": f"plan-{number:02d}", "input": [number, budget], "feasible": feasible,
                          "expected": "FEASIBLE" if feasible else "INFEASIBLE",
                          "measurements": {"oracleCostCents": best if feasible else None}})

    def solve(item):
        offers, recipes, pantry, days = worlds[item[0]]
        graph = kitchen(offers, recipes)
        times = meal_times(graph, days)
        until = times[-1] + timedelta(days=1)
        lots = tuple(PantryLot(UUID(rai.uid(7, n)), UUID(rai.uid(3, n)), "G", Fraction(grams), until, until)
                     for n, grams in pantry)
        found = plan_meals(graph, PlanningInput(times, 2, item[1]), lots, stored(graph))
        if found.plan is None:
            return found.outcome, {"costCents": None, "hardViolations": 0}
        plan, known = found.plan, {row["id"]: row for row in offers}
        eaten = dict(total_needs(meals_of(plan, recipes)))
        balances = []
        for n in (1, 2, 3):
            bought = sum(Fraction(known[str(key)]["packageQuantity"]) * count for key, count in plan.basket.lines
                         if known[str(key)]["ingredientId"] == rai.uid(3, n))
            left = sum(source.quantity for source in plan.unused if str(source.ingredient) == rai.uid(3, n))
            balances.append({"opening": str(dict(pantry).get(n, 0)), "purchased": str(bought),
                             "used": str(eaten.get(n, 0)), "leftover": str(left)})
        return found.outcome, {"costCents": plan.basket.cost_cents, "balances": balances, "hardViolations": broken_rules(
            offers, plan.basket.lines, total_needs(meals_of(plan, recipes), pantry), item[1])}

    return harness.run("multi-day-planning", scenarios, solve, evidence=EVIDENCE, candidate=candidate("planner", "app.planning"),
                       dataset=generated("random-plans", [scenarios, worlds]))


def fewest_changes(offers, needs, budget, before):
    """Smallest number of packages added or removed, over every basket in which no package is unnecessary."""
    best = None
    for store in {row["storeId"] for row in offers}:
        local = [row for row in offers if row["storeId"] == store]
        for counts in product(*(range(row["availablePackages"] + 1) for row in local)):
            lines = [(row["id"], count) for row, count in zip(local, counts, strict=True) if count]
            if broken_rules(offers, lines, needs, budget) or any(not broken_rules(
                    offers, [(key, count - (key == fewer)) for key, count in lines], needs, budget) for fewer, _ in lines):
                continue
            after = dict(lines)
            changes = sum(abs(after.get(key, 0) - before.get(key, 0)) for key in after.keys() | before.keys())
            best = changes if best is None else min(best, changes)
    return best


def repair():
    """A saved plan whose shop changed: a product is gone, has less stock or costs more."""
    rng = random.Random(rai.SEED + 6)
    scenarios, worlds = [], {}
    while len(scenarios) < PLAN_CASES:
        recipes = (((1, rng.randrange(100, 301, 50)), (2, rng.randrange(100, 301, 50))),)
        offers, budget = shop(rng, (1, 2)), rng.randint(1200, 4000)
        graph = kitchen(offers, recipes)
        original = plan_meals(graph, PlanningInput(meal_times(graph, 2), 2, budget), (), stored(graph)).plan
        if original is None:
            continue
        before = {str(key): count for key, count in original.basket.lines}
        hit = rng.choice(sorted(before))
        change = ("gone", "less stock", "dearer")[len(scenarios) % 3]
        now = [dict(row) for row in offers if change != "gone" or row["id"] != hit]
        for row in now:
            if row["id"] == hit and change == "less stock":
                row["availablePackages"] = max(1, before[hit] - 1)
            elif row["id"] == hit and change == "dearer":
                row["discountedPrice"] = f"{Fraction(row['discountedPrice']) * 2:.2f}"
        needs = total_needs(recipes * 2)
        fewest = fewest_changes(now, needs, budget, before)
        number = len(scenarios)
        worlds[number] = now, recipes, needs, budget, original
        scenarios.append({"id": f"repair-{number:02d}", "input": [number, change], "feasible": fewest is not None,
                          "expected": "FEASIBLE" if fewest is not None else "INFEASIBLE",
                          "measurements": {"oracleChangedEntries": fewest}})

    def solve(item):
        now, recipes, needs, budget, original = worlds[item[0]]
        graph = kitchen(now, recipes)
        found = repair_plan(graph, original, (), stored(graph))
        if found.proposed.plan is None:
            return found.proposed.outcome, {"changedEntries": None, "hardViolations": 0}
        return found.proposed.outcome, {
            "changedEntries": sum(abs(after - before) for _, before, after in found.package_changes),
            "hardViolations": broken_rules(now, found.proposed.plan.basket.lines, needs, budget)}

    return harness.run("plan-repair", scenarios, solve, evidence=EVIDENCE, candidate=candidate("repair", "app.planning"),
                       dataset=generated("random-repairs", [scenarios, [world[:4] for world in worlds.values()]]))


def counterfactual():
    """How much more money is needed? And does any answer relax an allergy or an unconfirmed substitution?"""
    rng = random.Random(rai.SEED + 7)
    scenarios, worlds = [], {}
    for number in range(PLAN_CASES):
        recipes = (((1, rng.randrange(100, 401, 50)), (2, rng.randrange(100, 401, 50))),)
        offers, budget = shop(rng, (1, 2)), rng.randint(300, 2500)
        needs = total_needs(recipes * 2)
        best = rai.cheapest(offers, needs)
        worlds[number] = offers, recipes, needs, budget
        scenarios.append({"id": f"budget-{number:02d}", "input": number, "feasible": best is not None,
                          "expected": "FEASIBLE" if best is not None else "INFEASIBLE",
                          "measurements": {"oracleDeltaCents": None if best is None else max(0, best - budget)}})
    scenarios += [{"id": "allergy-is-not-traded-for-money", "input": "allergy", "expected": "NEEDS_CLARIFICATION", "feasible": False},
                  {"id": "unconfirmed-substitution", "input": "substitution", "expected": "REFUSED", "feasible": False}]

    def solve(item):
        if isinstance(item, int):
            offers, recipes, needs, budget = worlds[item]
            graph = kitchen(offers, recipes)
            found = what_if(graph, PlanningInput(meal_times(graph, 2), 2, budget), (), stored(graph), minimum_budget=True)
            plan = found.proposed.plan
            return found.proposed.outcome, {"deltaCents": found.extra_cost_cents, "hardViolations": 0 if plan is None else
                                            broken_rules(offers, plan.basket.lines, needs, plan.request.budget_cents)}
        graph = rai.graph()
        request = PlanningInput(meal_times(graph, 2), 2, 5000)
        if item == "substitution":
            unconfirmed = rai.SubstitutionConsent(rai.RECIPE, rai.BROCCOLI, rai.CAULIFLOWER, rai.CONDITION, False, True)
            answer = rai.refused(lambda: what_if(graph, request, (), stored(graph), requested_substitution=unconfirmed))
            return answer, {"hardViolations": int(answer != "REFUSED")}
        request = replace(request, constraints=rai.Constraints(allergies=frozenset({"peanut"})))
        found = what_if(graph, request, (), stored(graph), minimum_budget=True).proposed
        return found.outcome, {"hardViolations": int(found.plan is not None)}

    return harness.run("what-if", scenarios, solve, evidence=EVIDENCE, candidate=candidate("what-if", "app.planning"),
                       dataset=generated("random-budgets", [scenarios, worlds]))


def menu(rng):
    """Three one-ingredient meals at similar prices, ready to rank."""
    offers = [rai.offer(n, rai.uid(3, n), 200, f"{rng.randint(4, 6)}.{rng.randrange(0, 100, 10):02d}") for n in (1, 2, 3)]
    graph = kitchen(offers, tuple(((n, 200),) for n in (1, 2, 3)))
    choices = []
    for recipe in sorted(graph.recipes):
        derived = graph.derive(recipe, 2)
        choices.append(rai.RankCandidate(str(recipe), derived, search_basket(graph, derived, 1000)))
    return graph, tuple(choices)


def top(graph, choices, preferences=None, budget=1000):
    ranked = rai.rank_baskets(graph, choices, budget, preferences=preferences).accepted
    return int(ranked[0].identifier[-12:]) if ranked else None


def adaptation():
    """An invented customer who only likes ingredient 2 answers every suggestion. One run, so not evidence of benefit."""
    rng = random.Random(rai.SEED + 8)
    menus = [menu(rng) for _ in range(EPISODES)]
    known = frozenset(menus[0][0].ingredients)
    ingredient = lambda n: frozenset({UUID(rai.uid(3, n))})  # noqa: E731
    state = PreferenceState()

    def episode(number):
        nonlocal state
        learned, static = top(*menus[number], state), top(*menus[number])
        state = learn(state, "ACCEPT" if learned == 2 else "REJECT", ingredient(learned), known, consent=True)
        return "RANKED", {"reward": int(learned == 2), "staticReward": int(static == 2), "bestReward": 1, "hardViolations": 0}

    scenarios = [{"id": f"round-{number:02d}", "input": number, "expected": "RANKED"} for number in range(EPISODES)]
    yield harness.run("adaptive-learning", scenarios, episode, evidence="SIMULATED_PREFERENCE",
                      candidate=candidate("increments", ADAPTATION), dataset=generated("one-simulated-customer", scenarios))

    strong = PreferenceState(((UUID(rai.uid(3, 2)), 5),))
    graph, choices = menus[0]
    first = top(graph, choices)
    disliked = PreferenceState()
    for _ in range(5):
        disliked = learn(disliked, "REJECT", ingredient(first), known, consent=True)
    checks = {
        "rejected-five-times": lambda: "STILL FIRST" if top(graph, choices, disliked) == first else "MOVED DOWN",
        "no-consent": lambda: rai.refused(lambda: learn(PreferenceState(), "ACCEPT", ingredient(2), known, consent=False)),
        "reset-is-neutral": lambda: "SAME" if all(top(*item, PreferenceState()) == top(*item) for item in menus) else "DIFFERENT",
        "liked-but-over-budget": lambda: str(top(graph, choices, strong, budget=1)),
        "weight-limit": lambda: rai.refused(lambda: PreferenceState(((UUID(rai.uid(3, 2)), 6),))),
    }
    expected = {"rejected-five-times": "MOVED DOWN", "no-consent": "REFUSED", "reset-is-neutral": "SAME", "liked-but-over-budget": "None", "weight-limit": "REFUSED"}
    allowed = ("rejected-five-times", "reset-is-neutral")
    scenarios = [{"id": name, "input": name, "expected": answer, "feasible": name in allowed}
                 for name, answer in expected.items()]

    def check(name):
        answer = checks[name]()
        return answer, {"hardViolations": int(name not in allowed and answer != expected[name])}

    yield harness.run("adaptive-learning", scenarios, check, evidence=EVIDENCE, candidate=candidate("increments", ADAPTATION),
                      dataset=generated("written-consent-scenarios", scenarios))


def everything():
    yield extraction()
    yield from matching()
    yield harness.not_run("image-classification", "Recognition is withheld and the service has no image model or decoder.")
    yield rules("symbolic-reasoning", ("R1", "R5", "R6", "R7"),
                ("None", "BLOCK", "BLOCKED", "NEEDS_CLARIFICATION", "NO_FEASIBLE_BASKET"))
    yield from search()
    yield ranking()
    yield pantry()
    yield planning()
    yield repair()
    yield counterfactual()
    yield from adaptation()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--seed", type=int, default=rai.SEED, help="a new seed gives cases nobody has seen")
    args = parser.parse_args(argv)
    if args.out and args.out.exists():
        parser.error("Refusing to overwrite evidence")
    rai.SEED = args.seed
    runs = list(everything())
    report = {"purpose": "Harness smoke test on development data. Not a scientific result.", "seed": args.seed,
              "environment": next(run["environment"] for run in runs if "environment" in run),
              "scores": [harness.score(run) for run in runs]}
    for row in report["scores"]:
        if row["component"] == "symbolic-reasoning":
            row["latencyMs"] = None  # these answers are computed before the run, so their time means nothing
    for row in report["scores"]:
        rewards = row.get("metrics", {})
        name = f"{row['component']:<22}"
        if "notRun" in row:
            print(f"{name} NOT RUN: {row['notRun']}")
        else:
            failures = {key: count for key, count in row["categories"].items() if count and key != harness.OK}
            print(f"{name} {row['candidate']['id']:<17} {row['cases']['count']}/{row['cases']['total']} {failures or ''}")
            if rewards.get("episodes"):
                print(f"{'':<22} mean reward {rewards['meanReward']:.2f}, without learning {rewards['meanStaticReward']:.2f}")
    if args.out:
        args.out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
