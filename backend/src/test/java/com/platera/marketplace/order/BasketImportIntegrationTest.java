package com.platera.marketplace.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import com.platera.cognitive.RecommendationQuotes;
import com.platera.cognitive.TestQuotes;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;

/** Confirming a recommendation quote against real carts, listings and pickup times. Refs #37 and #41. */
class BasketImportIntegrationTest extends PostgresIntegrationTest {
    private static final String STORE = "20000000-0000-4000-8000-000000000001";
    private static final String CHICKEN = "50000000-0000-4000-8000-000000000001";
    private static final String BROCCOLI = "50000000-0000-4000-8000-000000000002";
    private static final String OTHER_STORE_LISTING = "50000000-0000-4000-8000-000000000004";

    private final UUID slot = UUID.randomUUID();
    @Autowired
    private RecommendationQuotes quotes;
    private UUID customer;
    private String token;
    private List<Object[]> originalOffers;
    private String originalStock;

    @BeforeEach
    void prepare() throws Exception {
        originalOffers = List.of(offer(CHICKEN), offer(BROCCOLI));
        originalStock = stock();
        openPickup();
        signUp();
    }

    /** The database is shared by every subclass, so catalogue changes are put back. */
    @AfterEach
    void restore() {
        for (var offer : originalOffers) {
            jdbc.update("UPDATE listing SET discounted_price = ?, expires_at = ? WHERE id = ?", offer);
        }
        // An order keeps its pickup time, so a used one is moved into the past instead.
        jdbc.update("UPDATE pickup_slot SET starts_at = ?, ends_at = ? WHERE id = ?",
                Timestamp.from(Instant.now().minus(2, ChronoUnit.HOURS)),
                Timestamp.from(Instant.now().minus(1, ChronoUnit.HOURS)), slot);
        jdbc.update("""
                DELETE FROM pickup_slot s WHERE id = ?
                AND NOT EXISTS (SELECT 1 FROM marketplace_order o WHERE o.pickup_slot_id = s.id)
                """, slot);
    }

