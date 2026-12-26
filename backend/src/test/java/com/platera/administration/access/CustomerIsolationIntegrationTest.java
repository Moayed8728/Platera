package com.platera.administration.access;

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
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/**
 * One customer cannot see or use another customer's cart, checkout intent or order: the commerce side of a
 * recommendation that becomes a cart. Uses its own merchant, store and customers. All data is synthetic.
 */
class CustomerIsolationIntegrationTest extends PostgresIntegrationTest {
    private static final UUID SHARED_PRODUCT = UUID.fromString("40000000-0000-4000-8000-000000000003");

    private String merchant;
    private String store;
    private String listing;
    private String slot;
    private String owner;
    private String stranger;

    @BeforeEach
    void storeAndTwoCustomers() throws Exception {
        var email = "isolation.seller." + UUID.randomUUID() + "@example.invalid";
        var seller = id(registerMerchant(email, PASSWORD));
        jdbc.update("UPDATE app_user SET merchant_approval = 'APPROVED' WHERE id = ?::uuid", seller);
        merchant = signInToken(email, PASSWORD);
        store = id(send(merchant, post("/api/v1/merchant/stores"),
                "{\"name\":\"Isolation Test Shop\",\"city\":\"Johor Bahru\"}"));
        listing = id(send(merchant, post("/api/v1/merchant/stores/{s}/listings", store), """
                {"productId":"%s","originalPrice":"8.00","discountedPrice":"5.00","expiresAt":"%s","onHand":6}"""
                .formatted(SHARED_PRODUCT, Instant.now().plus(3, ChronoUnit.DAYS))));
        send(merchant, patch("/api/v1/merchant/stores/{s}/listings/{l}", store, listing), "{\"active\":true}")
                .andExpect(status().isOk());
        var start = Instant.now().plus(1, ChronoUnit.DAYS);
        slot = id(send(merchant, post("/api/v1/merchant/stores/{s}/pickup-slots", store),
                "{\"startsAt\":\"%s\",\"endsAt\":\"%s\",\"capacity\":5}".formatted(start, start.plusSeconds(3600))));
        owner = customer();
        stranger = customer();
    }

    @Test
    void cartsAndCheckoutIntentsBelongToOneCustomer() throws Exception {
        var intent = fillCartAndCreateIntent(owner);

        send(stranger, get("/api/v1/cart"), null).andExpect(status().isOk())
                .andExpect(jsonPath("$.items").isEmpty());
        checkout(stranger, intent, UUID.randomUUID()).andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("CHECKOUT_INTENT_NOT_FOUND"));

        assertThat(ordersFor(intent)).isZero();
        send(owner, get("/api/v1/cart"), null).andExpect(jsonPath("$.items[0].packages").value(2));
    }

    @Test
    void ordersAreConcealedFromOtherCustomers() throws Exception {
        var order = id(checkout(owner, fillCartAndCreateIntent(owner), UUID.randomUUID()));

        send(stranger, get("/api/v1/orders"), null).andExpect(status().isOk()).andExpect(jsonPath("$.total").value(0));
        // The same answer as for an order that does not exist, so an identifier cannot be probed.
        for (var target : new String[] {order, UUID.randomUUID().toString()}) {
            send(stranger, get("/api/v1/orders/{o}", target), null).andExpect(status().isNotFound())
                    .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));
            send(stranger, post("/api/v1/orders/{o}/cancel", target), null).andExpect(status().isNotFound())
                    .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));
        }

        send(owner, get("/api/v1/orders/{o}", order), null).andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("PLACED"));
    }

    @Test
    void aReplayKeyOfAnotherCustomerRevealsNothing() throws Exception {
        var intent = fillCartAndCreateIntent(owner);
        var key = UUID.randomUUID();
        var order = id(checkout(owner, intent, key));

        checkout(stranger, intent, key).andExpect(status().isNotFound());
        checkout(owner, intent, key).andExpect(status().isOk()).andExpect(jsonPath("$.id").value(order));
        assertThat(ordersFor(intent)).isOne();
    }

    /** What a later plan repair would react to: new prices and cart contents never reach a placed order. */
    @Test
    void aPlacedOrderKeepsItsTermsWhenPricesAndTheCartChange() throws Exception {
        var order = id(checkout(owner, fillCartAndCreateIntent(owner), UUID.randomUUID()));

        send(merchant, patch("/api/v1/merchant/stores/{s}/listings/{l}", store, listing),
                "{\"discountedPrice\":\"6.50\"}").andExpect(status().isOk());
        send(owner, put("/api/v1/cart"), items(1)).andExpect(status().isOk());

        send(owner, get("/api/v1/orders/{o}", order), null).andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("PLACED"))
                .andExpect(jsonPath("$.total").value("10.00"))
                .andExpect(jsonPath("$.items[0].packages").value(2));
    }

    private String fillCartAndCreateIntent(String customer) throws Exception {
        send(customer, put("/api/v1/cart"), items(2)).andExpect(status().isOk());
        return id(send(customer, post("/api/v1/checkout/intents"), null));
    }

    private String items(int packages) {
        return "{\"items\":[{\"listingId\":\"%s\",\"packages\":%d}]}".formatted(listing, packages);
    }

    private ResultActions checkout(String customer, String intent, UUID key) throws Exception {
        return send(customer, post("/api/v1/checkout").header("Idempotency-Key", key),
                "{\"intentId\":\"%s\",\"pickupSlotId\":\"%s\",\"expectedTotal\":\"10.00\"}".formatted(intent, slot));
    }

    private int ordersFor(String intent) {
        return jdbc.queryForObject("SELECT count(*) FROM marketplace_order WHERE checkout_intent_id = ?::uuid",
                Integer.class, intent);
    }

    private String customer() throws Exception {
        var email = "isolation.buyer." + UUID.randomUUID() + "@example.invalid";
        register(email, PASSWORD).andExpect(status().isCreated());
        return signInToken(email, PASSWORD);
    }

    private ResultActions send(String token, MockHttpServletRequestBuilder request, String json) throws Exception {
        request.header("Authorization", bearer(token));
        return mvc.perform(json == null ? request : request.contentType(MediaType.APPLICATION_JSON).content(json));
    }

    private static String id(ResultActions created) throws Exception {
        return JsonPath.read(created.andExpect(status().isCreated()).andReturn().getResponse().getContentAsString(),
                "$.id");
    }
}
