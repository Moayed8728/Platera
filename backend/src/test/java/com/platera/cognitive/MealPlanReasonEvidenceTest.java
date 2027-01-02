package com.platera.cognitive;

import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;

class MealPlanReasonEvidenceTest {
    @Test
    void compositeSearchFailureDoesNotInventABudgetProblemAlongsideKnownStockLoss() {
        assertEquals(List.of("STOCK"), MealPlanController.reasons(
                List.of("OFFER_OR_STOCK_CHANGED", "NO_SCHEDULE_WITHIN_VALIDATED_STOCK_AND_BUDGET"), "UNVERIFIED_FACT"));
    }

    @Test
    void missingOfferCannotProveStockLossOrExpiryWithoutAuthoritativeEvidence() {
        assertEquals(List.of("UNVERIFIED_FACT"), MealPlanController.reasons(List.of("OFFER_UNAVAILABLE"), "STOCK"));
        assertEquals(List.of("EXPIRY"), MealPlanController.reasons(List.of("EXPIRY_OR_STORAGE_CHANGED"), "UNVERIFIED_FACT"));
        assertEquals(List.of("BUDGET"), MealPlanController.reasons(List.of("BUDGET_EXCEEDED"), "UNVERIFIED_FACT"));
    }

    @Test
    void verifiedExpiryExplainsAReplacementForTheSavedPurchase() {
        var evidence = MealPlanController.repairProblems(List.of("OFFER_UNAVAILABLE"),
                List.of("EXPIRY_OR_STORAGE_CHANGED"));
        assertEquals(List.of("EXPIRY"), MealPlanController.reasons(evidence, "UNVERIFIED_FACT"));
    }

    @Test
    void verifiedStockExplainsMissingIngredientsAndRetainsIndependentSafetyEvidence() {
        var evidence = MealPlanController.repairProblems(
                List.of("OFFER_UNAVAILABLE", "INGREDIENT_UNAVAILABLE", "ALLERGEN_UNVERIFIED"),
                List.of("OFFER_OR_STOCK_CHANGED"));
        assertEquals(List.of("STOCK", "ALLERGEN_UNVERIFIED"), MealPlanController.reasons(evidence, "UNVERIFIED_FACT"));
    }

    @Test
    void mixedEvidenceKeepsTheUnknownCauseAndNeverReinterpretsAnotherProblem() {
        var evidence = MealPlanController.repairProblems(List.of("INGREDIENT_UNAVAILABLE", "OFFER_UNAVAILABLE"),
                List.of("OFFER_OR_STOCK_CHANGED", "OFFER_UNAVAILABLE"));
        assertEquals(List.of("INGREDIENT_UNAVAILABLE", "STOCK", "UNVERIFIED_FACT"),
                MealPlanController.reasons(evidence, "UNVERIFIED_FACT"));
        assertEquals(List.of("STORAGE_UNVERIFIED"), MealPlanController.repairProblems(List.of("STORAGE_UNVERIFIED"),
                List.of("EXPIRY_OR_STORAGE_CHANGED")));
    }
}
