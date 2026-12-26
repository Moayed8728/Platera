package com.platera.merchant.operations;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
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
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/** Owned stores, products, listings, pickup windows and the store summary. Synthetic data only. */
class MerchantCatalogIntegrationTest extends PostgresIntegrationTest {
    private static final UUID SHARED_PRODUCT = UUID.fromString("40000000-0000-4000-8000-000000000003");
    private static final UUID CHICKEN = UUID.fromString("30000000-0000-4000-8000-000000000001");
    private static final UUID FOREIGN_STORE = UUID.fromString("20000000-0000-4000-8000-000000000002");

    private UUID merchantId;
    private String token;

    @BeforeEach
    void approvedMerchant() throws Exception {
        String email = "catalog." + UUID.randomUUID() + "@example.invalid";
        var body = registerMerchant(email, PASSWORD).andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString();
        merchantId = UUID.fromString(JsonPath.read(body, "$.id"));
        jdbc.update("UPDATE app_user SET merchant_approval = 'APPROVED' WHERE id = ?", merchantId);
        token = signInToken(email, PASSWORD);
    }

    @Test
    void createsListsAndEditsOwnedStores() throws Exception {
        mvc.perform(auth(get("/api/v1/merchant/stores"))).andExpect(status().isOk())
                .andExpect(jsonPath("$.total").value(0)).andExpect(jsonPath("$.items").isEmpty());

        UUID store = store("  Zeta Surplus  ", "Johor Bahru");
        store("alpha bakery", "Skudai");
        mvc.perform(auth(get("/api/v1/merchant/stores"))).andExpect(status().isOk())
                .andExpect(jsonPath("$.total").value(2))
                .andExpect(jsonPath("$.items[0].name").value("alpha bakery"))
                .andExpect(jsonPath("$.items[1].name").value("Zeta Surplus"))
                .andExpect(jsonPath("$.items[1].active").value(true));
        mvc.perform(auth(get("/api/v1/merchant/stores")).param("size", "1").param("page", "1"))
                .andExpect(jsonPath("$.items.length()").value(1)).andExpect(jsonPath("$.total").value(2));

        send(patch("/api/v1/merchant/stores/{id}", store), """
                {"name":"Zeta Surplus","city":"Johor Bahru","description":"Bakery and deli",
                 "pickupInstructions":"Ring the side bell","active":false}""")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.description").value("Bakery and deli"))
                .andExpect(jsonPath("$.active").value(false));
        // Full replacement: omitted optional text is cleared.
        send(patch("/api/v1/merchant/stores/{id}", store), "{\"name\":\"Zeta Surplus\",\"city\":\"JB\",\"active\":true}")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.description").doesNotExist())
                .andExpect(jsonPath("$.pickupInstructions").doesNotExist());
        mvc.perform(auth(get("/api/v1/merchant/stores/{id}", store))).andExpect(status().isOk())
                .andExpect(jsonPath("$.city").value("JB"));
    }

