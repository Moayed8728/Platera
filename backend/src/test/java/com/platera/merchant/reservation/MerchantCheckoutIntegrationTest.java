package com.platera.merchant.reservation;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import com.platera.merchant.ReservationOperations;
import com.platera.merchant.ReservationOperations.Result;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.ObjectMapper;

/**
 * Merchant reservation provider through Marketplace's real checkout, cancel and the merchant fulfillment routes, on
 * embedded PostgreSQL. Each test uses its own approved merchant, store, listings, pickup windows and customers, so
 * shared dev fixtures stay untouched. All data is synthetic.
 */
class MerchantCheckoutIntegrationTest extends PostgresIntegrationTest {
    private static final UUID SHARED_PRODUCT = UUID.fromString("40000000-0000-4000-8000-000000000003");

    @Autowired ReservationOperations reservations;
    @Autowired PlatformTransactionManager transactions;
    @Autowired ObjectMapper json;

    private String merchant;
    private UUID store;

    @BeforeEach
    void merchantStore() throws Exception {
        String email = "seller." + UUID.randomUUID() + "@example.invalid";
        var body = registerMerchant(email, PASSWORD).andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString();
        jdbc.update("UPDATE app_user SET merchant_approval = 'APPROVED' WHERE id = ?",
                UUID.fromString(JsonPath.read(body, "$.id")));
        merchant = signInToken(email, PASSWORD);
        store = UUID.fromString(JsonPath.read(merchantSend(post("/api/v1/merchant/stores"),
                "{\"name\":\"Checkout Test Shop\",\"city\":\"Johor Bahru\"}").andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString(), "$.id"));
    }

