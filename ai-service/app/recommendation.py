"""Recommendation orchestration over a Java-owned, authenticated snapshot."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from time import monotonic
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints, field_validator

from app.adaptation import PreferenceState
from app.knowledge import Constraints, KnowledgeGraph, SafetyFact, SubstitutionConsent
from app.ranking import RankCandidate, rank_baskets
from app.search import Limits, search_basket
from app.snapshot import Amount, Money, Note, PositiveCount, Quantity, Snapshot, Timestamp, Unit, WireModel
from app.understanding import UnderstoodRequest
from app.understanding_v3 import understand_request


class ReviewedSafetyFact(WireModel):
    kind: Literal["ingredient", "product"]
    subjectId: UUID
    source: Note
    reviewedAt: Timestamp
    metadataVersion: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    dietsSupported: list[str] = Field(max_length=50)
    dietsBlocked: list[str] = Field(max_length=50)
    completeAllergens: Annotated[list[str], Field(max_length=50)] | None

    def to_fact(self, reference_time):
        tags = [self.dietsSupported, self.dietsBlocked, self.completeAllergens or []]
        if self.reviewedAt > reference_time or any(len(set(group)) != len(group) for group in tags):
            raise ValueError("Invalid safety evidence")
        return SafetyFact(self.kind, self.subjectId, self.source, frozenset(tags[0]), frozenset(tags[1]),
                          None if self.completeAllergens is None else frozenset(tags[2]))


class ConfirmedSubstitution(WireModel):
    recipeId: UUID
    ingredientId: UUID
    replacementId: UUID
    condition: Note
    snapshotId: UUID
    confirmed: Literal[True]


class ConfirmedInputs(WireModel):
    pantry: list[Amount] = Field(default_factory=list, max_length=100)
    substitutions: list[ConfirmedSubstitution] = Field(default_factory=list, max_length=50)


class RecommendationSnapshot(Snapshot):
    text: Annotated[str, StringConstraints(strict=True, min_length=1, max_length=500)]
    contractVersion: Literal[2]
    snapshotId: UUID
    safetyFacts: list[ReviewedSafetyFact] = Field(max_length=1500)
    confirmedInputs: ConfirmedInputs = Field(default_factory=ConfirmedInputs)
    preferences: dict[UUID, Annotated[int, Field(strict=True, ge=-5, le=5)]] = Field(
        default_factory=dict, max_length=500)

    @field_validator("text")
    @classmethod
    def require_nonblank_text(cls, value):
        if not value.strip():
            raise ValueError("Recommendation text must be nonblank")
        return value


class Observation(WireModel):
    field: str
    strength: Literal["HARD", "SOFT"]
    origin: Literal["TEXT"] = "TEXT"
    span: tuple[int, int]


class Parsed(WireModel):
    allergyStatement: Literal["UNPROVIDED", "USER_STATED_NONE", "REPORTED", "UNRESOLVED", "CONFLICT"]
    observations: list[Observation] = Field(max_length=100)
    budget: Money | None = None
    servings: PositiveCount | None = None
    requiredIngredientIds: list[UUID]
    preferredIngredientIds: list[UUID]
    excludedIngredientIds: list[UUID]


class Line(WireModel):
    listingId: UUID
    packages: Annotated[PositiveCount, Field(le=2147483647)]


class AllocationEvidence(WireModel):
    ingredientId: UUID
    listingId: UUID
    suppliedQuantity: Quantity
    unit: Unit
    method: Literal["EXACT", "SUBSTITUTION"]


class Recommendation(WireModel):
    recipeId: UUID
    storeId: UUID
    items: list[Line]
    total: Money
    explanation: str


class RecommendationV2(Recommendation):
    requiresConfirmation: Literal[True] = True
    allocationEvidence: list[AllocationEvidence]


class LegacyCandidate(Recommendation):
    evidence: list[AllocationEvidence]


class LegacyResult(WireModel):
    outcome: Literal["RECOMMENDED", "NEEDS_CLARIFICATION", "NO_FEASIBLE_RECIPE"]
    parsed: dict
    candidates: list[LegacyCandidate]


class RecommendationResult(WireModel):
    contractVersion: Literal[2] = 2
    snapshotId: UUID
    ruleVersion: str = "en-ms-grammar-v3-dev1+symbolic-search-mamdani-v2"
    outcome: Literal["RECOMMENDED", "NEEDS_CLARIFICATION", "NO_FEASIBLE_RECIPE", "INCOMPLETE"]
    parsed: Parsed
    clarifications: list[str] = Field(max_length=25)
    results: list[RecommendationV2] = Field(max_length=10)


def _confirmed(snapshot, graph):
    pantry, consents = {}, []
    if not isinstance(snapshot, RecommendationSnapshot):
        return pantry, ()
    for item in snapshot.confirmedInputs.pantry:
        key = item.ingredientId, item.unit
        if item.ingredientId not in graph.ingredients or key in pantry:
            raise ValueError("Unknown or duplicate confirmed pantry amount")
        pantry[key] = Fraction(item.quantity)
    for item in snapshot.confirmedInputs.substitutions:
        if item.snapshotId != snapshot.snapshotId or item.recipeId not in graph.recipes:
            raise ValueError("Substitution confirmation does not belong to this snapshot")
        recipe = graph.recipes[item.recipeId]
        if not any(rule.ingredientId == item.ingredientId and rule.replacementId == item.replacementId
                   and rule.condition == item.condition
                   and any(amount.ingredientId == item.ingredientId and amount.unit == rule.unit
                           for amount in recipe.ingredients) for rule in graph.snapshot.substitutions):
            raise ValueError("Unknown substitution confirmation")
        consents.append(SubstitutionConsent(item.recipeId, item.ingredientId, item.replacementId,
                                            item.condition, True, True))
    return pantry, tuple(consents)


def compute_recommendations(snapshot: RecommendationSnapshot | Snapshot,
                            interpretation: UnderstoodRequest | None = None) -> RecommendationResult | LegacyResult:
    """Run bounded extraction, symbolic rules, search and fuzzy ranking without writes."""
    deadline = monotonic() + 0.9
    v2 = isinstance(snapshot, RecommendationSnapshot)
    facts = tuple(item.to_fact(snapshot.referenceTime) for item in snapshot.safetyFacts) if v2 else ()
    graph = KnowledgeGraph(Snapshot.model_validate(snapshot.model_dump(
        mode="json", include=set(Snapshot.model_fields))), facts)
    pantry, consents = _confirmed(snapshot, graph)
    request = interpretation if interpretation is not None else understand_request(snapshot.text, graph.snapshot.ingredients)

    def resolve(names):
        return sorted({graph.resolve(name) for name in names} - {None})

    required, preferred, excluded = (resolve(names) for names in
        (request.required_ingredients, request.preferred_ingredients, request.excluded_ingredients))
    parsed = Parsed(allergyStatement=request.allergy_statement, budget=request.budget, servings=request.servings,
                    requiredIngredientIds=required, preferredIngredientIds=preferred, excludedIngredientIds=excluded,
                    observations=[Observation(field=item.field, strength=item.strength, span=(item.start, item.end))
                                  for item in request.evidence[:100]])

    def finish(outcome, reasons=(), results=()):
        if v2:
            return RecommendationResult(snapshotId=snapshot.snapshotId, outcome=outcome, parsed=parsed,
                                        clarifications=list(reasons)[:25], results=list(results))
        return LegacyResult(
            outcome="NEEDS_CLARIFICATION" if outcome == "INCOMPLETE" else outcome,
            parsed={key: value for key, value in {
                "budget": request.budget, "servings": request.servings, "exclusions": request.excluded_ingredients,
                "preferences": request.preferred_ingredients, "dietaryRestrictions": request.dietary_requirements,
            }.items() if value is not None},
            candidates=[LegacyCandidate(**result.model_dump(exclude={"requiresConfirmation", "allocationEvidence"}),
                                        evidence=result.allocationEvidence) for result in results],
        )

    if request.outcome != "PARSED":
        return finish("NEEDS_CLARIFICATION", [f"{item.field}.{item.reason}" for item in request.clarifications])
    if len(request.evidence) > 100:
        return finish("INCOMPLETE", ["OBSERVATION_LIMIT"])
    if request.planning_days not in (None, 1):
        return finish("NEEDS_CLARIFICATION", ["USE_MEAL_PLAN_WORKFLOW"])
    if any(not item.quantity or not item.unit or pantry.get((graph.resolve(item.ingredient), item.unit))
           != Fraction(item.quantity) for item in request.pantry):
        return finish("NEEDS_CLARIFICATION", ["CONFIRM_PANTRY_QUANTITIES"])

    restrictions = Constraints(excluded=frozenset(excluded) | frozenset(resolve(request.allergies)),
                               required=frozenset(required), diets=frozenset(request.dietary_requirements),
                               allergies=frozenset(request.allergies), maximum_minutes=request.preparation_minutes)
    # Ingredient-level declarations cannot establish product-level allergen status for household lots.
    if pantry and (restrictions.allergies or restrictions.diets):
        return finish("NEEDS_CLARIFICATION", ["PANTRY_SAFETY_EVIDENCE_REQUIRED"])
    budget = int(Decimal(request.budget) * 100)
    candidates = {}
    unknown = limited = pantry_only = False
    for discovery in graph.reverse_discover(frozenset(i for i, _ in pantry)):
        remaining = deadline - monotonic()
        if remaining <= 0 or len(candidates) >= 100:
            limited = True
            break
        derivation = graph.derive(discovery.recipe, request.servings, restrictions, consents)
        if derivation.outcome != "KNOWLEDGE_READY":
            unknown |= derivation.outcome == "NEEDS_CLARIFICATION"
            continue
        basket = search_basket(graph, derivation, budget, restrictions, pantry, consents=consents,
                               limits=replace(Limits(), maximum_seconds=remaining), _diagnose_shortfall=False)
        limited |= not basket.complete
        unknown |= basket.outcome == "NEEDS_CLARIFICATION"
        if basket.cost_cents is None:
            continue
        if not basket.lines:
            pantry_only = True
            continue
        candidate = RankCandidate(str(discovery.recipe), derivation, basket, consents)
        candidates[candidate.identifier] = candidate

    learning = PreferenceState(tuple(snapshot.preferences.items())) if v2 and snapshot.preferences else None
    if learning and not set(snapshot.preferences) <= graph.ingredients.keys():
        raise ValueError("Unknown learned ingredient")
    ranking = rank_baskets(graph, tuple(candidates.values()), budget, restrictions, pantry, frozenset(preferred), learning)
    results = []
    for ranked in ranking.accepted[:request.meal_count or 3]:
        candidate = candidates[ranked.identifier]
        basket = candidate.basket
        evidence = []
        for listing, packages in basket.lines:
            offer = graph.offers[listing]
            supplied = Decimal(offer.packageQuantity) * packages
            if supplied >= 1_000_000_000:
                break
            method = "SUBSTITUTION" if any(row.ingredient == offer.ingredientId and row.method == "SUBSTITUTION"
                                           for row in basket.allocations) else "EXACT"
            evidence.append(AllocationEvidence(ingredientId=offer.ingredientId, listingId=listing,
                                               suppliedQuantity=format(supplied, "f"), unit=offer.packageUnit,
                                               method=method))
        if len(evidence) != len(basket.lines) or len(evidence) > 100:
            limited = True
            continue
        cost = Decimal(basket.cost_cents) / 100
        used_pantry = sum(balance.pantry > 0 and balance.consumed > 0 for balance in basket.balances)
        remaining = Decimal(request.budget) - cost
        recipe = graph.recipes[candidate.derivation.recipe]
        source = "request preferences and saved feedback" if preferred and learning and learning.weights else (
            "request preferences" if preferred else "saved ingredient feedback" if learning and learning.weights else "neutral defaults")
        preference_note = f"Preference fit is {dict(ranked.features)['preferences'] * 100:.0f}/100 from {source}. "
        explanation = (f"This basket costs RM{cost:.2f}, leaving RM{remaining:.2f} of your budget. "
                       f"The recipe estimates {recipe.preparationMinutes} minutes of preparation. "
                       f"It uses {used_pantry} confirmed pantry ingredient/unit combinations. Packages cover the rest. "
                       + preference_note + f"Its computed ranking score is {ranked.evaluation.score:.1f}/100. "
                       "Checkout rechecks current prices and stock.")
        if not basket.complete:
            explanation += " Bounded search found this feasible option."
        results.append(RecommendationV2(recipeId=candidate.derivation.recipe, storeId=basket.store,
                         items=[Line(listingId=key, packages=count) for key, count in basket.lines],
                         total=f"{cost:.2f}", explanation=explanation, allocationEvidence=evidence))
    if results:
        return finish("RECOMMENDED", results=results)
    if limited or pantry_only or ranking.rejected:
        return finish("INCOMPLETE", ["PANTRY_ONLY_OUTSIDE_BASKET_CONTRACT" if pantry_only else "COMPUTATION_LIMIT"])
    if unknown:
        return finish("NEEDS_CLARIFICATION", ["AUTHORITATIVE_EVIDENCE_REQUIRED"])
    return finish("NO_FEASIBLE_RECIPE")
