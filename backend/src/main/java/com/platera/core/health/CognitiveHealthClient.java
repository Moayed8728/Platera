package com.platera.core.health;

import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
public class CognitiveHealthClient {
    private final RestClient client;

    public CognitiveHealthClient(Settings settings, RestClient.Builder builder) {
        if (settings.token() == null || settings.token().length() < 32) {
            throw new IllegalArgumentException("COGNITIVE_SERVICE_TOKEN must contain at least 32 characters");
        }
        var httpClient = java.net.http.HttpClient.newBuilder()
                .connectTimeout(settings.timeout())
                .build();
        var factory = new JdkClientHttpRequestFactory(httpClient);
        factory.setReadTimeout(settings.timeout());
        client = builder.baseUrl(settings.url().toString())
                .requestFactory(factory)
                .defaultHeader("X-Service-Token", settings.token())
                .build();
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

    @ConfigurationProperties("platera.cognitive")
    public record Settings(URI url, String token, Duration timeout) {}
}
