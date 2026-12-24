package com.platera.marketplace.catalog;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Read-only Marketplace boundary for the Merchant-owned catalog. */
public interface CatalogReadPort {
    Page<Store> findStores(int page, int size);

    Optional<Page<Listing>> findListings(
            UUID storeId, int page, int size, String query, BigDecimal maxPrice, Sort sort);

    Optional<Listing> findListing(UUID listingId);

    enum Sort { PRICE_ASC, EXPIRY_ASC }

    record Page<T>(List<T> items, int page, int size, long total) {
        public Page {
            items = List.copyOf(items);
        }
    }

    record Store(UUID id, String name, String city) {}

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
            int availablePackages) {}
}
