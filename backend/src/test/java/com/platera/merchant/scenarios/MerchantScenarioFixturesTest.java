package com.platera.merchant.scenarios;

import static org.assertj.core.api.Assertions.assertThat;

import com.platera.administration.PostgresIntegrationTest;
import com.platera.administration.account.Role;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.cognitive.CognitiveSnapshot;
import com.platera.integration.CatalogSnapshotAssembler;
import com.platera.merchant.MerchantCatalog;
import com.platera.merchant.ReservationOperations;
import com.platera.merchant.operations.MerchantOperationDtos.ListingChange;
import com.platera.merchant.operations.MerchantListingService;
import com.platera.merchant.reservation.JdbcReservationOperations;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.SerializationFeature;

/**
 * Reproducible, clearly simulated merchant scenarios for the cognitive engine (Task L, COG-010 change fixtures).
 *
 * <p>The scenarios are not written by hand. They are built in embedded PostgreSQL, changed through the real
 * {@link MerchantListingService}, and read back through the production {@link CatalogSnapshotAssembler} (the only
 * catalog path to Python) and {@link MerchantCatalog} eligibility. The output is compared with the committed
 * {@code merchant/scenarios/merchant-scenarios.v1.json}, so any change in Merchant behaviour shows up here.
 *
 * <p>To regenerate after an intended behaviour change, run with {@code -Dplatera.writeMerchantScenarios=true} and
 * review the diff. These are development fixtures, not held-out evaluation data, and carry no AI labels.
 */
class MerchantScenarioFixturesTest extends PostgresIntegrationTest {
    static final Path FIXTURE = Path.of("src/test/resources/merchant/scenarios/merchant-scenarios.v1.json");
    /** Fixed reference time so expiry is reproducible; listing L7 expires one day before it. */
    static final Instant REFERENCE = Instant.parse("2030-01-15T00:00:00Z");

    static final UUID MERCHANT = id("a7000000-0000-4000-8000-000000000001");
    static final UUID STORE = id("a7100000-0000-4000-8000-000000000001");
    static final UUID CHICKEN = id("30000000-0000-4000-8000-000000000001");
    static final UUID BROCCOLI = id("30000000-0000-4000-8000-000000000002");
    static final UUID CAULIFLOWER = id("30000000-0000-4000-8000-000000000003");

    static final UUID L1 = listing(1);
    static final UUID L2 = listing(2);
    static final UUID L5 = listing(5);

    @Autowired CatalogSnapshotAssembler assembler;
    @Autowired MerchantCatalog catalog;
    @Autowired MerchantListingService listings;
    @Autowired ReservationOperations reservations;
    @Autowired JdbcClient merchantJdbc;
    @Autowired ObjectMapper json;
    @Autowired PlatformTransactionManager transactions;

    @Test
    void scenariosMatchTheCommittedFixture() throws IOException {
        // One transaction rolled back at the end: the scenario store never leaks into other suites' catalogs.
        JsonNode actual = new TransactionTemplate(transactions).execute(status -> {
            status.setRollbackOnly();
            return build();
        });
        if (Boolean.getBoolean("platera.writeMerchantScenarios")) {
            Files.createDirectories(FIXTURE.getParent());
            Files.writeString(FIXTURE, json.writer(SerializationFeature.INDENT_OUTPUT).writeValueAsString(actual) + "\n");
        }
        JsonNode expected = json.readTree(Files.readString(FIXTURE));
        assertThat(actual).isEqualTo(expected);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM store WHERE id = ?", Integer.class, STORE)).isZero();
    }

