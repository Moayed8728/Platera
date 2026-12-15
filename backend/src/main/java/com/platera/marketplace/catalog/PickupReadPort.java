package com.platera.marketplace.catalog;

import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Advisory availability only. Reading a slot never books it. */
public interface PickupReadPort {
    Optional<List<Slot>> findPickupSlots(UUID storeId);

    record Slot(UUID id, UUID storeId, Instant startsAt, Instant endsAt, int remaining) {}
}
