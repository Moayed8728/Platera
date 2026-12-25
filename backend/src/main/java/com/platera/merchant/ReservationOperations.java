package com.platera.merchant;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

/** Checkout port for the Marketplace transaction; the production writer is {@code merchant.reservation.JdbcReservationOperations}. */
public interface ReservationOperations {
    Result reserve(Reservation request);

    Result release(UUID orderId);

    Result collect(UUID orderId);

    record Reservation(UUID orderId, UUID storeId, UUID pickupSlotId, Instant requestedAt, List<Line> lines) {
        public Reservation {
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(storeId);
            Objects.requireNonNull(pickupSlotId);
            Objects.requireNonNull(requestedAt);
            lines = List.copyOf(lines);
            if (lines.isEmpty() || lines.stream().map(Line::listingId).distinct().count() != lines.size()) {
                throw new IllegalArgumentException("Reservation requires unique listing IDs");
            }
        }
    }

    record Line(UUID listingId, int packages, BigDecimal expectedPricePerPackage) {
        public Line {
            Objects.requireNonNull(listingId);
            Objects.requireNonNull(expectedPricePerPackage);
            if (packages <= 0 || expectedPricePerPackage.signum() <= 0) {
                throw new IllegalArgumentException("Packages and expected price must be positive");
            }
        }
    }

    enum Result {
        APPLIED, ALREADY_APPLIED, RESERVATION_NOT_FOUND, LISTING_UNAVAILABLE, PRICE_CHANGED,
        PICKUP_UNAVAILABLE, STORE_MISMATCH, STATE_CONFLICT
    }
}
