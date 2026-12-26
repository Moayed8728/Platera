package com.platera.integration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.cognitive.RecommendationClient;
import com.platera.marketplace.domain.BasketReceiver;
import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;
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
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/** Verifies existing checkout protection downstream of a real private recommendation. */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("dev")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_DB_URL", matches = ".+")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_COGNITIVE_URL", matches = ".+")
@Transactional
class CognitiveBasketCheckoutIntegrationTest {
    private static final UUID STORE = UUID.fromString("20000000-0000-4000-8000-000000000001");
    private static final UUID CUSTOMER = UUID.fromString("10000000-0000-4000-8000-000000000101");
    private static final JsonMapper JSON = JsonMapper.builder().build();

    @Autowired CatalogSnapshotAssembler assembler;
    @Autowired RecommendationClient recommendations;
    @Autowired BasketReceiver basketReceiver;
    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;
    @Autowired Clock clock;

    @DynamicPropertySource
    static void configureServices(DynamicPropertyRegistry registry) {
        PhaseTwoSnapshotIntegrationTest.configureServices(registry);
    }

    @Test
    void aLiveRecommendationQuoteCheckoutsAndCollectsExactlyOnce() throws Exception {
        var slot = newSlot();
        var auth = login();
        var result = customerPost("/api/v1/recommendations", auth, Map.of("contractVersion", 2, "text", "RM20 for two"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("RECOMMENDED"))
                .andReturn().getResponse().getContentAsString();
        var quote = uuid(result, "$.results[0].cartQuote.id");
        var current = mvc.perform(get("/api/v1/cart").header("Authorization", auth)).andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        var revision = uuid(current, "$.revision");
        var updated = mvc.perform(put("/api/v1/cart").header("Authorization", auth).contentType(MediaType.APPLICATION_JSON)
                        .content(JSON.writeValueAsString(Map.of("recommendationQuoteId", quote,
                                "expectedCartRevision", revision, "confirmed", true))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.total").value("13.50"))
                .andReturn().getResponse().getContentAsString();
        assertThat(uuid(updated, "$.revision")).isNotEqualTo(revision);
        var lines = JSON.readTree(result).path("results").get(0).path("items").valueStream()
                .map(line -> new BasketReceiver.Selection(UUID.fromString(line.path("listingId").asString()),
                        line.path("packages").asInt())).toList();
        var basket = new BasketReceiver.Candidate(STORE, lines, new BigDecimal("13.50"));
        var baseline = inventory(basket);
        var intent = mvc.perform(post("/api/v1/checkout/intents").header("Authorization", auth))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        var prepared = new Prepared(auth, basket, baseline, slot, uuid(updated, "$.revision"), uuid(intent, "$.id"), UUID.randomUUID());
        var order = checkout(prepared).andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        var orderId = uuid(order, "$.id");
        checkout(prepared).andExpect(status().isOk()).andExpect(jsonPath("$.id").value(orderId.toString()));
        var merchant = login("merchant@example.invalid");
        mvc.perform(get("/api/v1/merchant/stores/{id}/orders", STORE).header("Authorization", merchant))
                .andExpect(status().isOk()).andExpect(jsonPath("$.items[0].id").value(orderId.toString()));
        fulfill(orderId, merchant, "READY_FOR_PICKUP");
        fulfill(orderId, merchant, "COLLECTED");
        fulfill(orderId, merchant, "COLLECTED");
        for (int index = 0; index < lines.size(); index++) {
            var previous = baseline.get(index);
            var line = lines.get(index);
            assertThat(stock(line.listingId())).isEqualTo(new Inventory(previous.onHand() - line.packages(), previous.reserved()));
        }
        assertThat(count("SELECT count(*) FROM pickup_booking WHERE order_id = ? AND status = 'COLLECTED'", orderId)).isOne();
        assertThat(count("SELECT count(*) FROM stock_reservation WHERE order_id = ? AND status = 'COLLECTED'", orderId)).isEqualTo(lines.size());
        assertThat(slotReserved(slot)).isOne();
        mvc.perform(get("/api/v1/orders/{id}", orderId).header("Authorization", auth))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("COLLECTED"));
        mvc.perform(get("/api/v1/orders").header("Authorization", auth))
                .andExpect(status().isOk()).andExpect(jsonPath("$.items[0].id").value(orderId.toString()))
                .andExpect(jsonPath("$.items[0].status").value("COLLECTED"));
    }

    @Test
    void recommendedLinesReserveOnceAndCancellationReleasesOnce() throws Exception {
        var prepared = prepareCheckout();
        var orderJson = checkout(prepared).andExpect(status().isCreated())
                .andExpect(jsonPath("$.status").value("PLACED")).andExpect(jsonPath("$.total").value("13.50"))
                .andReturn().getResponse().getContentAsString();
        UUID orderId = uuid(orderJson, "$.id");

        checkout(prepared).andExpect(status().isOk()).andExpect(jsonPath("$.id").value(orderId.toString()));
        assertThat(count("SELECT count(*) FROM marketplace_order WHERE checkout_intent_id = ?", prepared.intent())).isOne();
        assertThat(count("SELECT count(*) FROM stock_reservation WHERE order_id = ? AND status = 'RESERVED'", orderId))
                .isEqualTo(prepared.basket().items().size());
        assertThat(slotReserved(prepared.slot())).isOne();
        for (int index = 0; index < prepared.basket().items().size(); index++) {
            var item = prepared.basket().items().get(index);
            var original = prepared.inventory().get(index);
            assertThat(stock(item.listingId())).isEqualTo(new Inventory(original.onHand(), original.reserved() + item.packages()));
        }

        cancel(prepared, orderId).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("CANCELLED"));
        cancel(prepared, orderId).andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("ORDER_STATE_CONFLICT"));
        assertThat(inventory(prepared.basket())).isEqualTo(prepared.inventory());
        assertThat(slotReserved(prepared.slot())).isZero();
        assertThat(count("SELECT count(*) FROM pickup_booking WHERE order_id = ? AND status = 'RELEASED'", orderId)).isOne();
        checkout(prepared).andExpect(status().isOk()).andExpect(jsonPath("$.id").value(orderId.toString()))
                .andExpect(jsonPath("$.status").value("CANCELLED"));
    }

