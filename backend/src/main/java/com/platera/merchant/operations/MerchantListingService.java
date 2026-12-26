package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.MerchantCatalog;
import com.platera.merchant.domain.InventoryBalance;
import com.platera.merchant.domain.ListingTerms;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantListing;
import com.platera.merchant.operations.MerchantCatalogDtos.Page;
import com.platera.merchant.operations.MerchantOperationDtos.ListingChange;
import com.platera.merchant.operations.MerchantOperationDtos.ListingInput;
import com.platera.merchant.operations.MerchantOperationDtos.ListingView;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.UUID;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Owned listing writes ({@code createListing}, {@code updateListing}). Each call runs in one transaction and locks rows
 * in the accepted commerce order (account, store, product, listing, inventory), the same order checkout uses, so a
 * merchant edit and a reservation for the same listing serialize instead of deadlocking.
 *
 * <p>Rules: the store must belong to the caller; the product must be a shared catalog product or one the caller owns;
 * prices follow {@link ListingTerms}; creation, an expiry change and activation need a deadline strictly in the
 * future; a stock count can never drop below reserved packages. New listings start inactive, and merchant edits never
 * change administrator moderation.
 */
@Service
public class MerchantListingService {
    private final JdbcClient jdbc;
    private final OwnedStoreLocks stores;
    private final MerchantCatalog catalog;
    private final MerchantStorageEvidenceService storage;
    private final Clock clock;

    public MerchantListingService(JdbcClient jdbc, OwnedStoreLocks stores, MerchantCatalog catalog,
                                  MerchantStorageEvidenceService storage, Clock clock) {
        this.jdbc = jdbc;
        this.stores = stores;
        this.catalog = catalog;
        this.storage = storage;
        this.clock = clock;
    }

    /** Every listing of an owned store, including inactive, hidden and expired ones; soonest expiry first. */
    @Transactional(readOnly = true)
    public Page<MerchantListing> listOwned(AuthenticatedUser merchant, UUID storeId, int page, int size) {
        stores.requireOwnedStore(merchant, storeId);
        Instant now = clock.instant();
        long total = jdbc.sql("SELECT count(*) FROM listing WHERE store_id = :store")
                .param("store", storeId).query(Long.class).single();
        var rows = jdbc.sql("""
                        SELECT l.id, l.active, l.moderation_status, e.valid_until
                        FROM listing l LEFT JOIN cognitive_listing_storage_evidence e
                            ON e.listing_id = l.id AND e.valid_until > :now
                        WHERE l.store_id = :store
                        ORDER BY l.expires_at, l.id LIMIT :limit OFFSET :offset
                        """)
                .param("store", storeId).param("now", utc(now))
                .param("limit", size).param("offset", (long) page * size)
                .query((row, index) -> new Flags(row.getObject("id", UUID.class), row.getBoolean("active"),
                        row.getString("moderation_status"), row.getObject("valid_until", OffsetDateTime.class)))
                .list();
        var items = rows.stream().map(flags -> catalog.offer(flags.id(), now)
                        .map(offer -> owned(offer, flags)).orElseThrow(MerchantProblem::listingNotFound))
                .toList();
        return new Page<>(items, page, size, total);
    }

    @Transactional
    public ListingView create(AuthenticatedUser merchant, UUID storeId, ListingInput input) {
        Instant now = clock.instant();
        stores.lockOwnedStore(merchant, storeId);
        requireUsableProduct(merchant, input.productId());
        var terms = terms(new BigDecimal(input.originalPrice()), new BigDecimal(input.discountedPrice()),
                storagePrecision(input.expiresAt()));
        requireFuture(terms, now);

        UUID listingId = UUID.randomUUID();
        try {
            jdbc.sql("""
                    INSERT INTO listing (id, store_id, product_id, original_price, discounted_price, expires_at, active)
                    VALUES (:id, :store, :product, :original, :discounted, :expires, false)
                    """)
                    .param("id", listingId).param("store", storeId).param("product", input.productId())
                    .param("original", terms.originalPrice()).param("discounted", terms.discountedPrice())
                    .param("expires", utc(terms.expiresAt()))
                    .update();
        } catch (DuplicateKeyException duplicate) {
            throw MerchantProblem.conflict("LISTING_EXISTS",
                    "This store already lists this product with the same expiry.");
        }
        jdbc.sql("INSERT INTO inventory (listing_id, on_hand, reserved) VALUES (:listing, :onHand, 0)")
                .param("listing", listingId).param("onHand", input.onHand()).update();
        recordAdjustment(listingId, merchant, "INITIAL", null, input.onHand(), 0, now);
        return view(listingId, now);
    }

