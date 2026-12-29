"""Transient multi-day planning, repair and bounded alternatives on validated facts."""

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from fractions import Fraction
from itertools import combinations_with_replacement, product
from time import monotonic
from typing import Literal
from uuid import UUID

from app.knowledge import Constraints, KnowledgeGraph
from app.search import Allocation, BasketResult, Limits, search_schedule
from app.snapshot import Snapshot


@dataclass(frozen=True)
class PantryLot:
    id: UUID
    ingredient: UUID
    unit: str
    quantity: Fraction
    expires_at: datetime | None
    storage_valid_until: datetime | None


@dataclass(frozen=True)
class PlanningInput:
    times: tuple[datetime, ...]
    servings: int
    budget_cents: int
    constraints: Constraints = Constraints()


@dataclass(frozen=True)
class SourceUse:
    source: UUID
    kind: Literal["PANTRY", "LISTING"]
    ingredient: UUID
    unit: str
    quantity: Fraction


@dataclass(frozen=True)
class Meal:
    recipe: UUID
    at: datetime
    requirements: tuple[Allocation, ...]
    sources: tuple[SourceUse, ...]


@dataclass(frozen=True)
class Plan:
    request: PlanningInput
    meals: tuple[Meal, ...]
    basket: BasketResult
    unused: tuple[SourceUse, ...]
    assumptions: tuple[str, ...]


@dataclass(frozen=True)
class PlanResult:
    outcome: str
    plan: Plan | None = None
    complete: bool = True
    minimum_cost_proven: bool = False
    reasons: tuple[str, ...] = ()
    minimum_feasible_cents: int | None = None


@dataclass(frozen=True)
class Repair:
    original: Plan
    proposed: PlanResult
    problems: tuple[str, ...]
    package_changes: tuple[tuple[UUID, int, int], ...]
    changed_days: tuple[int, ...]
    cost_delta_cents: int | None


@dataclass(frozen=True)
class Alternative:
    change: str
    original: PlanResult
    proposed: PlanResult
    extra_cost_cents: int | None
    minimum_extra_proven: bool


def _plan_sources(graph, request, lots, offer_storage):
    reference = graph.snapshot.referenceTime
    if (type(request.servings) is not int or not 1 <= request.servings <= 20
            or type(request.budget_cents) is not int or not 0 <= request.budget_cents <= 999999999999
            or len(request.times) not in (2, 3)
            or any(item.utcoffset() is None for item in request.times)
            or not reference <= request.times[0] <= reference + timedelta(days=1)
            or any(at != request.times[0] + timedelta(days=index) for index, at in enumerate(request.times))):
        raise ValueError("A plan requires a bounded budget and two or three consecutive meal times")
    if len(lots) > 100 or len({lot.id for lot in lots}) != len(lots):
        raise ValueError("Invalid pantry lot identifiers or count")
    if not offer_storage.keys() <= graph.offers.keys():
        raise ValueError("Storage evidence refers to an unknown listing")
    last_meal = request.times[-1]

    def covers(until):
        if until is None:
            return False
        if until.utcoffset() is None:
            raise ValueError("Storage and expiry times must have offsets")
        return until > last_meal

    eligible_lots = []
    for lot in lots:
        if (lot.ingredient not in graph.ingredients or lot.unit not in {"G", "ML", "EACH"}
                or not isinstance(lot.quantity, Fraction) or lot.quantity <= 0):
            raise ValueError("Invalid pantry lot")
        if (covers(lot.expires_at) and covers(lot.storage_valid_until)
                and not (request.constraints.allergies or request.constraints.diets)
                and graph.decision(graph.safety_evidence("ingredient", lot.ingredient, request.constraints)) == "PASS"):
            eligible_lots.append(lot)
    eligible_lots.sort(key=lambda lot: (lot.expires_at, lot.id))
    pantry = defaultdict(Fraction)
    for lot in eligible_lots:
        pantry[lot.ingredient, lot.unit] += lot.quantity
    offers = [offer for offer in graph.snapshot.listings
              if covers(offer.expiresAt) and covers(offer_storage.get(offer.id))]
    snapshot = Snapshot.model_validate(graph.snapshot.model_dump(mode="json") | {
        "listings": [offer.model_dump(mode="json") for offer in offers],
    })
    products = {offer.productId for offer in offers}
    facts = tuple(value for value in graph.safety.values() if value.kind == "ingredient" or value.subject in products)
    return KnowledgeGraph(snapshot, facts), tuple(eligible_lots), dict(pantry)


