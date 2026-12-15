package com.platera.cognitive;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import java.util.stream.Collectors;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
public class KnowledgeRepository {
    private final JdbcClient jdbc;

    public KnowledgeRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public List<Ingredient> ingredients() {
        return jdbc.sql("""
                SELECT id, canonical_name,
                       ARRAY(SELECT alias FROM ingredient_alias a WHERE a.ingredient_id = i.id ORDER BY alias) AS aliases
                FROM ingredient i ORDER BY id
                """).query((row, index) -> new Ingredient(row.getObject("id", UUID.class),
                        row.getString("canonical_name"), List.of((String[]) row.getArray("aliases").getArray())))
                .list();
    }

    public List<Recipe> recipes() {
        var quantities = jdbc.sql("""
                SELECT recipe_id, ingredient_id, quantity, unit FROM recipe_ingredient
                ORDER BY recipe_id, ingredient_id
                """).query((row, index) -> new RecipeIngredient(row.getObject("recipe_id", UUID.class),
                        row.getObject("ingredient_id", UUID.class), row.getBigDecimal("quantity"), row.getString("unit")))
                .list().stream().collect(Collectors.groupingBy(RecipeIngredient::recipeId));
        return jdbc.sql("SELECT id, name, base_servings, preparation_minutes, provenance FROM recipe ORDER BY id")
                .query((row, index) -> {
                    UUID id = row.getObject("id", UUID.class);
                    return new Recipe(id, row.getString("name"), row.getInt("base_servings"),
                            row.getInt("preparation_minutes"), row.getString("provenance"),
                            List.copyOf(quantities.getOrDefault(id, List.of())));
                }).list();
    }

    public List<Substitution> substitutions() {
        return jdbc.sql("""
                SELECT ingredient_id, replacement_id, unit, ratio, condition, rationale
                FROM ingredient_substitution ORDER BY ingredient_id, replacement_id
                """).query((row, index) -> new Substitution(row.getObject("ingredient_id", UUID.class),
                        row.getObject("replacement_id", UUID.class), row.getString("unit"), row.getBigDecimal("ratio"),
                        row.getString("condition"), row.getString("rationale"))).list();
    }

    public record Ingredient(UUID id, String name, List<String> aliases) {}
    public record Recipe(UUID id, String name, int baseServings, int preparationMinutes, String provenance,
                         List<RecipeIngredient> ingredients) {}
    public record RecipeIngredient(UUID recipeId, UUID ingredientId, BigDecimal quantity, String unit) {}
    public record Substitution(UUID ingredientId, UUID replacementId, String unit, BigDecimal ratio,
                               String condition, String rationale) {}
}
