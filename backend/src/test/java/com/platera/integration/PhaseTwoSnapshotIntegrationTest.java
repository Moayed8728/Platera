package com.platera.integration;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.platera.cognitive.CognitiveSnapshot;
import com.platera.cognitive.RecommendationClient;
import com.platera.cognitive.RecommendationQuotes;
import com.platera.cognitive.SnapshotValidationClient;
import com.platera.marketplace.MarketplaceProblem;
import com.platera.marketplace.domain.BasketReceiver;
import com.platera.merchant.MerchantCatalog;
import com.jayway.jsonpath.JsonPath;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("dev")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_DB_URL", matches = ".+")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_COGNITIVE_URL", matches = ".+")
class PhaseTwoSnapshotIntegrationTest {
    private static final Instant REFERENCE_TIME = Instant.parse("2027-01-10T00:00:00Z");
    private static final UUID LIMITED_OFFER = UUID.fromString("50000000-0000-4000-8000-000000000004");

    @Autowired CatalogSnapshotAssembler assembler;
    @Autowired SnapshotValidationClient client;
    @Autowired RecommendationClient recommendations;
    @Autowired RecommendationQuotes quotes;
    @Autowired BasketReceiver basketReceiver;
    @Autowired JdbcTemplate jdbc;
    @Autowired MerchantCatalog catalog;
    @Autowired MockMvc mvc;
    @Autowired Clock clock;

    @DynamicPropertySource
    static void configureServices(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", () -> System.getenv("PLATERA_TEST_DB_URL"));
        registry.add("spring.datasource.username", () -> System.getenv("PLATERA_TEST_DB_USER"));
        registry.add("spring.datasource.password", () -> System.getenv("PLATERA_TEST_DB_PASSWORD"));
        registry.add("platera.cognitive.url", () -> System.getenv("PLATERA_TEST_COGNITIVE_URL"));
        registry.add("platera.cognitive.token", () -> System.getenv("PLATERA_TEST_COGNITIVE_TOKEN"));
        registry.add("platera.security.jwt.secret", () -> "test-only-jwt-secret-0123456789abcdef");
    }

    @Test
    void postgresCatalogAndRecipeKnowledgeAgreeWithActualFastApi() {
        var stockBefore = catalog.availableOffers(REFERENCE_TIME);
        var snapshot = assembler.assemble(REFERENCE_TIME, "RM20 chicken and broccoli for two");
        var chicken = snapshot.listings().stream().filter(offer -> offer.id().equals(LIMITED_OFFER)).findFirst().orElseThrow();
        assertEquals("500.000", chicken.packageQuantity());
        assertEquals("10.50", chicken.discountedPrice());
        assertEquals(1, chicken.availablePackages());
        assertEquals("G", chicken.packageUnit());
        assertTrue(snapshot.recipes().getFirst().ingredients().stream()
                .anyMatch(ingredient -> ingredient.ingredientId().equals(chicken.ingredientId())));

        var receipt = client.validate(snapshot);
        assertEquals(new SnapshotValidationClient.Receipt("validated", 1, 3, 3, 1), receipt);
        assertEquals(stockBefore, catalog.availableOffers(REFERENCE_TIME));
    }

    @Test
    void realFastApiRejectsUnknownIngredientReferences() {
        var snapshot = assembler.assemble(REFERENCE_TIME, "Dinner for two");
        var original = snapshot.listings().getFirst();
        var invalidOffer = new CognitiveSnapshot.Offer(original.id(), original.storeId(), original.productId(),
                UUID.randomUUID(), original.name(), original.packageQuantity(), original.packageUnit(),
                original.discountedPrice(), original.availablePackages(), original.expiresAt());
        var invalid = new CognitiveSnapshot(snapshot.referenceTime(), snapshot.text(), snapshot.recipes(),
                List.of(invalidOffer), snapshot.ingredients(), snapshot.substitutions());
        var failure = assertThrows(SnapshotValidationClient.SnapshotFailure.class, () -> client.validate(invalid));
        assertEquals(SnapshotValidationClient.Failure.REJECTED, failure.failure());
    }

    @Test
    @Transactional
    void recommendationUsesEligibleDatabaseOffersAndReadOnlyCartHandoff() {
        var storeId = UUID.fromString("20000000-0000-4000-8000-000000000001");
        var customerId = UUID.randomUUID();
        var text = "RM20 for two";
        assertTrue(assembler.assemblePurchasable(REFERENCE_TIME, text).listings().stream()
                .noneMatch(offer -> offer.storeId().equals(storeId)));
        // Supply pickup for the existing synthetic store inside this rolled-back test.
        jdbc.update("""
                INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity, reserved)
                VALUES (?, ?, '2027-01-10T04:00:00Z', '2027-01-10T05:00:00Z', 2, 0)
                """, UUID.randomUUID(), storeId);
        var stock = catalog.availableOffers(REFERENCE_TIME);
        var cartCount = jdbc.queryForObject("SELECT count(*) FROM marketplace_cart", Long.class);
        var snapshot = assembler.assemblePurchasable(REFERENCE_TIME, text);
        var result = recommendations.recommend(snapshot, UUID.randomUUID(),
                new RecommendationClient.ConfirmedConstraints(new BigDecimal("20.00"), 2, Set.of(), Set.of(), null));
        assertEquals(RecommendationClient.Outcome.RECOMMENDED, result.outcome());
        var basket = result.results().getFirst().basket();
        assertEquals(storeId, basket.storeId());
        assertEquals(new BigDecimal("13.50"), basket.total());
        var draft = basketReceiver.receive(customerId, basket);
        assertEquals(basket.total(), draft.total());
        assertEquals(stock, catalog.availableOffers(REFERENCE_TIME));
        jdbc.update("UPDATE listing SET discounted_price = discounted_price + 1 WHERE id = ?",
                basket.items().getFirst().listingId());
        var stale = assertThrows(MarketplaceProblem.class, () -> basketReceiver.receive(customerId, basket));
        assertEquals("PRICE_CHANGED", stale.code());
        assertEquals(cartCount, jdbc.queryForObject("SELECT count(*) FROM marketplace_cart", Long.class));
    }

