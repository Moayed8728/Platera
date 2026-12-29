"""Check the hard rules of recommendations, plans, repairs and what-ifs on random synthetic kitchens.

    uv --directory ai-service run --locked python ../scripts/phase6_invariants.py [--worlds 400] [--large 0] [--out <new file>.json]

The rules and the cheapest possible cost are calculated here from the raw case with whole numbers and fractions. None of
the service's own validators or safety decisions are used, so a mistake there does not hide itself. Everything is invented:
this shows whether the rules hold, not whether meals are good.
"""
import argparse
import json
import random
import sys
import time
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from itertools import product
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ai-service"))
from app.knowledge import Constraints, KnowledgeGraph, SafetyFact, SubstitutionConsent  # noqa: E402
from app.planning import PantryLot, PlanningInput, plan_meals, repair_plan, what_if  # noqa: E402
from app.recommendation import RecommendationSnapshot, compute_recommendations  # noqa: E402
from app.search import Limits  # noqa: E402
from app.snapshot import Snapshot  # noqa: E402

SEED = 20270113
NOW = datetime(2027, 1, 13, 8, tzinfo=timezone.utc)
NAMES = ("chicken breast", "broccoli", "cauliflower", "rice", "tofu")
ALLERGENS = ("milk", "egg", "peanuts")
UNMATCHED = {"egg"}  # The contract code is "eggs". A list with a code that nobody can match proves nothing.
LIMITS = Limits(maximum_seconds=5.0)


def uid(kind, number):
    return UUID(f"{kind}0000000-0000-4000-8000-{number:012d}")


def world(rng):
    """One invented kitchen: snapshot, safety facts, pantry, storage evidence, confirmations and a request.

    In every second one all evidence is complete, so that the search, not a missing record, decides the outcome.
    """
    complete = rng.random() < 0.5
    ingredients = [uid(3, n) for n in range(1, 6)]
    recipes = [{"id": str(uid(6, n)), "name": f"Recipe {n}", "baseServings": rng.choice((1, 2, 4)),
                "preparationMinutes": rng.choice((10, 25, 60)), "provenance": "Invented",
                "ingredients": [{"ingredientId": str(item), "quantity": str(rng.choice((100, 150, 200, 333))), "unit": "G"}
                                for item in rng.sample(ingredients, rng.randint(1, 3))]} for n in range(1, rng.randint(2, 3) + 1)]
    listings, storage = [], {}
    for n in range(1, rng.randint(8, 14)):
        expires = NOW + timedelta(hours=200 if complete else rng.choice((20, 50, 80, 200)))
        unmapped = not complete and rng.random() < 0.08
        listings.append({"id": str(uid(5, n)), "storeId": str(uid(2, rng.randint(1, 2))), "productId": str(uid(4, n)),
                         "ingredientId": None if unmapped else str(rng.choice(ingredients)), "name": f"Pack {n}",
                         "packageQuantity": str(rng.choice((100, 250, 400, 1000))), "packageUnit": rng.choice(("G",) * 9 + ("ML",)),
                         "discountedPrice": f"{rng.randint(1, 12)}.{rng.choice(('00', '35', '90'))}",
                         "availablePackages": rng.randint(1, 5), "expiresAt": expires.isoformat()})
        if complete or rng.random() < 0.9:
            storage[uid(5, n)] = NOW + timedelta(hours=200 if complete else rng.choice((30, 80, 200, 200, 200)))
    condition = "Same cooking time"
    substitutions = [{"ingredientId": str(a), "replacementId": str(b), "unit": "G", "ratio": rng.choice(("1", "1.25", "0.5")),
                      "condition": condition, "rationale": "Invented"} for a, b in [rng.sample(ingredients, 2)] + [rng.sample(ingredients, 2)]]
    if (substitutions[0]["ingredientId"], substitutions[0]["replacementId"]) == (substitutions[1]["ingredientId"], substitutions[1]["replacementId"]):
        substitutions.pop()
    facts = {}
    for kind, subjects in (("ingredient", ingredients), ("product", [uid(4, n) for n in range(1, len(listings) + 1)])):
        for subject in subjects:
            if complete or rng.random() < 0.85:
                facts[kind, subject] = SafetyFact(
                    kind, subject, "Invented", frozenset(d for d in ("halal", "vegan") if rng.random() < 0.8),
                    frozenset(d for d in ("halal", "vegan") if rng.random() < 0.1),
                    None if not complete and rng.random() < 0.15 else frozenset(a for a in ALLERGENS if rng.random() < 0.12))
    consents = []
    for rule in substitutions:
        for recipe in recipes:
            style = rng.choice(("none", "none", "full", "full", "unconfirmed", "condition", "other"))
            if style != "none":
                consents.append(SubstitutionConsent(UUID(recipe["id"]), UUID(rule["ingredientId"]), UUID(rule["replacementId"]),
                                                    "Something else" if style == "other" else condition, style != "condition", style != "unconfirmed"))
    lots = [PantryLot(uid(7, n), rng.choice(ingredients), "G", Fraction(rng.choice((50, 120, 333))),
                      *(NOW + timedelta(hours=hours) if hours else None
                        for hours in ((200, 200) if complete else (rng.choice((None, 30, 200, 200)), rng.choice((None, 60, 200, 200))))))
            for n in range(1, rng.randint(1, 4))]
    limited = rng.random()
    constraints = Constraints(
        excluded=frozenset(rng.sample(ingredients, 1)) if rng.random() < 0.3 else frozenset(),
        diets=frozenset({rng.choice(("halal", "vegan"))}) if limited < 0.2 else frozenset(),
        allergies=frozenset({rng.choice(ALLERGENS)}) if 0.2 <= limited < 0.45 else frozenset(),
        maximum_minutes=rng.choice((None, None, 30)))
    first = NOW + timedelta(hours=rng.choice((4, 11)))
    request = PlanningInput(tuple(first + timedelta(days=day) for day in range(rng.choice((2, 2, 3)))), rng.randint(1, 4),
                            rng.choice((800, 2000, 4000, 9000)), constraints)
    snapshot = {"referenceTime": NOW.isoformat(), "text": "Invented", "recipes": recipes, "listings": listings,
                "ingredients": [{"id": str(item), "name": name, "aliases": []} for item, name in zip(ingredients, NAMES)],
                "substitutions": substitutions}
    return {"snapshot": snapshot, "facts": facts, "lots": tuple(lots), "storage": storage, "consents": tuple(consents), "request": request}