    @Test
    void checkoutRejectsOffsettingPriceChangesAndLeavesCartIntact() throws Exception {
        var prepared = prepareCheckout();
        var first = prepared.basket().items().getFirst();
        var last = prepared.basket().items().getLast();
        assertThat(first.packages()).isOne();
        assertThat(last.packages()).isOne();
        jdbc.update("UPDATE listing SET discounted_price = discounted_price + 1 WHERE id = ?", first.listingId());
        jdbc.update("UPDATE listing SET discounted_price = discounted_price - 1 WHERE id = ?", last.listingId());
        var currentTotal = jdbc.queryForObject("SELECT sum(discounted_price) FROM listing WHERE id IN (?, ?)",
                BigDecimal.class, first.listingId(), last.listingId());
        assertThat(currentTotal).isEqualByComparingTo(prepared.basket().total());
        assertRejected(prepared, "PRICE_CHANGED");
    }

    @Test
    void checkoutRejectsAnExpiredRecommendedListingAndLeavesCartIntact() throws Exception {
        var prepared = prepareCheckout();
        jdbc.update("UPDATE listing SET expires_at = ? WHERE id = ?",
                Timestamp.from(clock.instant().minusSeconds(1)), prepared.basket().items().getFirst().listingId());
        assertRejected(prepared, "LISTING_UNAVAILABLE");
    }

    @Test
    void checkoutRejectsDepletedRecommendedStockAndLeavesCartIntact() throws Exception {
        var prepared = prepareCheckout();
        jdbc.update("UPDATE inventory SET on_hand = reserved WHERE listing_id = ?",
                prepared.basket().items().getFirst().listingId());
        assertRejected(prepared, "LISTING_UNAVAILABLE");
    }

