package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.domain.PickupCapacity;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantPickupSlot;
import com.platera.merchant.operations.MerchantCatalogDtos.Page;
import com.platera.merchant.operations.MerchantCatalogDtos.PickupChange;
import com.platera.merchant.operations.MerchantOperationDtos.PickupInput;
import com.platera.merchant.operations.MerchantOperationDtos.PickupSlotView;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.UUID;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Owned pickup windows ({@code createPickupSlot}, {@code listOwnedPickupSlots}, {@code updatePickupSlot}). A window
 * starts strictly in the future, ends after it starts and has positive capacity. Capacity can never drop below booked
 * places, and booked or started windows keep their times. The database's unique store/start/end window turns a
 * concurrent duplicate into a single success and 409s. Booking and release belong to the checkout reservation writer.
 */
@Service
public class MerchantPickupService {
    private static final String COLUMNS = "id, store_id, starts_at, ends_at, capacity, reserved";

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
        requireValidWindow(startsAt, endsAt, now);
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
            throw duplicateWindow();
        }
        return new PickupSlotView(slotId, storeId, startsAt, endsAt, input.capacity());
    }

    /** Every window of an owned store, including past and full ones, in start order. */
    @Transactional(readOnly = true)
    public Page<MerchantPickupSlot> listOwned(AuthenticatedUser merchant, UUID storeId, int page, int size) {
        stores.requireOwnedStore(merchant, storeId);
        long total = jdbc.sql("SELECT count(*) FROM pickup_slot WHERE store_id = :store")
                .param("store", storeId).query(Long.class).single();
        var items = jdbc.sql("SELECT " + COLUMNS + " FROM pickup_slot WHERE store_id = :store"
                        + " ORDER BY starts_at, id LIMIT :limit OFFSET :offset")
                .param("store", storeId).param("limit", size).param("offset", (long) page * size)
                .query(MerchantPickupService::map).list();
        return new Page<>(items, page, size, total);
    }

    @Transactional
    public MerchantPickupSlot update(AuthenticatedUser merchant, UUID storeId, UUID slotId, PickupChange change) {
        Instant now = clock.instant();
        stores.lockOwnedStore(merchant, storeId);
        var current = jdbc.sql("SELECT " + COLUMNS + " FROM pickup_slot WHERE id = :slot AND store_id = :store"
                        + " FOR UPDATE")
                .param("slot", slotId).param("store", storeId)
                .query(MerchantPickupService::map).optional()
                .orElseThrow(() -> new MerchantProblem(org.springframework.http.HttpStatus.NOT_FOUND,
                        "PICKUP_NOT_FOUND", "Pickup window not found."));
        if (!current.startsAt().isAfter(now)) {
            throw MerchantProblem.conflict("PICKUP_STARTED", "A pickup window that has started cannot change.");
        }
        Instant startsAt = change.startsAt() == null ? current.startsAt()
                : MerchantListingService.storagePrecision(change.startsAt());
        Instant endsAt = change.endsAt() == null ? current.endsAt()
                : MerchantListingService.storagePrecision(change.endsAt());
        boolean timesChanged = !startsAt.equals(current.startsAt()) || !endsAt.equals(current.endsAt());
        if (timesChanged) {
            if (current.reserved() > 0) {
                throw MerchantProblem.conflict("PICKUP_BOOKED",
                        "Customers have booked this window, so its times cannot change.");
            }
            requireValidWindow(startsAt, endsAt, now);
        }
        int capacity = current.capacity();
        if (change.capacity() != null) {
            try {
                capacity = new PickupCapacity(current.capacity(), current.reserved()).resize(change.capacity())
                        .capacity();
            } catch (IllegalArgumentException belowBooked) {
                throw MerchantProblem.conflict("CAPACITY_BELOW_BOOKED",
                        "Capacity cannot drop below the places customers have already booked.");
            }
        }
        try {
            jdbc.sql("UPDATE pickup_slot SET starts_at = :starts, ends_at = :ends, capacity = :capacity"
                            + " WHERE id = :slot")
                    .param("starts", MerchantListingService.utc(startsAt))
                    .param("ends", MerchantListingService.utc(endsAt))
                    .param("capacity", capacity).param("slot", slotId)
                    .update();
        } catch (DuplicateKeyException duplicate) {
            throw duplicateWindow();
        }
        return new MerchantPickupSlot(slotId, storeId, startsAt, endsAt, capacity, current.reserved(),
                capacity - current.reserved());
    }

    private static void requireValidWindow(Instant startsAt, Instant endsAt, Instant now) {
        if (!startsAt.isAfter(now)) {
            throw MerchantProblem.invalid("PICKUP_NOT_FUTURE", "A pickup window must start in the future.");
        }
        if (!endsAt.isAfter(startsAt)) {
            throw MerchantProblem.invalid("INVALID_PICKUP_WINDOW", "A pickup window must end after it starts.");
        }
    }

    private static MerchantProblem duplicateWindow() {
        return MerchantProblem.conflict("PICKUP_EXISTS", "This store already has a pickup window at that time.");
    }

    private static MerchantPickupSlot map(ResultSet row, int index) throws SQLException {
        int capacity = row.getInt("capacity");
        int reserved = row.getInt("reserved");
        return new MerchantPickupSlot(row.getObject("id", UUID.class), row.getObject("store_id", UUID.class),
                row.getObject("starts_at", OffsetDateTime.class).toInstant(),
                row.getObject("ends_at", OffsetDateTime.class).toInstant(), capacity, reserved, capacity - reserved);
    }
}