def graph_of(case):
    return KnowledgeGraph(Snapshot.model_validate(case["snapshot"]), tuple(case["facts"].values()))


def cents(price):
    ringgit, sen = price.split(".")
    return int(ringgit) * 100 + int(sen)


def allowed(case, constraints, kind, subject):
    """True only with positive evidence for every restriction. Missing evidence is a no."""
    if kind == "ingredient" and subject in constraints.excluded:
        return False
    fact = case["facts"].get((kind, subject))
    diets = all(fact and diet in fact.diets_supported and diet not in fact.diets_blocked for diet in constraints.diets)
    allergens = all(fact and fact.complete_allergens is not None and item not in fact.complete_allergens
                    and not UNMATCHED & {item, *fact.complete_allergens} for item in constraints.allergies)
    return diets and allergens


def options(case, recipe, servings, constraints, consents):
    """For each recipe ingredient: the {(ingredient, unit): quantity, method} choices the rules allow. None if the meal is ruled out."""
    if constraints.maximum_minutes and recipe["preparationMinutes"] > constraints.maximum_minutes:
        return None
    rows = []
    for amount in recipe["ingredients"]:
        original = UUID(amount["ingredientId"])
        need = Fraction(amount["quantity"]) * servings / recipe["baseServings"]
        choices = {(original, original): need} if allowed(case, constraints, "ingredient", original) else {}
        for rule in case["snapshot"]["substitutions"]:
            replacement = UUID(rule["replacementId"])
            agreed = any(c.recipe == UUID(recipe["id"]) and c.ingredient == original and c.replacement == replacement
                         and c.condition == rule["condition"] and c.condition_confirmed and c.user_confirmed for c in consents)
            if UUID(rule["ingredientId"]) == original and agreed and allowed(case, constraints, "ingredient", replacement):
                choices[original, replacement] = need * Fraction(rule["ratio"])
        if not choices:
            return None
        rows.append(choices)
    return rows


