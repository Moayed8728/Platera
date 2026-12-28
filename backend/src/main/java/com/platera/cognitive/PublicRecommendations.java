package com.platera.cognitive;

import com.platera.integration.CatalogSnapshotAssembler;
import java.math.BigDecimal;
import java.time.Clock;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.TransactionException;

@Service
public class PublicRecommendations {
    private final CatalogSnapshotAssembler snapshots;
    private final RecommendationClient cognitive;
    private final Clock clock;

    public PublicRecommendations(CatalogSnapshotAssembler snapshots, RecommendationClient cognitive, Clock clock) {
        this.snapshots = snapshots;
        this.cognitive = cognitive;
        this.clock = clock;
    }

    RecommendationClient.Result recommend(String text, boolean hasConfirmedInputs) {
        return evaluate(text, hasConfirmedInputs, Map.of(), List.of(), () -> true, false).result();
    }

    Assessment evaluate(String text, boolean hasConfirmedInputs, Map<UUID, Integer> weights,
                        List<RecommendationClient.PantryAmount> pantry, java.util.function.BooleanSupplier stillCurrent) {
        return evaluate(text, hasConfirmedInputs, weights, pantry, stillCurrent, true);
    }

    private Assessment evaluate(String text, boolean hasConfirmedInputs, Map<UUID, Integer> weights,
                                List<RecommendationClient.PantryAmount> pantry, java.util.function.BooleanSupplier stillCurrent,
                                boolean extended) {
        UUID snapshotId = UUID.randomUUID();
        var ingredientSnapshot = extended && !hasConfirmedInputs && RecommendationIntentV2.needsKnowledge(text)
                ? takeSnapshot(text) : null;
        var confirmed = extended ? RecommendationIntentV2.parse(text, ingredientSnapshot == null ? List.of() : ingredientSnapshot.ingredients())
                : RecommendationIntent.parse(text);
        if (hasConfirmedInputs || confirmed.isEmpty()) {
            var reason = clarification(text, hasConfirmedInputs, extended);
            var parsed = new RecommendationClient.Parsed(RecommendationClient.AllergyState.UNRESOLVED, null, null,
                    List.of(), List.of(), List.of(), List.of());
            return new Assessment(new RecommendationClient.Result(2, snapshotId, "java-recommendation-admission-v1",
                    null, null, null, RecommendationClient.Outcome.NEEDS_CLARIFICATION, parsed, List.of(reason), List.of()), null);
        }
        var constraints = confirmed.orElseThrow();
        var original = ingredientSnapshot == null ? takeSnapshot(text) : ingredientSnapshot;
        var known = original.ingredients().stream().map(CognitiveSnapshot.Ingredient::id).collect(Collectors.toSet());
        var applicable = weights.entrySet().stream().filter(weight -> known.contains(weight.getKey()))
                .collect(Collectors.toUnmodifiableMap(Map.Entry::getKey, Map.Entry::getValue));
        var result = applicable.isEmpty() && pantry.isEmpty() ? cognitive.recommend(original, snapshotId, constraints)
                : cognitive.recommend(original, snapshotId, constraints, applicable, pantry);
        if (result.outcome() != RecommendationClient.Outcome.RECOMMENDED) return new Assessment(result, null);
        if (result.parsed().allergyStatement() != RecommendationClient.AllergyState.UNPROVIDED
                || !constraints.preferred().equals(java.util.Set.copyOf(result.parsed().preferredIngredientIds()))) {
            throw new RecommendationClient.Failure("INVALID_RESPONSE");
        }

        var current = takeSnapshot(text);
        if (stillCurrent.getAsBoolean() && unchangedFacts(original, current, result)) {
            try {
                RecommendationClient.verify(current, snapshotId, constraints, result, pantry);
                return new Assessment(result, current);
            } catch (RecommendationClient.Failure stale) {
                // The same response passed validation against the original snapshot.
            }
        }
        return new Assessment(new RecommendationClient.Result(2, snapshotId, result.ruleVersion(),
                result.modelVersion(), null, null, RecommendationClient.Outcome.INCOMPLETE, result.parsed(),
                List.of("SNAPSHOT_CHANGED"), List.of()), null);
    }

    private static String clarification(String text, boolean unverifiedInputs, boolean extended) {
        if (unverifiedInputs) return "CONFIRMED_INPUTS_NOT_SUPPORTED";
        if (!extended) return "REQUEST_REQUIRES_CLARIFICATION";
        var normalized = RequestLanguage.normalize(text).toLowerCase(java.util.Locale.ROOT);
        if (normalized.matches("(?s).*\\b(?:two|three|2|3)[ -]+days\\b.*")) return "USE_MEAL_PLAN_WORKFLOW";
        if (normalized.matches("(?s).*\\b(?:allerg(?:y|ies|ic)|seafood)\\b.*")) return "AUTHORITATIVE_EVIDENCE_REQUIRED";
        if (normalized.matches("(?s).*\\bpantry\\b.*")) return "CONFIRM_PANTRY_QUANTITIES";
        if (normalized.matches("(?s).*\\b(?:using|cook|without|must include|must use)\\b.*")) {
            return "CONFIRM_BUDGET_SERVINGS_AND_INGREDIENTS";
        }
        return "REQUEST_REQUIRES_CLARIFICATION";
    }

    private CognitiveSnapshot takeSnapshot(String text) {
        try {
            return snapshots.assemblePurchasable(clock.instant(), text);
        } catch (DataAccessException | TransactionException | IllegalArgumentException failure) {
            throw new RecommendationClient.Failure("SNAPSHOT_UNAVAILABLE");
        }
    }

    private static boolean unchangedFacts(CognitiveSnapshot original, CognitiveSnapshot current,
                                          RecommendationClient.Result result) {
        var priorOffers = original.listings().stream()
                .collect(Collectors.toMap(CognitiveSnapshot.Offer::id, Function.identity()));
        var currentOffers = current.listings().stream()
                .collect(Collectors.toMap(CognitiveSnapshot.Offer::id, Function.identity()));
        var priorRecipes = original.recipes().stream()
                .collect(Collectors.toMap(CognitiveSnapshot.Recipe::id, Function.identity()));
        var currentRecipes = current.recipes().stream()
                .collect(Collectors.toMap(CognitiveSnapshot.Recipe::id, Function.identity()));
        return result.results().stream().allMatch(candidate ->
                priorRecipes.get(candidate.recipeId()).equals(currentRecipes.get(candidate.recipeId()))
                && candidate.items().stream().allMatch(line ->
                        sameOffer(priorOffers.get(line.listingId()), currentOffers.get(line.listingId()))));
    }

    private static boolean sameOffer(CognitiveSnapshot.Offer before, CognitiveSnapshot.Offer after) {
        return after != null && before.storeId().equals(after.storeId()) && before.productId().equals(after.productId())
                && Objects.equals(before.ingredientId(), after.ingredientId())
                && before.packageUnit().equals(after.packageUnit())
                && new BigDecimal(before.packageQuantity()).compareTo(new BigDecimal(after.packageQuantity())) == 0
                && new BigDecimal(before.discountedPrice()).compareTo(new BigDecimal(after.discountedPrice())) == 0;
    }

    record Assessment(RecommendationClient.Result result, CognitiveSnapshot verifiedSnapshot) {}
}
