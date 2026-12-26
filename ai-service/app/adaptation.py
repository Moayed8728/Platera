"""Bounded preference policy for Java-validated, consented feedback."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID


VERSION = "ingredient-increment-v1"
WEIGHT_LIMIT = 5


@dataclass(frozen=True)
class PreferenceState:
    weights: tuple[tuple[UUID, int], ...] = ()

    def __post_init__(self):
        if (len(self.weights) > 500 or len({key for key, _ in self.weights}) != len(self.weights)
                or any(not isinstance(key, UUID) or type(weight) is not int or abs(weight) > WEIGHT_LIMIT
                       for key, weight in self.weights)):
            raise ValueError("Invalid bounded preference state")

    def fit(self, ingredients: frozenset[UUID]) -> float:
        if not ingredients:
            return 0.5
        weights = dict(self.weights)
        return 0.5 + sum(weights.get(key, 0) for key in ingredients) / (2 * WEIGHT_LIMIT * len(ingredients))


def learn(state: PreferenceState, event: Literal["ACCEPT", "REJECT", "CORRECT"],
          ingredients: frozenset[UUID], known: frozenset[UUID], *, consent: bool,
          correction: UUID | None = None) -> PreferenceState:
    """Apply one event after Java has validated receipt, consent generation and replay."""
    if not consent:
        raise ValueError("Explicit consent is required")
    if (event not in {"ACCEPT", "REJECT", "CORRECT"} or not ingredients or not ingredients <= known
            or len(known) > 500 or (event == "CORRECT") != (correction is not None)
            or (correction is not None and (correction not in known or correction in ingredients))):
        raise ValueError("Feedback requires bounded canonical evidence")
    weights = {key: weight for key, weight in state.weights if key in known}
    updates = {key: 1 if event == "ACCEPT" else -1 for key in ingredients}
    if correction is not None:
        updates[correction] = 1
    for key, reward in updates.items():
        weights[key] = min(WEIGHT_LIMIT, max(-WEIGHT_LIMIT, weights.get(key, 0) + reward))
    return PreferenceState(tuple(sorted((key, weight) for key, weight in weights.items() if weight)))