    @Test
    void purchasableSnapshotsRefreshBatchesPricesStockAndPickupWithoutHoldingInventory() {
        new TransactionTemplate(transactions).executeWithoutResult(transaction -> {
            transaction.setRollbackOnly();
            seed();
            var slot = UUID.randomUUID();
            jdbc.update("""
                    INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity)
                    VALUES (?, ?, '2030-01-15T01:00:00Z', '2030-01-15T02:00:00Z', 1)
                    """, slot, STORE);
            // Same sellable variant, three independent stock rows and expiry deadlines.
            listing(10, 1, "16.00", "8.50", "2030-01-19T12:00:00Z", true, "VISIBLE", 2, 0);
            listing(11, 1, "16.00", "7.50", "2030-01-15T02:00:00Z", true, "VISIBLE", 8, 0);
            listing(12, 1, "16.00", "6.50", "2030-01-14T21:00:00Z", true, "VISIBLE", 9, 0);
            var baseline = purchasable(REFERENCE);
            assertThat(baseline).extracting(CognitiveSnapshot.Offer::id)
                    .contains(L1, L2, listing(10)).doesNotContain(listing(11), listing(12));
            assertThat(baseline.stream().filter(row -> row.id().equals(listing(3))).findFirst().orElseThrow().ingredientId())
                    .isNull();
            var chicken = baseline.stream().filter(offer -> CHICKEN.equals(offer.ingredientId())).toList();
            assertThat(chicken).hasSize(3);
            assertThat(chicken).extracting(CognitiveSnapshot.Offer::productId)
                    .containsExactly(product(1), product(2), product(1));
            assertThat(chicken).extracting(CognitiveSnapshot.Offer::availablePackages).containsExactly(4, 3, 2);
            assertThat(chicken).extracting(CognitiveSnapshot.Offer::discountedPrice)
                    .containsExactly("9.60", "19.60", "8.50");

            var actor = new AuthenticatedUser(MERCHANT, Role.MERCHANT, true);
            listings.update(actor, STORE, L1, new ListingChange(null, "11.20", null, null, null));
            listings.update(actor, STORE, L2, new ListingChange(null, null, null, 0, null));
            var refreshed = purchasable(REFERENCE.plusSeconds(1));
            assertThat(refreshed).extracting(CognitiveSnapshot.Offer::id).doesNotContain(L2);
            assertThat(refreshed.stream().filter(row -> row.id().equals(L1)).findFirst().orElseThrow().discountedPrice())
                    .isEqualTo("11.20");
            assertThat(chicken.getFirst().discountedPrice()).isEqualTo("9.60");
            assertThat(catalog.offer(L1, REFERENCE).orElseThrow().reserved()).isEqualTo(1);
            assertThat(catalog.pickupSlots(STORE, REFERENCE).getFirst().reserved()).isZero();

            jdbc.update("UPDATE listing SET active = false WHERE id = ?", L1);
            assertThat(purchasable(REFERENCE)).extracting(CognitiveSnapshot.Offer::id)
                    .doesNotContain(L1).contains(listing(10));
            jdbc.update("UPDATE pickup_slot SET reserved = capacity WHERE id = ?", slot);
            assertThat(purchasable(REFERENCE)).isEmpty();
            jdbc.update("UPDATE pickup_slot SET reserved = 0 WHERE id = ?", slot);
            jdbc.update("UPDATE app_user SET status = 'DISABLED' WHERE id = ?", MERCHANT);
            assertThat(purchasable(REFERENCE)).isEmpty();
        });
    }

    @Test
    void crossMerchantProductMismatchIsExcludedFromSnapshotAndReservation() {
        new TransactionTemplate(transactions).executeWithoutResult(transaction -> {
            transaction.setRollbackOnly();
            seed();
            var foreign = id("10000000-0000-4000-8000-000000000001");
            var slot = UUID.randomUUID();
            jdbc.update("""
                    INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity)
                    VALUES (?, ?, '2030-01-15T01:00:00Z', '2030-01-15T02:00:00Z', 2)
                    """, slot, STORE);
            jdbc.update("UPDATE product SET merchant_id = ? WHERE id = ?", foreign, product(1));

            assertThat(catalog.offer(L1, REFERENCE).orElseThrow().eligibility())
                    .isEqualTo(MerchantCatalog.Eligibility.INACTIVE);
            assertThat(purchasable(REFERENCE)).extracting(CognitiveSnapshot.Offer::id)
                    .doesNotContain(L1).contains(L2);
            var result = reservations.reserve(new ReservationOperations.Reservation(UUID.randomUUID(),
                    STORE, slot, REFERENCE, List.of(new ReservationOperations.Line(L1, 1, new BigDecimal("9.60")))));
            assertThat(result).isEqualTo(ReservationOperations.Result.LISTING_UNAVAILABLE);
            assertThat(catalog.offer(L1, REFERENCE).orElseThrow().reserved()).isEqualTo(1);
            assertThat(catalog.pickupSlots(STORE, REFERENCE).getFirst().reserved()).isZero();
        });
    }

