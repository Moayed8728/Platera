package com.platera.merchant;

import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
public class MerchantCatalog {
    private static final String STORES = """
            SELECT s.id, s.merchant_id, s.name, s.city, s.description, s.pickup_instructions, s.active
            FROM store s JOIN app_user owner ON s.merchant_id = owner.id AND owner.role = 'MERCHANT'
            """;
    private static final String PRODUCTS = """
            SELECT id, ingredient_id, name, description, category, package_quantity, package_unit, active
            FROM product
            """;
    private static final String OFFERS = """
            SELECT l.id, l.store_id, l.product_id, p.ingredient_id, p.name, p.category, p.description,
                   p.package_quantity, p.package_unit, l.original_price, l.discounted_price, l.expires_at,
                   COALESCE(i.on_hand, 0) AS on_hand, COALESCE(i.reserved, 0) AS reserved,
                   CASE
                       WHEN NOT l.active OR NOT s.active OR NOT p.active OR owner.role <> 'MERCHANT'
                            OR (p.merchant_id IS NOT NULL AND p.merchant_id <> s.merchant_id)
                            OR owner.status <> 'ACTIVE' OR owner.merchant_approval IS DISTINCT FROM 'APPROVED'
                            OR l.moderation_status <> 'VISIBLE' THEN 'INACTIVE'
                       WHEN l.expires_at <= :at THEN 'EXPIRED'
                       WHEN i.listing_id IS NULL THEN 'NO_INVENTORY'
                       WHEN i.on_hand = i.reserved THEN 'OUT_OF_STOCK'
                       ELSE 'AVAILABLE'
                   END AS eligibility
            FROM listing l JOIN store s ON s.id = l.store_id
            JOIN app_user owner ON owner.id = s.merchant_id
            JOIN product p ON p.id = l.product_id
            LEFT JOIN inventory i ON i.listing_id = l.id
            """;

    private final JdbcClient jdbc;

    public MerchantCatalog(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public List<Store> activeStores() {
        return jdbc.sql(STORES + " WHERE s.active AND owner.status = 'ACTIVE' AND owner.merchant_approval = 'APPROVED'"
                        + " ORDER BY s.name, s.id")
                .query(MerchantCatalog::mapStore).list();
    }

    public Optional<Store> store(UUID id) {
        return jdbc.sql(STORES + " WHERE s.id = :id")
                .param("id", id).query(MerchantCatalog::mapStore).optional();
    }

    public Optional<Product> product(UUID id) {
        return jdbc.sql(PRODUCTS + " WHERE id = :id").param("id", id)
                .query((row, index) -> new Product(row.getObject("id", UUID.class),
                        row.getObject("ingredient_id", UUID.class), row.getString("name"),
                        row.getString("description"), row.getString("category"),
                        row.getBigDecimal("package_quantity"), Unit.valueOf(row.getString("package_unit")),
                        row.getBoolean("active"))).optional();
    }

    public List<Offer> availableOffers(Instant at) {
        return jdbc.sql("SELECT * FROM (" + OFFERS + ") AS offer"
                        + " WHERE eligibility = 'AVAILABLE' ORDER BY store_id, id")
                .param("at", at.atOffset(ZoneOffset.UTC)).query(MerchantCatalog::mapOffer).list();
    }

    public List<Offer> storeOffers(UUID storeId, Instant at) {
        return jdbc.sql(OFFERS + " WHERE l.store_id = :store ORDER BY l.id")
                .param("at", at.atOffset(ZoneOffset.UTC)).param("store", storeId)
                .query(MerchantCatalog::mapOffer).list();
    }

    public Optional<Offer> offer(UUID listingId, Instant at) {
        return jdbc.sql(OFFERS + " WHERE l.id = :listing")
                .param("at", at.atOffset(ZoneOffset.UTC)).param("listing", listingId)
                .query(MerchantCatalog::mapOffer).optional();
    }

    public List<PickupSlot> pickupSlots(UUID storeId, Instant at) {
        return jdbc.sql("""
                SELECT slot.id, slot.store_id, slot.starts_at, slot.ends_at, slot.capacity, slot.reserved
                FROM pickup_slot slot JOIN store s ON s.id = slot.store_id
                JOIN app_user owner ON owner.id = s.merchant_id AND owner.role = 'MERCHANT'
                WHERE s.id = :store AND s.active AND slot.starts_at > :at
                  AND owner.status = 'ACTIVE' AND owner.merchant_approval = 'APPROVED'
                ORDER BY slot.starts_at, slot.id
                """).param("store", storeId).param("at", at.atOffset(ZoneOffset.UTC))
                .query((row, index) -> new PickupSlot(row.getObject("id", UUID.class),
                        row.getObject("store_id", UUID.class), instant(row, "starts_at"), instant(row, "ends_at"),
                        row.getInt("capacity"), row.getInt("reserved"))).list();
    }

    private static Store mapStore(ResultSet row, int index) throws SQLException {
        return new Store(row.getObject("id", UUID.class), row.getObject("merchant_id", UUID.class),
                row.getString("name"), row.getString("city"), row.getString("description"),
                row.getString("pickup_instructions"), row.getBoolean("active"));
    }

    private static Offer mapOffer(ResultSet row, int index) throws SQLException {
        return new Offer(row.getObject("id", UUID.class), row.getObject("store_id", UUID.class),
                row.getObject("product_id", UUID.class), row.getObject("ingredient_id", UUID.class),
                row.getString("name"), row.getBigDecimal("package_quantity"), Unit.valueOf(row.getString("package_unit")),
                row.getBigDecimal("original_price"), row.getBigDecimal("discounted_price"), instant(row, "expires_at"),
                row.getInt("on_hand"), row.getInt("reserved"), Eligibility.valueOf(row.getString("eligibility")),
                row.getString("category"), row.getString("description"));
    }

    private static Instant instant(ResultSet row, String column) throws SQLException {
        return row.getObject(column, OffsetDateTime.class).toInstant();
    }

    public enum Unit { G, ML, EACH }

    public enum Eligibility { AVAILABLE, INACTIVE, EXPIRED, NO_INVENTORY, OUT_OF_STOCK }

    public record Store(UUID id, UUID merchantId, String name, String city, String description,
                        String pickupInstructions, boolean active) {}

    public record Product(UUID id, UUID ingredientId, String name, String description, String category,
                          BigDecimal packageQuantity, Unit packageUnit, boolean active) {}

    public record Offer(UUID listingId, UUID storeId, UUID productId, UUID ingredientId, String name,
                        BigDecimal packageQuantity, Unit packageUnit, BigDecimal originalPrice,
                        BigDecimal discountedPrice, Instant expiresAt, int onHand, int reserved,
                        Eligibility eligibility, String category, String description) {
        public Offer(UUID listingId, UUID storeId, UUID productId, UUID ingredientId, String name,
                     BigDecimal packageQuantity, Unit packageUnit, BigDecimal originalPrice,
                     BigDecimal discountedPrice, Instant expiresAt, int onHand, int reserved, Eligibility eligibility) {
            this(listingId, storeId, productId, ingredientId, name, packageQuantity, packageUnit, originalPrice,
                    discountedPrice, expiresAt, onHand, reserved, eligibility, null, null);
        }
        public int availablePackages() {
            return eligibility == Eligibility.AVAILABLE ? onHand - reserved : 0;
        }

        public BigDecimal discountAmount() {
            return originalPrice.subtract(discountedPrice);
        }
    }

    public record PickupSlot(UUID id, UUID storeId, Instant startsAt, Instant endsAt, int capacity, int reserved) {
        public int remaining() {
            return capacity - reserved;
        }
    }
}
