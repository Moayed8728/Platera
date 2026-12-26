"""Mamdani ranking of independently validated feasible baskets, with evidence."""

import math
from dataclasses import dataclass
from fractions import Fraction

from app.adaptation import PreferenceState
from app.knowledge import Constraints, Derivation, KnowledgeGraph
from app.search import BasketResult, validate_basket


INPUTS = ("affordability", "time_fit", "preferences", "coverage", "convenience", "surplus_use")
WEIGHTS = (0.30, 0.15, 0.20, 0.10, 0.10, 0.15)
VERSION = "mamdani-development-v1"


def membership(value: float, label: str) -> float:
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Membership input must be finite in [0,1]")
    if label == "low":  # trapezoid (0,0,.2,.5)
        return 1.0 if value <= 0.2 else max(0.0, (0.5 - value) / 0.3)
    if label == "medium":  # triangle (.2,.5,.8)
        return max(0.0, min((value - 0.2) / 0.3, (0.8 - value) / 0.3))
    if label == "high":  # trapezoid (.5,.8,1,1)
        return 1.0 if value >= 0.8 else max(0.0, (value - 0.5) / 0.3)
    raise ValueError("Unknown linguistic label")


# Fixed development rule base: medium/high unary evidence supplies a neutral
# floor; explicit low inputs penalize suitability; compound strong fits promote it.
RULES = tuple((f"F-{index}-{label}", ((name, label),), "low" if label == "low" else "medium")
              for index, name in enumerate(INPUTS) for label in ("low", "medium", "high")) + (
    ("F-AFFORDABLE-COVERED", (("affordability", "high"), ("coverage", "high")), "high"),
    ("F-QUICK-CONVENIENT", (("time_fit", "high"), ("convenience", "high")), "high"),
    ("F-PREFERRED-UTILIZED", (("preferences", "high"), ("surplus_use", "high")), "high"),
)


@dataclass(frozen=True)
class FuzzyEvaluation:
    score: float
    weighted_score: float
    memberships: tuple[tuple[str, str, float], ...]
    fired_rules: tuple[tuple[str, float], ...]
    version: str = VERSION


def fuzzy_evaluate(features: dict[str, float]) -> FuzzyEvaluation:
    if features.keys() != set(INPUTS) or any(type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= 1 for value in features.values()):
        raise ValueError("Exactly six finite normalized ranking features are required")
    memberships = {(name, label): membership(features[name], label) for name in INPUTS for label in ("low", "medium", "high")}
    activation = {"low": 0.0, "medium": 0.0, "high": 0.0}
    fired = []
    for rule_id, conditions, consequent in RULES:
        strength = min(memberships[name, label] for name, label in conditions)
        if strength > 0:
            fired.append((rule_id, strength))
            activation[consequent] = max(activation[consequent], strength)
    area = moment = 0.0
    # Max aggregation of clipped output sets; discrete centroid on a fixed grid.
    for point in range(101):
        value = point / 100
        degree = max(min(strength, membership(value, label)) for label, strength in activation.items())
        area += degree
        moment += value * degree
    if area <= 0:
        # Complete unary coverage makes this unreachable for valid inputs.
        raise ValueError("Fuzzy rule base produced no aggregation")
    weighted = 100 * sum(features[name] * weight for name, weight in zip(INPUTS, WEIGHTS, strict=True))
    return FuzzyEvaluation(100 * moment / area, weighted,
        tuple((name, label, value) for (name, label), value in memberships.items()), tuple(fired))


@dataclass(frozen=True)
class RankCandidate:
    identifier: str
    derivation: Derivation
    basket: BasketResult
    consents: tuple = ()


@dataclass(frozen=True)
class Ranked:
    identifier: str
    features: tuple[tuple[str, float], ...]
    evaluation: FuzzyEvaluation


@dataclass(frozen=True)
class Ranking:
    accepted: tuple[Ranked, ...]
    rejected: tuple[tuple[str, str], ...]


def rank_baskets(graph: KnowledgeGraph, candidates: tuple[RankCandidate, ...], budget_cents: int,
                 constraints: Constraints = Constraints(), pantry=None, preferred=frozenset(),
                 preferences: PreferenceState | None = None) -> Ranking:
    if type(budget_cents) is not int or budget_cents < 0 or len(candidates) > 100:
        raise ValueError("Invalid ranking budget or candidate count")
    if len({item.identifier for item in candidates}) != len(candidates) or any(not item.identifier or len(item.identifier) > 100 for item in candidates):
        raise ValueError("Ranking identifiers must be unique and bounded")
    if not preferred <= graph.ingredients.keys():
        raise ValueError("Unknown preferred ingredient")
    accepted, rejected = [], []
    pantry = pantry or {}
    for candidate in candidates:
        try:
            verified = graph.derive(candidate.derivation.recipe, candidate.derivation.servings, constraints, candidate.consents)
            if verified.outcome != "KNOWLEDGE_READY" or verified.requirements != candidate.derivation.requirements:
                raise ValueError("Current symbolic rules reject this derivation")
            if candidate.basket.outcome not in {"FOUND", "INCOMPLETE"}:
                raise ValueError("No complete feasible allocation to rank")
            validate_basket(graph, verified, candidate.basket, budget_cents, constraints, pantry)
        except ValueError as error:
            rejected.append((candidate.identifier, str(error)))
            continue
        recipe = graph.recipes[candidate.derivation.recipe]
        cost = candidate.basket.cost_cents
        selected = {item.ingredient for item in candidate.basket.allocations}
        used_keys = {(item.ingredient, item.unit) for item in candidate.basket.allocations}
        balances = [item for item in candidate.basket.balances if (item.ingredient, item.unit) in used_keys]
        coverage = sum(float(min(Fraction(1), item.pantry / item.consumed)) for item in balances) / len(balances)
        utilization = sum(float(item.consumed / (item.pantry + item.purchased)) for item in balances) / len(balances)
        preference_fit = len(preferred & selected) / len(preferred) if preferred else 0.5
        if preferences and preferences.weights:
            learned_fit = preferences.fit(frozenset(selected))
            preference_fit = (3 * preference_fit + learned_fit) / 4 if preferred else learned_fit
        features = {
            "affordability": 1 - cost / budget_cents if budget_cents else 1.0,
            "time_fit": max(0.0, 1 - recipe.preparationMinutes / (constraints.maximum_minutes or 60)),
            "preferences": preference_fit,
            "coverage": coverage,
            "convenience": 1 / (1 + sum(amount for _, amount in candidate.basket.lines)),
            "surplus_use": utilization,
        }
        accepted.append(Ranked(candidate.identifier, tuple(features.items()), fuzzy_evaluate(features)))
    return Ranking(tuple(sorted(accepted, key=lambda item: (
        -item.evaluation.score, -item.evaluation.weighted_score, item.identifier))), tuple(rejected))
