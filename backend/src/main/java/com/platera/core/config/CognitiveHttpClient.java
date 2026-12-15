package com.platera.core.config;

import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class CognitiveHttpClient {
    private final RestClient rest;

    public CognitiveHttpClient(Settings settings, RestClient.Builder builder) {
        if (settings.token() == null || settings.token().length() < 32) {
            throw new IllegalArgumentException("COGNITIVE_SERVICE_TOKEN must contain at least 32 characters");
        }
        var httpClient = java.net.http.HttpClient.newBuilder().connectTimeout(settings.timeout()).build();
        var factory = new JdkClientHttpRequestFactory(httpClient);
        factory.setReadTimeout(settings.timeout());
        rest = builder.baseUrl(settings.url().toString()).requestFactory(factory)
                .defaultHeader("X-Service-Token", settings.token()).build();
    }

    public RestClient rest() {
        return rest;
    }

    @ConfigurationProperties("platera.cognitive")
    public record Settings(URI url, String token, Duration timeout) {}
}
