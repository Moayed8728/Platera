package com.platera.integration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.platera.administration.PostgresIntegrationTest;
import com.platera.marketplace.MarketplaceProblem;
import com.platera.marketplace.catalog.CatalogReadPort;
import com.platera.marketplace.domain.BasketReceiver;
import com.platera.marketplace.domain.PickupHandoff;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import java.nio.file.Files;
import java.nio.file.Path;
import tools.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.transaction.annotation.Transactional;

@Import(MarketplaceIntegrationTest.FixedTime.class)
@Transactional
class MarketplaceIntegrationTest extends PostgresIntegrationTest {
    private static final UUID STORE = UUID.fromString("20000000-0000-4000-8000-000000000002");
    private static final UUID LISTING = UUID.fromString("50000000-0000-4000-8000-000000000004");
    @Autowired CatalogReadPort catalog;
    @Autowired BasketReceiver baskets;
    @Autowired PickupHandoff pickup;
    @Autowired ObjectMapper json;

    @TestConfiguration(proxyBeanMethods = false)
    static class FixedTime {
        @Bean @Primary Clock fixedMarketplaceClock() {
            return Clock.fixed(Instant.parse("2027-01-10T00:00:00Z"), ZoneOffset.UTC);
        }
    }

    @Test
    void guestBrowsesRealCatalogAndDraftConformingPickupPage() throws Exception {
        mvc.perform(get("/api/v1/stores").param("size", "1"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.total").value(org.hamcrest.Matchers.greaterThanOrEqualTo(2)))
                .andExpect(jsonPath("$.items.length()").value(1));
        mvc.perform(get("/api/v1/stores/{id}/listings", STORE).param("q", " CHICKEN ")
                        .param("maxPrice", "10.50").param("sort", "PRICE_ASC"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.total").value(1))
                .andExpect(jsonPath("$.items[0].id").value(LISTING.toString()))
                .andExpect(jsonPath("$.items[0].discountedPrice").value("10.50"))
                .andExpect(jsonPath("$.items[0].packageQuantity").value("500"))
                .andExpect(jsonPath("$.items[0].availablePackages").value(1));
        mvc.perform(get("/api/v1/stores/{id}/pickup-slots", STORE))
                .andExpect(status().isOk()).andExpect(jsonPath("$.total").value(1))
                .andExpect(jsonPath("$.items[0].remaining").value(3));
        mvc.perform(get("/api/v1/stores/{id}/listings", STORE).param("page", "2147483647"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.items").isEmpty());
    }

    @Test
    void catalogVisibilityFollowsMerchantApprovalAndAdminModeration() throws Exception {
        jdbc.update("UPDATE listing SET moderation_status = 'HIDDEN' WHERE id = ?", LISTING);
        mvc.perform(get("/api/v1/listings/{id}", LISTING)).andExpect(status().isNotFound())
                .andExpect(content().contentTypeCompatibleWith("application/problem+json"))
                .andExpect(jsonPath("$.code").value("LISTING_NOT_FOUND"));
        assertThat(catalog.findListings(STORE, 0, 20, null, null, null).orElseThrow().items()).isEmpty();
        jdbc.update("UPDATE app_user SET merchant_approval = 'PENDING' WHERE id = "
                + "(SELECT merchant_id FROM store WHERE id = ?)", STORE);
        mvc.perform(get("/api/v1/stores/{id}/listings", STORE)).andExpect(status().isNotFound());
        mvc.perform(get("/api/v1/stores/{id}/pickup-slots", STORE)).andExpect(status().isNotFound());
        assertThat(catalog.findStores(0, 20).items()).noneMatch(store -> store.id().equals(STORE));
    }

    @ParameterizedTest
    @ValueSource(strings = {
                "UPDATE product SET active = false WHERE id = (SELECT product_id FROM listing WHERE id = ?)",
                "UPDATE store SET active = false WHERE id = (SELECT store_id FROM listing WHERE id = ?)",
                "UPDATE app_user SET status = 'DISABLED' WHERE id = (SELECT s.merchant_id FROM store s JOIN listing l ON l.store_id = s.id WHERE l.id = ?)",
                "UPDATE inventory SET reserved = on_hand WHERE listing_id = ?",
                "UPDATE listing SET active = false WHERE id = ?",
                "UPDATE listing SET expires_at = '2027-01-10T00:00:00Z' WHERE id = ?",
                "DELETE FROM inventory WHERE listing_id = ?",
                "UPDATE listing SET moderation_status = 'HIDDEN' WHERE id = ?",
                "UPDATE app_user SET merchant_approval = 'PENDING' WHERE id = (SELECT s.merchant_id FROM store s JOIN listing l ON l.store_id = s.id WHERE l.id = ?)",
                "UPDATE app_user SET merchant_approval = 'REJECTED' WHERE id = (SELECT s.merchant_id FROM store s JOIN listing l ON l.store_id = s.id WHERE l.id = ?)",
                "UPDATE app_user SET merchant_approval = NULL WHERE id = (SELECT s.merchant_id FROM store s JOIN listing l ON l.store_id = s.id WHERE l.id = ?)",
                "UPDATE app_user SET role = 'CUSTOMER', merchant_approval = NULL WHERE id = (SELECT s.merchant_id FROM store s JOIN listing l ON l.store_id = s.id WHERE l.id = ?)"})
    void productStoreOwnerAndStockChangesCannotLeakThroughAdapter(String sql) {
        assertThat(catalog.findListing(LISTING)).isPresent();
        jdbc.update(sql, LISTING);
        assertThat(catalog.findListing(LISTING)).isEmpty();
    }

    @Test
    void errorsAreSafeProblemsAndNoUnimplementedWriteRouteIsOpened() throws Exception {
        for (var query : List.of("size=101", "page=-1", "maxPrice=10", "sort=INVALID")) {
            mvc.perform(get("/api/v1/stores/" + STORE + "/listings?" + query))
                    .andExpect(status().isBadRequest()).andExpect(jsonPath("$.status").value(400))
                    .andExpect(jsonPath("$.type").value("about:blank"))
                    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
        }
        mvc.perform(get("/api/v1/listings/not-a-uuid")).andExpect(status().isBadRequest());
        mvc.perform(post("/api/v1/stores")).andExpect(status().isUnauthorized());
        var token = signInToken("customer@example.invalid", DEMO_PASSWORD);
        mvc.perform(post("/api/v1/stores").header("Authorization", bearer(token))).andExpect(status().isForbidden());
        mvc.perform(get("/api/v1/admin/overview").header("Authorization", bearer(token))).andExpect(status().isForbidden());
        mvc.perform(get("/api/v1/stores").header("Authorization", "Bearer invalid")).andExpect(status().isUnauthorized());
    }

    @Test
    void actualRecommendationShapeBecomesQuoteAndPickupCandidateWithoutStockChanges() throws Exception {
        var customer = UUID.fromString("10000000-0000-4000-8000-000000000101");
        var before = jdbc.queryForMap("SELECT on_hand, reserved FROM inventory WHERE listing_id = ?", LISTING);
        var candidate = json.readValue(Files.readString(Path.of("../docs/contracts/fixtures/basket-candidate.json")),
                BasketReceiver.Candidate.class);
        var quote = baskets.receive(customer, candidate);
        var slot = jdbc.queryForObject("SELECT id FROM pickup_slot WHERE store_id = ? AND capacity > reserved ORDER BY starts_at LIMIT 1", UUID.class, STORE);
        var request = pickup.prepare(UUID.randomUUID(), quote, slot);
        assertThat(request.lines().getFirst().listingId()).isEqualTo(LISTING);
        assertThat(request.lines().getFirst().expectedPricePerPackage()).isEqualByComparingTo("10.50");
        assertThat(jdbc.queryForMap("SELECT on_hand, reserved FROM inventory WHERE listing_id = ?", LISTING)).isEqualTo(before);
        jdbc.update("UPDATE listing SET discounted_price = 10.00 WHERE id = ?", LISTING);
        assertThat(assertThrows(MarketplaceProblem.class, () -> baskets.receive(customer,
                new BasketReceiver.Candidate(STORE, List.of(new BasketReceiver.Selection(LISTING, 1)), new BigDecimal("10.50")))).code())
                .isEqualTo("PRICE_CHANGED");
    }
}