    @Test
    void rejectsInvalidStoresAndConcealsForeignOnes() throws Exception {
        send(post("/api/v1/merchant/stores"), "{\"name\":\"   \",\"city\":\"JB\"}")
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("INVALID_STORE"));
        send(post("/api/v1/merchant/stores"), "{\"name\":\"" + "x".repeat(121) + "\",\"city\":\"JB\"}")
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("INVALID_STORE"));
        send(post("/api/v1/merchant/stores"), "{\"city\":\"JB\"}")
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.fields[0]").value("name"));
        mvc.perform(auth(get("/api/v1/merchant/stores/{id}", FOREIGN_STORE)))
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("STORE_NOT_FOUND"));
        send(patch("/api/v1/merchant/stores/{id}", FOREIGN_STORE), "{\"name\":\"Mine\",\"city\":\"JB\",\"active\":false}")
                .andExpect(status().isNotFound());
        for (var path : List.of("/summary", "/listings", "/pickup-slots")) {
            mvc.perform(auth(get("/api/v1/merchant/stores/{id}" + path, FOREIGN_STORE)))
                    .andExpect(status().isNotFound());
        }
        assertThat(jdbc.queryForObject("SELECT active FROM store WHERE id = ?", Boolean.class, FOREIGN_STORE)).isTrue();
    }

    @Test
    void ownedProductsKeepUnknownSafetyEvidenceAndLockListedIdentity() throws Exception {
        var created = send(post("/api/v1/merchant/products"), """
                {"name":"Jasmine rice","category":"Grains","packageQuantity":"1000.000","packageUnit":"G"}""")
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.packageQuantity").value("1000"))
                .andExpect(jsonPath("$.ingredientId").doesNotExist())
                .andExpect(jsonPath("$.listed").value(false))
                .andExpect(jsonPath("$.dietaryEvidence").value("UNKNOWN"))
                .andExpect(jsonPath("$.allergenEvidence").value("UNKNOWN"))
                .andReturn().getResponse().getContentAsString();
        UUID product = UUID.fromString(JsonPath.read(created, "$.id"));
        assertThat(jdbc.queryForObject("SELECT merchant_id FROM product WHERE id = ?", UUID.class, product))
                .isEqualTo(merchantId);

        // Unlisted: identity can still change, including the canonical ingredient.
        send(patch("/api/v1/merchant/products/{id}", product), """
                {"name":"Chicken thigh","packageQuantity":"750","packageUnit":"G","ingredientId":"%s","active":true}"""
                .formatted(CHICKEN))
                .andExpect(status().isOk()).andExpect(jsonPath("$.ingredientId").value(CHICKEN.toString()))
                .andExpect(jsonPath("$.category").doesNotExist());

        UUID store = store("Product Shop", "JB");
        send(post("/api/v1/merchant/stores/{id}/listings", store), """
                {"productId":"%s","originalPrice":"20.00","discountedPrice":"12.00","expiresAt":"%s","onHand":2}"""
                .formatted(product, Instant.now().plus(2, ChronoUnit.DAYS))).andExpect(status().isCreated());

        send(patch("/api/v1/merchant/products/{id}", product), """
                {"name":"Chicken thigh","packageQuantity":"500","packageUnit":"G","ingredientId":"%s","active":true}"""
                .formatted(CHICKEN))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("PRODUCT_IN_USE"));
        // Description, category and activation stay editable once listed.
        send(patch("/api/v1/merchant/products/{id}", product), """
                {"name":"Chicken thigh","description":"Boneless","category":"Meat","packageQuantity":"750.0",
                 "packageUnit":"G","ingredientId":"%s","active":false}""".formatted(CHICKEN))
                .andExpect(status().isOk()).andExpect(jsonPath("$.listed").value(true))
                .andExpect(jsonPath("$.active").value(false));
        mvc.perform(auth(get("/api/v1/merchant/products"))).andExpect(jsonPath("$.total").value(1));
    }

    @Test
    void rejectsInvalidProductsAndNeverExposesSharedOrForeignOnes() throws Exception {
        send(post("/api/v1/merchant/products"), "{\"name\":\"Eggs\",\"packageQuantity\":\"6.5\",\"packageUnit\":\"EACH\"}")
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("INVALID_PRODUCT"));
        send(post("/api/v1/merchant/products"), "{\"name\":\"Milk\",\"packageQuantity\":\"1.0001\",\"packageUnit\":\"ML\"}")
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.fields[0]").value("packageQuantity"));
        send(post("/api/v1/merchant/products"), "{\"name\":\"Milk\",\"packageQuantity\":\"1\",\"packageUnit\":\"KG\"}")
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("MALFORMED_REQUEST"));
        send(post("/api/v1/merchant/products"), """
                {"name":"Milk","packageQuantity":"1000","packageUnit":"ML","ingredientId":"%s"}"""
                .formatted(UUID.randomUUID()))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("UNKNOWN_INGREDIENT"));
        mvc.perform(auth(get("/api/v1/merchant/products/{id}", SHARED_PRODUCT)))
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("PRODUCT_NOT_FOUND"));
        send(patch("/api/v1/merchant/products/{id}", SHARED_PRODUCT),
                "{\"name\":\"Mine\",\"packageQuantity\":\"1\",\"packageUnit\":\"G\",\"active\":false}")
                .andExpect(status().isNotFound());
        assertThat(jdbc.queryForObject("SELECT active FROM product WHERE id = ?", Boolean.class, SHARED_PRODUCT))
                .isTrue();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM product WHERE merchant_id = ?", Integer.class, merchantId))
                .isZero();
    }

    @Test
    void ownedListingsShowEveryStateAndTheSummaryCountsRealRows() throws Exception {
        UUID store = store("Summary Shop", "JB");
        Instant now = Instant.now();
        UUID live = listing(store, "16.00", "9.60", now.plus(3, ChronoUnit.DAYS), 10, true);
        UUID low = listing(store, "8.00", "5.00", now.plus(12, ChronoUnit.HOURS), 2, true);
        UUID inactive = listing(store, "6.00", "3.00", now.plus(5, ChronoUnit.DAYS), 4, false);
        UUID hidden = listing(store, "9.00", "4.50", now.plus(4, ChronoUnit.DAYS), 3, true);
        jdbc.update("UPDATE listing SET moderation_status = 'HIDDEN' WHERE id = ?", hidden);
        jdbc.update("UPDATE inventory SET reserved = 4 WHERE listing_id = ?", live);
        UUID expired = listing(store, "7.00", "3.50", now.plus(1, ChronoUnit.DAYS), 1, true);
        jdbc.update("UPDATE listing SET expires_at = now() - interval '1 hour' WHERE id = ?", expired);
        send(post("/api/v1/merchant/stores/{id}/pickup-slots", store),
                "{\"startsAt\":\"%s\",\"endsAt\":\"%s\",\"capacity\":5}".formatted(now.plus(1, ChronoUnit.DAYS),
                        now.plus(1, ChronoUnit.DAYS).plus(1, ChronoUnit.HOURS))).andExpect(status().isCreated());

        mvc.perform(auth(get("/api/v1/merchant/stores/{id}/listings", store))).andExpect(status().isOk())
                .andExpect(jsonPath("$.total").value(5))
                .andExpect(jsonPath("$.items[0].id").value(expired.toString()))
                .andExpect(jsonPath("$.items[0].eligibility").value("EXPIRED"))
                .andExpect(jsonPath("$.items[1].id").value(low.toString()))
                .andExpect(jsonPath("$.items[1].eligibility").value("AVAILABLE"))
                .andExpect(jsonPath("$.items[2].id").value(live.toString()))
                .andExpect(jsonPath("$.items[2].discountAmount").value("6.40"))
                .andExpect(jsonPath("$.items[2].discountPercentage").value("40.00"))
                .andExpect(jsonPath("$.items[2].onHand").value(10))
                .andExpect(jsonPath("$.items[2].reserved").value(4))
                .andExpect(jsonPath("$.items[2].unreservedPackages").value(6))
                .andExpect(jsonPath("$.items[2].availablePackages").value(6))
                .andExpect(jsonPath("$.items[3].moderation").value("HIDDEN"))
                .andExpect(jsonPath("$.items[3].availablePackages").value(0))
                .andExpect(jsonPath("$.items[3].unreservedPackages").value(3))
                .andExpect(jsonPath("$.items[4].active").value(false))
                .andExpect(jsonPath("$.items[4].eligibility").value("INACTIVE"));

        mvc.perform(auth(get("/api/v1/merchant/stores/{id}/summary", store))).andExpect(status().isOk())
                .andExpect(jsonPath("$.activeListings").value(4))
                .andExpect(jsonPath("$.purchasableListings").value(2))
                .andExpect(jsonPath("$.onHandPackages").value(15))
                .andExpect(jsonPath("$.reservedPackages").value(4))
                .andExpect(jsonPath("$.availablePackages").value(8))
                .andExpect(jsonPath("$.lowStockListings").value(2))
                .andExpect(jsonPath("$.outOfStockListings").value(0))
                .andExpect(jsonPath("$.expiringSoonListings").value(1))
                .andExpect(jsonPath("$.expiredActiveListings").value(1))
                .andExpect(jsonPath("$.hiddenListings").value(1))
                .andExpect(jsonPath("$.upcomingPickupSlots").value(1))
                .andExpect(jsonPath("$.upcomingPickupCapacity").value(5))
                .andExpect(jsonPath("$.upcomingPickupBooked").value(0));
    }

    @Test
    void pickupWindowsResizeWithoutDisplacingBookings() throws Exception {
        UUID store = store("Pickup Shop", "JB");
        Instant start = Instant.now().plus(2, ChronoUnit.DAYS).truncatedTo(ChronoUnit.HOURS);
        var body = send(post("/api/v1/merchant/stores/{id}/pickup-slots", store),
                "{\"startsAt\":\"%s\",\"endsAt\":\"%s\",\"capacity\":5}".formatted(start, start.plusSeconds(3600)))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        UUID slot = UUID.fromString(JsonPath.read(body, "$.id"));

        send(patch("/api/v1/merchant/stores/{s}/pickup-slots/{id}", store, slot),
                "{\"startsAt\":\"%s\",\"endsAt\":\"%s\"}".formatted(start.plusSeconds(1800), start.plusSeconds(5400)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.startsAt").value(start.plusSeconds(1800).toString()));
        jdbc.update("UPDATE pickup_slot SET reserved = 3 WHERE id = ?", slot);

        send(patch("/api/v1/merchant/stores/{s}/pickup-slots/{id}", store, slot), "{\"capacity\":2}")
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("CAPACITY_BELOW_BOOKED"));
        send(patch("/api/v1/merchant/stores/{s}/pickup-slots/{id}", store, slot),
                "{\"endsAt\":\"%s\"}".formatted(start.plusSeconds(9000)))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("PICKUP_BOOKED"));
        send(patch("/api/v1/merchant/stores/{s}/pickup-slots/{id}", store, slot), "{\"capacity\":3}")
                .andExpect(status().isOk()).andExpect(jsonPath("$.remaining").value(0));
        send(patch("/api/v1/merchant/stores/{s}/pickup-slots/{id}", store, slot), "{}")
                .andExpect(status().isBadRequest());
        send(patch("/api/v1/merchant/stores/{s}/pickup-slots/{id}", store, UUID.randomUUID()), "{\"capacity\":3}")
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("PICKUP_NOT_FOUND"));

        jdbc.update("UPDATE pickup_slot SET starts_at = now() - interval '1 hour', ends_at = now() + interval '1 hour'"
                + " WHERE id = ?", slot);
        send(patch("/api/v1/merchant/stores/{s}/pickup-slots/{id}", store, slot), "{\"capacity\":9}")
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("PICKUP_STARTED"));
        mvc.perform(auth(get("/api/v1/merchant/stores/{id}/pickup-slots", store)))
                .andExpect(jsonPath("$.total").value(1)).andExpect(jsonPath("$.items[0].capacity").value(3))
                .andExpect(jsonPath("$.items[0].reserved").value(3));
    }

    @Test
    void storeCreationRequiresCurrentApproval() throws Exception {
        jdbc.update("UPDATE app_user SET status = 'DISABLED' WHERE id = ?", merchantId);
        send(post("/api/v1/merchant/stores"), "{\"name\":\"Late\",\"city\":\"JB\"}").andExpect(status().isUnauthorized());
        jdbc.update("UPDATE app_user SET status = 'ACTIVE', merchant_approval = 'PENDING' WHERE id = ?", merchantId);
        send(post("/api/v1/merchant/stores"), "{\"name\":\"Late\",\"city\":\"JB\"}").andExpect(status().isForbidden());
        assertThat(jdbc.queryForObject("SELECT count(*) FROM store WHERE merchant_id = ?", Integer.class, merchantId))
                .isZero();
    }

    @Test
    void storageDateIsConfirmedByTheOwnerAndNeverOutlivesTheBatch() throws Exception {
        UUID store = store("Label Shop", "JB");
        Instant now = Instant.now().truncatedTo(ChronoUnit.SECONDS);
        UUID listing = listing(store, "16.00", "9.60", now.plus(3, ChronoUnit.DAYS), 4, true);
        assertStorage(store, null);

        Instant label = now.plus(2, ChronoUnit.DAYS);
        for (var body : List.of("{\"storageUntil\":\"" + label + "\"}",
                "{\"storageUntil\":\"" + label + "\",\"confirmed\":false}", "{\"confirmed\":true}")) {
            send(put(STORAGE, store, listing), body).andExpect(status().isBadRequest());
        }
        declare(store, listing, now.minus(1, ChronoUnit.HOURS)).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("STORAGE_NOT_FUTURE"));
        assertStorage(store, null);

        declare(store, listing, label).andExpect(status().isOk())
                .andExpect(jsonPath("$.listingId").value(listing.toString()))
                .andExpect(jsonPath("$.storageUntil").value(label.toString()));
        assertStorage(store, label);
        assertThat(jdbc.queryForObject("SELECT source FROM cognitive_listing_storage_evidence WHERE listing_id = ?",
                String.class, listing)).isEqualTo("MERCHANT_LABEL_CHECK:" + merchantId);
        Instant corrected = now.plus(1, ChronoUnit.DAYS);
        declare(store, listing, corrected).andExpect(status().isOk());

        // The same packages at another price, or fewer of them, are still the ones that were checked.
        change(store, listing, "{\"discountedPrice\":\"8.00\",\"onHand\":3}");
        change(store, listing, "{\"expiresAt\":\"" + now.plus(3, ChronoUnit.DAYS) + "\"}");
        assertStorage(store, corrected);
        // More packages or a new deadline may be another batch.
        change(store, listing, "{\"onHand\":5}");
        assertStorage(store, null);
        declare(store, listing, label).andExpect(status().isOk());
        change(store, listing, "{\"expiresAt\":\"" + now.plus(4, ChronoUnit.DAYS) + "\"}");
        assertStorage(store, null);

        declare(store, listing, label).andExpect(status().isOk());
        for (int attempt = 0; attempt < 2; attempt++) {
            mvc.perform(auth(delete(STORAGE, store, listing))).andExpect(status().isNoContent());
        }
        assertStorage(store, null);
    }

    @Test
    void storageDatesOfForeignListingsCannotBeSetOrRemoved() throws Exception {
        UUID foreign = UUID.fromString("50000000-0000-4000-8000-000000000004");
        UUID own = store("Own Shop", "JB");
        Instant label = Instant.now().plus(2, ChronoUnit.DAYS);
        for (var store : List.of(FOREIGN_STORE, own)) {
            declare(store, foreign, label).andExpect(status().isNotFound());
            mvc.perform(auth(delete(STORAGE, store, foreign))).andExpect(status().isNotFound());
        }
        assertThat(jdbc.queryForObject("SELECT count(*) FROM cognitive_listing_storage_evidence WHERE source LIKE ?",
                Integer.class, "%" + merchantId)).isZero();
    }

    private static final String STORAGE = "/api/v1/merchant/stores/{s}/listings/{l}/storage-evidence";

    private ResultActions declare(UUID store, UUID listing, Instant until) throws Exception {
        return send(put(STORAGE, store, listing), "{\"storageUntil\":\"" + until + "\",\"confirmed\":true}");
    }

    private void change(UUID store, UUID listing, String body) throws Exception {
        send(patch("/api/v1/merchant/stores/{s}/listings/{l}", store, listing), body).andExpect(status().isOk());
    }

    private void assertStorage(UUID store, Instant expected) throws Exception {
        mvc.perform(auth(get("/api/v1/merchant/stores/{id}/listings", store))).andExpect(status().isOk())
                .andExpect(jsonPath("$.items[0].storageUntil").value(expected == null ? null : expected.toString()));
    }

    private UUID store(String name, String city) throws Exception {
        var body = send(post("/api/v1/merchant/stores"), "{\"name\":\"%s\",\"city\":\"%s\"}".formatted(name, city))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return UUID.fromString(JsonPath.read(body, "$.id"));
    }

    private UUID listing(UUID store, String original, String discounted, Instant expiry, int onHand, boolean active)
            throws Exception {
        var body = send(post("/api/v1/merchant/stores/{id}/listings", store), """
                {"productId":"%s","originalPrice":"%s","discountedPrice":"%s","expiresAt":"%s","onHand":%d}"""
                .formatted(SHARED_PRODUCT, original, discounted, expiry, onHand))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        UUID id = UUID.fromString(JsonPath.read(body, "$.id"));
        if (active) {
            send(patch("/api/v1/merchant/stores/{s}/listings/{id}", store, id), "{\"active\":true}")
                    .andExpect(status().isOk());
        }
        return id;
    }

    private MockHttpServletRequestBuilder auth(MockHttpServletRequestBuilder request) {
        return request.header("Authorization", bearer(token));
    }

    private ResultActions send(MockHttpServletRequestBuilder request, String json) throws Exception {
        return mvc.perform(auth(request).contentType(MediaType.APPLICATION_JSON).content(json));
    }
}
