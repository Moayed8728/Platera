package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.MerchantCatalog;
import com.platera.merchant.domain.InventoryBalance;
import com.platera.merchant.domain.ListingTerms;
import com.platera.merchant.operations.MerchantOperationDtos.ListingChange;
import com.platera.merchant.operations.MerchantOperationDtos.ListingInput;
import com.platera.merchant.operations.MerchantOperationDtos.ListingView;
import java.math.BigDecimal;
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
    private final Clock clock;

    public MerchantListingService(JdbcClient jdbc, OwnedStoreLocks stores, MerchantCatalog catalog, Clock clock) {
        this.jdbc = jdbc;
        this.stores = stores;
        this.catalog = catalog;
        this.clock = clock;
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
        if (change.onHand() != null) {
            recount(listingId, change.onHand());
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

    /** Absolute physical count. Reserved packages belong to orders and are never displaced by a recount. */
    private void recount(UUID listingId, int onHand) {
        var balance = jdbc.sql("SELECT on_hand, reserved FROM inventory WHERE listing_id = :listing FOR UPDATE")
                .param("listing", listingId)
                .query((row, index) -> new InventoryBalance(row.getInt("on_hand"), row.getInt("reserved")))
                .optional();
        if (balance.isEmpty()) {
            jdbc.sql("INSERT INTO inventory (listing_id, on_hand, reserved) VALUES (:listing, :onHand, 0)")
                    .param("listing", listingId).param("onHand", onHand).update();
            return;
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
}
