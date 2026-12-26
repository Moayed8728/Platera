package com.platera.cognitive;

import com.platera.administration.auth.AuthenticatedUser;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class KnowledgeController {
    private final KnowledgeRepository knowledge;

    KnowledgeController(KnowledgeRepository knowledge) { this.knowledge = knowledge; }

    @GetMapping("/api/v1/pantry/ingredients")
    List<IngredientRef> ingredients(@AuthenticationPrincipal AuthenticatedUser actor) {
        CognitiveRequest.customer(actor);
        return knowledge.ingredients().stream().map(row -> new IngredientRef(row.id(), row.name())).toList();
    }

    @GetMapping("/api/v1/recipes/{id}")
    Recipe recipe(@PathVariable UUID id) {
        var recipe = knowledge.recipes().stream().filter(row -> row.id().equals(id)).findFirst()
                .orElseThrow(() -> new CognitiveRequest.Problem(HttpStatus.NOT_FOUND, "RECIPE_NOT_FOUND"));
        return new Recipe(recipe.id(), recipe.name(), recipe.baseServings(), recipe.preparationMinutes(),
                recipe.ingredients().stream().map(item -> new Amount(item.ingredientId(), item.quantity().toPlainString(),
                        item.unit())).toList());
    }

    @GetMapping("/api/v1/ingredients/{id}/substitutions")
    Substitutions substitutions(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id) {
        CognitiveRequest.customer(actor);
        if (knowledge.ingredients().stream().noneMatch(row -> row.id().equals(id))) {
            throw new CognitiveRequest.Problem(HttpStatus.NOT_FOUND, "INGREDIENT_NOT_FOUND");
        }
        return new Substitutions(knowledge.substitutions().stream().filter(row -> row.ingredientId().equals(id))
                .map(row -> new Substitution(row.ingredientId(), row.replacementId(), row.rationale(), row.condition(),
                        row.unit(), row.ratio().stripTrailingZeros().toPlainString())).toList());
    }

    record IngredientRef(UUID id, String name) {}
    record Recipe(UUID id, String name, int baseServings, int preparationMinutes, List<Amount> ingredients) {}
    record Amount(UUID ingredientId, String quantity, String unit) {}
    record Substitutions(List<Substitution> items) {}
    record Substitution(UUID ingredientId, UUID replacementId, String rationale, String condition, String unit,
                        String ratio) {}
}