def _assemble(graph, request, schedule, basket, lots):
    remaining = defaultdict(list)
    for lot in lots:
        remaining[lot.ingredient, lot.unit].append(SourceUse(lot.id, "PANTRY", lot.ingredient, lot.unit, lot.quantity))
    for listing, count in sorted(basket.lines, key=lambda line: (graph.offers[line[0]].expiresAt, line[0])):
        offer = graph.offers[listing]
        remaining[offer.ingredientId, offer.packageUnit].append(SourceUse(
            listing, "LISTING", offer.ingredientId, offer.packageUnit, Fraction(offer.packageQuantity) * count))
    meals, offset = [], 0
    for at, day in zip(request.times, schedule, strict=True):
        allocations = basket.allocations[offset:offset + len(day.requirements)]
        offset += len(allocations)
        sources = []
        for allocation in allocations:
            key = allocation.ingredient, allocation.unit
            need = allocation.quantity
            for index, source in enumerate(remaining[key]):
                used = min(need, source.quantity)
                if used:
                    sources.append(replace(source, quantity=used))
                    remaining[key][index] = replace(source, quantity=source.quantity - used)
                    need -= used
                if not need:
                    break
            if need:
                raise ValueError("Basket does not conserve source quantities")
        meals.append(Meal(day.recipe, at, allocations, tuple(sources)))
    unused = tuple(source for group in remaining.values() for source in group if source.quantity)
    return Plan(request, tuple(meals), basket, unused, (
        "Only sources with recorded expiry and validated storage through the final meal are included.",
        "Unused quantities are uncooked pantry or package ingredients. Purchases require fresh checkout validation.",
    ))


def _source_problems(graph, eligible, schedule, constraints, pantry, lots, last_meal):
    """Report only blockers on unmet requirements, never unrelated catalog rows."""
    problems = set()
    fixed = defaultdict(Fraction)
    requirements = [r for day in schedule for r in day.requirements]
    for requirement in requirements:
        if len(requirement.options) == 1:
            option = requirement.options[0]
            fixed[option.ingredient, option.unit] += option.quantity
    for requirement in requirements:
        blockers = []
        for option in requirement.options:
            key = option.ingredient, option.unit
            available = pantry.get(key, Fraction(0))
            need = max(option.quantity, fixed[key])
            if available >= need:
                blockers.append(set())
                continue
            matching = [o for o in graph.offers.values() if (o.ingredientId, o.packageUnit) == key]
            by_store = defaultdict(Fraction)
            blocked = set()
            for offer in matching:
                if offer.id not in eligible.offers:
                    blocked.add("EXPIRY_OR_STORAGE_CHANGED" if offer.expiresAt <= last_meal else "STORAGE_UNVERIFIED")
                    continue
                checks = graph.validate_candidate(option.ingredient, offer.id, constraints)
                if graph.decision(checks) == "PASS":
                    by_store[offer.storeId] += offer.availablePackages * Fraction(offer.packageQuantity)
                else:
                    blocked.update(_safety_problems(checks))
            if available + max(by_store.values(), default=Fraction(0)) >= need:
                blockers.append(set())
                continue
            if any((lot.ingredient, lot.unit) == key and lot.storage_valid_until is None for lot in lots):
                blocked.add("STORAGE_UNVERIFIED")
            if by_store:
                blocked.add("INSUFFICIENT_STOCK")
            blockers.append(blocked or {"INGREDIENT_UNAVAILABLE"})
        if blockers and all(blockers):
            problems.update(set.union(*blockers))
    return problems


def _safety_problems(evidence):
    codes = {
        ("K-ALLERGY", "UNKNOWN"): "ALLERGEN_UNVERIFIED",
        ("K-ALLERGY", "BLOCK"): "ALLERGY_RESTRICTION",
        ("K-DIET", "UNKNOWN"): "DIET_UNVERIFIED",
        ("K-DIET", "BLOCK"): "DIET_INCOMPATIBLE",
        ("K-EXCLUSION", "BLOCK"): "INGREDIENT_EXCLUDED",
        ("K-SUB-UNIT", "BLOCK"): "SUBSTITUTION_UNSUPPORTED",
        ("K-REQUIRED", "BLOCK"): "REQUIRED_INGREDIENT_ABSENT",
        ("K-TIME", "BLOCK"): "PREPARATION_LIMIT",
    }
    return {codes[key] for row in evidence if (key := (row.rule, row.decision)) in codes}


