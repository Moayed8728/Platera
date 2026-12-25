package com.platera.merchant.operations;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.beans.factory.annotation.Autowired;

/**
 * Owned listing and pickup writes through the real security chain against embedded PostgreSQL. Every test makes its
 * own approved merchant and store, so shared dev fixtures and other suites are untouched. All data is synthetic.
 */
class MerchantOperationsIntegrationTest extends PostgresIntegrationTest {
    /** Shared catalog product from the dev fixture: no owner, active, 500 g. */
    private static final UUID SHARED_PRODUCT = UUID.fromString("40000000-0000-4000-8000-000000000003");
    /** Store owned by the demo merchant market@example.invalid. */
    private static final UUID FOREIGN_STORE = UUID.fromString("20000000-0000-4000-8000-000000000002");

    @Autowired PlatformTransactionManager transactions;

    private UUID merchantId;
    private String token;
    private UUID storeId;

    @BeforeEach
    void approvedMerchantWithStore() throws Exception {
        String email = "owner." + UUID.randomUUID() + "@example.invalid";
        var body = registerMerchant(email, PASSWORD).andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString();
        merchantId = UUID.fromString(JsonPath.read(body, "$.id"));
        jdbc.update("UPDATE app_user SET merchant_approval = 'APPROVED' WHERE id = ?", merchantId);
        token = signInToken(email, PASSWORD);
        storeId = UUID.randomUUID();
        jdbc.update("INSERT INTO store (id, merchant_id, name, city) VALUES (?, ?, 'Test Surplus Shop', 'Johor Bahru')",
                storeId, merchantId);
    }

    @Test
    void createsInactiveListingWithInventoryThenActivatesIt() throws Exception {
        var expiry = future(3);
        var created = createListing(storeId, SHARED_PRODUCT, "16.00", "9.60", expiry, 5)
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.storeId").value(storeId.toString()))
                .andExpect(jsonPath("$.productId").value(SHARED_PRODUCT.toString()))
                .andExpect(jsonPath("$.name").value("Chicken breast, 500 g"))
                .andExpect(jsonPath("$.originalPrice").value("16.00"))
                .andExpect(jsonPath("$.discountedPrice").value("9.60"))
                .andExpect(jsonPath("$.packageQuantity").value("500"))
                .andExpect(jsonPath("$.packageUnit").value("G"))
                // New listings start inactive, so nothing is purchasable yet.
                .andExpect(jsonPath("$.availablePackages").value(0))
                .andReturn().getResponse().getContentAsString();
        UUID listingId = UUID.fromString(JsonPath.read(created, "$.id"));
        assertThat(jdbc.queryForObject("SELECT on_hand FROM inventory WHERE listing_id = ?", Integer.class, listingId))
                .isEqualTo(5);
        assertThat(jdbc.queryForObject("SELECT moderation_status FROM listing WHERE id = ?", String.class, listingId))
                .isEqualTo("VISIBLE");

        updateListing(storeId, listingId, "{\"active\":true}")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.availablePackages").value(5));
    }

