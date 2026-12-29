package com.platera.cognitive;

import com.platera.core.config.CognitiveHttpClient;
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
class ConversationPolicyClient {
    private final RestClient client;
    private final KnowledgeRepository knowledge;
    ConversationPolicyClient(CognitiveHttpClient client, KnowledgeRepository knowledge) {
        this.client = client.rest();
        this.knowledge = knowledge;
    }
    ConversationStorage.Proposal propose(String text, ConversationStorage.Facts facts) {
        if (text == null || text.isBlank() || text.codePointCount(0, text.length()) > 500) {
            throw CognitiveRequest.invalid();
        }
        var ingredients = knowledge.ingredients();
        try {
            var answer = client.post().uri("/internal/v1/conversations/propose")
                    .contentType(MediaType.APPLICATION_JSON).body(new Input(text, facts, ingredients))
                    .exchange((request, response) -> CognitiveRequest.privateReply(response, ConversationStorage.Proposal.class));
            if (answer == null || answer.facts() == null || answer.openRestrictions() == null
                    || answer.changes() == null || answer.clarifications() == null
                    || !List.of("PROPOSED", "UNCHANGED", "NEEDS_CLARIFICATION").contains(answer.outcome())) {
                throw new RecommendationClient.Failure("INVALID_RESPONSE");
            }
            var known = ingredients.stream().map(KnowledgeRepository.Ingredient::id).collect(java.util.stream.Collectors.toSet());
            if (!known.containsAll(answer.facts().requiredIngredientIds())
                    || !known.containsAll(answer.facts().excludedIngredientIds())
                    || !known.containsAll(answer.facts().preferredIngredientIds())) {
                throw new RecommendationClient.Failure("INVALID_RESPONSE");
            }
            return answer;
        } catch (RestClientException | IllegalArgumentException failure) {
            throw new RecommendationClient.Failure("SERVICE_UNAVAILABLE");
        }
    }
    private record Input(String text, ConversationStorage.Facts facts, List<KnowledgeRepository.Ingredient> ingredients) {}
}
