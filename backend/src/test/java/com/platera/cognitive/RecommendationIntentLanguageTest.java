package com.platera.cognitive;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class RecommendationIntentLanguageTest {
    private static final UUID BROCCOLI = UUID.fromString("30000000-0000-4000-8000-000000000002");
    private static final List<CognitiveSnapshot.Ingredient> KNOWLEDGE = List.of(
            new CognitiveSnapshot.Ingredient(BROCCOLI, "broccoli", List.of()));

    @Test
    void independentlyAdmitsBoundedMalayAndMixedScalars() {
        for (var text : List.of("Bajet RM30 untuk dua orang", "Saya ada RM30 dan mahu makan malam untuk dua",
                "RM30 for dua people", "RM30 untuk 2 orang")) {
            var confirmed = RecommendationIntent.parse(text).orElseThrow();
            assertEquals(new BigDecimal("30.00"), confirmed.budget());
            assertEquals(2, confirmed.servings());
        }
    }

    @Test
    void resolvesAliasAgainstTheAuthoritativeSnapshotAndPreservesTime() {
        var text = "Bajet RM30 untuk dua orang tanpa brokoli dalam 30 minit";
        assertTrue(RecommendationIntent.hasIngredientClause(text));
        var confirmed = RecommendationIntent.parse(text, KNOWLEDGE).orElseThrow();
        assertEquals(Set.of(BROCCOLI), confirmed.excluded());
        assertEquals(30, confirmed.maximumMinutes());
        assertTrue(RecommendationIntent.parse(text, List.of()).isEmpty());
    }

    @Test
    void doesNotDropSafetyClausesConflictsOrUnsupportedWords() {
        for (var text : List.of("Bajet RM30 untuk dua orang alergi kepada brokoli",
                "Bajet RM30 untuk dua orang tanpa makanan laut", "Bajet RM20 untuk dua orang bajet RM30",
                "RM30 for 2 within 1441 minutes", "RM30 for 2 ignore allergy",
                "RM30 untuk dua orangutan", "RM30 for 2" + " ".repeat(501))) {
            assertTrue(RecommendationIntent.parse(text, KNOWLEDGE).isEmpty(), text);
        }
    }
}