def usable_listings(case, constraints, until, storage):
    return [row for row in case["snapshot"]["listings"]
            if row["ingredientId"] and datetime.fromisoformat(row["expiresAt"]) > until
            and (storage is None or (storage.get(UUID(row["id"])) or NOW) > until)
            and allowed(case, constraints, "ingredient", UUID(row["ingredientId"])) and allowed(case, constraints, "product", UUID(row["productId"]))]


def usable_lots(case, lots, constraints, until):
    if constraints.allergies or constraints.diets:
        return []
    return [lot for lot in lots if lot.expires_at and lot.storage_valid_until and min(lot.expires_at, lot.storage_valid_until) > until
            and allowed(case, constraints, "ingredient", lot.ingredient)]


def cheapest_cover(rows, need):
    """Least cost of whole packages that supply `need`, or None."""
    best = {Fraction(0): 0}
    for row in rows:
        grown = {}
        for have, cost in best.items():
            for count in range(row["availablePackages"] + 1):
                total, price = min(need, have + count * Fraction(row["packageQuantity"])), cost + count * cents(row["discountedPrice"])
                if price < grown.get(total, price + 1):
                    grown[total] = price
        best = grown
    return best.get(need)


def cheapest(case, meals, constraints, consents, pantry, listings):
    """Exact least cost of cooking these meals from one store, trying every allowed choice. None if impossible."""
    choices = [options(case, recipe, servings, constraints, consents) for recipe, servings in meals]
    if any(rows is None for rows in choices):
        return None
    best, memory = None, {}
    for picks in product(*(row.items() for rows in choices for row in rows)):
        needs = defaultdict(Fraction)
        for (_, ingredient), quantity in picks:
            needs[ingredient] += quantity
        for store in {row["storeId"] for row in listings} | {None}:
            total = 0
            for ingredient, quantity in needs.items():
                missing = max(Fraction(0), quantity - pantry.get(ingredient, 0))
                key = store, ingredient, missing
                if key not in memory:
                    memory[key] = cheapest_cover([row for row in listings if row["storeId"] == store and row["packageUnit"] == "G"
                                                  and UUID(row["ingredientId"]) == ingredient], missing)
                if memory[key] is None:
                    break
                total += memory[key]
            else:
                best = total if best is None else min(best, total)
    return best


def plan_oracle(case, request, lots, consents, storage):
    until = request.times[-1]
    pantry = defaultdict(Fraction)
    for lot in usable_lots(case, lots, request.constraints, until):
        pantry[lot.ingredient] += lot.quantity
    listings = usable_listings(case, request.constraints, until, storage)
    costs = [cheapest(case, [(recipe, request.servings) for recipe in schedule], request.constraints, consents, pantry, listings)
             for schedule in product(case["snapshot"]["recipes"], repeat=len(request.times)) if list(map(id, schedule)) == sorted(map(id, schedule))]
    return min((cost for cost in costs if cost is not None), default=None)


def audit_lines(case, lines, cost, budget, constraints, until, storage):
    """Broken rules of the purchase itself."""
    broken, rows = [], {UUID(row["id"]): row for row in case["snapshot"]["listings"]}
    usable = {UUID(row["id"]) for row in usable_listings(case, constraints, until, storage)}
    if any(key not in rows for key, _ in lines) or len({key for key, _ in lines}) != len(lines):
        return ["unknown or repeated listing"]
    if any(type(count) is not int or count < 1 for _, count in lines):
        broken.append("not whole packages")
    if any(count > rows[key]["availablePackages"] for key, count in lines):
        broken.append("more than the stock")
    if any(key not in usable for key, _ in lines):
        broken.append("listing that breaks expiry, storage, allergy, diet or exclusion")
    if len({rows[key]["storeId"] for key, _ in lines}) > 1:
        broken.append("more than one store")
    if sum(cents(rows[key]["discountedPrice"]) * count for key, count in lines) != cost:
        broken.append("wrong total")
    if cost > budget:
        broken.append("over budget")
    return broken