    @Test
    void listsOwnedProductsButConcealsAnotherMerchantsProducts() throws Exception {
        UUID owned = product(merchantId, true);
        createListing(storeId, owned, "5.00", "2.50", future(2), 1).andExpect(status().isCreated());

        UUID other = UUID.fromString(JsonPath.read(registerMerchant("other." + UUID.randomUUID() + "@example.invalid",
                PASSWORD).andReturn().getResponse().getContentAsString(), "$.id"));
        createListing(storeId, product(other, true), "5.00", "2.50", future(2), 1)
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("PRODUCT_NOT_FOUND"));
        createListing(storeId, UUID.randomUUID(), "5.00", "2.50", future(2), 1)
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("PRODUCT_NOT_FOUND"));
        createListing(storeId, product(merchantId, false), "5.00", "2.50", future(2), 1)
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("PRODUCT_INACTIVE"));
    }

    @Test
    void anotherMerchantsStoreAndListingsAreConcealed() throws Exception {
        createListing(FOREIGN_STORE, SHARED_PRODUCT, "16.00", "9.60", future(3), 1)
                .andExpect(status().isNotFound())
                .andExpect(content().contentTypeCompatibleWith("application/problem+json"))
                .andExpect(jsonPath("$.code").value("STORE_NOT_FOUND"));
        updateListing(FOREIGN_STORE, UUID.fromString("50000000-0000-4000-8000-000000000004"), "{\"onHand\":99}")
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("STORE_NOT_FOUND"));
        // A foreign listing addressed through the caller's own store is equally unknown.
        updateListing(storeId, UUID.fromString("50000000-0000-4000-8000-000000000004"), "{\"onHand\":99}")
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("LISTING_NOT_FOUND"));
        createPickup(FOREIGN_STORE, future(1), future(1).plus(1, ChronoUnit.HOURS), 3)
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("STORE_NOT_FOUND"));
        assertThat(jdbc.queryForObject(
                "SELECT on_hand FROM inventory WHERE listing_id = '50000000-0000-4000-8000-000000000004'",
                Integer.class)).isEqualTo(2);
    }

    @Test
    void rejectsInvalidPricesQuantitiesAndExpiry() throws Exception {
        createListing(storeId, SHARED_PRODUCT, "10.00", "10.00", future(1), 1)
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("INVALID_PRICE"));
        createListing(storeId, SHARED_PRODUCT, "0.00", "0.00", future(1), 1)
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("INVALID_PRICE"));
        createListing(storeId, SHARED_PRODUCT, "-1.00", "0.50", future(1), 1)
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
                .andExpect(jsonPath("$.fields[0]").value("originalPrice"));
        createListing(storeId, SHARED_PRODUCT, "10.5", "5.00", future(1), 1)
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.fields[0]").value("originalPrice"));
        createListing(storeId, SHARED_PRODUCT, "10.00", "5.00", future(1), -1)
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.fields[0]").value("onHand"));
        createListing(storeId, SHARED_PRODUCT, "10.00", "5.00", Instant.now().minusSeconds(60), 1)
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("EXPIRY_NOT_FUTURE"));
        mvc.perform(post("/api/v1/merchant/stores/{store}/listings", storeId).header("Authorization", bearer(token))
                        .contentType(MediaType.APPLICATION_JSON).content("{\"productId\":"))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("MALFORMED_REQUEST"));
        assertThat(jdbc.queryForObject("SELECT count(*) FROM listing WHERE store_id = ?", Integer.class, storeId))
                .isZero();
    }

    @Test
    void partialUpdatesRevalidateTheMergedTermsAndKeepModeration() throws Exception {
        UUID listingId = listing(storeId, "12.00", "8.00", future(2), 4);
        jdbc.update("UPDATE listing SET moderation_status = 'HIDDEN' WHERE id = ?", listingId);

        updateListing(storeId, listingId, "{}")
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
        updateListing(storeId, listingId, "{\"discountedPrice\":\"12.00\"}")
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("INVALID_PRICE"));
        updateListing(storeId, listingId, "{\"expiresAt\":\"2020-01-01T00:00:00Z\"}")
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("EXPIRY_NOT_FUTURE"));
        updateListing(storeId, listingId, "{\"discountedPrice\":\"6.00\",\"active\":true}")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.originalPrice").value("12.00"))
                .andExpect(jsonPath("$.discountedPrice").value("6.00"))
                // Still hidden by an administrator, so not purchasable.
                .andExpect(jsonPath("$.availablePackages").value(0));
        assertThat(jdbc.queryForObject("SELECT moderation_status FROM listing WHERE id = ?", String.class, listingId))
                .isEqualTo("HIDDEN");
    }

    @Test
    void expiredListingsCanBeTurnedOffButNotOn() throws Exception {
        UUID listingId = listing(storeId, "12.00", "8.00", future(2), 4);
        jdbc.update("UPDATE listing SET expires_at = now() - interval '1 hour', active = true WHERE id = ?", listingId);

        updateListing(storeId, listingId, "{\"active\":true}")
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("LISTING_EXPIRED"));
        updateListing(storeId, listingId, "{\"active\":false}").andExpect(status().isOk());
        assertThat(jdbc.queryForObject("SELECT active FROM listing WHERE id = ?", Boolean.class, listingId)).isFalse();
    }

    @Test
    void stockRecountNeverDropsBelowReservedPackages() throws Exception {
        UUID listingId = listing(storeId, "12.00", "8.00", future(2), 5);
        jdbc.update("UPDATE inventory SET reserved = 3 WHERE listing_id = ?", listingId);

        updateListing(storeId, listingId, "{\"onHand\":2}")
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("STOCK_BELOW_RESERVED"));
        updateListing(storeId, listingId, "{\"onHand\":3,\"active\":true}")
                .andExpect(status().isOk()).andExpect(jsonPath("$.availablePackages").value(0));
        updateListing(storeId, listingId, "{\"onHand\":7}")
                .andExpect(status().isOk()).andExpect(jsonPath("$.availablePackages").value(4));
        assertThat(jdbc.queryForList("SELECT on_hand, reserved FROM inventory WHERE listing_id = ?", listingId))
                .singleElement().satisfies(row -> {
                    assertThat(row.get("on_hand")).isEqualTo(7);
                    assertThat(row.get("reserved")).isEqualTo(3);
                });
    }

    @Test
    void aRejectedUpdateLeavesTheListingUnchanged() throws Exception {
        UUID listingId = listing(storeId, "12.00", "8.00", future(2), 5);
        jdbc.update("UPDATE inventory SET reserved = 4 WHERE listing_id = ?", listingId);

        // The price part is valid, but the stock part fails: the whole edit rolls back.
        updateListing(storeId, listingId, "{\"discountedPrice\":\"5.00\",\"onHand\":1}")
                .andExpect(status().isConflict());
        assertThat(jdbc.queryForObject("SELECT discounted_price FROM listing WHERE id = ?", String.class, listingId))
                .isEqualTo("8.00");
    }

    @Test
    void merchantsLosingApprovalOrPendingMerchantsCannotWrite() throws Exception {
        jdbc.update("UPDATE app_user SET merchant_approval = 'REJECTED' WHERE id = ?", merchantId);
        createListing(storeId, SHARED_PRODUCT, "16.00", "9.60", future(3), 1)
                .andExpect(status().isForbidden()).andExpect(jsonPath("$.code").value("FORBIDDEN"));
        assertThat(jdbc.queryForObject("SELECT count(*) FROM listing WHERE store_id = ?", Integer.class, storeId))
                .isZero();
        var customer = signInToken("customer@example.invalid", DEMO_PASSWORD);
        mvc.perform(post("/api/v1/merchant/stores/{store}/pickup-slots", storeId)
                        .header("Authorization", bearer(customer)).contentType(MediaType.APPLICATION_JSON)
                        .content(pickupJson(future(1), future(1).plusSeconds(3600), 2)))
                .andExpect(status().isForbidden());
        mvc.perform(post("/api/v1/merchant/stores/{store}/pickup-slots", storeId)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(pickupJson(future(1), future(1).plusSeconds(3600), 2)))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void createsFuturePickupWindowsAndRejectsInvalidOnes() throws Exception {
        var starts = future(1).truncatedTo(ChronoUnit.HOURS);
        createPickup(storeId, starts, starts.plus(1, ChronoUnit.HOURS), 4)
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.storeId").value(storeId.toString()))
                .andExpect(jsonPath("$.remaining").value(4));
        createPickup(storeId, starts, starts.plus(1, ChronoUnit.HOURS), 2)
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("PICKUP_EXISTS"));
        createPickup(storeId, Instant.now().minusSeconds(60), Instant.now().plusSeconds(3600), 2)
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("PICKUP_NOT_FUTURE"));
        createPickup(storeId, starts.plus(2, ChronoUnit.HOURS), starts.plus(2, ChronoUnit.HOURS), 2)
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("INVALID_PICKUP_WINDOW"));
        createPickup(storeId, starts.plus(3, ChronoUnit.HOURS), starts.plus(4, ChronoUnit.HOURS), 0)
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.fields[0]").value("capacity"));
        assertThat(jdbc.queryForObject("SELECT count(*) FROM pickup_slot WHERE store_id = ?", Integer.class, storeId))
                .isEqualTo(1);
    }

    @Test
    void concurrentDuplicateListingsAndPickupWindowsCreateExactlyOne() throws Exception {
        var expiry = future(4);
        var starts = future(2).truncatedTo(ChronoUnit.HOURS);
        var listingStatuses = concurrently(8,
                () -> createListing(storeId, SHARED_PRODUCT, "16.00", "9.60", expiry, 3).andReturn()
                        .getResponse().getStatus());
        var pickupStatuses = concurrently(8,
                () -> createPickup(storeId, starts, starts.plus(1, ChronoUnit.HOURS), 2).andReturn()
                        .getResponse().getStatus());

        assertThat(listingStatuses).containsOnly(201, 409).filteredOn(code -> code == 201).hasSize(1);
        assertThat(pickupStatuses).containsOnly(201, 409).filteredOn(code -> code == 201).hasSize(1);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM listing WHERE store_id = ?", Integer.class, storeId))
                .isEqualTo(1);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM inventory i JOIN listing l ON l.id = i.listing_id"
                + " WHERE l.store_id = ?", Integer.class, storeId)).isEqualTo(1);
    }

    /**
     * A recount racing a simulated reservation: both lock the inventory row, so whichever commits second sees the
     * other's result. The invariant reserved <= on hand holds and the recount fails cleanly rather than with a
     * database error when the reservation wins.
     */
    @Test
    void concurrentRecountAndReservationKeepStockConsistent() throws Exception {
        UUID listingId = listing(storeId, "12.00", "8.00", future(2), 4);
        var reservations = new TransactionTemplate(transactions);
        for (int round = 0; round < 10; round++) {
            jdbc.update("UPDATE inventory SET on_hand = 4, reserved = 0 WHERE listing_id = ?", listingId);
            var start = new CountDownLatch(1);
            try (var pool = Executors.newFixedThreadPool(2)) {
                Future<Integer> reserve = pool.submit(() -> {
                    start.await();
                    return reservations.execute(tx -> {
                        int reserved = jdbc.queryForObject(
                                "SELECT reserved FROM inventory WHERE listing_id = ? FOR UPDATE", Integer.class,
                                listingId);
                        int onHand = jdbc.queryForObject("SELECT on_hand FROM inventory WHERE listing_id = ?",
                                Integer.class, listingId);
                        if (onHand - reserved < 3) {
                            return 0;
                        }
                        return jdbc.update("UPDATE inventory SET reserved = reserved + 3 WHERE listing_id = ?",
                                listingId);
                    });
                });
                Future<Integer> recount = pool.submit(() -> {
                    start.await();
                    return updateListing(storeId, listingId, "{\"onHand\":2}").andReturn().getResponse().getStatus();
                });
                start.countDown();
                int reservedRows = reserve.get(30, TimeUnit.SECONDS);
                int recountStatus = recount.get(30, TimeUnit.SECONDS);

                var row = jdbc.queryForMap("SELECT on_hand, reserved FROM inventory WHERE listing_id = ?", listingId);
                int onHand = (Integer) row.get("on_hand");
                int reserved = (Integer) row.get("reserved");
                assertThat(reserved).isLessThanOrEqualTo(onHand);
                if (recountStatus == 200) {
                    assertThat(reservedRows).isZero();
                    assertThat(onHand).isEqualTo(2);
                } else {
                    assertThat(recountStatus).isEqualTo(409);
                    assertThat(reservedRows).isEqualTo(1);
                    assertThat(onHand).isEqualTo(4);
                    assertThat(reserved).isEqualTo(3);
                }
            }
        }
    }

    private List<Integer> concurrently(int requests, Callable<Integer> request) throws Exception {
        var start = new CountDownLatch(1);
        try (var pool = Executors.newFixedThreadPool(requests)) {
            List<Future<Integer>> results = new ArrayList<>();
            for (int i = 0; i < requests; i++) {
                results.add(pool.submit(() -> {
                    start.await();
                    return request.call();
                }));
            }
            start.countDown();
            List<Integer> statuses = new ArrayList<>();
            for (var result : results) {
                statuses.add(result.get(30, TimeUnit.SECONDS));
            }
            return statuses;
        }
    }

    private UUID listing(UUID store, String original, String discounted, Instant expiry, int onHand) throws Exception {
        var body = createListing(store, SHARED_PRODUCT, original, discounted, expiry, onHand)
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return UUID.fromString(JsonPath.read(body, "$.id"));
    }

    private UUID product(UUID owner, boolean active) {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO product (id, name, package_quantity, package_unit, active, merchant_id)
                VALUES (?, 'Synthetic test rice, 1 kg', 1000, 'G', ?, ?)
                """, id, active, owner);
        return id;
    }

    private ResultActions createListing(UUID store, UUID product, String original, String discounted, Instant expiry,
                                        int onHand) throws Exception {
        return mvc.perform(post("/api/v1/merchant/stores/{store}/listings", store)
                .header("Authorization", bearer(token)).contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"productId":"%s","originalPrice":"%s","discountedPrice":"%s","expiresAt":"%s","onHand":%d}
                        """.formatted(product, original, discounted, expiry, onHand)));
    }

    private ResultActions updateListing(UUID store, UUID listing, String json) throws Exception {
        return mvc.perform(patch("/api/v1/merchant/stores/{store}/listings/{listing}", store, listing)
                .header("Authorization", bearer(token)).contentType(MediaType.APPLICATION_JSON).content(json));
    }

    private ResultActions createPickup(UUID store, Instant starts, Instant ends, int capacity) throws Exception {
        return mvc.perform(post("/api/v1/merchant/stores/{store}/pickup-slots", store)
                .header("Authorization", bearer(token)).contentType(MediaType.APPLICATION_JSON)
                .content(pickupJson(starts, ends, capacity)));
    }

    private static String pickupJson(Instant starts, Instant ends, int capacity) {
        return "{\"startsAt\":\"%s\",\"endsAt\":\"%s\",\"capacity\":%d}".formatted(starts, ends, capacity);
    }

    private static Instant future(int days) {
        return Instant.now().plus(days, ChronoUnit.DAYS);
    }
}
