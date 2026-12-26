"""Bounded whole-package single-store search. No reservations or database writes."""

import heapq
import math
import time
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from itertools import count
from uuid import UUID

from app.knowledge import Constraints, Derivation, KnowledgeGraph, RequirementOption


@dataclass(frozen=True)
class Limits:
    maximum_states: int = 20000
    maximum_frontier: int = 5000
    maximum_seconds: float = 2.0
    maximum_offers_per_ingredient: int = 24

    def __post_init__(self):
        if any(type(v) is not int or v < 1 for v in (self.maximum_states, self.maximum_frontier, self.maximum_offers_per_ingredient)):
            raise ValueError("Search counts must be positive integers")
        if not math.isfinite(self.maximum_seconds) or self.maximum_seconds <= 0:
            raise ValueError("Search time limit must be positive and finite")


@dataclass(frozen=True)
class Allocation:
    original: UUID
    ingredient: UUID
    quantity: Fraction
    unit: str
    method: str


@dataclass(frozen=True)
class Balance:
    ingredient: UUID
    unit: str
    pantry: Fraction
    purchased: Fraction
    consumed: Fraction
    leftover: Fraction


@dataclass(frozen=True)
class BasketResult:
    outcome: str
    method: str
    store: UUID | None
    lines: tuple[tuple[UUID, int], ...]
    cost_cents: int | None
    allocations: tuple[Allocation, ...]
    balances: tuple[Balance, ...]
    expanded_states: int
    package_states: int
    elapsed_seconds: float
    complete: bool
    optimal: bool
    limitation: str | None = None
    budget_shortfall_cents: int | None = None


@dataclass
class _State:
    index: int
    store: UUID | None
    cost: int
    packages: dict[UUID, int]
    supply: dict[tuple[UUID, str], Fraction]
    allocations: tuple[Allocation, ...]


class _BoundReached(Exception):
    pass


def _money(offer) -> int:
    return int(Decimal(offer.discountedPrice) * 100)