def _unverified_offer_problems(graph, schedule, constraints):
    keys = {(option.ingredient, option.unit) for day in schedule
            for requirement in day.requirements for option in requirement.options}
    return {reason for offer in graph.offers.values()
            if (offer.ingredientId, offer.packageUnit) in keys
            for reason in _safety_problems(graph.validate_candidate(offer.ingredientId, offer.id, constraints))
            if reason in {"ALLERGEN_UNVERIFIED", "DIET_UNVERIFIED"}}


def plan_meals(graph, request, lots, offer_storage, consents=(), *, original=None, recipe_choice=None,
               required_recipe=None, fixed_recipes=None, limits=Limits()):
    """Read-only planner. Provider must establish storage and pickup evidence before calling."""
    deadline = monotonic() + limits.maximum_seconds
    eligible, usable_lots, pantry = _plan_sources(graph, request, lots, offer_storage)
    derived = [eligible.derive(recipe, request.servings, request.constraints, consents)
               for recipe in sorted(eligible.recipes)]
    unknown = any(day.outcome == "NEEDS_CLARIFICATION" for day in derived)
    ready = [day for day in derived if day.outcome == "KNOWLEDGE_READY"]
    original_ids = tuple(meal.recipe for meal in original.meals) if original else ()
    previous_lines = dict(original.basket.lines) if original else None
    horizon = len(request.times)
    if original and len(original_ids) != horizon:
        raise ValueError("Repair must preserve the planning horizon")
    schedules = (product(ready, repeat=horizon) if original else combinations_with_replacement(ready, horizon))
    by_recipe = {day.recipe: day for day in ready}
    if recipe_choice is not None or fixed_recipes:
        choices = [ready] * horizon
        for fixed_day, fixed_recipe in (fixed_recipes or {}).items():
            if type(fixed_day) is not int or not 1 <= fixed_day <= horizon:
                raise ValueError("Invalid fixed recipe day")
            selected = by_recipe.get(fixed_recipe)
            choices[fixed_day - 1] = [selected] if selected is not None else []
        schedules = product(*choices)
    if recipe_choice is not None:
        day, recipe = recipe_choice
        if not 1 <= day <= horizon or recipe not in graph.recipes:
            raise ValueError("Invalid meal recipe choice")
        selected = by_recipe.get(recipe)
        if fixed_recipes and day in fixed_recipes and fixed_recipes[day] != recipe:
            raise ValueError("Recipe choice conflicts with a preserved day")
        choices[day - 1] = [selected] if selected is not None else []
        schedules = product(*choices)
    if required_recipe is not None:
        schedules = (days for days in schedules if any(day.recipe == required_recipe for day in days))
    original_respects_fixed = all(original_ids[day - 1] == recipe for day, recipe in (fixed_recipes or {}).items()) if original else True
    original_respects_choice = recipe_choice is None or (bool(original_ids) and original_ids[recipe_choice[0] - 1] == recipe_choice[1])
    if original and original_respects_fixed and original_respects_choice and all(recipe in by_recipe for recipe in original_ids):
        first = tuple(by_recipe[recipe] for recipe in original_ids)
        schedules = _original_first(first, schedules)

    best = None
    failed = []
    complete = True
    states = limits.maximum_states
    # Enumeration is lazy and shares the basket state budget and wall deadline.
    # A separate schedule-count cutoff would discard work within those limits.
    for schedule in schedules:
        seconds = deadline - monotonic()
        if states <= 0 or seconds <= 0:
            complete = False
            break
        options = replace(limits, maximum_seconds=seconds, maximum_states=states)
        basket = search_schedule(eligible, schedule, request.budget_cents, request.constraints,
                                 pantry, options, consents, previous_lines)
        states -= basket.expanded_states + basket.package_states
        complete &= basket.complete
        unknown |= basket.outcome == "NEEDS_CLARIFICATION"
        if basket.cost_cents is None:
            failed.append((schedule, basket.outcome))
            continue
        recipe_ids = tuple(day.recipe for day in schedule)
        price_order = basket.cost_cents, recipe_ids, basket.lines
        if original:
            actual = dict(basket.lines)
            edits = sum(abs(actual.get(key, 0) - previous_lines.get(key, 0))
                        for key in actual.keys() | previous_lines.keys())
            changed_meals = sum(a != b for a, b in zip(original_ids, recipe_ids, strict=True))
            order = changed_meals, edits, *price_order
        else:
            order = price_order
        if best is None or order < best[0]:
            best = order, schedule, basket
        if original and order[:2] == (0, 0):
            break
    if best:
        has_all_sources = len(usable_lots) == len(lots) and len(eligible.offers) == len(graph.offers)
        return PlanResult("FEASIBLE", _assemble(eligible, request, best[1], best[2], usable_lots),
                          complete, complete and not unknown and has_all_sources and original is None)
    if not complete:
        return PlanResult("INCOMPLETE", complete=False, reasons=("SEARCH_LIMIT",))

    # Explain only after the primary search has tried all bounded schedules.
    # The diagnostic never competes with a search for a purchasable plan.
    problems = set()
    minimums = []
    for schedule, outcome in failed:
        seconds = deadline - monotonic()
        if states <= 0 or seconds <= 0:
            complete = False
            break
        diagnostic = search_schedule(eligible, schedule, 999999999999, request.constraints,
                pantry, replace(limits, maximum_seconds=seconds, maximum_states=states), consents)
        states -= diagnostic.expanded_states + diagnostic.package_states
        complete &= diagnostic.complete
        if diagnostic.optimal and diagnostic.cost_cents is not None and diagnostic.cost_cents > request.budget_cents:
            problems.add("BUDGET_EXCEEDED")
            minimums.append(diagnostic.cost_cents)
        else:
            problems.update(_source_problems(graph, eligible, schedule, request.constraints, pantry, lots, request.times[-1]))
        if outcome == "NEEDS_CLARIFICATION":
            problems.update(_unverified_offer_problems(eligible, schedule, request.constraints))
    selected_ids = set((fixed_recipes or {}).values())
    if recipe_choice:
        selected_ids.add(recipe_choice[1])
    for day in derived:
        if day.outcome != "KNOWLEDGE_READY" and (not selected_ids or day.recipe in selected_ids):
            problems.update(_safety_problems(day.evidence))
    if required_recipe and not minimums and not problems:
        problems.add("SUBSTITUTION_UNSUPPORTED")
    if not complete:
        # Affordable search above was exhaustive. A capped price explanation
        # cannot invalidate that proof, but cannot establish an exact minimum.
        if not unknown:
            return PlanResult("INFEASIBLE", reasons=("NO_VALIDATED_SCHEDULE", "MINIMUM_UNPROVEN"))
        return PlanResult("INCOMPLETE", complete=False, reasons=tuple(sorted(problems | {"SEARCH_LIMIT"})))
    unresolved = {"ALLERGEN_UNVERIFIED", "DIET_UNVERIFIED", "STORAGE_UNVERIFIED"}
    if problems & unresolved or (unknown and not problems):
        return PlanResult("NEEDS_CLARIFICATION", reasons=tuple(sorted(problems or {"AUTHORITATIVE_EVIDENCE_REQUIRED"})))
    minimum = min(minimums) if minimums and len(minimums) == len(failed) and not unknown and problems == {"BUDGET_EXCEEDED"} else None
    return PlanResult("INFEASIBLE", reasons=tuple(sorted(problems or {"NO_VALIDATED_SCHEDULE"})),
                      minimum_feasible_cents=minimum)