    private List<CognitiveSnapshot.Offer> purchasable(Instant at) {
        return assembler.assemblePurchasable(at, "Simulated Merchant Phase 4 refresh").listings().stream()
                .filter(offer -> STORE.equals(offer.storeId())).toList();
    }

    @Test
    void reservationRejectsPickupThatStartedWhileRequestWasInFlight() {
        new TransactionTemplate(transactions).executeWithoutResult(transaction -> {
            transaction.setRollbackOnly();
            seed();
            var slot = UUID.randomUUID();
            jdbc.update("""
                    INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity)
                    VALUES (?, ?, '2030-01-15T01:00:00Z', '2030-01-15T02:00:00Z', 1)
                    """, slot, STORE);
            var lockedAt = Clock.fixed(REFERENCE.plusSeconds(3600), ZoneOffset.UTC);
            var provider = new JdbcReservationOperations(merchantJdbc, lockedAt);
            var request = new ReservationOperations.Reservation(UUID.randomUUID(), STORE, slot, REFERENCE,
                    List.of(new ReservationOperations.Line(L1, 1, new BigDecimal("9.60"))));
            assertThat(provider.reserve(request)).isEqualTo(ReservationOperations.Result.PICKUP_UNAVAILABLE);
            assertThat(catalog.offer(L1, REFERENCE).orElseThrow().reserved()).isOne();
            assertThat(catalog.pickupSlots(STORE, REFERENCE).getFirst().reserved()).isZero();
        });
    }

    private JsonNode build() {
        seed();
        var merchant = new AuthenticatedUser(MERCHANT, Role.MERCHANT, true);
        var scenarios = new ArrayList<Map<String, Object>>();

        scenarios.add(scenario("baseline",
                "Package sizes in G, ML and EACH; two chicken pack sizes as alternatives; a misleading product name "
                        + "and a product with no ingredient mapping (both left unknown); limited, out-of-stock, "
                        + "expired, moderated and inactive listings.",
                List.of()));

        listings.update(merchant, STORE, L1, new ListingChange(null, "11.20", null, null, null));
        scenarios.add(scenario("price_change",
                "L1 sale price rises from 9.60 to 11.20 after a plan was drafted; a stale plan must be revalidated.",
                List.of("L1 discountedPrice 9.60 -> 11.20")));

        listings.update(merchant, STORE, L2, new ListingChange(null, null, null, 1, null));
        listings.update(merchant, STORE, L5, new ListingChange(null, null, null, 4, null));
        scenarios.add(scenario("stock_change",
                "L2 is recounted from 3 to 1 package (limited stock); L5 is restocked from 2 to 4 with 2 still "
                        + "reserved, so it becomes purchasable again.",
                List.of("L2 onHand 3 -> 1", "L5 onHand 2 -> 4 (reserved 2)")));

        var document = new LinkedHashMap<String, Object>();
        document.put("format", "platera.merchant-scenarios.v1");
        document.put("simulated", true);
        document.put("notice", "PLATERA-authored simulated merchant data for development and repair tests. "
                + "Not real stores, prices or products. Not held-out evaluation data; contains no AI labels.");
        document.put("generatedBy", "backend MerchantScenarioFixturesTest via CatalogSnapshotAssembler");
        document.put("referenceTime", REFERENCE.toString());
        document.put("storeId", STORE.toString());
        document.put("scenarios", scenarios);
        return json.valueToTree(document);
    }

    private Map<String, Object> scenario(String name, String description, List<String> changes) {
        CognitiveSnapshot snapshot = assembler.assemble(REFERENCE, "Merchant scenario " + name);
        // Only this scenario store; the shared dev fixtures stay out of the file.
        var offered = snapshot.listings().stream().filter(offer -> offer.storeId().equals(STORE)).toList();
        var merchantView = catalog.storeOffers(STORE, REFERENCE).stream().map(offer -> {
            var row = new LinkedHashMap<String, Object>();
            row.put("id", offer.listingId().toString());
            row.put("name", offer.name());
            row.put("originalPrice", offer.originalPrice().toPlainString());
            row.put("discountedPrice", offer.discountedPrice().toPlainString());
            row.put("onHand", offer.onHand());
            row.put("reserved", offer.reserved());
            row.put("eligibility", offer.eligibility().name());
            return row;
        }).toList();
        var result = new LinkedHashMap<String, Object>();
        result.put("name", name);
        result.put("description", description);
        result.put("changes", changes);
        result.put("snapshotListings", offered);
        result.put("merchantView", merchantView);
        return result;
    }