def _ceil(value: Fraction) -> int:
    return -(-value.numerator // value.denominator)


def _key(state):
    return (state.index, str(state.store), tuple(sorted(state.packages.items(), key=lambda row: str(row[0]))),
            tuple(sorted(state.supply.items(), key=lambda row: (str(row[0][0]), row[0][1]))))


def _goal_order(state):
    return state.cost, str(state.store), tuple((str(key), value) for key, value in sorted(state.packages.items(), key=lambda row: str(row[0])))


def search_basket(graph: KnowledgeGraph, derivation: Derivation, budget_cents: int,
                  constraints: Constraints = Constraints(), pantry: dict[tuple[UUID, str], Fraction] | None = None,
                  method: str = "branch_and_bound", limits: Limits = Limits(), consents=(), _diagnose_shortfall=True) -> BasketResult:
    """Minimize purchase cost for one already-derived recipe.

    Initial state: confirmed usable pantry, no purchases, next requirement zero.
    Action: select an allowed ingredient and acquire enough whole packages at one
    fixed store. Goal: all requirements allocated within budget/stock. New package
    leftovers can satisfy later requirements exactly once. A* uses h=0, with
    nonnegative authoritative package prices and state reopening; branch-and-bound
    prunes only costs already above an incumbent. Capped runs never claim optimality.
    """
    started = time.perf_counter()
    if method not in {"exhaustive", "greedy", "astar", "branch_and_bound"}:
        raise ValueError("Unknown search method")
    if type(budget_cents) is not int or budget_cents < 0 or budget_cents > 999999999999:
        raise ValueError("Budget must be bounded integer MYR cents")
    if derivation.recipe not in graph.recipes:
        raise ValueError("Derivation does not belong to this knowledge snapshot")
    pantry = dict(pantry or {})
    for (ingredient, unit), quantity in pantry.items():
        if ingredient not in graph.ingredients or unit not in {"G", "ML", "EACH"} or not isinstance(quantity, Fraction) or quantity < 0:
            raise ValueError("Pantry must contain validated canonical exact quantities")
    if derivation.outcome != "KNOWLEDGE_READY":
        return BasketResult(derivation.outcome, method, None, (), None, (), (), 0, 0,
                            time.perf_counter() - started, True, False, "Symbolic derivation is not ready")
    _verify_derivation(graph, derivation, constraints, consents)
    return _search(graph, derivation.requirements, budget_cents, constraints, pantry, method,
                   limits, started, _diagnose_shortfall)


def search_schedule(graph: KnowledgeGraph, days: tuple[Derivation, ...], budget_cents: int,
                    constraints: Constraints, pantry, limits: Limits, consents=(), previous_lines=None):
    """Search conserved purchases for prevalidated, horizon-eligible sources."""
    started = time.perf_counter()
    if len(days) not in (2, 3) or type(budget_cents) is not int or not 0 <= budget_cents <= 999999999999:
        raise ValueError("Invalid planning horizon or budget")
    requirements = tuple(requirement for day in days
                         for requirement in _verify_derivation(graph, day, constraints, consents).requirements)
    day_sizes = tuple(len(day.requirements) for day in days)
    return _search(graph, requirements, budget_cents, constraints, pantry, "branch_and_bound",
                   limits, started, False, previous_lines, day_sizes)


def _verify_derivation(graph, derivation, constraints, consents):
    verified = graph.derive(derivation.recipe, derivation.servings, constraints, consents)
    if verified.outcome != "KNOWLEDGE_READY" or verified.requirements != derivation.requirements:
        raise ValueError("Derivation does not match current rules/constraints/confirmed substitutions")
    # Never accept an injected requirement/quantity just because its outcome says ready.
    recipe = graph.recipes[derivation.recipe]
    if len(derivation.requirements) != len(recipe.ingredients) or type(derivation.servings) is not int or not 1 <= derivation.servings <= 100:
        raise ValueError("Invalid derived recipe shape")
    for original, derived in zip(recipe.ingredients, derivation.requirements, strict=True):
        if original.ingredientId != derived.original_ingredient or not derived.options:
            raise ValueError("Invalid derived ingredient")
        expected = Fraction(original.quantity) * Fraction(derivation.servings, recipe.baseServings)
        for option in derived.options:
            if option.ingredient not in graph.ingredients or option.unit != original.unit or option.quantity <= 0:
                raise ValueError("Invalid requirement option")
            if option.method == "EXACT" and (option.ingredient != original.ingredientId or option.quantity != expected):
                raise ValueError("Exact requirement differs from authoritative recipe")
            if option.method == "SUBSTITUTION":
                rule = next((item for item in graph.snapshot.substitutions if item.ingredientId == original.ingredientId
                             and item.replacementId == option.ingredient and item.unit == option.unit), None)
                if rule is None or option.quantity != expected * Fraction(rule.ratio):
                    raise ValueError("Unsupported substitution requirement")
            elif option.method != "EXACT":
                raise ValueError("Unknown requirement method")
            if graph.decision(graph.safety_evidence("ingredient", option.ingredient, constraints)) != "PASS":
                raise ValueError("Derivation does not satisfy current ingredient constraints")
    if constraints.maximum_minutes is not None and recipe.preparationMinutes > constraints.maximum_minutes:
        raise ValueError("Derivation does not satisfy current time constraint")
    return verified


def _search(graph, requirements, budget_cents, constraints, pantry, method, limits, started,
            diagnose_shortfall, previous_lines=None, day_sizes=()):
    def goal_order(state):
        order = _goal_order(state)
        if previous_lines is None:
            return order
        edits = sum(abs(state.packages.get(key, 0) - previous_lines.get(key, 0))
                    for key in state.packages.keys() | previous_lines.keys())
        return edits, *order

    expanded = package_states = 0
    best = None
    limitation = None
    saw_unknown = any(offer.ingredientId is None for offer in graph.snapshot.listings)
    offers_by_key = {}
    for offer in graph.snapshot.listings:
        if offer.ingredientId is not None:
            evidence = graph.validate_candidate(offer.ingredientId, offer.id, constraints)
            decision = graph.decision(evidence)
            saw_unknown |= decision == "UNKNOWN"
            if decision == "PASS":
                offers_by_key.setdefault((offer.storeId, offer.ingredientId, offer.packageUnit), []).append(offer)
    for offers in offers_by_key.values():
        offers.sort(key=lambda offer: (Fraction(_money(offer), 1) / Fraction(offer.packageQuantity), str(offer.id)))

    def guard(frontier_size=0):
        if expanded + package_states >= limits.maximum_states:
            raise _BoundReached("state limit")
        if frontier_size > limits.maximum_frontier:
            raise _BoundReached("frontier limit")
        if time.perf_counter() - started >= limits.maximum_seconds:
            raise _BoundReached("time limit")

    def acquire(state, option, greedy=False):
        nonlocal package_states
        key = option.ingredient, option.unit
        available = state.supply.get(key, Fraction(0))
        missing = max(Fraction(0), option.quantity - available)
        offers = offers_by_key.get((state.store, *key), [])
        if len(offers) > limits.maximum_offers_per_ingredient:
            raise _BoundReached("offer candidate limit")
        if not missing:
            yield {}, Fraction(0)
            return
        if not offers:
            return
        if greedy:
            packages = {}
            supplied = Fraction(0)
            for offer in offers:
                guard()
                package_states += 1
                count_needed = min(offer.availablePackages - state.packages.get(offer.id, 0), _ceil((missing - supplied) / Fraction(offer.packageQuantity)))
                if count_needed > 0:
                    packages[offer.id] = count_needed
                    supplied += count_needed * Fraction(offer.packageQuantity)
                if supplied >= missing:
                    yield packages, supplied
                    return
            return
        # Iterative depth-first enumeration; do not recursively traverse up to 1000 offers.
        stack = [(0, Fraction(0), {})]
        while stack:
            guard(len(stack))
            index, supplied, packages = stack.pop()
            package_states += 1
            if supplied >= missing:
                yield packages, supplied
                continue
            if index >= len(offers):
                continue
            offer = offers[index]
            maximum = min(offer.availablePackages - state.packages.get(offer.id, 0), _ceil((missing - supplied) / Fraction(offer.packageQuantity)))
            # Buying beyond this need cannot help: same-price stock may be bought
            # in a later action; availability only decreases by our own purchases.
            for amount in range(maximum + 1):
                guard(len(stack))
                updated = dict(packages)
                if amount:
                    updated[offer.id] = amount
                stack.append((index + 1, supplied + amount * Fraction(offer.packageQuantity), updated))

    def children(state):
        required = requirements[state.index]
        for option in sorted(required.options, key=lambda item: (str(item.ingredient), item.method)):
            for added, supplied in acquire(state, option, method == "greedy"):
                packages = dict(state.packages)
                cost = state.cost
                for listing, amount in added.items():
                    packages[listing] = packages.get(listing, 0) + amount
                    cost += amount * _money(graph.offers[listing])
                if cost > budget_cents:
                    continue
                supply = dict(state.supply)
                key = option.ingredient, option.unit
                supply[key] = supply.get(key, Fraction(0)) + supplied - option.quantity
                allocation = Allocation(required.original_ingredient, option.ingredient, option.quantity, option.unit, option.method)
                yield _State(state.index + 1, state.store, cost, packages, supply, (*state.allocations, allocation))

    roots = [_State(0, store, 0, {}, dict(pantry), ()) for store in [None, *sorted({o.storeId for o in graph.snapshot.listings}, key=str)]]
    frontier, sequence, visited = [], count(), {}

    def push(state):
        guard(len(frontier))
        if method == "astar":
            heapq.heappush(frontier, (state.cost, next(sequence), state))  # admissible h=0
        else:
            frontier.append(state)

    try:
        for state in reversed(roots):
            push(state)
        while frontier:
            guard(len(frontier))
            state = heapq.heappop(frontier)[2] if method == "astar" else frontier.pop()
            expanded += 1
            if method != "exhaustive":
                key = _key(state)
                if constraints.required:
                    key += (tuple(item.ingredient for item in state.allocations),)
                previous = visited.get(key)
                if previous is not None and previous <= state.cost:
                    continue
                visited[key] = state.cost
            if method == "branch_and_bound" and previous_lines is None and best and state.cost > best.cost:
                continue
            if state.index == len(requirements):
                offset = 0
                missed = False
                for size in day_sizes or (len(requirements),):
                    missed |= not constraints.required <= {item.ingredient
                                                           for item in state.allocations[offset:offset + size]}
                    offset += size
                if missed:
                    continue
                if best is None or goal_order(state) < goal_order(best):
                    best = state
                if method == "astar":
                    # Global frontier includes every store root; uniform-cost first
                    # goal has minimum purchase cost under the stated finite model.
                    break
                continue
            if method == "greedy":
                candidates = list(children(state))
                if candidates:
                    push(min(candidates, key=_goal_order))
            else:
                for child in children(state):
                    push(child)
    except _BoundReached as error:
        limitation = str(error)
    complete = limitation is None
    if best is None:
        outcome = "INCOMPLETE" if not complete else "NEEDS_CLARIFICATION" if saw_unknown else "NO_RESULT" if method == "greedy" else "NO_FEASIBLE_BASKET"
        shortfall = None
        # Diagnostic only: retain the original NO_FEASIBLE_BASKET outcome and never
        # return an over-budget basket. An exact min-cost run uses only the remaining
        # state/time allowance and identical stock/safety/consent constraints.
        if outcome == "NO_FEASIBLE_BASKET" and diagnose_shortfall:
            remaining_states = limits.maximum_states - expanded - package_states
            remaining_seconds = limits.maximum_seconds - (time.perf_counter() - started)
            if remaining_states > 0 and remaining_seconds > 0:
                diagnostic = _search(graph, requirements, 999999999999, constraints, pantry, "astar",
                    Limits(remaining_states, limits.maximum_frontier, remaining_seconds,
                           limits.maximum_offers_per_ingredient), time.perf_counter(), False)
                expanded += diagnostic.expanded_states
                package_states += diagnostic.package_states
                if diagnostic.complete and diagnostic.optimal and diagnostic.cost_cents is not None:
                    shortfall = max(0, diagnostic.cost_cents - budget_cents)
        return BasketResult(outcome, method, None, (), None, (), (), expanded, package_states,
            time.perf_counter() - started, complete, False, limitation, shortfall)
    totals = {}
    for allocation in best.allocations:
        key = allocation.ingredient, allocation.unit
        totals[key] = totals.get(key, Fraction(0)) + allocation.quantity
    purchases = {}
    for listing, amount in best.packages.items():
        offer = graph.offers[listing]
        key = offer.ingredientId, offer.packageUnit
        purchases[key] = purchases.get(key, Fraction(0)) + amount * Fraction(offer.packageQuantity)
    balances = tuple(Balance(key[0], key[1], pantry.get(key, Fraction(0)), purchases.get(key, Fraction(0)), totals.get(key, Fraction(0)),
                     pantry.get(key, Fraction(0)) + purchases.get(key, Fraction(0)) - totals.get(key, Fraction(0)))
                     for key in sorted(pantry.keys() | purchases.keys() | totals.keys(), key=lambda item: (str(item[0]), item[1])))
    result = BasketResult("FOUND" if complete else "INCOMPLETE", method, best.store if best.packages else None,
        tuple(sorted(best.packages.items(), key=lambda item: str(item[0]))), best.cost, best.allocations, balances,
        expanded, package_states, time.perf_counter() - started, complete,
        complete and method != "greedy" and previous_lines is None, limitation)
    _validate_allocations(graph, requirements, result, budget_cents, constraints, pantry)
    return result


def validate_basket(graph, derivation, result, budget_cents, constraints=Constraints(), pantry=None):
    """Independent returned-basket arithmetic/reference/stock/conservation audit."""
    return _validate_allocations(graph, derivation.requirements, result, budget_cents, constraints, pantry)


def _validate_allocations(graph, requirements, result, budget_cents, constraints, pantry):
    pantry = pantry or {}
    if result.cost_cents is None or len(result.allocations) != len(requirements):
        raise ValueError("Missing complete allocation")
    stores, cost, supply = set(), 0, dict(pantry)
    purchased, consumed = {}, {}
    if len({key for key, _ in result.lines}) != len(result.lines):
        raise ValueError("Repeated purchase line")
    for listing, amount in result.lines:
        offer = graph.offers.get(listing)
        if offer is None or type(amount) is not int or not 1 <= amount <= offer.availablePackages:
            raise ValueError("Invalid listing/package count")
        if graph.decision(graph.validate_candidate(offer.ingredientId, listing, constraints)) != "PASS":
            raise ValueError("Invalid candidate constraints")
        stores.add(offer.storeId)
        cost += amount * _money(offer)
        key = offer.ingredientId, offer.packageUnit
        provided = amount * Fraction(offer.packageQuantity)
        supply[key] = supply.get(key, Fraction(0)) + provided
        purchased[key] = purchased.get(key, Fraction(0)) + provided
    if len(stores) > 1 or (stores and result.store not in stores) or (not stores and result.store is not None):
        raise ValueError("Single-store invariant violated")
    if cost != result.cost_cents or cost > budget_cents:
        raise ValueError("Budget/price invariant violated")
    for required, allocation in zip(requirements, result.allocations, strict=True):
        if allocation.original != required.original_ingredient or not any(
            (allocation.ingredient, allocation.quantity, allocation.unit, allocation.method) == (o.ingredient, o.quantity, o.unit, o.method)
            for o in required.options):
            raise ValueError("Allocation is not a validated requirement option")
        key = allocation.ingredient, allocation.unit
        supply[key] = supply.get(key, Fraction(0)) - allocation.quantity
        consumed[key] = consumed.get(key, Fraction(0)) + allocation.quantity
        if supply[key] < 0:
            raise ValueError("Ingredient conservation violated")
    if not constraints.required <= {item.ingredient for item in result.allocations}:
        raise ValueError("Mandatory ingredient is missing")
    if len({(b.ingredient, b.unit) for b in result.balances}) != len(result.balances):
        raise ValueError("Repeated balance")
    if {(b.ingredient, b.unit) for b in result.balances} != supply.keys():
        raise ValueError("Missing ingredient balance")
    for balance in result.balances:
        key = balance.ingredient, balance.unit
        if balance.pantry != pantry.get((balance.ingredient, balance.unit), Fraction(0)) or balance.leftover != supply.get((balance.ingredient, balance.unit), Fraction(0)):
            raise ValueError("Balance disagrees with recomputed supply")
        if balance.purchased != purchased.get(key, Fraction(0)) or balance.consumed != consumed.get(key, Fraction(0)):
            raise ValueError("Balance disagrees with actual purchases/requirements")
        if balance.pantry + balance.purchased != balance.consumed + balance.leftover:
            raise ValueError("Balance conservation violated")
    return True