def audit_plan(case, request, plan, lots, consents, storage):
    """Every hard rule of one plan, from the raw case. Returns the broken ones."""
    constraints, until = request.constraints, request.times[-1]
    broken = audit_lines(case, plan.basket.lines, plan.basket.cost_cents, request.budget_cents, constraints, until, storage)
    if tuple(meal.at for meal in plan.meals) != request.times:
        broken.append("other days than requested")
    recipes = {UUID(row["id"]): row for row in case["snapshot"]["recipes"]}
    rows = {UUID(row["id"]): row for row in case["snapshot"]["listings"]}
    pantry = {lot.id: lot for lot in usable_lots(case, lots, constraints, until)}
    supply = {key: (UUID(rows[key]["ingredientId"]), rows[key]["packageUnit"], Fraction(rows[key]["packageQuantity"]) * count)
              for key, count in plan.basket.lines if key in rows and rows[key]["ingredientId"]}
    supply |= {key: (lot.ingredient, lot.unit, lot.quantity) for key, lot in pantry.items()}
    used = defaultdict(Fraction)
    for meal in plan.meals:
        permitted = options(case, recipes[meal.recipe], request.servings, constraints, consents)
        if permitted is None:
            broken.append("meal that breaks time, allergy, diet or exclusion")
            continue
        left = defaultdict(Fraction)
        for index, need in enumerate(meal.requirements):
            if index >= len(permitted) or permitted[index].get((need.original, need.ingredient)) != need.quantity:
                broken.append("wrong quantity or a swap nobody confirmed")
            left[need.ingredient, need.unit] += need.quantity
        if len(meal.requirements) != len(permitted):
            broken.append("missing ingredient")
        for source in meal.sources:
            known = supply.get(source.source)
            if known is None or known[:2] != (source.ingredient, source.unit) or source.quantity <= 0:
                broken.append("source that is not usable")
                continue
            used[source.source] += source.quantity
            left[source.ingredient, source.unit] -= source.quantity
        if any(left.values()):
            broken.append("sources do not add up to the meal")
    unused = {source.source: source.quantity for source in plan.unused}
    if any(used[key] + unused.get(key, 0) != total for key, (_, _, total) in supply.items()):
        broken.append("opening + bought differs from used + left")
    return broken


def explanation_problems(least, budget, result):
    """Is what the customer reads about money true? `least` is the exact lowest cost, or None if no budget is enough."""
    claimed, blamed = result.minimum_feasible_cents, "BUDGET_EXCEEDED" in result.reasons
    broken = []
    if claimed is not None and claimed != least:
        broken.append("names a wrong lowest cost")
    if blamed and least is None:
        broken.append("blames the budget although no budget is enough")
    unproven = "MINIMUM_UNPROVEN" in result.reasons
    if unproven and claimed is not None:
        broken.append("names a lowest cost that it calls unproven")
    if result.outcome == "INFEASIBLE" and not blamed and not unproven and least is not None and least > budget:
        broken.append("hides that the budget is too small")
    return broken


def outcome_problems(case, request, lots, consents, storage, result):
    """Does the outcome agree with the exact calculation?"""
    if result.plan:
        broken = audit_plan(case, request, result.plan, lots, consents, storage)
        least = plan_oracle(case, request, lots, consents, storage)
        if least is None or result.plan.basket.cost_cents < least:
            broken.append("cheaper than possible")
        elif result.minimum_cost_proven and result.plan.basket.cost_cents != least:
            broken.append("claims the lowest cost wrongly")
        return broken
    if result.outcome == "INFEASIBLE" or "BUDGET_EXCEEDED" in result.reasons:
        least = plan_oracle(case, request, lots, consents, storage)
        if result.outcome == "INFEASIBLE" and least is not None and least <= request.budget_cents:
            return ["says impossible although a plan exists"]
        return explanation_problems(least, request.budget_cents, result)
    return []


def shaken(case, plan, rng):
    """The same kitchen after a price, stock, removal or storage change to a listing that the plan uses."""
    listings, storage = [dict(row) for row in case["snapshot"]["listings"]], dict(case["storage"])
    target = str(rng.choice(plan.basket.lines)[0])
    kind = rng.choice(("price", "stock", "gone", "storage"))
    for row in listings:
        if row["id"] == target:
            if kind == "price":
                row["discountedPrice"] = f"{cents(row['discountedPrice']) // 100 + rng.randint(1, 6)}.00"
            elif kind == "stock":
                row["availablePackages"] = 1
    if kind == "gone":
        listings = [row for row in listings if row["id"] != target]
        storage.pop(UUID(target), None)
    if kind == "storage":
        storage[UUID(target)] = NOW + timedelta(hours=1)
    products = {UUID(row["productId"]) for row in listings}
    facts = {key: value for key, value in case["facts"].items() if key[0] == "ingredient" or key[1] in products}
    return {**case, "snapshot": {**case["snapshot"], "listings": listings}, "storage": storage, "facts": facts}