def _original_first(original, schedules):
    yield original
    yield from (schedule for schedule in schedules if schedule != original)


def repair_plan(graph, original, lots, offer_storage, *, budget_cents=None, consents=(), limits=Limits()):
    """Replan a read-only draft under current facts, preserving hard constraints."""
    request = replace(original.request, budget_cents=budget_cents) if budget_cents is not None else original.request
    before = dict(original.basket.lines)
    problems = set()
    for key, count in before.items():
        offer = graph.offers.get(key)
        if offer is None:
            problems.add("OFFER_UNAVAILABLE")
        elif offer.availablePackages < count:
            problems.add("OFFER_OR_STOCK_CHANGED")
        elif offer.expiresAt <= request.times[-1] or offer_storage.get(key) is None or offer_storage[key] <= request.times[-1]:
            problems.add("EXPIRY_OR_STORAGE_CHANGED")
    if all(key in graph.offers for key in before):
        current_price = sum(int(Fraction(graph.offers[key].discountedPrice) * 100) * count for key, count in before.items())
        if current_price != original.basket.cost_cents:
            problems.add("PRICE_CHANGED")
        if current_price > request.budget_cents:
            problems.add("BUDGET_EXCEEDED")
    result = plan_meals(graph, request, lots, offer_storage, consents, original=original, limits=limits)
    if not result.plan:
        return Repair(original, result, tuple(sorted(problems)), (), (), None)
    revised = result.plan
    after = dict(revised.basket.lines)
    edits = tuple((key, before.get(key, 0), after.get(key, 0))
                  for key in sorted(before.keys() | after.keys()) if before.get(key, 0) != after.get(key, 0))
    changed_days = tuple(index for index, (old, new) in enumerate(zip(original.meals, revised.meals, strict=True), 1)
                         if old.recipe != new.recipe)
    old_pantry = tuple(use for meal in original.meals for use in meal.sources if use.kind == "PANTRY")
    new_pantry = tuple(use for meal in revised.meals for use in meal.sources if use.kind == "PANTRY")
    if old_pantry != new_pantry:
        problems.add("PANTRY_ALLOCATION_CHANGED")
    return Repair(original, result, tuple(sorted(problems)), edits, changed_days,
                  revised.basket.cost_cents - original.basket.cost_cents)


