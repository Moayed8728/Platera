package com.platera.cognitive;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.platera.integration.CatalogSnapshotAssembler;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

class PublicRecommendationsTest {
    private static final Instant AT = Instant.parse("2027-01-10T00:00:00Z");
    private static final String TEXT = "RM20 for two";
    private final CatalogSnapshotAssembler snapshots = mock(CatalogSnapshotAssembler.class);
    private final RecommendationClient cognitive = mock(RecommendationClient.class);
    private final PublicRecommendations service = new PublicRecommendations(snapshots, cognitive, Clock.fixed(AT, ZoneOffset.UTC));

    @ParameterizedTest
    @ValueSource(strings = {"RM20 for two", "RM20 for 2 servings", "I have RM20 and want dinner for two.",
            "Dinner for two under RM20"})
    void parsesBudgetAndServingsIndependently(String text) {
        var intent = RecommendationIntent.parse(text).orElseThrow();
        assertEquals(new BigDecimal("20.00"), intent.budget());
        assertEquals(2, intent.servings());
    }

    @ParameterizedTest
    @ValueSource(strings = {"RM20 for two; allergic to peanuts", "RM20 for two without milk", "RM20 for two halal",
            "I have RM20 and want dinner for two, vegetarian", "RM20 or RM40 for two", "RM20 for two\nwith oats",
            "RM20 for 101", "RM0 for two", "RM20 for two within 1441 minutes"})
    void unsupportedTextDoesNotReachCatalogOrReasoner(String text) {
        var answer = service.recommend(text, false);
        assertEquals(RecommendationClient.Outcome.NEEDS_CLARIFICATION, answer.outcome());
        assertEquals(List.of("REQUEST_REQUIRES_CLARIFICATION"), answer.clarifications());
        assertTrue(answer.results().isEmpty());
        verifyNoInteractions(snapshots, cognitive);
    }

    @Test
    void unverifiedInputsDoNotEnterTheReasoner() {
        assertEquals(List.of("CONFIRMED_INPUTS_NOT_SUPPORTED"), service.recommend(TEXT, true).clarifications());
        verifyNoInteractions(snapshots, cognitive);
    }

    @Test
    void returnsTheBasketOnlyWhileSelectedFactsAreCurrent() throws Exception {
        var fixture = fixture();
        route(fixture, fixture.snapshot());
        assertEquals(RecommendationClient.Outcome.RECOMMENDED, service.recommend(TEXT, false).outcome());
    }

    @Test
    void offsettingPriceChangesInvalidateTheQuoteEvenWhenTheTotalIsUnchanged() throws Exception {
        var fixture = fixture();
        var first = fixture.snapshot().listings().getFirst();
        var second = fixture.snapshot().listings().getLast();
        route(fixture, withOffers(fixture.snapshot(), List.of(reprice(first, "10.00"), reprice(second, "3.50"))));
        var stale = service.recommend(TEXT, false);
        assertEquals(RecommendationClient.Outcome.INCOMPLETE, stale.outcome());
        assertEquals(List.of("SNAPSHOT_CHANGED"), stale.clarifications());
        assertTrue(stale.results().isEmpty());
    }

    @Test
    void withdrawnOffersInvalidateTheQuote() throws Exception {
        var fixture = fixture();
        route(fixture, withOffers(fixture.snapshot(), List.of(fixture.snapshot().listings().getFirst())));
        assertEquals(List.of("SNAPSHOT_CHANGED"), service.recommend(TEXT, false).clarifications());
    }

    @Test
    void doesNotPublishAnAllergyDeclarationTheCustomerNeverMade() throws Exception {
        var fixture = fixture();
        route(fixture, fixture.snapshot(), RecommendationClient.AllergyState.USER_STATED_NONE);
        var failure = assertThrows(RecommendationClient.Failure.class, () -> service.recommend(TEXT, false));
        assertEquals("INVALID_RESPONSE", failure.getMessage());
    }

    private void route(Fixture fixture, CognitiveSnapshot current) {
        route(fixture, current, RecommendationClient.AllergyState.UNPROVIDED);
    }

    private void route(Fixture fixture, CognitiveSnapshot current, RecommendationClient.AllergyState allergyState) {
        when(snapshots.assemblePurchasable(AT, TEXT)).thenReturn(fixture.snapshot(), current);
        when(cognitive.recommend(eq(fixture.snapshot()), any(UUID.class), any())).thenAnswer(invocation ->
                new RecommendationClient.Result(2, invocation.getArgument(1), fixture.result().ruleVersion(),
                        null, null, null, RecommendationClient.Outcome.RECOMMENDED,
                        new RecommendationClient.Parsed(allergyState, "20.00", 2, List.of(), List.of(), List.of(), List.of()),
                        List.of(), fixture.result().results()));
    }

    private static Fixture fixture() throws Exception {
        var json = JsonMapper.builder().build();
        var root = json.readTree(Files.readAllBytes(Path.of("../docs/contracts/fixtures/phase4-recommendations.json")));
        var snapshotNode = (ObjectNode) root.path("snapshot");
        snapshotNode.remove(List.of("contractVersion", "snapshotId", "safetyFacts"));
        snapshotNode.put("text", TEXT);
        return new Fixture(json.treeToValue(snapshotNode, CognitiveSnapshot.class),
                json.treeToValue(root.path("success").path("response"), RecommendationClient.Result.class));
    }

    private static CognitiveSnapshot withOffers(CognitiveSnapshot snapshot, List<CognitiveSnapshot.Offer> offers) {
        return new CognitiveSnapshot(snapshot.referenceTime(), snapshot.text(), snapshot.recipes(), offers,
                snapshot.ingredients(), snapshot.substitutions());
    }

    private static CognitiveSnapshot.Offer reprice(CognitiveSnapshot.Offer offer, String price) {
        return new CognitiveSnapshot.Offer(offer.id(), offer.storeId(), offer.productId(), offer.ingredientId(),
                offer.name(), offer.packageQuantity(), offer.packageUnit(), price, offer.availablePackages(), offer.expiresAt());
    }

    private record Fixture(CognitiveSnapshot snapshot, RecommendationClient.Result result) {}
}