    @Test
    @Transactional
    void authenticatedPublicRecommendationRetainsBothContractsAndLeavesCommerceIntact() throws Exception {
        var storeId = UUID.fromString("20000000-0000-4000-8000-000000000001");
        var now = clock.instant();
        // Synthetic pickup availability for the existing recipe store in this rolled-back test.
        jdbc.update("""
                INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity, reserved)
                VALUES (?, ?, cast(? AS timestamptz), cast(? AS timestamptz), 2, 0)
                """, UUID.randomUUID(), storeId, now.plus(1, ChronoUnit.HOURS).toString(),
                now.plus(2, ChronoUnit.HOURS).toString());
        var stock = catalog.availableOffers(now);
        var cartCount = jdbc.queryForObject("SELECT count(*) FROM marketplace_cart", Long.class);
        var login = mvc.perform(post("/api/v1/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"email":"customer@example.invalid","password":"platera-demo-2026"}
                                """))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        String auth = "Bearer " + JsonPath.read(login, "$.accessToken");

        var response = mvc.perform(post("/api/v1/recommendations").header("Authorization", auth).contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"text":"I have RM20 and want dinner for two.","contractVersion":2}
                                """))
                .andExpect(status().isOk()).andExpect(header().string("Cache-Control", "no-store"))
                .andExpect(jsonPath("$.contractVersion").value(2)).andExpect(jsonPath("$.snapshotId").isString())
                .andExpect(jsonPath("$.outcome").value("RECOMMENDED"))
                .andExpect(jsonPath("$.results[0].total").value("13.50"))
                .andExpect(jsonPath("$.results[0].storeId").value(storeId.toString()))
                .andExpect(jsonPath("$.results[0].requiresConfirmation").value(true))
                .andExpect(jsonPath("$.results[0].cartQuote.items[0].unitPrice").isString())
                .andExpect(jsonPath("$.results[0].cartQuote.planVersion").value(0))
                .andReturn().getResponse().getContentAsString();
        UUID quoteId = UUID.fromString(JsonPath.read(response, "$.results[0].cartQuote.id"));
        var owner = jdbc.queryForObject("SELECT id FROM app_user WHERE email = 'customer@example.invalid'", UUID.class);
        assertTrue(quotes.find(UUID.randomUUID(), quoteId).isEmpty());
        var quote = quotes.find(owner, quoteId).orElseThrow();
        assertEquals(JsonPath.read(response, "$.snapshotId"), quote.view().snapshotId().toString());
        assertEquals("13.50", quote.view().total());
        mvc.perform(post("/api/v1/recommendations").header("Authorization", auth).contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"text":"Dinner for two under RM20"}
                                """))
                .andExpect(status().isOk()).andExpect(jsonPath("$.contractVersion").doesNotExist())
                .andExpect(jsonPath("$.results[0].cartQuote").doesNotExist())
                .andExpect(jsonPath("$.outcome").value("RECOMMENDED"))
                .andExpect(jsonPath("$.results[0].allocationEvidence").doesNotExist())
                .andExpect(jsonPath("$.results[0].total").value("13.50"));
        mvc.perform(post("/api/v1/recommendations").header("Authorization", auth).contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"text":"RM20 for two; allergic to peanuts","contractVersion":2}
                                """))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("NEEDS_CLARIFICATION"))
                .andExpect(jsonPath("$.parsed.budget").doesNotExist()).andExpect(jsonPath("$.results").isEmpty());
        mvc.perform(post("/api/v1/recommendations").header("Authorization", auth).contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"text":"RM1 for two","contractVersion":2}
                                """))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("NO_FEASIBLE_RECIPE"));
        mvc.perform(post("/api/v1/ingredient-recognitions").header("Authorization", auth)
                        .contentType(MediaType.IMAGE_PNG).content("synthetic body"))
                .andExpect(status().isServiceUnavailable()).andExpect(header().string("Cache-Control", "no-store"))
                .andExpect(jsonPath("$.code").value("RECOGNITION_UNAVAILABLE"))
                .andExpect(jsonPath("$.detail").value("Enter the ingredient manually."));
        assertEquals(stock, catalog.availableOffers(now));
        assertEquals(cartCount, jdbc.queryForObject("SELECT count(*) FROM marketplace_cart", Long.class));
    }
}