    @Test
    void checkoutReservesStockAndPickupAndCancellationReleasesBothOnce() throws Exception {
        UUID listing = listing("16.00", "9.60", 5);
        UUID slot = slot(3);
        var customer = customer();
        var before = evaluationState(listing, slot);
        var order = checkout(customer, listing, 2, slot, "19.20").andExpect(status().isCreated())
                .andExpect(jsonPath("$.status").value("PLACED")).andReturn().getResponse().getContentAsString();
        UUID orderId = UUID.fromString(JsonPath.read(order, "$.id"));
        assertStock(listing, 5, 2);
        assertSlot(slot, 1);
        assertThat(jdbc.queryForObject("SELECT status FROM stock_reservation WHERE order_id = ?", String.class, orderId))
                .isEqualTo("RESERVED");
        var placed = evaluationState(listing, slot);

        long started = System.nanoTime();
        mvc.perform(post("/api/v1/orders/{id}/cancel", orderId).header("Authorization", bearer(customer)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("CANCELLED"));
        long elapsed = System.nanoTime() - started;
        assertStock(listing, 5, 0);
        assertSlot(slot, 0);
        var cancelled = evaluationState(listing, slot);
        mvc.perform(post("/api/v1/orders/{id}/cancel", orderId).header("Authorization", bearer(customer)))
                .andExpect(status().isConflict());
        assertStock(listing, 5, 0);
        assertSlot(slot, 0);
        evaluationResult("MER5-T01", Map.of("before", before, "placed", placed, "cancelled", cancelled,
                "afterRetry", evaluationState(listing, slot), "cancelNanos", elapsed));
    }

    @Test
    void merchantFulfillmentCollectsStockOnceAndKeepsTheSlotBooking() throws Exception {
        UUID listing = listing("8.00", "5.00", 4);
        UUID slot = slot(2);
        var customer = customer();
        assertStock(listing, 4, 0);
        assertSlot(slot, 0);
        var before = evaluationState(listing, slot);
        UUID orderId = UUID.fromString(JsonPath.read(checkout(customer, listing, 3, slot, "15.00")
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString(), "$.id"));
        assertStock(listing, 4, 3);
        assertSlot(slot, 1);
        var placed = evaluationState(listing, slot);

        mvc.perform(get("/api/v1/merchant/stores/{s}/orders", store).header("Authorization", bearer(merchant)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.total").value(1))
                .andExpect(jsonPath("$.items[0].id").value(orderId.toString()))
                .andExpect(jsonPath("$.items[0].items[0].listingId").value(listing.toString()))
                .andExpect(jsonPath("$.items[0].items[0].packages").value(3))
                .andExpect(jsonPath("$.items[0].total").value("15.00"));
        fulfill(orderId, "COLLECTED").andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("INVALID_TRANSITION"));
        fulfill(orderId, "PLACED").andExpect(status().isBadRequest());
        fulfill(orderId, "READY_FOR_PICKUP").andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("READY_FOR_PICKUP"));
        assertStock(listing, 4, 3);
        long started = System.nanoTime();
        fulfill(orderId, "COLLECTED").andExpect(status().isOk()).andExpect(jsonPath("$.status").value("COLLECTED"));
        long elapsed = System.nanoTime() - started;
        assertStock(listing, 1, 0);
        assertSlot(slot, 1);
        var collected = evaluationState(listing, slot);
        // A retried collection returns the order unchanged and consumes nothing more.
        fulfill(orderId, "COLLECTED").andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("COLLECTED"));
        assertStock(listing, 1, 0);
        assertThat(jdbc.queryForList("""
                SELECT o.status AS order_status, r.status AS stock_status, b.status AS pickup_status
                FROM marketplace_order o
                JOIN marketplace_order_line line ON line.order_id = o.id
                JOIN stock_reservation r ON r.order_id = o.id AND r.listing_id = line.listing_id
                    AND r.packages = line.packages
                JOIN listing l ON l.id = r.listing_id AND l.product_id = line.product_id
                JOIN inventory i ON i.listing_id = l.id
                JOIN pickup_booking b ON b.order_id = o.id
                WHERE o.id = ? AND l.id = ? AND l.store_id = ? AND b.pickup_slot_id = ?
                """, orderId, listing, store, slot))
                .containsExactly(Map.of("order_status", "COLLECTED", "stock_status", "COLLECTED",
                        "pickup_status", "COLLECTED"));
        evaluationResult("MER5-T02", Map.of("before", before, "placed", placed, "collected", collected,
                "afterRetry", evaluationState(listing, slot), "collectNanos", elapsed));
        mvc.perform(post("/api/v1/orders/{id}/cancel", orderId).header("Authorization", bearer(customer)))
                .andExpect(status().isConflict());
        assertStock(listing, 1, 0);
        assertSlot(slot, 1);

        mvc.perform(get("/api/v1/merchant/stores/{s}/statistics", store).header("Authorization", bearer(merchant)))
                .andExpect(jsonPath("$.ordersPlaced").value(1)).andExpect(jsonPath("$.ordersCollected").value(1));
    }

    @Test
    void anotherMerchantCannotSeeOrFulfillTheOrders() throws Exception {
        UUID listing = listing("8.00", "5.00", 4);
        UUID slot = slot(2);
        UUID orderId = UUID.fromString(JsonPath.read(checkout(customer(), listing, 1, slot, "5.00")
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString(), "$.id"));
        var other = signInToken("market@example.invalid", DEMO_PASSWORD);
        mvc.perform(get("/api/v1/merchant/stores/{s}/orders", store).header("Authorization", bearer(other)))
                .andExpect(status().isNotFound());
        mvc.perform(patch("/api/v1/merchant/stores/{s}/orders/{o}", store, orderId)
                        .header("Authorization", bearer(other)).contentType(MediaType.APPLICATION_JSON)
                        .content("{\"status\":\"READY_FOR_PICKUP\"}"))
                .andExpect(status().isNotFound());
        assertThat(jdbc.queryForObject("SELECT status FROM marketplace_order WHERE id = ?", String.class, orderId))
                .isEqualTo("PLACED");
    }

