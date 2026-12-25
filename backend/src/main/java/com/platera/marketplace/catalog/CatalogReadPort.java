package com.platera.marketplace.catalog;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Read-only Marketplace boundary for the Merchant-owned catalog. */
public interface CatalogReadPort {
    Page<Store> findStores(int page, int size);

    default Page<Store> findStores(int page, int size, String query, String category) {
        return findStores(page, size);
    }

    Optional<Page<Listing>> findListings(
            UUID storeId, int page, int size, String query, BigDecimal maxPrice, Sort sort);

    Optional<Listing> findListing(UUID listingId);

    default List<Listing> alternateBatches(Listing listing) { return List.of(); }

    default Page<Listing> discover(
            int page, int size, String query, String category, BigDecimal maxPrice, Sort sort) {
        return new Page<>(List.of(), page, size, 0);
    }

    enum Sort { PRICE_ASC, EXPIRY_ASC, SAVINGS_DESC }

    record Page<T>(List<T> items, int page, int size, long total) {
        public Page {
            items = List.copyOf(items);
        }
    }

    record Store(UUID id, String name, String city, String description, String pickupInstructions) {
        public Store(UUID id, String name, String city) { this(id, name, city, null, null); }
    }

    /** Values are projections from Merchant; this module never persists stock or prices. */
    record Listing(
            UUID id,
            UUID storeId,
            UUID productId,
            UUID ingredientId,
            String name,
            BigDecimal originalPrice,
            BigDecimal discountedPrice,
            Instant expiresAt,
            BigDecimal packageQuantity,
            String packageUnit,
            int availablePackages, String category, String description) {
        public Listing(UUID id, UUID storeId, UUID productId, UUID ingredientId, String name,
                       BigDecimal originalPrice, BigDecimal discountedPrice, Instant expiresAt,
                       BigDecimal packageQuantity, String packageUnit, int availablePackages) {
            this(id, storeId, productId, ingredientId, name, originalPrice, discountedPrice, expiresAt,
                    packageQuantity, packageUnit, availablePackages, null, null);
        }
    }
}