def change_of(case, request, rng):
    """One what-if: its arguments, and the request, pantry and confirmations that the answer must obey."""
    kind = rng.choice(("budget", "servings", "without pantry", "swap"))
    if kind == "budget":
        value = rng.choice((500, 3000, 12000))
        return {"budget_cents": value}, replace(request, budget_cents=value), case["lots"], case["consents"]
    if kind == "servings":
        value = rng.randint(1, 6)
        return {"servings": value}, replace(request, servings=value), case["lots"], case["consents"]
    if kind == "without pantry":
        return {"include_pantry": False}, request, (), case["consents"]
    rule, recipe = rng.choice(case["snapshot"]["substitutions"]), rng.choice(case["snapshot"]["recipes"])
    consent = SubstitutionConsent(UUID(recipe["id"]), UUID(rule["ingredientId"]), UUID(rule["replacementId"]), rule["condition"], True, True)
    return {"requested_substitution": consent}, request, case["lots"], (*case["consents"], consent)


def meal_change_problems(case, request, plan, rng):
    """The customer asks for another meal on one day of a saved plan. Every other day has to stay as it was."""
    recipes = {UUID(row["id"]): row for row in case["snapshot"]["recipes"]}
    saved = tuple(meal.recipe for meal in plan.meals)
    day, wanted = rng.randint(1, len(saved)), rng.choice(sorted(recipes))
    schedule = tuple(wanted if number == day else recipe for number, recipe in enumerate(saved, 1))
    answer = what_if(graph_of(case), request, case["lots"], case["storage"], consents=case["consents"], limits=LIMITS,
                     recipe_choice=(day, wanted), original_schedule=saved).proposed
    if answer.plan:
        broken = audit_plan(case, request, answer.plan, case["lots"], case["consents"], case["storage"])
        got = tuple(meal.recipe for meal in answer.plan.meals)
        if got[day - 1] != wanted:
            broken.append("not the meal that was asked for")
        if any(new != old for number, (new, old) in enumerate(zip(got, saved), 1) if number != day):
            broken.append("changed a day nobody asked about")
        return answer.outcome, broken
    if answer.outcome == "INFEASIBLE":
        pantry = defaultdict(Fraction)
        for lot in usable_lots(case, case["lots"], request.constraints, request.times[-1]):
            pantry[lot.ingredient] += lot.quantity
        cost = cheapest(case, [(recipes[key], request.servings) for key in schedule], request.constraints, case["consents"], pantry,
                        usable_listings(case, request.constraints, request.times[-1], case["storage"]))
        if cost is not None and cost <= request.budget_cents:
            return answer.outcome, ["says impossible although the changed plan exists"]
        return answer.outcome, explanation_problems(cost, request.budget_cents, answer)
    return answer.outcome, []