    @Test
    void cancellationStillReleasesStockAfterTheListingWasDeactivated() throws Exception {
        UUID listing = listing("8.00", "5.00", 4);
        UUID slot = slot(2);
        var customer = customer();
        UUID orderId = UUID.fromString(JsonPath.read(checkout(customer, listing, 2, slot, "10.00")
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString(), "$.id"));
        merchantSend(patch("/api/v1/merchant/stores/{s}/listings/{l}", store, listing), "{\"active\":false}")
                .andExpect(status().isOk());
        jdbc.update("UPDATE store SET active = false WHERE id = ?", store);

        mvc.perform(post("/api/v1/orders/{id}/cancel", orderId).header("Authorization", bearer(customer)))
                .andExpect(status().isOk());
        assertStock(listing, 4, 0);
        assertSlot(slot, 0);
    }

    @Test
    void merchantCannotRecountBelowStockReservedByARealOrder() throws Exception {
        UUID listing = listing("8.00", "5.00", 4);
        checkout(customer(), listing, 3, slot(2), "15.00").andExpect(status().isCreated());
        merchantSend(patch("/api/v1/merchant/stores/{s}/listings/{l}", store, listing), "{\"onHand\":2}")
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("STOCK_BELOW_RESERVED"));
        merchantSend(patch("/api/v1/merchant/stores/{s}/listings/{l}", store, listing), "{\"onHand\":6}")
                .andExpect(status().isOk());
        mvc.perform(get("/api/v1/merchant/stores/{s}/listings/{l}/inventory-history", store, listing)
                        .header("Authorization", bearer(merchant)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.total").value(2))
                .andExpect(jsonPath("$.items[0].kind").value("RECOUNT"))
                .andExpect(jsonPath("$.items[0].previousOnHand").value(4))
                .andExpect(jsonPath("$.items[0].onHand").value(6))
                .andExpect(jsonPath("$.items[0].reserved").value(3))
                .andExpect(jsonPath("$.items[1].kind").value("INITIAL"))
                .andExpect(jsonPath("$.items[1].onHand").value(4));
    }

    /** Ten buyers race for three packages: exactly three orders succeed and stock never oversells. */
    @Test
    void concurrentCheckoutsNeverOversellTheLastPackages() throws Exception {
        UUID listing = listing("10.00", "4.00", 3);
        UUID slot = slot(50);
        var intents = new ArrayList<String[]>();
        for (int i = 0; i < 10; i++) {
            var customer = customer();
            intents.add(new String[] {customer, intent(customer, listing, 1)});
        }
        var before = evaluationState(listing, slot);
        long started = System.nanoTime();
        var statuses = race(intents, request -> checkoutIntent(request[0], request[1], slot, "4.00"));
        long elapsed = System.nanoTime() - started;

        assertThat(statuses).as("statuses").filteredOn(code -> code == 201).hasSize(3);
        assertThat(statuses).containsOnly(201, 409);
        assertStock(listing, 3, 3);
        assertSlot(slot, 3);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM marketplace_order WHERE store_id = ?", Integer.class,
                store)).isEqualTo(3);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM stock_reservation WHERE listing_id = ?", Integer.class,
                listing)).isEqualTo(3);
        evaluationResult("MER5-T03", Map.of("before", before, "afterRace", evaluationState(listing, slot),
                "statuses", statuses.stream().sorted().toList(), "raceNanos", elapsed));
    }

    /** Eight buyers race for a two-place pickup window: two orders, no overbooking, no stranded stock. */
    @Test
    void concurrentCheckoutsNeverOverbookAPickupWindow() throws Exception {
        UUID listing = listing("10.00", "4.00", 100);
        UUID slot = slot(2);
        var intents = new ArrayList<String[]>();
        for (int i = 0; i < 8; i++) {
            var customer = customer();
            intents.add(new String[] {customer, intent(customer, listing, 1)});
        }
        var before = evaluationState(listing, slot);
        long started = System.nanoTime();
        var statuses = race(intents, request -> checkoutIntent(request[0], request[1], slot, "4.00"));
        long elapsed = System.nanoTime() - started;

        assertThat(statuses.stream().filter(code -> code == 201)).hasSize(2);
        assertThat(statuses).containsOnly(201, 409);
        assertSlot(slot, 2);
        // Losers rolled back completely: only the two winners hold stock.
        assertStock(listing, 100, 2);
        evaluationResult("MER5-T04", Map.of("before", before, "afterRace", evaluationState(listing, slot),
                "statuses", statuses.stream().sorted().toList(), "raceNanos", elapsed));
    }

    /** The same idempotency key retried concurrently creates one order and one reservation. */
    @Test
    void concurrentRetriesOfOneCheckoutReserveOnce() throws Exception {
        UUID listing = listing("10.00", "4.00", 5);
        UUID slot = slot(5);
        var customer = customer();
        var intent = intent(customer, listing, 2);
        var key = UUID.randomUUID().toString();
        var requests = new ArrayList<String[]>();
        for (int i = 0; i < 5; i++) {
            requests.add(new String[] {customer, intent});
        }
        var before = evaluationState(listing, slot);
        long started = System.nanoTime();
        var statuses = race(requests, request -> mvc.perform(post("/api/v1/checkout")
                        .header("Authorization", bearer(request[0])).header("Idempotency-Key", key)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(checkoutJson(request[1], slot, "8.00")))
                .andReturn().getResponse().getStatus());
        long elapsed = System.nanoTime() - started;

        assertThat(statuses).containsOnly(200, 201).filteredOn(code -> code == 201).hasSize(1);
        assertStock(listing, 5, 2);
        assertSlot(slot, 1);
        evaluationResult("MER5-T05", Map.of("before", before, "afterRace", evaluationState(listing, slot),
                "statuses", statuses.stream().sorted().toList(), "raceNanos", elapsed));
    }

    @Test
    void aPriceChangeAfterTheIntentRejectsCheckoutAndLeavesNoReservation() throws Exception {
        UUID listing = listing("10.00", "4.00", 5);
        UUID slot = slot(5);
        var customer = customer();
        var intent = intent(customer, listing, 1);
        merchantSend(patch("/api/v1/merchant/stores/{s}/listings/{l}", store, listing),
                "{\"discountedPrice\":\"4.50\"}").andExpect(status().isOk());
        checkoutIntent(customer, intent, slot, "4.00");
        assertStock(listing, 5, 0);
        assertSlot(slot, 0);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM marketplace_order WHERE store_id = ?", Integer.class,
                store)).isZero();
    }

    @Test
    void checkoutReceiptWriteFailureRollsBackStockPickupAndOrder() throws Exception {
        UUID listing = listing("10.00", "4.00", 2);
        UUID slot = slot(1);
        String customer = customer();
        String intent = intent(customer, listing, 1);
        UUID key = UUID.randomUUID();
        // Target only this synthetic request, after Merchant has applied its writes in the transaction.
        jdbc.execute("""
                ALTER TABLE checkout_receipt ADD CONSTRAINT phase4_test_receipt_failure
                CHECK (idempotency_key <> '%s'::uuid) NOT VALID
                """.formatted(key));
        try {
            mvc.perform(post("/api/v1/checkout").header("Authorization", bearer(customer))
                            .header("Idempotency-Key", key.toString()).contentType(MediaType.APPLICATION_JSON)
                            .content(checkoutJson(intent, slot, "4.00")))
                    .andExpect(status().isServiceUnavailable());
        } finally {
            jdbc.execute("ALTER TABLE checkout_receipt DROP CONSTRAINT phase4_test_receipt_failure");
        }
        assertStock(listing, 2, 0);
        assertSlot(slot, 0);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM marketplace_order WHERE checkout_intent_id = ?",
                Integer.class, UUID.fromString(intent))).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM stock_reservation WHERE listing_id = ?",
                Integer.class, listing)).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM pickup_booking WHERE pickup_slot_id = ?",
                Integer.class, slot)).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM checkout_receipt WHERE idempotency_key = ?",
                Integer.class, key)).isZero();
        mvc.perform(post("/api/v1/checkout").header("Authorization", bearer(customer))
                        .header("Idempotency-Key", key.toString()).contentType(MediaType.APPLICATION_JSON)
                        .content(checkoutJson(intent, slot, "4.00")))
                .andExpect(status().isCreated());
        assertStock(listing, 2, 1);
        assertSlot(slot, 1);
    }

    /**
     * Port-level rollback: a reservation whose last check fails after earlier lines were validated must write
     * nothing, and the caller's transaction (here a template that rolls back on a rejected result) discards the order.
     */
    @Test
    void portRejectionsWriteNothingAndRepeatsAreIdempotent() throws Exception {
        UUID cheap = listing("10.00", "4.00", 5);
        UUID scarce = listing("12.00", "6.00", 1);
        UUID slot = slot(5);
        var customer = customer();
        UUID orderId = UUID.fromString(JsonPath.read(checkout(customer, cheap, 1, slot, "4.00")
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString(), "$.id"));
        var tx = new TransactionTemplate(transactions);

        // Same order replayed with identical lines: ALREADY_APPLIED and no second hold.
        var replay = tx.execute(status -> reservations.reserve(new ReservationOperations.Reservation(orderId, store,
                slot, Instant.now(), List.of(new ReservationOperations.Line(cheap, 1, new BigDecimal("4.00"))))));
        assertThat(replay).isEqualTo(Result.ALREADY_APPLIED);
        var mismatch = tx.execute(status -> reservations.reserve(new ReservationOperations.Reservation(orderId, store,
                slot, Instant.now(), List.of(new ReservationOperations.Line(cheap, 2, new BigDecimal("4.00"))))));
        assertThat(mismatch).isEqualTo(Result.STATE_CONFLICT);
        assertStock(cheap, 5, 1);

        // A fresh order whose second line lacks stock: rejected with nothing reserved on the first line.
        UUID second = UUID.fromString(JsonPath.read(checkout(customer(), cheap, 1, slot, "4.00")
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString(), "$.id"));
        tx.executeWithoutResult(status -> jdbc.update("DELETE FROM stock_reservation WHERE order_id = ?", second));
        tx.executeWithoutResult(status -> jdbc.update("DELETE FROM pickup_booking WHERE order_id = ?", second));
        tx.executeWithoutResult(status -> jdbc.update(
                "UPDATE inventory SET reserved = reserved - 1 WHERE listing_id = ?", cheap));
        tx.executeWithoutResult(status -> jdbc.update("UPDATE pickup_slot SET reserved = reserved - 1 WHERE id = ?",
                slot));
        var insufficient = tx.execute(status -> {
            var result = reservations.reserve(new ReservationOperations.Reservation(second, store, slot, Instant.now(),
                    List.of(new ReservationOperations.Line(cheap, 1, new BigDecimal("4.00")),
                            new ReservationOperations.Line(scarce, 2, new BigDecimal("6.00")))));
            status.setRollbackOnly();
            return result;
        });
        assertThat(insufficient).isEqualTo(Result.LISTING_UNAVAILABLE);
        assertStock(cheap, 5, 1);
        assertStock(scarce, 1, 0);

        // Release and collect on an order with no receipts.
        Result missing = tx.execute(status -> reservations.release(UUID.randomUUID()));
        assertThat(missing).isEqualTo(Result.RESERVATION_NOT_FOUND);
        // The port refuses to run outside the caller's transaction.
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> reservations.release(orderId))
                .isInstanceOf(org.springframework.transaction.IllegalTransactionStateException.class);
    }

    private interface Request {
        int send(String[] request) throws Exception;
    }

    private List<Integer> race(List<String[]> requests, Request call) throws Exception {
        var start = new CountDownLatch(1);
        try (var pool = Executors.newFixedThreadPool(requests.size())) {
            List<Future<Integer>> results = new ArrayList<>();
            for (var request : requests) {
                results.add(pool.submit(() -> {
                    start.await();
                    return call.send(request);
                }));
            }
            start.countDown();
            List<Integer> statuses = new ArrayList<>();
            for (var result : results) {
                statuses.add(result.get(60, TimeUnit.SECONDS));
            }
            return statuses;
        }
    }

    @Test
    void aCustomerDisabledWhileCheckoutWaitsGetsNoOrder() throws Exception {
        UUID listing = listing("10.00", "6.00", 4);
        UUID slot = slot(3);
        String email = "waiting." + UUID.randomUUID() + "@example.invalid";
        register(email, PASSWORD).andExpect(status().isCreated());
        String customer = signInToken(email, PASSWORD);
        UUID customerId = jdbc.queryForObject("SELECT id FROM app_user WHERE email = ?", UUID.class, email);
        String intent = intent(customer, listing, 1);

        // An administrator's disable is in progress: it holds the account row while checkout arrives.
        var locked = new CountDownLatch(1);
        var release = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(2);
        try {
            Future<?> admin = pool.submit(() -> new TransactionTemplate(transactions).executeWithoutResult(status -> {
                jdbc.update("UPDATE app_user SET status = 'DISABLED' WHERE id = ?", customerId);
                locked.countDown();
                await(release);
            }));
            assertThat(locked.await(10, TimeUnit.SECONDS)).isTrue();
            Future<Integer> buyer = pool.submit(() -> checkoutIntent(customer, intent, slot, "6.00"));
            Thread.sleep(500); // the checkout is now waiting on the account row
            release.countDown();
            admin.get(10, TimeUnit.SECONDS);
            assertThat(buyer.get(10, TimeUnit.SECONDS)).isEqualTo(401);
        } finally {
            pool.shutdownNow();
        }
        assertThat(jdbc.queryForObject("SELECT count(*) FROM marketplace_order WHERE customer_id = ?", Integer.class,
                customerId)).isZero();
        assertStock(listing, 4, 0);
    }

    @Test
    void aCustomerCanStartANewCheckoutWhileAnotherIsBeingPlaced() throws Exception {
        UUID listing = listing("10.00", "6.00", 40);
        UUID slot = slot(40);
        String customer = customer();
        var pool = Executors.newFixedThreadPool(2);
        try {
            for (int round = 0; round < 8; round++) {
                String intent = intent(customer, listing, 1);
                var start = new CountDownLatch(1);
                Future<Integer> placing = pool.submit(() -> {
                    await(start);
                    return checkoutIntent(customer, intent, slot, "6.00");
                });
                Future<String> next = pool.submit(() -> {
                    await(start);
                    var response = mvc.perform(post("/api/v1/checkout/intents")
                            .header("Authorization", bearer(customer))).andReturn().getResponse();
                    return response.getStatus() == 201 ? "201"
                            : response.getStatus() + " " + JsonPath.read(response.getContentAsString(), "$.code");
                });
                start.countDown();
                // Before the fix the order insert waited on the account lock and PostgreSQL reported a deadlock (503).
                assertThat(placing.get(20, TimeUnit.SECONDS)).as("checkout, round %d", round).isEqualTo(201);
                // The new intent either reads the cart before checkout empties it, or finds it already empty.
                assertThat(next.get(20, TimeUnit.SECONDS)).as("new intent, round %d", round)
                        .isIn("201", "409 CART_EMPTY");
            }
        } finally {
            pool.shutdownNow();
        }
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(10, TimeUnit.SECONDS)) throw new IllegalStateException("timed out");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }

    private UUID listing(String original, String discounted, int onHand) throws Exception {
        var body = merchantSend(post("/api/v1/merchant/stores/{s}/listings", store), """
                {"productId":"%s","originalPrice":"%s","discountedPrice":"%s","expiresAt":"%s","onHand":%d}"""
                .formatted(SHARED_PRODUCT, original, discounted, Instant.now().plus(3, ChronoUnit.DAYS)
                        .plusNanos((long) (Math.random() * 1_000_000) * 1000), onHand))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        UUID id = UUID.fromString(JsonPath.read(body, "$.id"));
        merchantSend(patch("/api/v1/merchant/stores/{s}/listings/{l}", store, id), "{\"active\":true}")
                .andExpect(status().isOk());
        return id;
    }

    private UUID slot(int capacity) throws Exception {
        var start = Instant.now().plus(1, ChronoUnit.DAYS).plusSeconds((long) (Math.random() * 100_000));
        var body = merchantSend(post("/api/v1/merchant/stores/{s}/pickup-slots", store),
                "{\"startsAt\":\"%s\",\"endsAt\":\"%s\",\"capacity\":%d}".formatted(start, start.plusSeconds(3600),
                        capacity))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return UUID.fromString(JsonPath.read(body, "$.id"));
    }

    private String customer() throws Exception {
        String email = "buyer." + UUID.randomUUID() + "@example.invalid";
        register(email, PASSWORD).andExpect(status().isCreated());
        return signInToken(email, PASSWORD);
    }

    private String intent(String customer, UUID listing, int packages) throws Exception {
        mvc.perform(put("/api/v1/cart").header("Authorization", bearer(customer))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"items\":[{\"listingId\":\"%s\",\"packages\":%d}]}".formatted(listing, packages)))
                .andExpect(status().isOk());
        return JsonPath.read(mvc.perform(post("/api/v1/checkout/intents").header("Authorization", bearer(customer)))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString(), "$.id");
    }

    private ResultActions checkout(String customer, UUID listing, int packages, UUID slot, String total)
            throws Exception {
        var intent = intent(customer, listing, packages);
        return mvc.perform(post("/api/v1/checkout").header("Authorization", bearer(customer))
                .header("Idempotency-Key", UUID.randomUUID().toString()).contentType(MediaType.APPLICATION_JSON)
                .content(checkoutJson(intent, slot, total)));
    }

    private int checkoutIntent(String customer, String intent, UUID slot, String total) throws Exception {
        var response = mvc.perform(post("/api/v1/checkout").header("Authorization", bearer(customer))
                        .header("Idempotency-Key", UUID.randomUUID().toString())
                        .contentType(MediaType.APPLICATION_JSON).content(checkoutJson(intent, slot, total)))
                .andReturn().getResponse();
        return response.getStatus();
    }

    private static String checkoutJson(String intent, UUID slot, String total) {
        return "{\"intentId\":\"%s\",\"pickupSlotId\":\"%s\",\"expectedTotal\":\"%s\"}".formatted(intent, slot, total);
    }

    private ResultActions fulfill(UUID orderId, String status) throws Exception {
        return merchantSend(patch("/api/v1/merchant/stores/{s}/orders/{o}", store, orderId),
                "{\"status\":\"" + status + "\"}");
    }

    private ResultActions merchantSend(
            org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder request, String json)
            throws Exception {
        return mvc.perform(request.header("Authorization", bearer(merchant)).contentType(MediaType.APPLICATION_JSON)
                .content(json));
    }

    private void assertStock(UUID listing, int onHand, int reserved) {
        Map<String, Object> row = jdbc.queryForMap("SELECT on_hand, reserved FROM inventory WHERE listing_id = ?",
                listing);
        assertThat(row.get("on_hand")).as("on hand").isEqualTo(onHand);
        assertThat(row.get("reserved")).as("reserved").isEqualTo(reserved);
    }

    private void assertSlot(UUID slot, int reserved) {
        assertThat(jdbc.queryForObject("SELECT reserved FROM pickup_slot WHERE id = ?", Integer.class, slot))
                .as("pickup reserved").isEqualTo(reserved);
    }

    private Map<String, Object> evaluationState(UUID listing, UUID slot) {
        if (!Boolean.getBoolean("platera.measureMerchantEvaluation")) return Map.of();
        return jdbc.queryForMap("""
                SELECT i.on_hand, i.reserved AS stock_reserved, s.reserved AS pickup_reserved
                FROM inventory i CROSS JOIN pickup_slot s
                WHERE i.listing_id = ? AND s.id = ?
                """, listing, slot);
    }

    private void evaluationResult(String scenario, Map<String, Object> values) {
        if (Boolean.getBoolean("platera.measureMerchantEvaluation")) {
            System.out.println("MERCHANT_EVALUATION " + json.writeValueAsString(Map.of(
                    "scenario", scenario, "observed", values)));
        }
    }
}
