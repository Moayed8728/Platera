package com.platera.cognitive;

import java.util.UUID;
import java.util.function.BooleanSupplier;
import java.util.stream.Collectors;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

/** Converts confirmed context into the existing independently validated admission path. */
@Component
@ConditionalOnProperty(name = "platera.cognitive.conversation-memory-enabled", havingValue = "true")
class ConversationSearch {
    private final ObjectProvider<ConversationStorage> stores;
    private final KnowledgeRepository knowledge;
    ConversationSearch(ObjectProvider<ConversationStorage> stores, KnowledgeRepository knowledge) {
        this.stores = stores;
        this.knowledge = knowledge;
    }
    Resolved resolve(UUID owner, UUID id, int revision) {
        var store = stores.getIfAvailable();
        if (store == null) throw new CognitiveRequest.Problem(HttpStatus.SERVICE_UNAVAILABLE, "CONVERSATION_UNAVAILABLE");
        var loaded = store.loadForSearch(owner, id, revision);
        var view = loaded.conversation();
        if (!view.openRestrictions().isEmpty()) {
            throw new CognitiveRequest.Problem(HttpStatus.CONFLICT, "RESTRICTION_OPEN");
        }
        var facts = view.facts();
        // One-meal service still cannot certify declared diet/allergy constraints.
        // Keep that boundary and require the existing planner confirmation flow.
        if (!facts.allergies().isEmpty() || !facts.dietaryRestrictions().isEmpty()
                || facts.days() != null && facts.days() > 1 || facts.maximumMinutes() != null) {
            return new Resolved(null, () -> { store.checkBeforeAnswer(owner, id, loaded); return true; });
        }
        if (facts.budget() == null || facts.servings() == null) return new Resolved(null, () -> true);
        var names = knowledge.ingredients().stream().collect(Collectors.toMap(KnowledgeRepository.Ingredient::id,
                KnowledgeRepository.Ingredient::name));
        var text = new StringBuilder("RM").append(facts.budget()).append(" for ").append(facts.servings()).append(" people");
        append(text, " must use ", facts.requiredIngredientIds(), names);
        append(text, " without ", facts.excludedIngredientIds(), names);
        append(text, " prefer ", facts.preferredIngredientIds(), names);
        if (text.length() > 500) return new Resolved(null, () -> true);
        return new Resolved(text.toString(), () -> { store.checkBeforeAnswer(owner, id, loaded); return true; });
    }
    private static void append(StringBuilder text, String cue, java.util.Set<UUID> ids, java.util.Map<UUID, String> names) {
        if (ids.isEmpty()) return;
        if (!names.keySet().containsAll(ids)) throw new CognitiveRequest.Problem(HttpStatus.CONFLICT, "CONVERSATION_CHANGED");
        text.append(cue).append(ids.stream().sorted().map(names::get).collect(Collectors.joining(" and ")));
    }
    record Resolved(String text, BooleanSupplier stillCurrent) {}
}