    @Test
    void anOrderFromAQuoteKeepsItsTermsWhenPricesAndMatchesChange() throws Exception {
        change(confirmation(quote(), revision())).andExpect(status().isOk());
        String intent = JsonPath.read(mvc.perform(post("/api/v1/checkout/intents").header("Authorization", bearer(token)))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString(), "$.id");
        String order = JsonPath.read(mvc.perform(post("/api/v1/checkout").header("Authorization", bearer(token))
                        .header("Idempotency-Key", UUID.randomUUID().toString()).contentType(MediaType.APPLICATION_JSON)
                        .content("{\"intentId\":\"%s\",\"pickupSlotId\":\"%s\",\"expectedTotal\":\"13.50\"}"
                                .formatted(intent, slot)))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString(), "$.id");
        var placed = order(order);

        jdbc.update("UPDATE listing SET discounted_price = discounted_price + 1 WHERE id = ?::uuid", CHICKEN);
        change(confirmation(quote(), revision())).andExpect(status().isOk()).andExpect(jsonPath("$.total").value("14.50"));
        assertThat(order(order)).isEqualTo(placed).contains("\"13.50\"", "PLACED", CHICKEN, BROCCOLI);

        mvc.perform(post("/api/v1/orders/" + order + "/cancel").header("Authorization", bearer(token)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("CANCELLED"))
                .andExpect(jsonPath("$.total").value("13.50"));
        assertThat(stock()).isEqualTo(originalStock);
        cart().andExpect(jsonPath("$.total").value("14.50"));
    }

    @Test
    void confirmsTheQuoteWithoutReservingAnythingAndContinuesToCheckout() throws Exception {
        var fixture = JsonPath.parse(Files.readString(Path.of("../docs/contracts/fixtures/cart-quote-proposal.json")));
        var request = fixture.set("$.confirmation.recommendationQuoteId", quote().toString())
                .set("$.confirmation.expectedCartRevision", revision()).read("$.confirmation");
        var cart = change(JsonPath.parse(request).jsonString()).andExpect(status().isOk())
                .andExpect(jsonPath("$.items.length()").value(2))
                .andExpect(jsonPath("$.items[0].listingId").value(CHICKEN))
                .andExpect(jsonPath("$.items[1].listingId").value(BROCCOLI))
                .andExpect(jsonPath("$.total").value("13.50"))
                .andReturn().getResponse().getContentAsString();
        assertThat(revision()).isEqualTo(JsonPath.<String>read(cart, "$.revision"));
        assertThat(stock()).isEqualTo(originalStock);
        assertThat(jdbc.queryForObject("SELECT reserved FROM pickup_slot WHERE id = ?", Integer.class, slot)).isZero();
        mvc.perform(post("/api/v1/checkout/intents").header("Authorization", bearer(token)))
                .andExpect(status().isCreated());
    }

    @Test
    void replacesAnyEarlierCartOnlyAtTheRevisionTheCustomerSaw() throws Exception {
        var stale = confirmation(quote(), revision());
        change("{\"items\":[{\"listingId\":\"" + OTHER_STORE_LISTING + "\",\"packages\":1}]}").andExpect(status().isOk());
        rejected(stale, 409, "CART_CHANGED");
        var current = confirmation(quote(), revision());
        change(current).andExpect(status().isOk())
                .andExpect(jsonPath("$.items.length()").value(2)).andExpect(jsonPath("$.total").value("13.50"));
        rejected(current, 409, "CART_CHANGED");
    }

    @Test
    void simultaneousConfirmationsReplaceTheCartOnce() throws Exception {
        var request = confirmation(quote(), revision());
        Callable<Integer> confirm = () -> change(request).andReturn().getResponse().getStatus();
        try (var pool = Executors.newFixedThreadPool(2)) {
            var answers = pool.invokeAll(List.of(confirm, confirm));
            assertThat(List.of(answers.get(0).get(), answers.get(1).get())).containsExactlyInAnyOrder(200, 409);
        }
        cart().andExpect(jsonPath("$.total").value("13.50"));
    }

    @Test
    void anotherCustomersOrAnUnknownQuoteIsNotFound() throws Exception {
        var foreign = quote();
        signUp();
        rejected(confirmation(foreign, revision()), 404, "CART_QUOTE_NOT_FOUND");
        rejected(confirmation(UUID.randomUUID(), revision()), 404, "CART_QUOTE_NOT_FOUND");
    }

    @Test
    void offsettingPriceChangesRejectTheWholeBasket() throws Exception {
        var quote = quote();
        jdbc.update("UPDATE listing SET discounted_price = discounted_price + 1 WHERE id = ?::uuid", CHICKEN);
        jdbc.update("UPDATE listing SET discounted_price = discounted_price - 1 WHERE id = ?::uuid", BROCCOLI);
        rejected(confirmation(quote, revision()), 409, "PRICE_CHANGED");
    }

    @Test
    void aSwappedProductExpiryOrMissingStockIsRejected() throws Exception {
        rejected(confirmation(TestQuotes.issue(quotes, jdbc, customer, List.of(CHICKEN), 1_000_000), revision()),
                409, "LISTING_UNAVAILABLE");
        rejected(confirmation(TestQuotes.issueForAnotherProduct(quotes, jdbc, customer, CHICKEN), revision()),
                409, "LISTING_UNAVAILABLE");
        var quote = quote();
        expire(BROCCOLI, Instant.now().minusSeconds(1));
        rejected(confirmation(quote, revision()), 409, "LISTING_UNAVAILABLE");
    }

    @Test
    void aBasketThatCannotBeCollectedBeforeItExpiresIsRejected() throws Exception {
        var quote = quote();
        expire(BROCCOLI, Instant.now().plus(90, ChronoUnit.MINUTES));
        rejected(confirmation(quote, revision()), 409, "PICKUP_UNAVAILABLE");
        jdbc.update("DELETE FROM pickup_slot WHERE id = ?", slot);
        rejected(confirmation(quote, revision()), 409, "PICKUP_UNAVAILABLE");
    }

    @Test
    void unconfirmedMixedOrPricedConfirmationsAreRefused() throws Exception {
        var valid = confirmation(quote(), revision());
        for (var body : List.of(
                valid.replace("true", "false"),
                valid.replace(",\"confirmed\":true", ""),
                valid.replaceFirst("\"expectedCartRevision\":\"[^\"]+\",", ""),
                valid.replace("}", ",\"items\":[]}"),
                valid.replace("}", ",\"unitPrice\":\"0.01\"}"),
                valid.replace("}", ",\"customerId\":\"" + UUID.randomUUID() + "\"}"),
                "{\"items\":[],\"confirmed\":true}",
                "{}")) {
            change(body).andExpect(status().isBadRequest());
        }
        cart().andExpect(jsonPath("$.items.length()").value(0));
    }

    /** The contract gives every refusal a problem code, also when Spring refuses it before our code runs. */
    @Test
    void invalidRequestsHaveTheContractsProblemCode() throws Exception {
        rejected("{\"items\":[{\"listingId\":\"" + CHICKEN + "\",\"packages\":0}]}", 400, "VALIDATION_FAILED");
        rejected("{}", 400, "VALIDATION_FAILED");
        rejected("{\"items\":", 400, "MALFORMED_REQUEST");
        rejected("{\"items\":[{\"listingId\":\"not-an-id\",\"packages\":1}]}", 400, "MALFORMED_REQUEST");

        var body = "{\"intentId\":\"%s\",\"pickupSlotId\":\"%s\",\"expectedTotal\":\"13.50\"}".formatted(UUID.randomUUID(), slot);
        var checkout = post("/api/v1/checkout").header("Authorization", bearer(token)).contentType(MediaType.APPLICATION_JSON);
        mvc.perform(checkout.content(body)).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
        mvc.perform(checkout.header("Idempotency-Key", "not-an-id")).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
    }

    private void rejected(String body, int status, String code) throws Exception {
        var before = cart().andReturn().getResponse().getContentAsString();
        change(body).andExpect(status().is(status)).andExpect(jsonPath("$.code").value(code));
        assertThat(cart().andReturn().getResponse().getContentAsString()).isEqualTo(before);
    }

    private UUID quote() {
        return TestQuotes.issue(quotes, jdbc, customer, List.of(CHICKEN, BROCCOLI), 1);
    }

    private static String confirmation(UUID quote, String revision) {
        return "{\"recommendationQuoteId\":\"%s\",\"expectedCartRevision\":\"%s\",\"confirmed\":true}"
                .formatted(quote, revision);
    }

    private void signUp() throws Exception {
        var email = "import-" + UUID.randomUUID() + "@example.invalid";
        register(email, PASSWORD).andExpect(status().isCreated());
        token = signInToken(email, PASSWORD);
        customer = jdbc.queryForObject("SELECT id FROM app_user WHERE email = ?", UUID.class, email);
    }

    private ResultActions change(String body) throws Exception {
        return mvc.perform(put("/api/v1/cart").header("Authorization", bearer(token))
                .contentType(MediaType.APPLICATION_JSON).content(body));
    }

    private ResultActions cart() throws Exception {
        return mvc.perform(get("/api/v1/cart").header("Authorization", bearer(token))).andExpect(status().isOk());
    }

    private String order(String id) throws Exception {
        return mvc.perform(get("/api/v1/orders/" + id).header("Authorization", bearer(token)))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
    }

    private String revision() throws Exception {
        return JsonPath.read(cart().andReturn().getResponse().getContentAsString(), "$.revision");
    }

    private void openPickup() {
        jdbc.update("INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity, reserved) VALUES (?, ?::uuid, ?, ?, 2, 0)",
                slot, STORE, Timestamp.from(Instant.now().plus(1, ChronoUnit.HOURS)),
                Timestamp.from(Instant.now().plus(2, ChronoUnit.HOURS)));
    }

    private void expire(String listing, Instant at) {
        jdbc.update("UPDATE listing SET expires_at = ? WHERE id = ?::uuid", Timestamp.from(at), listing);
    }

    private Object[] offer(String listing) {
        return jdbc.queryForObject("SELECT discounted_price, expires_at, id FROM listing WHERE id = ?::uuid",
                (row, index) -> new Object[] {row.getBigDecimal(1), row.getTimestamp(2), row.getObject(3)}, listing);
    }

    private String stock() {
        return jdbc.queryForList("SELECT listing_id, on_hand, reserved FROM inventory ORDER BY listing_id").toString();
    }
}