    @Transactional
    public ListingView update(AuthenticatedUser merchant, UUID storeId, UUID listingId, ListingChange change) {
        Instant now = clock.instant();
        stores.lockOwnedStore(merchant, storeId);
        // The product reference is immutable, so reading it before locking keeps the store-product-listing order.
        UUID productId = jdbc.sql("SELECT product_id FROM listing WHERE id = :listing AND store_id = :store")
                .param("listing", listingId).param("store", storeId)
                .query(UUID.class).optional().orElseThrow(MerchantProblem::listingNotFound);
        boolean productActive = jdbc.sql("SELECT active FROM product WHERE id = :id FOR SHARE")
                .param("id", productId).query(Boolean.class).single();
        var current = jdbc.sql("""
                        SELECT original_price, discounted_price, expires_at, active
                        FROM listing WHERE id = :listing FOR UPDATE
                        """)
                .param("listing", listingId)
                .query((row, index) -> new Current(row.getBigDecimal("original_price"),
                        row.getBigDecimal("discounted_price"),
                        row.getObject("expires_at", OffsetDateTime.class).toInstant(), row.getBoolean("active")))
                .single();

        var terms = terms(
                change.originalPrice() == null ? current.originalPrice() : new BigDecimal(change.originalPrice()),
                change.discountedPrice() == null ? current.discountedPrice() : new BigDecimal(change.discountedPrice()),
                change.expiresAt() == null ? current.expiresAt() : storagePrecision(change.expiresAt()));
        if (change.expiresAt() != null) {
            requireFuture(terms, now);
        }
        boolean active = change.active() == null ? current.active() : change.active();
        if (Boolean.TRUE.equals(change.active())) {
            if (!terms.expiresAt().isAfter(now)) {
                throw MerchantProblem.conflict("LISTING_EXPIRED", "An expired listing cannot be activated.");
            }
            if (!productActive) {
                throw MerchantProblem.conflict("PRODUCT_INACTIVE",
                        "A listing for an inactive product cannot be activated.");
            }
        }
        boolean restocked = change.onHand() != null && recount(listingId, change.onHand(), merchant, now);
        if (restocked || !terms.expiresAt().equals(current.expiresAt())) {
            // Added packages or a new deadline may mean another batch, so its label has to be checked again.
            storage.forget(listingId);
        }
        jdbc.sql("""
                UPDATE listing SET original_price = :original, discounted_price = :discounted,
                       expires_at = :expires, active = :active
                WHERE id = :listing
                """)
                .param("original", terms.originalPrice()).param("discounted", terms.discountedPrice())
                .param("expires", utc(terms.expiresAt())).param("active", active).param("listing", listingId)
                .update();
        return view(listingId, now);
    }

    /**
     * Absolute physical count. Reserved packages belong to orders and are never displaced by a recount.
     *
     * @return whether packages were added
     */
    private boolean recount(UUID listingId, int onHand, AuthenticatedUser merchant, Instant now) {
        var balance = jdbc.sql("SELECT on_hand, reserved FROM inventory WHERE listing_id = :listing FOR UPDATE")
                .param("listing", listingId)
                .query((row, index) -> new InventoryBalance(row.getInt("on_hand"), row.getInt("reserved")))
                .optional();
        if (balance.isEmpty()) {
            jdbc.sql("INSERT INTO inventory (listing_id, on_hand, reserved) VALUES (:listing, :onHand, 0)")
                    .param("listing", listingId).param("onHand", onHand).update();
            recordAdjustment(listingId, merchant, "INITIAL", null, onHand, 0, now);
            return onHand > 0;
        }
        InventoryBalance counted;
        try {
            counted = balance.get().recount(onHand);
        } catch (IllegalArgumentException belowReserved) {
            throw MerchantProblem.conflict("STOCK_BELOW_RESERVED",
                    "Stock cannot be set below the packages already reserved for orders.");
        }
        jdbc.sql("UPDATE inventory SET on_hand = :onHand WHERE listing_id = :listing")
                .param("onHand", counted.onHand()).param("listing", listingId).update();
        recordAdjustment(listingId, merchant, "RECOUNT", balance.get().onHand(), counted.onHand(),
                counted.reserved(), now);
        return counted.onHand() > balance.get().onHand();
    }

    /** Append-only stock history (V11 inventory_adjustment); order movements live in stock_reservation. */
    private void recordAdjustment(UUID listingId, AuthenticatedUser actor, String kind, Integer previousOnHand,
                                  int onHand, int reserved, Instant at) {
        jdbc.sql("""
                INSERT INTO inventory_adjustment
                    (id, listing_id, actor_id, kind, previous_on_hand, on_hand, reserved, occurred_at)
                VALUES (:id, :listing, :actor, :kind, :previous, :onHand, :reserved, :at)
                """)
                .param("id", UUID.randomUUID()).param("listing", listingId).param("actor", actor.id())
                .param("kind", kind).param("previous", previousOnHand, java.sql.Types.INTEGER)
                .param("onHand", onHand).param("reserved", reserved).param("at", utc(at))
                .update();
    }

