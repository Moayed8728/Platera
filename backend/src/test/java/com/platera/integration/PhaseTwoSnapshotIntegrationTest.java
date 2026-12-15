package com.platera.integration;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.platera.cognitive.CognitiveSnapshot;
import com.platera.cognitive.SnapshotValidationClient;
import com.platera.merchant.MerchantCatalog;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest
@ActiveProfiles("dev")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_DB_URL", matches = ".+")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_COGNITIVE_URL", matches = ".+")
class PhaseTwoSnapshotIntegrationTest {
    private static final Instant REFERENCE_TIME = Instant.parse("2027-01-10T00:00:00Z");
    private static final UUID LIMITED_OFFER = UUID.fromString("50000000-0000-4000-8000-000000000004");

    @Autowired CatalogSnapshotAssembler assembler;
    @Autowired SnapshotValidationClient client;
    @Autowired MerchantCatalog catalog;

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
}
