package com.platera.core.health;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.platera.core.config.CognitiveHttpClient;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class CognitiveHealthClientTest {
    private static final String TOKEN = "test-token-only-for-health-checks";
    private HttpServer server;

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.start();
    }

    @AfterEach
    void stopServer() {
        server.stop(0);
    }

    @Test
    void sendsServiceTokenAndReadsHealth() {
        server.createContext("/internal/v1/health", exchange -> {
            if (TOKEN.equals(exchange.getRequestHeaders().getFirst("X-Service-Token"))) {
                respond(exchange, 200, "{\"status\":\"up\"}");
            } else {
                respond(exchange, 401, "{}");
            }
        });

        assertTrue(client(Duration.ofSeconds(2)).ready());
    }

    @Test
    void rejectsUnexpectedStatus() {
        server.createContext("/internal/v1/health", exchange -> respond(exchange, 200, "{\"status\":\"unknown\"}"));

        assertFalse(client(Duration.ofSeconds(2)).ready());
    }

    @Test
    void treatsTimeoutAsUnavailable() {
        server.createContext("/internal/v1/health", exchange -> {
            try (exchange) {
                Thread.sleep(500);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        });

        assertFalse(client(Duration.ofMillis(150)).ready());
    }

    private CognitiveHealthClient client(Duration timeout) {
        var url = URI.create("http://127.0.0.1:" + server.getAddress().getPort());
        var settings = new CognitiveHttpClient.Settings(url, TOKEN, timeout);
        return new CognitiveHealthClient(new CognitiveHttpClient(settings, RestClient.builder()));
    }

    private void respond(HttpExchange exchange, int status, String json) throws IOException {
        byte[] body = json.getBytes(StandardCharsets.UTF_8);
        try (exchange) {
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(status, body.length);
            exchange.getResponseBody().write(body);
        }
    }
}