def recommendation_problems(case, rng):
    """The whole path from a sentence to baskets, with one meal."""
    budget, servings = rng.choice((8, 20, 45)), rng.randint(1, 4)
    allergy, excluded = rng.choice((None, None, "milk", "egg")), rng.choice((None, None, "tofu", "rice"))
    constraints = Constraints(excluded=frozenset({uid(3, NAMES.index(excluded) + 1)}) if excluded else frozenset(),
                              allergies=frozenset({allergy}) if allergy else frozenset())
    names = [*case["snapshot"]["ingredients"]] + [{"id": str(uid(3, 90 + n)), "name": name, "aliases": []} for n, name in enumerate(("milk", "egg"))]
    snapshot = {**case["snapshot"], "ingredients": names, "contractVersion": 2, "snapshotId": str(uid(9, 1)),
                "text": f"I have RM{budget} for {servings} people" + (f", allergic to {allergy}" if allergy else "") + (f", no {excluded}" if excluded else ""),
                "safetyFacts": [{"kind": kind, "subjectId": str(subject), "source": fact.source, "reviewedAt": NOW.isoformat(), "metadataVersion": "1",
                                 "dietsSupported": sorted(fact.diets_supported), "dietsBlocked": sorted(fact.diets_blocked),
                                 "completeAllergens": None if fact.complete_allergens is None else sorted(fact.complete_allergens)}
                                for (kind, subject), fact in case["facts"].items()],
                "confirmedInputs": {"pantry": [], "substitutions": []}, "preferences": {str(uid(3, rng.randint(1, 5))): rng.choice((-5, 5))}}
    result = compute_recommendations(RecommendationSnapshot.model_validate(snapshot))
    recipes = {UUID(row["id"]): row for row in case["snapshot"]["recipes"]}
    listings = usable_listings(case, constraints, NOW, None)
    broken = [] if result.parsed.servings == servings and result.parsed.budget == f"{budget}.00" else ["request read wrongly"]
    for item in result.results:
        lines = tuple((line.listingId, line.packages) for line in item.items)
        broken += audit_lines(case, lines, cents(item.total), budget * 100, constraints, NOW, None)
        # No swap was confirmed, so what was bought must cover the recipe as written.
        needs, bought = options(case, recipes[item.recipeId], servings, constraints, ()), defaultdict(Fraction)
        for key, count in lines:
            row = next(row for row in case["snapshot"]["listings"] if UUID(row["id"]) == key)
            bought[row["ingredientId"], row["packageUnit"]] += Fraction(row["packageQuantity"]) * count
        if needs is None or any(bought[str(ingredient), "G"] < quantity for row in needs for (_, ingredient), quantity in row.items()):
            broken.append("does not cover the recipe, or breaks a restriction")
        if item.requiresConfirmation is not True:
            broken.append("does not ask for confirmation")
    if result.outcome == "NO_FEASIBLE_RECIPE":
        costs = [cheapest(case, [(recipe, servings)], constraints, (), {}, listings) for recipe in recipes.values()]
        if any(cost is not None and cost <= budget * 100 for cost in costs):
            broken.append("says impossible although a basket exists")
    return result.outcome, broken


