package com.platera.core.health;

import com.platera.core.config.CognitiveHttpClient;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
public class CognitiveHealthClient {
    private final RestClient client;

    public CognitiveHealthClient(CognitiveHttpClient client) {
        this.client = client.rest();
    }

    public boolean ready() {
        try {
            var response = client.get().uri("/internal/v1/health").retrieve()
                    .toEntity(HealthController.Health.class);
            var health = response.getBody();
            return response.getStatusCode().is2xxSuccessful() && health != null && "up".equals(health.status());
        } catch (RestClientException failure) {
            return false;
        }
    }
}
