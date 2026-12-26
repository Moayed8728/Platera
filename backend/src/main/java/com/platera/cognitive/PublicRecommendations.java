package com.platera.cognitive;

import com.platera.integration.CatalogSnapshotAssembler;
import java.math.BigDecimal;
import java.time.Clock;
import java.util.List;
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
        return evaluate(text, hasConfirmedInputs).result();
    }

    Assessment evaluate(String text, boolean hasConfirmedInputs) {
        UUID snapshotId = UUID.randomUUID();
        var confirmed = RecommendationIntent.parse(text);
        if (hasConfirmedInputs || confirmed.isEmpty()) {
            var reason = hasConfirmedInputs ? "CONFIRMED_INPUTS_NOT_SUPPORTED" : "REQUEST_REQUIRES_CLARIFICATION";
            var parsed = new RecommendationClient.Parsed(RecommendationClient.AllergyState.UNRESOLVED, null, null,
                    List.of(), List.of(), List.of(), List.of());
            return new Assessment(new RecommendationClient.Result(2, snapshotId, "java-recommendation-admission-v1",
                    null, null, null, RecommendationClient.Outcome.NEEDS_CLARIFICATION, parsed, List.of(reason), List.of()), null);
        }
        var constraints = confirmed.orElseThrow();
        var original = takeSnapshot(text);
        var result = cognitive.recommend(original, snapshotId, constraints);
        if (result.outcome() != RecommendationClient.Outcome.RECOMMENDED) return new Assessment(result, null);
        if (result.parsed().allergyStatement() != RecommendationClient.AllergyState.UNPROVIDED
                || !result.parsed().preferredIngredientIds().isEmpty()) {
            throw new RecommendationClient.Failure("INVALID_RESPONSE");
        }

        var current = takeSnapshot(text);
        if (unchangedFacts(original, current, result)) {
            try {
                RecommendationClient.verify(current, snapshotId, constraints, result);
                return new Assessment(result, current);
            } catch (RecommendationClient.Failure stale) {
                // The same response passed validation against the original snapshot.
            }
        }
        return new Assessment(new RecommendationClient.Result(2, snapshotId, result.ruleVersion(),
                result.modelVersion(), null, null, RecommendationClient.Outcome.INCOMPLETE, result.parsed(),
                List.of("SNAPSHOT_CHANGED"), List.of()), null);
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
