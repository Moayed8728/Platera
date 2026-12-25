package com.platera.marketplace.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.platera.administration.PostgresIntegrationTest;
import com.platera.marketplace.catalog.CatalogReadPort;
import org.springframework.beans.factory.annotation.Autowired;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

class MarketplaceCheckoutIntegrationTest extends PostgresIntegrationTest {
    private static final String LISTING = "50000000-0000-4000-8000-000000000004";
    private static final String STORE = "20000000-0000-4000-8000-000000000002";

    @Autowired CatalogReadPort catalog;

    @Test
    void persistsOneStoreCartAndCreatesARevalidatedIntent() throws Exception {
        assertThat(catalog.findListing(UUID.fromString(LISTING))).isPresent();
        var token = signInToken("customer@example.invalid", DEMO_PASSWORD);
        mvc.perform(put("/api/v1/cart").header("Authorization", bearer(token))
                        .contentType(MediaType.APPLICATION_JSON).content("{\"items\":[{\"listingId\":\"" + LISTING
                                + "\",\"packages\":1}]}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.items[0].listingId").value(LISTING))
                .andExpect(jsonPath("$.total").value("10.50"));

        var intentResponse = mvc.perform(post("/api/v1/checkout/intents")
                        .header("Authorization", bearer(token)))
                .andExpect(status().isCreated()).andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn().getResponse().getContentAsString();
        var intent = new tools.jackson.databind.ObjectMapper().readTree(intentResponse).get("id").asText();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM checkout_intent_line WHERE intent_id = ?",
                Integer.class, UUID.fromString(intent))).isEqualTo(1);
        assertThat(jdbc.queryForObject("SELECT store_id FROM marketplace_cart WHERE customer_id = "
                + "(SELECT id FROM app_user WHERE email = 'customer@example.invalid')", UUID.class).toString())
                .isEqualTo(STORE);
    }

    @Test
    void rejectedCheckoutPersistsNoOrderOrReservation() throws Exception {
        // The Merchant reservation writer now exists (MER-002 V11). A full pickup window still fails closed: no order,
        // no stock hold and no booking. Successful checkouts are covered by MerchantCheckoutIntegrationTest on its
        // own synthetic store, so shared fixture stock is never consumed here.
        var token = signInToken("customer@example.invalid", DEMO_PASSWORD);
        mvc.perform(put("/api/v1/cart").header("Authorization", bearer(token))
                        .contentType(MediaType.APPLICATION_JSON).content("{\"items\":[{\"listingId\":\"" + LISTING
                                + "\",\"packages\":1}]}"))
                .andExpect(status().isOk());
        var intent = new tools.jackson.databind.ObjectMapper().readTree(mvc.perform(
                        post("/api/v1/checkout/intents").header("Authorization", bearer(token)))
                .andReturn().getResponse().getContentAsString()).get("id").asText();
        var fullSlot = "70000000-0000-4000-8000-000000000002";
        var reservedBefore = jdbc.queryForObject("SELECT reserved FROM inventory WHERE listing_id = ?::uuid",
                Integer.class, LISTING);
        mvc.perform(post("/api/v1/checkout").header("Authorization", bearer(token))
                        .header("Idempotency-Key", UUID.randomUUID().toString()).contentType(MediaType.APPLICATION_JSON)
                        .content("{\"intentId\":\"" + intent + "\",\"pickupSlotId\":\"" + fullSlot
                                + "\",\"expectedTotal\":\"10.50\"}"))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("PICKUP_UNAVAILABLE"));
        assertThat(jdbc.queryForObject("SELECT count(*) FROM marketplace_order WHERE checkout_intent_id = ?::uuid",
                Integer.class, intent)).isZero();
        assertThat(jdbc.queryForObject("SELECT reserved FROM inventory WHERE listing_id = ?::uuid", Integer.class,
                LISTING)).isEqualTo(reservedBefore);
    }

    @Test
    void customerRoutesRequireAuthenticationAndRejectNonCustomerAccounts() throws Exception {
        mvc.perform(get("/api/v1/cart")).andExpect(status().isUnauthorized());
        var token = signInToken("admin@example.invalid", DEMO_PASSWORD);
        mvc.perform(get("/api/v1/cart").header("Authorization", bearer(token)))
                .andExpect(status().isForbidden());
    }

    @Test
    void browserCheckoutPreflightAllowsIdempotencyKeyOnlyOnCheckoutCommit() throws Exception {
        mvc.perform(options("/api/v1/checkout")
                        .header("Origin", "http://localhost:7357")
                        .header("Access-Control-Request-Method", "POST")
                        .header("Access-Control-Request-Headers", "authorization,content-type,idempotency-key"))
                .andExpect(status().isOk())
                .andExpect(header().string("Access-Control-Allow-Headers", org.hamcrest.Matchers.containsString("idempotency-key")));
        mvc.perform(options("/api/v1/checkout/intents")
                        .header("Origin", "http://localhost:7357")
                        .header("Access-Control-Request-Method", "POST")
                        .header("Access-Control-Request-Headers", "idempotency-key"))
                .andExpect(status().isForbidden());
    }
}
