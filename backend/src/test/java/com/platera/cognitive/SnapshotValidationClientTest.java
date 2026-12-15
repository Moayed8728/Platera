package com.platera.cognitive;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.platera.core.config.CognitiveHttpClient;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class SnapshotValidationClientTest {
    private static final String TOKEN = "test-token-only-for-snapshot-checks";
    private static final CognitiveSnapshot SNAPSHOT = new CognitiveSnapshot("2027-01-10T00:00:00Z",
            "Dinner for two", List.of(), List.of(), List.of(), List.of());

    private HttpServer server;

    @BeforeEach
    void start() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.start();
    }

    @AfterEach
    void stop() {
        server.stop(0);
    }

    @Test
    void sendsAuthenticationAndChecksReceipt() {
        server.createContext("/internal/v1/snapshots/validate", exchange -> {
            var request = new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            if ("POST".equals(exchange.getRequestMethod()) && request.contains("Dinner for two")
                    && TOKEN.equals(exchange.getRequestHeaders().getFirst("X-Service-Token"))) {
                reply(exchange, 200, """
                        {"status":"validated","recipes":0,"listings":0,"ingredients":0,"substitutions":0}
                        """);
            } else {
                reply(exchange, 401, "{}");
            }
        });
        assertEquals("validated", client(Duration.ofSeconds(2)).validate(SNAPSHOT).status());
    }

    @Test
    void rejectsMissingReceiptCounts() {
        server.createContext("/internal/v1/snapshots/validate", exchange -> reply(exchange, 200, "{\"status\":\"validated\"}"));
        var error = assertThrows(SnapshotValidationClient.SnapshotFailure.class,
                () -> client(Duration.ofSeconds(2)).validate(SNAPSHOT));
        assertEquals(SnapshotValidationClient.Failure.INVALID_RESPONSE, error.failure());
    }

    @Test
    void classifiesStatus422() {
        server.createContext("/internal/v1/snapshots/validate", exchange -> reply(exchange, 422, "{}"));
        var error = assertThrows(SnapshotValidationClient.SnapshotFailure.class,
                () -> client(Duration.ofSeconds(2)).validate(SNAPSHOT));
        assertEquals(SnapshotValidationClient.Failure.REJECTED, error.failure());
    }

    @Test
    void classifiesTimeout() {
        server.createContext("/internal/v1/snapshots/validate", exchange -> {
            try (exchange) {
                Thread.sleep(500);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        });
        var error = assertThrows(SnapshotValidationClient.SnapshotFailure.class,
                () -> client(Duration.ofMillis(150)).validate(SNAPSHOT));
        assertEquals(SnapshotValidationClient.Failure.UNAVAILABLE, error.failure());
    }

    private SnapshotValidationClient client(Duration timeout) {
        var settings = new CognitiveHttpClient.Settings(
                URI.create("http://127.0.0.1:" + server.getAddress().getPort()), TOKEN, timeout);
        return new SnapshotValidationClient(new CognitiveHttpClient(settings, RestClient.builder()));
    }

    private static void reply(HttpExchange exchange, int status, String json) throws IOException {
        try (exchange) {
            byte[] body = json.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(status, body.length);
            exchange.getResponseBody().write(body);
        }
    }
}
