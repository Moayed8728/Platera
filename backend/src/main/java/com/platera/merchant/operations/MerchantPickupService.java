package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.operations.MerchantOperationDtos.PickupInput;
import com.platera.merchant.operations.MerchantOperationDtos.PickupSlotView;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Owned pickup window creation ({@code createPickupSlot}). A window starts strictly in the future, ends after it
 * starts and has positive capacity. The database's unique store/start/end window turns a concurrent duplicate into a
 * single success and 409s. Capacity booking and release belong to the checkout reservation writer.
 */
@Service
public class MerchantPickupService {
    private final JdbcClient jdbc;
    private final OwnedStoreLocks stores;
    private final Clock clock;

    public MerchantPickupService(JdbcClient jdbc, OwnedStoreLocks stores, Clock clock) {
        this.jdbc = jdbc;
        this.stores = stores;
        this.clock = clock;
    }

    @Transactional
    public PickupSlotView create(AuthenticatedUser merchant, UUID storeId, PickupInput input) {
        Instant now = clock.instant();
        stores.lockOwnedStore(merchant, storeId);
        Instant startsAt = MerchantListingService.storagePrecision(input.startsAt());
        Instant endsAt = MerchantListingService.storagePrecision(input.endsAt());
        if (!startsAt.isAfter(now)) {
            throw MerchantProblem.invalid("PICKUP_NOT_FUTURE", "A pickup window must start in the future.");
        }
        if (!endsAt.isAfter(startsAt)) {
            throw MerchantProblem.invalid("INVALID_PICKUP_WINDOW", "A pickup window must end after it starts.");
        }
        UUID slotId = UUID.randomUUID();
        try {
            jdbc.sql("""
                    INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity, reserved)
                    VALUES (:id, :store, :starts, :ends, :capacity, 0)
                    """)
                    .param("id", slotId).param("store", storeId)
                    .param("starts", MerchantListingService.utc(startsAt))
                    .param("ends", MerchantListingService.utc(endsAt))
                    .param("capacity", input.capacity())
                    .update();
        } catch (DuplicateKeyException duplicate) {
            throw MerchantProblem.conflict("PICKUP_EXISTS", "This store already has a pickup window at that time.");
        }
        return new PickupSlotView(slotId, storeId, startsAt, endsAt, input.capacity());
    }
}
