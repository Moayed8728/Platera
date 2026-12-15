package com.platera.marketplace.domain;

import com.platera.marketplace.MarketplaceProblem;
import com.platera.marketplace.catalog.PickupReadPort;
import com.platera.merchant.ReservationOperations;
import java.time.Clock;
import java.util.Objects;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

/** Prepares a candidate Merchant request only; MER-002/INT-001 will own atomic stock/capacity writes. */
@Service
public class PickupHandoff {
    private final PickupReadPort pickup;
    private final Clock clock;

    public PickupHandoff(PickupReadPort pickup, Clock clock) {
        this.pickup = pickup;
        this.clock = clock;
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public ReservationOperations.Reservation prepare(UUID orderId, CartDraft cart, UUID slotId) {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(cart);
        Objects.requireNonNull(slotId);
        var at = clock.instant();
        var slot = pickup.findPickupSlots(cart.storeId()).orElseThrow(PickupHandoff::unavailable).stream()
                .filter(value -> value.id().equals(slotId) && value.storeId().equals(cart.storeId()))
                .findFirst().orElseThrow(PickupHandoff::unavailable);
        if (slot.remaining() < 1 || !slot.startsAt().isAfter(at) || !slot.endsAt().isAfter(slot.startsAt())) {
            throw unavailable();
        }
        return new ReservationOperations.Reservation(orderId, cart.storeId(), slotId, at,
                cart.items().stream().map(line -> new ReservationOperations.Line(
                        line.listingId(), line.packages(), line.unitPrice())).toList());
    }

    private static MarketplaceProblem unavailable() {
        return new MarketplaceProblem(HttpStatus.CONFLICT, "PICKUP_UNAVAILABLE", "Choose an available pickup window.");
    }
}
