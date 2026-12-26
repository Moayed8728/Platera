package com.platera.cognitive;

import com.platera.core.config.CognitiveHttpClient;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
class FeedbackPolicyClient {
    private final RestClient client;

    FeedbackPolicyClient(CognitiveHttpClient client) { this.client = client.rest(); }

    Map<UUID, Integer> update(Map<UUID, Integer> current, Set<UUID> selected, Set<UUID> known,
                              PreferenceStore.Feedback feedback) {
        try {
            var result = client.post().uri("/internal/v1/cognitive-preferences/learn")
                    .contentType(MediaType.APPLICATION_JSON).body(
                            new Input(current, selected, known, feedback.kind(), feedback.correction()))
                    .exchange((request, response) -> CognitiveRequest.privateReply(response, Result.class));
            if (result == null || result.weights() == null || !known.containsAll(result.weights().keySet())) {
                throw new RecommendationClient.Failure("INVALID_RESPONSE");
            }
            var expected = new java.util.HashMap<>(current);
            expected.keySet().retainAll(known);
            for (var ingredient : selected) {
                int step = feedback.kind() == PreferenceStore.Kind.ACCEPT ? 1 : -1;
                expected.put(ingredient, Math.clamp(expected.getOrDefault(ingredient, 0) + step, -5, 5));
            }
            if (feedback.correction() != null) {
                var correction = feedback.correction();
                expected.put(correction, Math.min(5, expected.getOrDefault(correction, 0) + 1));
            }
            expected.values().removeIf(weight -> weight == 0);
            if (!expected.equals(result.weights())) throw new RecommendationClient.Failure("INVALID_RESPONSE");
            return result.weights();
        } catch (RestClientException failure) {
            throw new RecommendationClient.Failure("SERVICE_UNAVAILABLE");
        }
    }

    private record Input(Map<UUID, Integer> weights, Set<UUID> selected, Set<UUID> known, PreferenceStore.Kind event,
                         UUID correction) {}
    private record Result(Map<UUID, Integer> weights) {}
}
