package com.platera.cognitive;

import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

/** Internal Java-to-Python wire format. Decimal values and UTC instants are serialized as text. */
public record CognitiveSnapshot(String referenceTime, String text, List<Recipe> recipes, List<Offer> listings,
                                List<Ingredient> ingredients, List<Substitution> substitutions) {
    public CognitiveSnapshot {
        Instant.parse(Objects.requireNonNull(referenceTime));
        if (text == null || text.isBlank() || text.codePointCount(0, text.length()) > 500) {
            throw new IllegalArgumentException("Snapshot text must contain 1 to 500 characters");
        }
        recipes = List.copyOf(recipes);
        listings = List.copyOf(listings);
        ingredients = List.copyOf(ingredients);
        substitutions = List.copyOf(substitutions);
        if (recipes.size() > 200 || listings.size() > 1000 || ingredients.size() > 500 || substitutions.size() > 500) {
            throw new IllegalArgumentException("Snapshot exceeds the allowed item limits");
        }
    }

    public static CognitiveSnapshot fromKnowledge(
            Instant referenceTime, String text, KnowledgeRepository knowledge, List<Offer> offers) {
        var recipes = knowledge.recipes().stream().map(recipe -> new Recipe(recipe.id(), recipe.name(),
                recipe.baseServings(), recipe.preparationMinutes(), recipe.provenance(),
                recipe.ingredients().stream().map(ingredient -> new Amount(ingredient.ingredientId(),
                        ingredient.quantity().toPlainString(), ingredient.unit())).toList())).toList();
        var ingredients = knowledge.ingredients().stream()
                .map(item -> new Ingredient(item.id(), item.name(), item.aliases())).toList();
        var substitutions = knowledge.substitutions().stream().map(item -> new Substitution(item.ingredientId(),
                item.replacementId(), item.unit(), item.ratio().toPlainString(), item.condition(), item.rationale())).toList();
        return new CognitiveSnapshot(referenceTime.toString(), text, recipes, offers, ingredients, substitutions);
    }

    public record Recipe(UUID id, String name, int baseServings, int preparationMinutes, String provenance,
                         List<Amount> ingredients) {}
    public record Amount(UUID ingredientId, String quantity, String unit) {}
    public record Offer(UUID id, UUID storeId, UUID productId, UUID ingredientId, String name,
                        String packageQuantity, String packageUnit, String discountedPrice,
                        int availablePackages, String expiresAt) {}
    public record Ingredient(UUID id, String name, List<String> aliases) {}
    public record Substitution(UUID ingredientId, UUID replacementId, String unit, String ratio,
                               String condition, String rationale) {}
}