    public record InventoryAdjustment(UUID id, UUID listingId, String kind, Integer previousOnHand, int onHand,
                                      int reserved, Instant occurredAt) {}

    /** Stock history of one owned listing, newest first. */
    @Transactional(readOnly = true)
    public Page<InventoryAdjustment> history(AuthenticatedUser merchant, UUID storeId, UUID listingId, int page,
                                             int size) {
        stores.requireOwnedStore(merchant, storeId);
        jdbc.sql("SELECT 1 FROM listing WHERE id = :listing AND store_id = :store")
                .param("listing", listingId).param("store", storeId)
                .query(Integer.class).optional().orElseThrow(MerchantProblem::listingNotFound);
        long total = jdbc.sql("SELECT count(*) FROM inventory_adjustment WHERE listing_id = :listing")
                .param("listing", listingId).query(Long.class).single();
        var items = jdbc.sql("""
                        SELECT id, listing_id, kind, previous_on_hand, on_hand, reserved, occurred_at
                        FROM inventory_adjustment WHERE listing_id = :listing
                        ORDER BY occurred_at DESC, id LIMIT :limit OFFSET :offset
                        """)
                .param("listing", listingId).param("limit", size).param("offset", (long) page * size)
                .query((row, index) -> new InventoryAdjustment(row.getObject("id", UUID.class),
                        row.getObject("listing_id", UUID.class), row.getString("kind"),
                        row.getObject("previous_on_hand", Integer.class), row.getInt("on_hand"),
                        row.getInt("reserved"), row.getObject("occurred_at", OffsetDateTime.class).toInstant()))
                .list();
        return new Page<>(items, page, size, total);
    }

    /** Shared products (no owner) and the caller's own products may be listed; another merchant's are concealed. */
    private void requireUsableProduct(AuthenticatedUser merchant, UUID productId) {
        var product = jdbc.sql("SELECT merchant_id, active FROM product WHERE id = :id FOR SHARE")
                .param("id", productId)
                .query((row, index) -> new ProductAccess(row.getObject("merchant_id", UUID.class),
                        row.getBoolean("active")))
                .optional()
                .filter(access -> access.owner() == null || access.owner().equals(merchant.id()))
                .orElseThrow(MerchantProblem::productNotFound);
        if (!product.active()) {
            throw MerchantProblem.conflict("PRODUCT_INACTIVE", "An inactive product cannot be listed.");
        }
    }

    private static MerchantListing owned(MerchantCatalog.Offer offer, Flags flags) {
        var terms = new ListingTerms(offer.originalPrice(), offer.discountedPrice(), offer.expiresAt());
        return new MerchantListing(offer.listingId(), offer.storeId(), offer.productId(), offer.name(),
                MerchantOperationDtos.money(offer.originalPrice()), MerchantOperationDtos.money(offer.discountedPrice()),
                MerchantOperationDtos.money(terms.discountAmount()),
                terms.discountPercentage().setScale(2, RoundingMode.HALF_UP).toPlainString(),
                offer.expiresAt(), offer.packageQuantity().stripTrailingZeros().toPlainString(), offer.packageUnit(),
                flags.active(), flags.moderation(), offer.eligibility(), offer.onHand(), offer.reserved(),
                offer.onHand() - offer.reserved(), offer.availablePackages(),
                flags.storageUntil() == null ? null : flags.storageUntil().toInstant());
    }

    private ListingView view(UUID listingId, Instant now) {
        return catalog.offer(listingId, now).map(ListingView::of).orElseThrow(MerchantProblem::listingNotFound);
    }

    private static ListingTerms terms(BigDecimal original, BigDecimal discounted, Instant expiresAt) {
        try {
            return new ListingTerms(original, discounted, expiresAt);
        } catch (IllegalArgumentException invalid) {
            throw MerchantProblem.invalid("INVALID_PRICE", invalid.getMessage() + ".");
        }
    }

    private static void requireFuture(ListingTerms terms, Instant now) {
        try {
            terms.requireUnexpiredAt(now);
        } catch (IllegalArgumentException expired) {
            throw MerchantProblem.invalid("EXPIRY_NOT_FUTURE", "The expiry must be in the future.");
        }
    }

    /** PostgreSQL keeps microseconds; validate the value that will actually be stored. */
    static Instant storagePrecision(Instant value) {
        return value.truncatedTo(ChronoUnit.MICROS);
    }

    static OffsetDateTime utc(Instant value) {
        return value.atOffset(ZoneOffset.UTC);
    }

    private record Current(BigDecimal originalPrice, BigDecimal discountedPrice, Instant expiresAt, boolean active) {}

    private record ProductAccess(UUID owner, boolean active) {}

    private record Flags(UUID id, boolean active, String moderation, OffsetDateTime storageUntil) {}
}