    @Test
    void checkoutRejectsAListingExpiringBeforePickupEnds() throws Exception {
        var prepared = prepareCheckout();
        // The offer is still active now. The Merchant reservation must catch the slot-specific restriction.
        jdbc.update("UPDATE listing SET expires_at = ? WHERE id = ?",
                Timestamp.from(clock.instant().plus(30, ChronoUnit.MINUTES)),
                prepared.basket().items().getFirst().listingId());
        checkout(prepared).andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("PICKUP_UNAVAILABLE"));
        assertThat(inventory(prepared.basket())).isEqualTo(prepared.inventory());
        assertThat(slotReserved(prepared.slot())).isZero();
    }

    private Prepared prepareCheckout() throws Exception {
        var now = clock.instant();
        var slot = newSlot();
        var auth = login();
        var snapshot = assembler.assemblePurchasable(now, "RM20 for two");
        var result = recommendations.recommend(snapshot, UUID.randomUUID(),
                new RecommendationClient.ConfirmedConstraints(new BigDecimal("20.00"), 2, Set.of(), Set.of(), null));
        assertThat(result.outcome()).isEqualTo(RecommendationClient.Outcome.RECOMMENDED);
        var basket = result.results().getFirst().basket();
        assertThat(basket.storeId()).isEqualTo(STORE);
        assertThat(basket.items()).hasSize(2);
        assertThat(basket.total()).isEqualByComparingTo("13.50");
        var inventory = inventory(basket);
        var existingCarts = count("SELECT count(*) FROM marketplace_cart WHERE customer_id = ?", CUSTOMER);
        assertThat(basketReceiver.receive(CUSTOMER, basket).total()).isEqualTo(basket.total());
        assertThat(count("SELECT count(*) FROM marketplace_cart WHERE customer_id = ?", CUSTOMER)).isEqualTo(existingCarts);

        var update = mvc.perform(put("/api/v1/cart").header("Authorization", auth).contentType(MediaType.APPLICATION_JSON)
                        .content(JSON.writeValueAsString(Map.of("items", basket.items()))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.total").value("13.50"))
                .andReturn().getResponse().getContentAsString();
        var revision = uuid(update, "$.revision");
        var intent = mvc.perform(post("/api/v1/checkout/intents").header("Authorization", auth))
                .andExpect(status().isCreated()).andExpect(jsonPath("$.cartRevision").value(revision.toString()))
                .andReturn().getResponse().getContentAsString();
        assertThat(inventory(basket)).isEqualTo(inventory);
        assertThat(slotReserved(slot)).isZero();
        return new Prepared(auth, basket, inventory, slot, revision, uuid(intent, "$.id"), UUID.randomUUID());
    }

    private String login() throws Exception {
        return login("customer@example.invalid");
    }

    private String login(String email) throws Exception {
        var login = mvc.perform(post("/api/v1/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content(JSON.writeValueAsString(Map.of("email", email, "password", "platera-demo-2026"))))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return "Bearer " + JsonPath.read(login, "$.accessToken");
    }

    private UUID newSlot() {
        var now = clock.instant();
        var slot = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity, reserved)
                VALUES (?, ?, ?, ?, 2, 0)
                """, slot, STORE, Timestamp.from(now.plus(1, ChronoUnit.HOURS)),
                Timestamp.from(now.plus(2, ChronoUnit.HOURS)));
        return slot;
    }

    private ResultActions customerPost(String path, String auth, Object payload) throws Exception {
        return mvc.perform(post(path).header("Authorization", auth).contentType(MediaType.APPLICATION_JSON)
                .content(JSON.writeValueAsString(payload)));
    }

    private void fulfill(UUID orderId, String merchant, String orderStatus) throws Exception {
        mvc.perform(patch("/api/v1/merchant/stores/{s}/orders/{o}", STORE, orderId).header("Authorization", merchant)
                        .contentType(MediaType.APPLICATION_JSON).content(JSON.writeValueAsString(Map.of("status", orderStatus))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value(orderStatus));
    }

    private ResultActions checkout(Prepared prepared) throws Exception {
        return mvc.perform(post("/api/v1/checkout").header("Authorization", prepared.auth())
                .header("Idempotency-Key", prepared.key()).contentType(MediaType.APPLICATION_JSON)
                .content(JSON.writeValueAsString(Map.of("intentId", prepared.intent(), "pickupSlotId", prepared.slot(),
                        "expectedTotal", prepared.basket().total().toPlainString()))));
    }

    private ResultActions cancel(Prepared prepared, UUID orderId) throws Exception {
        return mvc.perform(post("/api/v1/orders/{id}/cancel", orderId).header("Authorization", prepared.auth()));
    }

    private void assertRejected(Prepared prepared, String code) throws Exception {
        var before = inventory(prepared.basket());
        checkout(prepared).andExpect(status().isConflict()).andExpect(jsonPath("$.code").value(code));
        assertThat(count("SELECT count(*) FROM marketplace_order WHERE checkout_intent_id = ?", prepared.intent())).isZero();
        assertThat(count("SELECT count(*) FROM checkout_receipt WHERE idempotency_key = ?", prepared.key())).isZero();
        assertThat(count("SELECT count(*) FROM pickup_booking WHERE pickup_slot_id = ?", prepared.slot())).isZero();
        assertThat(slotReserved(prepared.slot())).isZero();
        assertThat(inventory(prepared.basket())).isEqualTo(before);
        mvc.perform(get("/api/v1/cart").header("Authorization", prepared.auth()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.revision").value(prepared.revision().toString()))
                .andExpect(jsonPath("$.items.length()").value(prepared.basket().items().size()))
                .andExpect(jsonPath("$.total").value("13.50"));
    }

    private static UUID uuid(String json, String path) {
        return UUID.fromString(JsonPath.read(json, path));
    }

    private int count(String statement, UUID id) {
        return jdbc.queryForObject(statement, Integer.class, id);
    }

    private int slotReserved(UUID id) {
        return count("SELECT reserved FROM pickup_slot WHERE id = ?", id);
    }

    private List<Inventory> inventory(BasketReceiver.Candidate basket) {
        return basket.items().stream().map(item -> stock(item.listingId())).toList();
    }

    private Inventory stock(UUID listing) {
        return jdbc.queryForObject("SELECT on_hand, reserved FROM inventory WHERE listing_id = ?",
                (row, index) -> new Inventory(row.getInt("on_hand"), row.getInt("reserved")), listing);
    }

    private record Inventory(int onHand, int reserved) {}
    private record Prepared(String auth, BasketReceiver.Candidate basket, List<Inventory> inventory, UUID slot,
                            UUID revision, UUID intent, UUID key) {}
}
