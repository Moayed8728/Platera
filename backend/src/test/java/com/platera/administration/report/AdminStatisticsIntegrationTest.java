package com.platera.administration.report;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/** Counts real orders made through checkout, cancellation and fulfillment. The database is shared: assert changes. */
class AdminStatisticsIntegrationTest extends PostgresIntegrationTest {
    private static final String SHARED_PRODUCT = "40000000-0000-4000-8000-000000000003";

    @Test
    void countsPlacedAndCollectedOrdersOfEveryStore() throws Exception {
        var admin = signInToken("admin@example.invalid", DEMO_PASSWORD);
        var before = statistics(admin);
        assertThat(before).containsOnlyKeys("ordersPlaced", "ordersCollected");

        var first = new Shop("stats.first@example.invalid");
        var second = new Shop("stats.second@example.invalid");
        register("stats.buyer@example.invalid", PASSWORD).andExpect(status().isCreated());
        var buyer = signInToken("stats.buyer@example.invalid", PASSWORD);

        var collected = first.order(buyer);
        var cancelled = second.order(buyer);
        assertChange(before, statistics(admin), 2, 0);

        send(post("/api/v1/orders/{id}/cancel", cancelled), buyer, "", "$.status", "CANCELLED");
        first.fulfill(collected, "READY_FOR_PICKUP");
        // A cancelled order was still placed; an order waiting for pickup is not collected yet.
        assertChange(before, statistics(admin), 2, 0);

        first.fulfill(collected, "COLLECTED");
        assertChange(before, statistics(admin), 2, 1);
    }

    @Test
    void onlyAdministratorsReadThem() throws Exception {
        mvc.perform(get("/api/v1/admin/statistics")).andExpect(status().isUnauthorized());
        for (var email : new String[] {"customer@example.invalid", "merchant@example.invalid"}) {
            mvc.perform(get("/api/v1/admin/statistics")
                            .header("Authorization", bearer(signInToken(email, DEMO_PASSWORD))))
                    .andExpect(status().isForbidden()).andExpect(jsonPath("$.code").value("FORBIDDEN"));
        }
    }

    private Map<String, Integer> statistics(String admin) throws Exception {
        return JsonPath.read(mvc.perform(get("/api/v1/admin/statistics").header("Authorization", bearer(admin)))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString(), "$");
    }

    private static void assertChange(Map<String, Integer> before, Map<String, Integer> now, int placed,
            int collected) {
        assertThat(now.get("ordersPlaced") - before.get("ordersPlaced")).isEqualTo(placed);
        assertThat(now.get("ordersCollected") - before.get("ordersCollected")).isEqualTo(collected);
    }

    private String send(MockHttpServletRequestBuilder request, String token, String json, String path)
            throws Exception {
        return JsonPath.read(mvc.perform(request.header("Authorization", bearer(token))
                        .contentType(MediaType.APPLICATION_JSON).content(json))
                .andExpect(status().is2xxSuccessful()).andReturn().getResponse().getContentAsString(), path);
    }

    private void send(MockHttpServletRequestBuilder request, String token, String json, String path, String expected)
            throws Exception {
        assertThat(send(request, token, json, path)).isEqualTo(expected);
    }

    /** An approved merchant with one store, listing and pickup window, all created through the API. */
    private final class Shop {
        final String merchant;
        final String store;
        final String listing;
        final String slot;

        Shop(String email) throws Exception {
            registerMerchant(email, PASSWORD).andExpect(status().isCreated());
            jdbc.update("UPDATE app_user SET merchant_approval = 'APPROVED' WHERE email = ?", email);
            merchant = signInToken(email, PASSWORD);
            store = send(post("/api/v1/merchant/stores"), merchant,
                    "{\"name\":\"Statistics Shop\",\"city\":\"Johor Bahru\"}", "$.id");
            var start = Instant.now().plus(1, ChronoUnit.DAYS).truncatedTo(ChronoUnit.SECONDS);
            listing = send(post("/api/v1/merchant/stores/{s}/listings", store), merchant, """
                    {"productId":"%s","originalPrice":"8.00","discountedPrice":"5.00","expiresAt":"%s","onHand":4}"""
                    .formatted(SHARED_PRODUCT, start.plus(2, ChronoUnit.DAYS)), "$.id");
            send(patch("/api/v1/merchant/stores/{s}/listings/{l}", store, listing), merchant, "{\"active\":true}", "$.id");
            slot = send(post("/api/v1/merchant/stores/{s}/pickup-slots", store), merchant,
                    "{\"startsAt\":\"%s\",\"endsAt\":\"%s\",\"capacity\":3}"
                            .formatted(start, start.plusSeconds(3600)), "$.id");
        }

        String order(String buyer) throws Exception {
            send(put("/api/v1/cart"), buyer,
                    "{\"items\":[{\"listingId\":\"%s\",\"packages\":1}]}".formatted(listing), "$.revision");
            var intent = send(post("/api/v1/checkout/intents"), buyer, "", "$.id");
            return send(post("/api/v1/checkout").header("Idempotency-Key", UUID.randomUUID().toString()), buyer,
                    "{\"intentId\":\"%s\",\"pickupSlotId\":\"%s\",\"expectedTotal\":\"5.00\"}"
                            .formatted(intent, slot), "$.id");
        }

        void fulfill(String order, String status) throws Exception {
            send(patch("/api/v1/merchant/stores/{s}/orders/{o}", store, order), merchant,
                    "{\"status\":\"" + status + "\"}", "$.status", status);
        }
    }
}