    private void seed() {
        jdbc.update("INSERT INTO app_user (id, email, role, merchant_approval, created_at) VALUES "
                + "(?, 'scenario.grocer@example.invalid', 'MERCHANT', 'APPROVED', '2029-12-01T00:00:00Z')", MERCHANT);
        jdbc.update("INSERT INTO store (id, merchant_id, name, city, description, pickup_instructions) VALUES "
                + "(?, ?, 'Simulated Scenario Grocer', 'Johor Bahru', 'Simulated store for AI scenarios', "
                + "'Simulated pickup counter')", STORE, MERCHANT);
        // product, ingredient (null = unknown, never inferred from the name), name, quantity, unit, category
        product(1, CHICKEN, "Chicken breast, 500 g", "500", "G", "Meat");
        product(2, CHICKEN, "Chicken breast, 1 kg", "1000", "G", "Meat");
        product(3, null, "Chicken-flavour instant noodles, 5 x 70 g", "5", "EACH", "Pantry");
        product(4, BROCCOLI, "Broccoli florets, 250 g", "250", "G", "Vegetables");
        product(5, CAULIFLOWER, "Cauliflower, 400 g", "400", "G", "Vegetables");
        product(6, null, "Fresh milk, 1 L", "1000", "ML", "Dairy");
        product(7, BROCCOLI, "Broccoli, 300 g", "300", "G", "Vegetables");
        product(8, CHICKEN, "Chicken thigh fillet, 500 g", "500", "G", "Meat");
        product(9, BROCCOLI, "Broccoli, 500 g", "500", "G", "Vegetables");
        // listing, product, original, discounted, expiry, active, moderation, onHand, reserved
        listing(1, 1, "16.00", "9.60", "2030-01-20T12:00:00Z", true, "VISIBLE", 5, 1);
        listing(2, 2, "28.00", "19.60", "2030-01-20T12:00:00Z", true, "VISIBLE", 3, 0);
        listing(3, 3, "6.50", "3.90", "2030-03-01T00:00:00Z", true, "VISIBLE", 10, 0);
        listing(4, 4, "5.00", "2.50", "2030-01-18T12:00:00Z", true, "VISIBLE", 4, 0);
        listing(5, 5, "6.00", "3.00", "2030-01-19T12:00:00Z", true, "VISIBLE", 2, 2);
        listing(6, 6, "7.50", "4.50", "2030-01-17T00:00:00Z", true, "VISIBLE", 6, 0);
        listing(7, 7, "5.50", "2.20", "2030-01-14T00:00:00Z", true, "VISIBLE", 3, 0);
        listing(8, 8, "14.00", "7.00", "2030-01-20T12:00:00Z", true, "HIDDEN", 4, 0);
        listing(9, 9, "8.00", "4.00", "2030-01-20T12:00:00Z", false, "VISIBLE", 4, 0);
    }

    private void product(int n, UUID ingredient, String name, String quantity, String unit, String category) {
        jdbc.update("INSERT INTO product (id, ingredient_id, name, package_quantity, package_unit, category, merchant_id) "
                        + "VALUES (?, ?, ?, ?::numeric, ?, ?, ?)",
                product(n), ingredient, name, quantity, unit, category, MERCHANT);
    }

    private void listing(int n, int product, String original, String discounted, String expiry, boolean active,
                         String moderation, int onHand, int reserved) {
        jdbc.update("INSERT INTO listing (id, store_id, product_id, original_price, discounted_price, expires_at, active, "
                        + "moderation_status) VALUES (?, ?, ?, ?::numeric, ?::numeric, ?::timestamptz, ?, ?)",
                listing(n), STORE, product(product), original, discounted, expiry, active, moderation);
        jdbc.update("INSERT INTO inventory (listing_id, on_hand, reserved) VALUES (?, ?, ?)", listing(n), onHand, reserved);
    }

    private static UUID product(int n) {
        return id("a7200000-0000-4000-8000-%012d".formatted(n));
    }

    private static UUID listing(int n) {
        return id("a7300000-0000-4000-8000-%012d".formatted(n));
    }

    private static UUID id(String value) {
        return UUID.fromString(value);
    }
}