def what_if(graph, request, lots, offer_storage, *, budget_cents=None, servings=None,
            include_pantry=None, consents=(), requested_substitution=None, minimum_budget=False,
            recipe_choice=None, original_schedule=None, limits=Limits()):
    """Try exactly one explicit change with the original hard restrictions intact."""
    changes = (budget_cents is not None, servings is not None, include_pantry is not None,
               requested_substitution is not None, minimum_budget, recipe_choice is not None)
    if sum(changes) != 1:
        raise ValueError("Supply exactly one proposed change")
    if original_schedule is not None and len(original_schedule) != len(request.times):
        raise ValueError("Original schedule must preserve the horizon")
    preserved = dict(enumerate(original_schedule, 1)) if original_schedule is not None else None
    baseline = plan_meals(graph, request, () if include_pantry is True else lots,
                          offer_storage, consents, fixed_recipes=preserved, limits=limits)
    revised = request
    if minimum_budget:
        change = "MINIMUM_BUDGET"
        revised = replace(request, budget_cents=999999999999)
    elif budget_cents is not None:
        change = "BUDGET"
        revised = replace(request, budget_cents=budget_cents)
    elif servings is not None:
        change = "SERVINGS"
        revised = replace(request, servings=servings)
    elif requested_substitution is not None:
        if not requested_substitution.user_confirmed or not requested_substitution.condition_confirmed:
            raise ValueError("The substitution and its curated condition require confirmation")
        change = "CONFIRMED_SUBSTITUTION"
        # A later choice for the same recipe ingredient replaces the earlier one.
        consents = (*(item for item in consents if (item.recipe, item.ingredient)
                      != (requested_substitution.recipe, requested_substitution.ingredient)), requested_substitution)
    elif recipe_choice is not None:
        change = "RECIPE"
        # A day-specific choice does not grant permission to replace other days.
        if preserved is None and baseline.plan is not None:
            preserved = {day: meal.recipe for day, meal in enumerate(baseline.plan.meals, 1)}
        preserved = {day: recipe for day, recipe in (preserved or {}).items() if day != recipe_choice[0]}
    else:
        change = "USE_PANTRY" if include_pantry else "WITHOUT_PANTRY"
        if not include_pantry:
            lots = ()
    result = plan_meals(graph, revised, lots, offer_storage, consents, recipe_choice=recipe_choice,
                        fixed_recipes=preserved if recipe_choice is not None else None,
                        required_recipe=requested_substitution.recipe if requested_substitution else None, limits=limits)
    if requested_substitution is not None and result.plan and not any(
        meal.recipe == requested_substitution.recipe
        and any(need.method == "SUBSTITUTION" and need.original == requested_substitution.ingredient
                and need.ingredient == requested_substitution.replacement for need in meal.requirements)
        for meal in result.plan.meals
    ):
        result = PlanResult("INCOMPLETE", complete=False, reasons=("PROPOSED_SUBSTITUTION_NOT_FOUND",))
    extra = None
    if result.plan:
        extra = max(0, result.plan.basket.cost_cents - request.budget_cents)
        if minimum_budget:
            budget = max(request.budget_cents, result.plan.basket.cost_cents)
            result = replace(result, plan=replace(result.plan, request=replace(request, budget_cents=budget)))
    return Alternative(change, baseline, result, extra, minimum_budget and result.minimum_cost_proven)