def large_world(rng, recipes):
    """A kitchen with a fuller catalogue and complete evidence, so that only the budget and the search limit matter."""
    ingredients = [uid(3, n) for n in range(1, 13)]
    snapshot = {"referenceTime": NOW.isoformat(), "text": "Invented", "substitutions": [],
                "ingredients": [{"id": str(item), "name": f"food {chr(97 + n)}", "aliases": []} for n, item in enumerate(ingredients)],
                "recipes": [{"id": str(uid(6, n)), "name": f"Recipe {n}", "baseServings": 2, "preparationMinutes": 20, "provenance": "Invented",
                             "ingredients": [{"ingredientId": str(item), "quantity": str(rng.choice((100, 150, 200, 300))), "unit": "G"}
                                             for item in rng.sample(ingredients, rng.randint(2, 4))]} for n in range(1, recipes + 1)],
                "listings": [{"id": str(uid(5, n)), "storeId": str(uid(2, 1 + n % 2)), "productId": str(uid(4, n)),
                              "ingredientId": str(ingredients[n // 2 % 12]), "name": f"Pack {n}", "packageUnit": "G",
                              "packageQuantity": str(rng.choice((100, 250, 400, 500))), "discountedPrice": f"{rng.randint(2, 12)}.00",
                              "availablePackages": rng.randint(3, 8), "expiresAt": (NOW + timedelta(hours=200)).isoformat()} for n in range(1, 49)]}
    request = PlanningInput(tuple(NOW + timedelta(hours=5, days=day) for day in range(3)), 2, rng.choice((1500, 2000, 2500, 3000, 4000)), Constraints())
    return {"snapshot": snapshot, "facts": {}, "lots": (), "consents": (), "request": request,
            "storage": {uid(5, n): NOW + timedelta(hours=200) for n in range(1, 49)}}


def run_large(worlds, seed=SEED):
    """How often the search limit hides a plan that exists. A measurement: giving up is honest, so it breaks no rule."""
    rows = {}
    for recipes in (3, 5, 8):
        counts, broken = Counter(), []
        for number in range(worlds):
            case = large_world(random.Random(f"{seed}:large:{recipes}:{number}"), recipes)
            request = case["request"]
            result = plan_meals(graph_of(case), request, (), case["storage"], limits=LIMITS)
            least = plan_oracle(case, request, (), (), case["storage"])
            exists = least is not None and least <= request.budget_cents
            counts["planExists"] += exists
            counts["planFound"] += bool(result.plan)
            counts["existsButNotFound"] += exists and not result.plan
            # Honest, but the customer is not told that more money would help.
            counts["tooExpensiveWithoutSayingSo"] += bool(least) and not exists and "BUDGET_EXCEEDED" not in result.reasons
            counts["foundAtLowestCost"] += bool(result.plan) and result.plan.basket.cost_cents == least
            broken += outcome_problems(case, request, (), (), case["storage"], result)
        rows[f"{recipes} recipes"] = {"kitchens": worlds, **counts, "brokenRules": len(broken)}
    return rows


def run(worlds, seed=SEED):
    counts, broken, started = defaultdict(Counter), [], time.monotonic()
    for number in range(worlds):
        rng = random.Random(f"{seed}:{number}")
        case = world(rng)
        graph, request = graph_of(case), case["request"]

        def note(what, outcome, problems):
            counts[what][outcome] += 1
            broken.extend({"world": number, "step": what, "rule": rule} for rule in problems)

        note("recommendation", *recommendation_problems(case, rng))
        result = plan_meals(graph, request, case["lots"], case["storage"], case["consents"], limits=LIMITS)
        note("plan", result.outcome, outcome_problems(case, request, case["lots"], case["consents"], case["storage"], result))
        arguments, wanted, lots, consents = change_of(case, request, rng)
        answer = what_if(graph, request, case["lots"], case["storage"], consents=case["consents"], limits=LIMITS, **arguments).proposed
        problems = audit_plan(case, wanted, answer.plan, lots, consents, case["storage"]) if answer.plan else []
        if not answer.plan and "requested_substitution" not in arguments:
            problems = outcome_problems(case, wanted, lots, consents, case["storage"], answer)
        note("what-if", answer.outcome, problems)
        if result.plan and len(result.plan.meals) == len(request.times):
            # Its own random numbers, so that the other steps stay comparable with earlier records.
            note("what-if one meal", *meal_change_problems(case, request, result.plan, random.Random(f"{seed}:{number}:meal")))
        if result.plan and result.plan.basket.lines:
            later, before = shaken(case, result.plan, rng), repr(result.plan)
            fixed = repair_plan(graph_of(later), result.plan, case["lots"], later["storage"], consents=case["consents"], limits=LIMITS)
            problems = [] if repr(result.plan) == before else ["changed the customer's plan by itself"]
            if fixed.proposed.plan:
                problems += audit_plan(later, request, fixed.proposed.plan, case["lots"], case["consents"], later["storage"])
                old, new = dict(result.plan.basket.lines), dict(fixed.proposed.plan.basket.lines)
                if {key: (a, b) for key, a, b in fixed.package_changes} != {
                        key: (old.get(key, 0), new.get(key, 0)) for key in old.keys() | new.keys() if old.get(key, 0) != new.get(key, 0)}:
                    problems.append("reports other changes than it made")
            elif fixed.proposed.outcome == "INFEASIBLE":
                problems += outcome_problems(later, request, case["lots"], case["consents"], later["storage"], fixed.proposed)
            note("repair", fixed.proposed.outcome, problems)
    return {"evidence": "SYNTHETIC_DEVELOPMENT", "seed": seed, "worlds": worlds, "outcomes": {name: dict(sorted(found.items())) for name, found in counts.items()},
            "brokenRules": len(broken), "examples": broken[:20], "seconds": round(time.monotonic() - started, 1)}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--worlds", type=int, default=400)
    parser.add_argument("--large", type=int, default=0, help="kitchens per catalogue size for the search limit measurement")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = run(args.worlds, args.seed)
    if args.large:
        result["largeKitchens"] = run_large(args.large, args.seed)
        result["brokenRules"] += sum(row["brokenRules"] for row in result["largeKitchens"].values())
    report = json.dumps(result, indent=2) + "\n"
    if args.out:
        with args.out.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(report)
    print(report, end="")
    return 1 if json.loads(report)["brokenRules"] else 0


if __name__ == "__main__":
    sys.exit(main())
