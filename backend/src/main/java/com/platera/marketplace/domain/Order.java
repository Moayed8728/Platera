package com.platera.marketplace.domain;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/** Order state and immutable price snapshot foundation; no persistence or public order operation exists yet. */
public record Order(UUID id, CartDraft cart, UUID pickupSlotId, Status status, Instant createdAt) {
    public Order {
        Objects.requireNonNull(id);
        Objects.requireNonNull(cart);
        Objects.requireNonNull(pickupSlotId);
        Objects.requireNonNull(status);
        Objects.requireNonNull(createdAt);
    }

    public enum Status { PLACED, READY_FOR_PICKUP, COLLECTED, CANCELLED }

    public Order transition(Status next) {
        boolean permitted = status == Status.PLACED && (next == Status.READY_FOR_PICKUP || next == Status.CANCELLED)
                || status == Status.READY_FOR_PICKUP && next == Status.COLLECTED;
        if (!permitted) throw new IllegalStateException("Invalid order transition");
        return new Order(id, cart, pickupSlotId, next, createdAt);
    }
}
