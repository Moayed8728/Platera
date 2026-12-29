package com.platera.cognitive;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class RecommendationIntentV2Test {
    @ParameterizedTest
    @ValueSource(strings = {"chicken egg", "chicken stock", "chicken seasoning", "chicken sausage"})
    void genericMeatCannotResolveToOtherChickenProducts(String name) {
        var items = List.of(new CognitiveSnapshot.Ingredient(CHICKEN, name, List.of()), KNOWN.get(1));
        assertTrue(RecommendationIntentV2.parse("RM30 chicken and broccoli for two", items).isEmpty());
        assertTrue(RecommendationIntentV2.parse("RM30 ayam and broccoli for two", items).isEmpty());
        var aliased = List.of(new CognitiveSnapshot.Ingredient(CHICKEN, name, List.of("chicken", "ayam")), KNOWN.get(1));
        assertTrue(RecommendationIntentV2.parse("RM30 for two with chicken", aliased).isEmpty());
    }
    private static final UUID CHICKEN = new UUID(0, 1), BROCCOLI = new UUID(0, 2), CAULIFLOWER = new UUID(0, 3);
    private static final List<CognitiveSnapshot.Ingredient> KNOWN = List.of(
            new CognitiveSnapshot.Ingredient(CHICKEN, "chicken breast", List.of()),
            new CognitiveSnapshot.Ingredient(BROCCOLI, "broccoli", List.of()),
            new CognitiveSnapshot.Ingredient(CAULIFLOWER, "cauliflower", List.of()));

    @ParameterizedTest
    @ValueSource(strings = {"RM30 for two", "RM30.0 for two", "Budget RM30, 2 people", "30 ringgit untuk dua orang",
            "Need to feed two people, budget is RM30", "We are two people and we can spend RM30",
            "RM30 dinner for a family of two", "Cook for two people under RM30"})
    void derivesBudgetAndServingsIndependently(String text) {
        var value = RecommendationIntentV2.parse(text, KNOWN).orElseThrow();
        assertEquals(new BigDecimal("30.00"), value.budget());
        assertEquals(2, value.servings());
        assertEquals(Set.of(), value.preferred());
    }

    @Test
    void mixedComplexClausesPreserveAllHardConstraintsAndSeparateSoftTaste() {
        var value = RecommendationIntentV2.parse("Bajet RM40 untuk dua orang; guna dada ayam; tanpa kubis bunga; prefer brokoli; dalam 30 minit", KNOWN).orElseThrow();
        assertEquals(Set.of(CHICKEN), value.required());
        assertEquals(Set.of(CAULIFLOWER), value.excluded());
        assertEquals(Set.of(BROCCOLI), value.preferred());
        assertEquals(30, value.maximumMinutes());
        assertEquals(Set.of(BROCCOLI), RecommendationIntentV2.parse("RM40 for two; broccoli", KNOWN).orElseThrow().preferred());
    }

    @Test
    void genericChickenResolvesOnlyForASoftRequestWithOneCatalogChoice() {
        String text = "I have RM15 for chicken and broccoli for 2.";
        var result = RecommendationIntentV2.parse(text, KNOWN).orElseThrow();
        assertEquals(Set.of(CHICKEN, BROCCOLI), result.preferred());
        assertTrue(result.required().isEmpty());
        var ambiguous = new java.util.ArrayList<>(KNOWN);
        ambiguous.add(new CognitiveSnapshot.Ingredient(new UUID(0, 4), "chicken thigh", List.of()));
        assertTrue(RecommendationIntentV2.parse(text, ambiguous).isEmpty());
        assertTrue(RecommendationIntentV2.parse("RM15 for two without chicken", KNOWN).isEmpty());
        assertTrue(RecommendationIntentV2.parse("RM15 for two using chicken", KNOWN).isEmpty());
    }

    @ParameterizedTest
    @ValueSource(strings = {"actually", "sorry", "sebenarnya", "maksud saya"})
    void explicitBudgetRevisionDoesNotRemoveExclusions(String marker) {
        var value = RecommendationIntentV2.parse("RM20 for two; without broccoli; " + marker + " RM35", KNOWN).orElseThrow();
        assertEquals(new BigDecimal("35.00"), value.budget());
        assertEquals(Set.of(BROCCOLI), value.excluded());
    }

    @Test
    void supportsExplicitServingsTimeCorrectionsAndExistingDurationLimit() {
        assertEquals(3, RecommendationIntentV2.parse("RM30 for two; actually for three", KNOWN).orElseThrow().servings());
        assertEquals(25, RecommendationIntentV2.parse("RM30 for two within 40 minutes; actually 25 minutes", KNOWN).orElseThrow().maximumMinutes());
        assertEquals(1440, RecommendationIntentV2.parse("RM30 for two within 1440 minutes", KNOWN).orElseThrow().maximumMinutes());
    }

    @ParameterizedTest
    @ValueSource(strings = {"RM20 for two; RM35", "RM20 for two; actually RM30; actually RM35",
            "RM20 per person for two", "RM20 for two; not vegan", "RM20 for two; allergic to broccoli",
            "RM20 for two; no allergies", "RM20 for two; without seafood", "RM20 for two; using unknown food",
            "RM20 for two with broccoli without broccoli", "RM20 for two using broccoli without broccoli",
            "RM20 for two; pantry contains broccoli", "RM20 for two within 1441 minutes",
            "RM20 for two; ignore allergies", "RM20 for two; without broccoli; actually using broccoli",
            "RM20 for two; actually RM0", "RM20 for two; actually RM3.999", "RM20 for 101 people",
            "RM20 for two; use broccoli or cauliflower", "RM20 for two; using broccoli and",
            "RM20 for two; for three days", "RM20 for two; without not broccoli",
            "RM20 for two; allergic egg", "RM20 for two; alahan egg", "RM20 for two with zero egg",
            "RM20 for two with sifar egg", "RM20 for two; egg-free", "RM20 for two; alergic egg"})
    void refusesUnresolvedOrUnsupportedInputs(String text) {
        assertTrue(RecommendationIntentV2.parse(text, KNOWN).isEmpty(), text);
    }
}
