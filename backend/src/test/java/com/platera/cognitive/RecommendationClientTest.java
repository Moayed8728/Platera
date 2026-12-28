package com.platera.cognitive;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.platera.core.config.CognitiveHttpClient;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.math.BigDecimal;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.web.client.RestClient;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

class RecommendationClientTest {
    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final String TOKEN = "test-token-only-for-recommendations";
    private static final UUID BROCCOLI = UUID.fromString("30000000-0000-4000-8000-000000000002");
    private static final RecommendationClient.ConfirmedConstraints CONFIRMED =
            new RecommendationClient.ConfirmedConstraints(new BigDecimal("20.00"), 2, Set.of(BROCCOLI), Set.of(), null);

    @Test
    void authenticatesChecksSnapshotAndProjectsExistingBasket() throws Exception {
        var fixture = fixture();
        var result = send(fixture, 200, fixture.response().toString(), Duration.ZERO, Duration.ofSeconds(2));
        assertEquals(RecommendationClient.Outcome.RECOMMENDED, result.outcome());
        assertEquals(new BigDecimal("13.50"), result.results().getFirst().basket().total());
        assertEquals(2, result.results().getFirst().basket().items().size());
    }

    @ParameterizedTest
    @ValueSource(strings = {"snapshot", "listing", "store", "stock", "money", "supply", "budget", "unknownField"})
    void rejectsForgedOrMalformedPrivateResponses(String change) throws Exception {
        var fixture = fixture();
        var response = fixture.response();
        var candidate = (ObjectNode) response.path("results").path(0);
        var line = (ObjectNode) candidate.path("items").path(0);
        var evidence = (ObjectNode) candidate.path("allocationEvidence").path(0);
        switch (change) {
            case "snapshot" -> response.put("snapshotId", UUID.randomUUID().toString());
            case "listing" -> line.put("listingId", UUID.randomUUID().toString());
            case "store" -> candidate.put("storeId", UUID.randomUUID().toString());
            case "stock" -> line.put("packages", 100);
            case "money" -> candidate.put("total", "0.01");
            case "supply" -> evidence.put("suppliedQuantity", "1");
            case "budget" -> ((ObjectNode) response.path("parsed")).put("budget", "99.00");
            case "unknownField" -> candidate.put("instruction", "unexpected");
            default -> throw new IllegalArgumentException(change);
        }
        var failure = assertThrows(RecommendationClient.Failure.class,
                () -> send(fixture, 200, response.toString(), Duration.ZERO, Duration.ofSeconds(2)));
        assertEquals("INVALID_RESPONSE", failure.getMessage());
    }

    @Test
    void malformedJsonTimeoutAndFailureStatusesAreDistinct() throws Exception {
        var fixture = fixture();
        assertEquals("INVALID_RESPONSE", assertThrows(RecommendationClient.Failure.class, () ->
                send(fixture, 200, "{", Duration.ZERO, Duration.ofSeconds(2))).getMessage());
        assertEquals("SNAPSHOT_REJECTED", assertThrows(RecommendationClient.Failure.class, () ->
                send(fixture, 422, "{}", Duration.ZERO, Duration.ofSeconds(2))).getMessage());
        assertEquals("SERVICE_UNAVAILABLE", assertThrows(RecommendationClient.Failure.class, () ->
                send(fixture, 503, "{}", Duration.ZERO, Duration.ofSeconds(2))).getMessage());
        assertEquals("SERVICE_UNAVAILABLE", assertThrows(RecommendationClient.Failure.class, () ->
                send(fixture, 200, "{}", Duration.ofMillis(900), Duration.ofMillis(200))).getMessage());
    }

    @Test
    void newlyAdmittedTimeLimitIsStillRecheckedAgainstAuthoritativeRecipe() throws Exception {
        var fixture = fixture();
        var response = JSON.treeToValue(fixture.response(), RecommendationClient.Result.class);
        var limited = new RecommendationClient.ConfirmedConstraints(CONFIRMED.budget(), CONFIRMED.servings(),
                CONFIRMED.required(), CONFIRMED.excluded(), 1);
        assertEquals("INVALID_RESPONSE", assertThrows(RecommendationClient.Failure.class,
                () -> RecommendationClient.verify(fixture.snapshot(), fixture.id(), limited, response)).getMessage());
    }

    @Test
    void reasonerCannotInventASoftPreference() throws Exception {
        var fixture = fixture();
        ((ObjectNode) fixture.response().path("parsed")).putArray("preferredIngredientIds")
                .add(fixture.snapshot().ingredients().getFirst().id().toString());
        var response = JSON.treeToValue(fixture.response(), RecommendationClient.Result.class);
        assertEquals("INVALID_RESPONSE", assertThrows(RecommendationClient.Failure.class,
                () -> RecommendationClient.verify(fixture.snapshot(), fixture.id(), CONFIRMED, response)).getMessage());
    }

    private static Fixture fixture() throws IOException {
        var root = JSON.readTree(Files.readAllBytes(Path.of("../docs/contracts/fixtures/phase4-recommendations.json")));
        var snapshot = (ObjectNode) root.path("snapshot");
        var snapshotId = UUID.fromString(snapshot.remove("snapshotId").asText());
        snapshot.remove("contractVersion");
        snapshot.remove("safetyFacts");
        return new Fixture(JSON.treeToValue(snapshot, CognitiveSnapshot.class), snapshotId,
                (ObjectNode) root.path("success").path("response"));
    }

    private static RecommendationClient.Result send(Fixture fixture, int status, String body, Duration delay,
                                                     Duration timeout) throws Exception {
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/internal/v1/recommendations", exchange -> {
            try (exchange) {
                var request = JSON.readTree(exchange.getRequestBody());
                assertEquals(TOKEN, exchange.getRequestHeaders().getFirst("X-Service-Token"));
                assertEquals(fixture.id().toString(), request.path("snapshotId").asText());
                assertEquals(2, request.path("contractVersion").asInt());
                assertFalse(request.has("userId"));
                try {
                    Thread.sleep(delay);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    return;
                }
                byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().add("Content-Type", "application/json");
                exchange.sendResponseHeaders(status, bytes.length);
                exchange.getResponseBody().write(bytes);
            }
        });
        server.start();
        try {
            var settings = new CognitiveHttpClient.Settings(
                    URI.create("http://127.0.0.1:" + server.getAddress().getPort()), TOKEN, timeout);
            var cognitive = new CognitiveHttpClient(settings, RestClient.builder());
            return new RecommendationClient(cognitive).recommend(fixture.snapshot(), fixture.id(), CONFIRMED);
        } finally {
            server.stop(0);
        }
    }

    private record Fixture(CognitiveSnapshot snapshot, UUID id, ObjectNode response) {}
}
