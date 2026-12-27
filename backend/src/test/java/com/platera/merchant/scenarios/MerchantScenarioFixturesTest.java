package com.platera.merchant.scenarios;

import static org.assertj.core.api.Assertions.assertThat;

import com.platera.administration.PostgresIntegrationTest;
import com.platera.administration.account.Role;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.cognitive.CognitiveSnapshot;
import com.platera.cognitive.RecommendationClient;
import com.platera.core.config.CognitiveHttpClient;
import com.platera.integration.CatalogSnapshotAssembler;
import com.platera.merchant.MerchantCatalog;
import com.platera.merchant.ReservationOperations;
import com.platera.merchant.operations.MerchantOperationDtos.ListingChange;
import com.platera.merchant.operations.MerchantListingService;
import com.platera.merchant.reservation.JdbcReservationOperations;
import java.io.IOException;
import java.math.BigDecimal;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.client.RestClient;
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
    private static final Path EVALUATION = FIXTURE.resolveSibling("merchant-evaluation.v1.json");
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
    private static final UUID OTHER_STORE = id("a7100000-0000-4000-8000-000000000002");
    private static final UUID EVAL_SLOT = id("a7400000-0000-4000-8000-000000000001");
    private static final UUID OTHER_SLOT = id("a7400000-0000-4000-8000-000000000002");
    private static final Instant SECOND_MEAL = REFERENCE.plusSeconds(30 * 3600);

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
    void evaluationCatalogMatchesTheCommittedFixture() throws IOException {
        JsonNode actual = new TransactionTemplate(transactions).execute(transaction -> {
            transaction.setRollbackOnly();
            return evaluationCatalog();
        });
        String rendered = json.writer(SerializationFeature.INDENT_OUTPUT).writeValueAsString(actual)
                .replace("\r\n", "\n") + "\n";
        if (Boolean.getBoolean("platera.writeMerchantEvaluation")) {
            Files.writeString(EVALUATION, rendered);
        }
        assertThat(Files.readString(EVALUATION).replace("\r\n", "\n")).isEqualTo(rendered);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM store WHERE id IN (?, ?)",
                Integer.class, STORE, OTHER_STORE)).isZero();
    }

    private JsonNode evaluationCatalog() {
        seed();
        jdbc.update("INSERT INTO store (id, merchant_id, name, city) VALUES (?, ?, ?, ?)",
                OTHER_STORE, MERCHANT, "Simulated Second Grocer", "Johor Bahru");
        jdbc.update("""
                INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity) VALUES
                (?, ?, '2030-01-15T01:00:00Z', '2030-01-15T02:00:00Z', 1),
                (?, ?, '2030-01-15T02:00:00Z', '2030-01-15T03:00:00Z', 1)
                """, EVAL_SLOT, STORE, OTHER_SLOT, OTHER_STORE);
        listing(10, 1, "16.00", "8.50", "2030-01-19T12:00:00Z", true, "VISIBLE", 1, 0);
        listing(11, 4, "5.00", "2.00", "2030-01-19T12:00:00Z", true, "VISIBLE", 4, 0);
        jdbc.update("UPDATE listing SET store_id = ? WHERE id = ?", OTHER_STORE, listing(11));
        jdbc.update("""
                INSERT INTO cognitive_listing_storage_evidence (listing_id, valid_until, reviewed_at, source)
                SELECT id, '2030-01-17T00:00:00Z', '2030-01-14T12:00:00Z', 'SYNTHETIC_EVALUATION_ONLY'
                FROM listing WHERE id IN (?, ?, ?, ?)
                """, L1, L2, listing(4), listing(10));

        var base = evaluationOffers();
        probeCognitive("MER5-S00", base, "11.00");
        var pickupSlots = List.of(pickupState(EVAL_SLOT), pickupState(OTHER_SLOT));
        var baselineStock = new ArrayList<>(catalog.storeOffers(STORE, REFERENCE));
        baselineStock.addAll(catalog.storeOffers(OTHER_STORE, REFERENCE));
        var storage = jdbc.query("""
                SELECT e.listing_id, e.valid_until, e.reviewed_at, e.source
                FROM cognitive_listing_storage_evidence e
                JOIN listing l ON l.id = e.listing_id
                WHERE l.store_id = ?
                ORDER BY e.listing_id
                """, (row, index) -> new LabelDate(row.getObject("listing_id", UUID.class),
                row.getTimestamp("valid_until").toInstant(), row.getTimestamp("reviewed_at").toInstant(),
                row.getString("source")), STORE);
        var snapshots = new LinkedHashMap<String, Object>();
        snapshots.put("MER5-S00", base);
        var demand = Map.of(CHICKEN, 600, BROCCOLI, 400);
        var cases = new LinkedHashMap<String, Object>();
        verifyCase(cases, "MER5-Q01", "MER5-S00", base, demand, "23.10", "23.10");
        verifyCase(cases, "MER5-Q02", "MER5-S00", base, demand, "23.09", null);
        verifyCase(cases, "MER5-Q03", "MER5-S00", base, Map.of(CHICKEN, 600, BROCCOLI, 1250), "80.00", null);
        verifyCase(cases, "MER5-Q04", "MER5-S00", base, Map.of(CHICKEN, 600, BROCCOLI, 400), "22.10", null);
        var planOffers = plannedOffers(base, storage, SECOND_MEAL);
        verifyCase(cases, "MER5-P01", "MER5-S00", planOffers,
                Map.of(CHICKEN, 300 + 300, BROCCOLI, 125 + 125), "20.60", "20.60");
        verifyCase(cases, "MER5-P02", "MER5-S00", planOffers,
                Map.of(CHICKEN, 200 + 200, BROCCOLI, 600 + 600), "80.00", null);
        var labelDeadline = Instant.parse("2030-01-17T00:00:00Z");
        verifyCase(cases, "MER5-P03", "MER5-S00", plannedOffers(base, storage, labelDeadline),
                Map.of(CHICKEN, 600, BROCCOLI, 250), "80.00", null);
        var substitutions = assembler.assemblePurchasable(REFERENCE, "Merchant development evaluation")
                .substitutions().stream().filter(rule -> rule.ingredientId().equals(BROCCOLI)
                        && rule.replacementId().equals(CAULIFLOWER)).toList();
        assertThat(substitutions).hasSize(1);

        var actor = new AuthenticatedUser(MERCHANT, Role.MERCHANT, true);
        listings.update(actor, STORE, listing(10), new ListingChange(null, null, null, 0, null));
        capture(snapshots, "MER5-S01", base, listing(10), null, "12.10");
        verifyCase(cases, "MER5-Q05", "MER5-S01", evaluationOffers(), demand, "30.00", "24.20");
        listings.update(actor, STORE, L1, new ListingChange(null, "11.20", null, null, null));
        capture(snapshots, "MER5-S02", base, L1, "11.20", "13.70");
        verifyCase(cases, "MER5-Q06", "MER5-S02", evaluationOffers(), demand, "30.00", "24.60");
        jdbc.update("UPDATE listing SET expires_at = ?::timestamptz WHERE id = ?", REFERENCE.toString(), L2);
        capture(snapshots, "MER5-S03", base, L2, null, "13.70");
        verifyCase(cases, "MER5-Q07", "MER5-S03", evaluationOffers(), demand, "30.00", "27.40");
        jdbc.update("UPDATE listing SET active = false WHERE id = ?", L1);
        capture(snapshots, "MER5-S04", base, L1, null, null);
        verifyCase(cases, "MER5-Q08", "MER5-S04", evaluationOffers(), demand, "30.00", null);
        listings.update(actor, STORE, L5, new ListingChange(null, null, null, 4, null));
        capture(snapshots, "MER5-S05", base, L5, "3.00", null);
        verifyCase(cases, "MER5-Q09", "MER5-S05", evaluationOffers(), Map.of(CAULIFLOWER, 400), "3.00", "3.00");
        jdbc.update("UPDATE pickup_slot SET reserved = capacity WHERE id = ?", EVAL_SLOT);
        capture(snapshots, "MER5-S06", base, L5, null, null);
        assertThat(evaluationOffers()).allMatch(offer -> offer.storeId().equals(OTHER_STORE));
        verifyCase(cases, "MER5-Q10", "MER5-S06", evaluationOffers(), Map.of(CAULIFLOWER, 400), "3.00", null);

        var document = new LinkedHashMap<String, Object>();
        document.put("version", "platera.merchant-evaluation.v1");
        document.put("scope", "Synthetic development evaluation only; no real product safety evidence");
        document.put("referenceTime", REFERENCE);
        document.put("allergenEvidence", "UNKNOWN");
        document.put("stores", jdbc.queryForList(
                "SELECT id, name, city FROM store WHERE id IN (?, ?) ORDER BY id", STORE, OTHER_STORE));
        document.put("baselineStock", baselineStock);
        document.put("labelDates", storage);
        var firstMeal = REFERENCE.plusSeconds(6 * 3600);
        document.put("planMealTimes", new TreeMap<>(Map.of(
                "MER5-P01", List.of(firstMeal, SECOND_MEAL),
                "MER5-P02", List.of(firstMeal, SECOND_MEAL),
                "MER5-P03", List.of(firstMeal, labelDeadline))));
        document.put("dailyDemandGrams", new TreeMap<>(Map.of(
                "MER5-P01", List.of(new TreeMap<>(Map.of(CHICKEN, 300, BROCCOLI, 125)),
                        new TreeMap<>(Map.of(CHICKEN, 300, BROCCOLI, 125))),
                "MER5-P02", List.of(new TreeMap<>(Map.of(CHICKEN, 200, BROCCOLI, 600)),
                        new TreeMap<>(Map.of(CHICKEN, 200, BROCCOLI, 600))))));
        document.put("substitutionCandidates", substitutions);
        document.put("pickupSlots", pickupSlots);
        document.put("snapshots", snapshots);
        document.put("snapshotChanges", new TreeMap<>(Map.of(
                "MER5-S01", "Recount listing 10 from one package to zero",
                "MER5-S02", "Raise listing 1 from MYR 9.60 to 11.20",
                "MER5-S03", "Set listing 2 expiry to the snapshot reference time",
                "MER5-S04", "Deactivate listing 1",
                "MER5-S05", "Recount listing 5 from two to four with two reserved",
                "MER5-S06", "Fill the first store's only pickup place")));
        document.put("basketCases", cases);
        return json.valueToTree(document);
    }

    private List<CognitiveSnapshot.Offer> evaluationOffers() {
        return assembler.assemblePurchasable(REFERENCE, "Merchant development evaluation").listings().stream()
                .filter(offer -> offer.storeId().equals(STORE) || offer.storeId().equals(OTHER_STORE))
                .sorted(Comparator.comparing(CognitiveSnapshot.Offer::id)).toList();
    }

    private static List<CognitiveSnapshot.Offer> plannedOffers(
            List<CognitiveSnapshot.Offer> offers, List<LabelDate> storage, Instant lastMeal) {
        return offers.stream().filter(offer -> storage.stream().anyMatch(label ->
                label.listingId().equals(offer.id()) && !label.reviewedAt().isAfter(REFERENCE)
                        && label.validUntil().isAfter(lastMeal))).toList();
    }

    private Map<String, Object> pickupState(UUID id) {
        return jdbc.queryForObject("""
                SELECT store_id, starts_at, ends_at, capacity, reserved FROM pickup_slot WHERE id = ?
                """, (row, index) ->
                new TreeMap<>(Map.<String, Object>of("id", id, "storeId", row.getObject("store_id", UUID.class),
                        "startsAt", row.getTimestamp("starts_at").toInstant(),
                        "endsAt", row.getTimestamp("ends_at").toInstant(),
                        "capacity", row.getInt("capacity"), "reserved", row.getInt("reserved"))), id);
    }

    private void probeCognitive(String version, List<CognitiveSnapshot.Offer> offers, String expectedTotal) {
        if (!Boolean.getBoolean("platera.probeMerchantEvaluation")) return;
        var settings = new CognitiveHttpClient.Settings(URI.create(System.getenv("PLATERA_TEST_COGNITIVE_URL")),
                System.getenv("PLATERA_TEST_COGNITIVE_TOKEN"), Duration.ofSeconds(2));
        var client = new RecommendationClient(new CognitiveHttpClient(settings, RestClient.builder()));
        var knowledge = assembler.assemblePurchasable(REFERENCE, "RM30 for two");
        var recipe = id("60000000-0000-4000-8000-000000000001");
        var snapshot = new CognitiveSnapshot(knowledge.referenceTime(), knowledge.text(),
                knowledge.recipes().stream().filter(row -> row.id().equals(recipe)).toList(),
                offers, knowledge.ingredients(), knowledge.substitutions());
        var constraints = new RecommendationClient.ConfirmedConstraints(
                new BigDecimal("30.00"), 2, Set.of(), Set.of(), null);
        var result = client.recommend(snapshot, UUID.randomUUID(), constraints);
        if (expectedTotal == null) {
            assertThat(result.outcome()).as(version).isIn(RecommendationClient.Outcome.NO_FEASIBLE_RECIPE,
                    RecommendationClient.Outcome.NEEDS_CLARIFICATION);
            assertThat(result.results()).isEmpty();
        } else {
            assertThat(result.outcome()).isEqualTo(RecommendationClient.Outcome.RECOMMENDED);
            assertThat(result.results().getFirst().basket().total()).isEqualByComparingTo(expectedTotal);
        }
        System.out.println("MERCHANT_EVALUATION " + json.writeValueAsString(Map.of(
                "scenario", version, "outcome", result.outcome(), "clarifications", result.clarifications(),
                "totalsMyr", result.results().stream()
                        .map(item -> item.basket().total().toPlainString()).toList())));
    }

    private void capture(Map<String, Object> snapshots, String id, List<CognitiveSnapshot.Offer> base,
                         UUID changed, String expectedPrice, String cognitiveTotal) {
        var current = evaluationOffers();
        assertThat(current.stream().filter(offer -> offer.id().equals(changed))
                .map(CognitiveSnapshot.Offer::discountedPrice).toList())
                .containsExactlyElementsOf(expectedPrice == null ? List.of() : List.of(expectedPrice));
        snapshots.put(id, new TreeMap<>(Map.of(
                "relativeTo", "MER5-S00",
                "removed", base.stream().map(CognitiveSnapshot.Offer::id)
                        .filter(previous -> current.stream().noneMatch(offer -> offer.id().equals(previous))).toList(),
                "upserted", current.stream().filter(offer -> !base.contains(offer)).toList())));
        probeCognitive(id, current, cognitiveTotal);
    }

    private static void verifyCase(Map<String, Object> cases, String id, String snapshot,
                                   List<CognitiveSnapshot.Offer> offers, Map<UUID, Integer> demand,
                                   String budget, String expected) {
        BigDecimal limit = new BigDecimal(budget);
        BigDecimal minimum = null;
        for (UUID store : List.of(STORE, OTHER_STORE)) {
            var pool = offers.stream().filter(offer -> offer.storeId().equals(store)
                    && offer.packageUnit().equals("G") && offer.ingredientId() != null
                    && demand.containsKey(offer.ingredientId())).toList();
            var candidate = minimumCost(pool, 0, demand, limit);
            if (candidate != null && (minimum == null || candidate.compareTo(minimum) < 0)) {
                minimum = candidate;
            }
        }
        if (expected == null) {
            assertThat(minimum).as(id).isNull();
        } else {
            assertThat(minimum).as(id).isEqualByComparingTo(expected);
        }
        var row = new LinkedHashMap<String, Object>();
        row.put("snapshot", snapshot);
        row.put("demandGrams", new TreeMap<>(demand));
        row.put("budgetMyr", budget);
        row.put("expectedMinimumMyr", expected);
        if (expected != null) {
            var packages = switch (id) {
                case "MER5-Q01" -> Map.of(L1, 1, listing(10), 1, listing(4), 2);
                case "MER5-Q05", "MER5-Q07" -> Map.of(L1, 2, listing(4), 2);
                case "MER5-Q06" -> Map.of(L2, 1, listing(4), 2);
                case "MER5-Q09" -> Map.of(L5, 1);
                case "MER5-P01" -> Map.of(L1, 1, listing(10), 1, listing(4), 1);
                default -> throw new IllegalArgumentException("Missing expected basket for " + id);
            };
            verifyWitness(offers, demand, expected, packages);
            row.put("expectedPackages", new TreeMap<>(packages));
        }
        cases.put(id, row);
    }

    private static void verifyWitness(List<CognitiveSnapshot.Offer> offers, Map<UUID, Integer> demand,
                                      String total, Map<UUID, Integer> packages) {
        var wanted = offers.stream().filter(offer -> packages.containsKey(offer.id())).toList();
        assertThat(wanted).hasSize(packages.size());
        assertThat(wanted.stream().map(CognitiveSnapshot.Offer::storeId).distinct()).hasSize(1);
        BigDecimal price = BigDecimal.ZERO;
        var supplied = new HashMap<UUID, Integer>();
        for (var offer : wanted) {
            int count = packages.get(offer.id());
            assertThat(count).isBetween(1, offer.availablePackages());
            assertThat(Instant.parse(offer.expiresAt())).isAfter(REFERENCE);
            assertThat(offer.packageUnit()).isEqualTo("G");
            supplied.merge(offer.ingredientId(),
                    count * new BigDecimal(offer.packageQuantity()).intValueExact(), Integer::sum);
            price = price.add(new BigDecimal(offer.discountedPrice()).multiply(BigDecimal.valueOf(count)));
        }
        assertThat(price).isEqualByComparingTo(total);
        demand.forEach((ingredient, grams) -> assertThat(supplied.getOrDefault(ingredient, 0))
                .isGreaterThanOrEqualTo(grams));
    }

    // Small independent oracle. Enumerate every in-stock integer count at one store.
    private static BigDecimal minimumCost(List<CognitiveSnapshot.Offer> pool, int index,
                                          Map<UUID, Integer> demand, BigDecimal remainingBudget) {
        if (index == pool.size()) {
            return demand.values().stream().allMatch(grams -> grams <= 0) ? BigDecimal.ZERO : null;
        }
        var offer = pool.get(index);
        var price = new BigDecimal(offer.discountedPrice());
        int grams = new BigDecimal(offer.packageQuantity()).intValueExact();
        var remaining = new HashMap<>(demand);
        BigDecimal minimum = null;
        for (int count = 0; count <= offer.availablePackages(); count++) {
            BigDecimal cost = price.multiply(BigDecimal.valueOf(count));
            if (cost.compareTo(remainingBudget) > 0) break;
            remaining.put(offer.ingredientId(), demand.get(offer.ingredientId()) - count * grams);
            var rest = minimumCost(pool, index + 1, remaining, remainingBudget.subtract(cost));
            if (rest != null && (minimum == null || cost.add(rest).compareTo(minimum) < 0)) {
                minimum = cost.add(rest);
            }
        }
        return minimum;
    }

    private record LabelDate(UUID listingId, Instant validUntil, Instant reviewedAt, String source) {}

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
