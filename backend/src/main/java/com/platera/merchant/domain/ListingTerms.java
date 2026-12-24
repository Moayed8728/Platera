package com.platera.merchant.domain;

import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Instant;

/**
 * Validated MYR prices and an expiry value, including for historical listings.
 * Before offering for sale, call requireUnexpiredAt with the authoritative reference time.
 * Full listing eligibility remains MerchantCatalog's responsibility.
 */
public record ListingTerms(BigDecimal originalPrice, BigDecimal discountedPrice, Instant expiresAt) {
    private static final BigDecimal MAXIMUM_PRICE = new BigDecimal("9999999999.99");

    public ListingTerms {
        originalPrice = CatalogConstraints.positiveDecimal(originalPrice, 2, MAXIMUM_PRICE, "Original price");
        discountedPrice = CatalogConstraints.positiveDecimal(discountedPrice, 2, MAXIMUM_PRICE, "Discounted price");
        if (discountedPrice.compareTo(originalPrice) >= 0) {
            throw new IllegalArgumentException("Discounted price must be below original price");
        }
        if (expiresAt == null) {
            throw new IllegalArgumentException("Expiry is required");
        }
    }

    public BigDecimal discountAmount() {
        return originalPrice.subtract(discountedPrice);
    }

    /** Derived percentage with DECIMAL128 precision; prices remain exact and authoritative. */
    public BigDecimal discountPercentage() {
        return discountAmount().multiply(BigDecimal.valueOf(100)).divide(originalPrice, MathContext.DECIMAL128);
    }

    public void requireUnexpiredAt(Instant referenceTime) {
        if (referenceTime == null || !expiresAt.isAfter(referenceTime)) {
            throw new IllegalArgumentException("Expiry must be strictly after the supplied reference time");
        }
    }
}
