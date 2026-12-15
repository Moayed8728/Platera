package com.platera.marketplace.domain;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

/** Immutable, non-persistent quote. No reservation or price guarantee is implied. */
public record CartDraft(UUID customerId, UUID storeId, List<Line> items) {
    public CartDraft {
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(storeId);
        items = List.copyOf(items);
        if (items.isEmpty() || items.size() > 100
                || items.stream().map(Line::listingId).distinct().count() != items.size()
                || items.stream().anyMatch(line -> !line.storeId().equals(storeId))) {
            throw new IllegalArgumentException("A basket requires 1–100 unique lines from one store");
        }
        money(items.stream().map(Line::subtotal).reduce(BigDecimal.ZERO, BigDecimal::add));
    }

    public BigDecimal total() {
        return money(items.stream().map(Line::subtotal).reduce(BigDecimal.ZERO, BigDecimal::add));
    }

    public String currency() { return "MYR"; }

    public static BigDecimal money(BigDecimal value) {
        Objects.requireNonNull(value);
        if (value.signum() < 0 || value.compareTo(new BigDecimal("9999999999.99")) > 0) {
            throw new IllegalArgumentException("Money is outside the supported range");
        }
        return value.setScale(2, RoundingMode.UNNECESSARY);
    }

    public record Line(UUID listingId, UUID storeId, int packages, BigDecimal unitPrice) {
        public Line {
            Objects.requireNonNull(listingId);
            Objects.requireNonNull(storeId);
            unitPrice = money(unitPrice);
            if (packages < 1 || unitPrice.signum() <= 0) {
                throw new IllegalArgumentException("Packages and unit price must be positive");
            }
            money(unitPrice.multiply(BigDecimal.valueOf(packages)));
        }

        public BigDecimal subtotal() { return unitPrice.multiply(BigDecimal.valueOf(packages)); }
    }
}
