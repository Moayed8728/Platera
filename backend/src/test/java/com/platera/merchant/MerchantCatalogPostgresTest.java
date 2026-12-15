package com.platera.merchant;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.datasource.DriverManagerDataSource;

@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_DB_URL", matches = ".+")
class MerchantCatalogPostgresTest {
    private static final Instant REFERENCE_TIME = Instant.parse("2027-01-10T00:00:00Z");
    private static final UUID MARKET = UUID.fromString("20000000-0000-4000-8000-000000000002");
    private static MerchantCatalog catalog;
    private static JdbcClient jdbc;
    private static Flyway flyway;

    @BeforeAll
    static void migrateFixtureDatabase() {
        var dataSource = new DriverManagerDataSource(System.getenv("PLATERA_TEST_DB_URL"),
                System.getenv("PLATERA_TEST_DB_USER"), System.getenv("PLATERA_TEST_DB_PASSWORD"));
        flyway = Flyway.configure().dataSource(dataSource)
                .locations("classpath:db/migration", "classpath:db/dev").load();
        flyway.migrate();
        jdbc = JdbcClient.create(dataSource);
        catalog = new MerchantCatalog(jdbc);
    }

    @Test
    void availableOffersPreserveIdentifiersUnitsPricesAndPackageCounts() {
        var offers = catalog.availableOffers(REFERENCE_TIME);
        var marketOffer = offers.stream().filter(offer -> offer.storeId().equals(MARKET)).findFirst().orElseThrow();
        assertEquals(3, offers.size());
        assertEquals(listing(4), marketOffer.listingId());
        assertEquals(1, marketOffer.availablePackages());
        assertEquals(MerchantCatalog.Unit.G, marketOffer.packageUnit());
        assertEquals(0, new BigDecimal("500").compareTo(marketOffer.packageQuantity()));
        assertEquals(new BigDecimal("10.50"), marketOffer.discountedPrice());
        assertEquals(new BigDecimal("5.50"), marketOffer.discountAmount());
        assertEquals(marketOffer.ingredientId(), catalog.product(marketOffer.productId()).orElseThrow().ingredientId());
        assertEquals("Johor Bahru", catalog.store(MARKET).orElseThrow().city());
        assertEquals(2, catalog.activeStores().size());
    }

    @Test
    void rejectsExpiredOutOfStockAndInactiveOffers() {
        var expiry = catalog.offer(listing(4), REFERENCE_TIME).orElseThrow().expiresAt();
        assertEquals(MerchantCatalog.Eligibility.EXPIRED, catalog.offer(listing(3), REFERENCE_TIME).orElseThrow().eligibility());
        assertEquals(MerchantCatalog.Eligibility.EXPIRED, catalog.offer(listing(4), expiry).orElseThrow().eligibility());
        assertEquals(MerchantCatalog.Eligibility.OUT_OF_STOCK, catalog.offer(listing(5), REFERENCE_TIME).orElseThrow().eligibility());
        assertEquals(MerchantCatalog.Eligibility.INACTIVE, catalog.offer(listing(6), REFERENCE_TIME).orElseThrow().eligibility());
        assertEquals(List.of(1, 0, 0), catalog.storeOffers(MARKET, REFERENCE_TIME).stream()
                .map(MerchantCatalog.Offer::availablePackages).toList());
    }

    @Test
    void pickupHasFixedTimesAndCapacityAndSeedIsRepeatable() {
        var windows = catalog.pickupSlots(MARKET, REFERENCE_TIME);
        assertEquals(List.of(3, 0), windows.stream().map(MerchantCatalog.PickupSlot::remaining).toList());
        assertEquals(1, catalog.pickupSlots(MARKET, windows.getFirst().startsAt()).size());
        assertEquals(0, flyway.migrate().migrationsExecuted);
        assertEquals(windows, catalog.pickupSlots(MARKET, REFERENCE_TIME));
    }

    @Test
    void postgresEnforcesStockPriceAndPackageConstraints() {
        assertThrows(DataIntegrityViolationException.class, () -> jdbc.sql(
                "UPDATE inventory SET reserved = on_hand + 1 WHERE listing_id = :id").param("id", listing(4)).update());
        assertThrows(DataIntegrityViolationException.class, () -> jdbc.sql(
                "UPDATE listing SET discounted_price = original_price WHERE id = :id").param("id", listing(4)).update());
        assertThrows(DataIntegrityViolationException.class, () -> jdbc.sql(
                "UPDATE pickup_slot SET ends_at = starts_at WHERE store_id = :id").param("id", MARKET).update());
        assertThrows(DataIntegrityViolationException.class, () -> jdbc.sql(
                "UPDATE product SET package_quantity = 1.5 WHERE package_unit = 'EACH'").update());
        assertTrue(catalog.store(UUID.randomUUID()).isEmpty());
        assertFalse(catalog.availableOffers(REFERENCE_TIME).isEmpty());
    }

    private static UUID listing(int suffix) {
        return UUID.fromString("50000000-0000-4000-8000-%012d".formatted(suffix));
    }
}
