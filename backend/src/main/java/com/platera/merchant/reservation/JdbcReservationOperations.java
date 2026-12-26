package com.platera.merchant.reservation;

import com.platera.merchant.ReservationOperations;
import com.platera.merchant.domain.InventoryBalance;
import com.platera.merchant.domain.PickupCapacity;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/**
 * Production {@link ReservationOperations}: authoritative stock and pickup writes inside the caller's transaction.
 *
 * <p>Marketplace opens the PostgreSQL transaction, locks the order and customer, and calls this port. Every method is
 * {@code MANDATORY}: there is no independent commit and no HTTP hop, so a rejected result (which the caller turns into
 * an exception) rolls back the order, stock, pickup and receipts together.
 *
 * <p>Locks follow the accepted commerce order after the caller's order/account locks: store, product, listing,
 * inventory, pickup slot, with ascending UUIDs within each type. Concurrent checkouts for the same listing therefore
 * queue on the inventory row instead of overselling or deadlocking, and a merchant price edit (which locks the listing
 * row for update) cannot interleave with the price check.
 *
 * <p>Inventory and pickup rows are locked {@code FOR NO KEY UPDATE}, the lock PostgreSQL itself takes for an update
 * of non-key columns. The caller inserts the order first, and its foreign key to the pickup slot takes a
 * {@code KEY SHARE} lock on the slot in every waiting checkout; a plain {@code FOR UPDATE} conflicts with those and
 * deadlocks concurrent buyers, while {@code NO KEY UPDATE} does not.
 *
 * <p>Each order has at most one set of stock reservations and one pickup booking (V11 primary keys). Release and
 * collection consult those receipts, not current sale eligibility, so a cancellation still returns stock after the
 * seller or listing became inactive. A repeated release or collection returns {@code ALREADY_APPLIED} and changes
 * nothing; release after collection, or collection after release, is {@code STATE_CONFLICT}.
 */
@Service
public class JdbcReservationOperations implements ReservationOperations {
    private final JdbcClient jdbc;
    private final Clock clock;

    public JdbcReservationOperations(JdbcClient jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Override
    @Transactional(propagation = Propagation.MANDATORY)
    public Result reserve(Reservation request) {
        var existing = receipts(request.orderId());
        if (!existing.isEmpty()) {
            return sameLines(existing, request.lines()) ? Result.ALREADY_APPLIED : Result.STATE_CONFLICT;
        }
        var store = jdbc.sql("""
                        SELECT s.merchant_id, s.active AND owner.role = 'MERCHANT' AND owner.status = 'ACTIVE'
                               AND owner.merchant_approval = 'APPROVED' AS selling
                        FROM store s JOIN app_user owner ON owner.id = s.merchant_id
                        WHERE s.id = :store FOR SHARE OF s
                        """)
                .param("store", request.storeId())
                .query((row, index) -> new SellingStore(row.getObject("merchant_id", UUID.class), row.getBoolean("selling")))
                .optional();
        if (store.isEmpty()) {
            return Result.STORE_MISMATCH;
        }
        if (!store.get().selling()) {
            return Result.LISTING_UNAVAILABLE;
        }

        var lines = request.lines().stream().sorted(Comparator.comparing(Line::listingId)).toList();
        List<UUID> listingIds = lines.stream().map(Line::listingId).toList();
        List<UUID> productIds = jdbc.sql("SELECT DISTINCT product_id FROM listing WHERE id IN (:ids) ORDER BY product_id")
                .param("ids", listingIds).query(UUID.class).list();
        Map<UUID, Boolean> productActive = new HashMap<>();
        if (!productIds.isEmpty()) {
            jdbc.sql("""
                            SELECT id, active AND (merchant_id IS NULL OR merchant_id = :owner) AS sellable
                            FROM product WHERE id IN (:ids) ORDER BY id FOR SHARE
                            """)
                    .param("ids", productIds).param("owner", store.get().owner())
                    .query((row, index) -> productActive.put(row.getObject("id", UUID.class), row.getBoolean("sellable")))
                    .list();
        }
        Map<UUID, ListingRow> listings = new HashMap<>();
        jdbc.sql("""
                        SELECT id, store_id, product_id, active, moderation_status, expires_at, discounted_price
                        FROM listing WHERE id IN (:ids) ORDER BY id FOR SHARE
                        """)
                .param("ids", listingIds)
                .query((row, index) -> new ListingRow(row.getObject("id", UUID.class),
                        row.getObject("store_id", UUID.class), row.getObject("product_id", UUID.class),
                        row.getBoolean("active"), "VISIBLE".equals(row.getString("moderation_status")),
                        row.getObject("expires_at", OffsetDateTime.class).toInstant(),
                        row.getBigDecimal("discounted_price")))
                .list().forEach(listing -> listings.put(listing.id(), listing));
        Map<UUID, InventoryBalance> stock = new HashMap<>();
        jdbc.sql("SELECT listing_id, on_hand, reserved FROM inventory WHERE listing_id IN (:ids)"
                        + " ORDER BY listing_id FOR NO KEY UPDATE")
                .param("ids", listingIds)
                .query((row, index) -> stock.put(row.getObject("listing_id", UUID.class),
                        new InventoryBalance(row.getInt("on_hand"), row.getInt("reserved"))))
                .list();

        for (var line : lines) {
            var listing = listings.get(line.listingId());
            if (listing == null) {
                return Result.LISTING_UNAVAILABLE;
            }
            if (!listing.storeId().equals(request.storeId())) {
                return Result.STORE_MISMATCH;
            }
            if (!listing.active() || !listing.visible() || !productActive.getOrDefault(listing.productId(), false)
                    || !listing.expiresAt().isAfter(request.requestedAt())) {
                return Result.LISTING_UNAVAILABLE;
            }
            if (listing.discountedPrice().compareTo(line.expectedPricePerPackage()) != 0) {
                return Result.PRICE_CHANGED;
            }
            var balance = stock.get(line.listingId());
            if (balance == null || balance.available() < line.packages()) {
                return Result.LISTING_UNAVAILABLE;
            }
        }

        var slot = lockSlot(request.pickupSlotId());
        // The request timestamp can be stale after waiting for stock or pickup row locks.
        Instant lockedAt = clock.instant();
        if (slot.isEmpty() || !slot.get().storeId().equals(request.storeId())
                || !slot.get().startsAt().isAfter(request.requestedAt()) || !slot.get().startsAt().isAfter(lockedAt)
                || slot.get().capacity().remaining() == 0) {
            return Result.PICKUP_UNAVAILABLE;
        }

        if (listings.values().stream().anyMatch(listing -> !listing.expiresAt().isAfter(slot.get().endsAt()))) {
            return Result.PICKUP_UNAVAILABLE;
        }

        var at = utc(lockedAt);
        for (var line : lines) {
            var reserved = stock.get(line.listingId()).reserve(line.packages());
            jdbc.sql("UPDATE inventory SET reserved = :reserved WHERE listing_id = :listing")
                    .param("reserved", reserved.reserved()).param("listing", line.listingId()).update();
            jdbc.sql("""
                    INSERT INTO stock_reservation (order_id, listing_id, packages, status, reserved_at)
                    VALUES (:order, :listing, :packages, 'RESERVED', :at)
                    """)
                    .param("order", request.orderId()).param("listing", line.listingId())
                    .param("packages", line.packages()).param("at", at).update();
        }
        var booked = slot.get().capacity().reserve();
        jdbc.sql("UPDATE pickup_slot SET reserved = :reserved WHERE id = :slot")
                .param("reserved", booked.reserved()).param("slot", request.pickupSlotId()).update();
        jdbc.sql("""
                INSERT INTO pickup_booking (order_id, pickup_slot_id, status, booked_at)
                VALUES (:order, :slot, 'BOOKED', :at)
                """)
                .param("order", request.orderId()).param("slot", request.pickupSlotId()).param("at", at).update();
        return Result.APPLIED;
    }

    @Override
    @Transactional(propagation = Propagation.MANDATORY)
    public Result release(UUID orderId) {
        return settle(orderId, "RELEASED");
    }

    @Override
    @Transactional(propagation = Propagation.MANDATORY)
    public Result collect(UUID orderId) {
        return settle(orderId, "COLLECTED");
    }

    private Result settle(UUID orderId, String outcome) {
        var receipts = receipts(orderId);
        var booking = jdbc.sql("SELECT pickup_slot_id, status FROM pickup_booking WHERE order_id = :order")
                .param("order", orderId)
                .query((row, index) -> new Booking(row.getObject("pickup_slot_id", UUID.class), row.getString("status")))
                .optional();
        if (receipts.isEmpty() || booking.isEmpty()) {
            return Result.RESERVATION_NOT_FOUND;
        }
        if (receipts.stream().allMatch(receipt -> receipt.status().equals(outcome))
                && booking.get().status().equals(outcome)) {
            return Result.ALREADY_APPLIED;
        }
        if (receipts.stream().anyMatch(receipt -> !receipt.status().equals("RESERVED"))
                || !booking.get().status().equals("BOOKED")) {
            return Result.STATE_CONFLICT;
        }

        // Store, product and listing are only read through the receipts here, so locking starts at inventory.
        List<UUID> listingIds = receipts.stream().map(Receipt::listingId).sorted().toList();
        Map<UUID, InventoryBalance> stock = new HashMap<>();
        jdbc.sql("SELECT listing_id, on_hand, reserved FROM inventory WHERE listing_id IN (:ids)"
                        + " ORDER BY listing_id FOR NO KEY UPDATE")
                .param("ids", listingIds)
                .query((row, index) -> stock.put(row.getObject("listing_id", UUID.class),
                        new InventoryBalance(row.getInt("on_hand"), row.getInt("reserved"))))
                .list();
        var slot = lockSlot(booking.get().slotId()).orElseThrow();
        var settledAt = utc(clock.instant());

        for (var receipt : receipts) {
            var balance = stock.get(receipt.listingId());
            var next = outcome.equals("RELEASED") ? balance.release(receipt.packages())
                    : balance.collect(receipt.packages());
            jdbc.sql("UPDATE inventory SET on_hand = :onHand, reserved = :reserved WHERE listing_id = :listing")
                    .param("onHand", next.onHand()).param("reserved", next.reserved())
                    .param("listing", receipt.listingId()).update();
        }
        jdbc.sql("UPDATE stock_reservation SET status = :status, settled_at = :at WHERE order_id = :order")
                .param("status", outcome).param("at", settledAt).param("order", orderId).update();
        if (outcome.equals("RELEASED")) {
            // Collection keeps the slot's cumulative booking; only cancellation frees the place.
            jdbc.sql("UPDATE pickup_slot SET reserved = :reserved WHERE id = :slot")
                    .param("reserved", slot.capacity().release().reserved()).param("slot", booking.get().slotId())
                    .update();
        }
        jdbc.sql("UPDATE pickup_booking SET status = :status, settled_at = :at WHERE order_id = :order")
                .param("status", outcome).param("at", settledAt).param("order", orderId).update();
        return Result.APPLIED;
    }

    private List<Receipt> receipts(UUID orderId) {
        return jdbc.sql("SELECT listing_id, packages, status FROM stock_reservation WHERE order_id = :order"
                        + " ORDER BY listing_id")
                .param("order", orderId)
                .query((row, index) -> new Receipt(row.getObject("listing_id", UUID.class), row.getInt("packages"),
                        row.getString("status")))
                .list();
    }

    private Optional<Slot> lockSlot(UUID slotId) {
        return jdbc.sql("SELECT store_id, starts_at, ends_at, capacity, reserved FROM pickup_slot WHERE id = :slot FOR NO KEY UPDATE")
                .param("slot", slotId)
                .query((row, index) -> new Slot(row.getObject("store_id", UUID.class),
                        row.getObject("starts_at", OffsetDateTime.class).toInstant(),
                        row.getObject("ends_at", OffsetDateTime.class).toInstant(),
                        new PickupCapacity(row.getInt("capacity"), row.getInt("reserved"))))
                .optional();
    }

    private static boolean sameLines(List<Receipt> receipts, List<Line> lines) {
        if (receipts.size() != lines.size()) {
            return false;
        }
        Map<UUID, Integer> requested = new HashMap<>();
        lines.forEach(line -> requested.put(line.listingId(), line.packages()));
        return receipts.stream().allMatch(receipt -> Integer.valueOf(receipt.packages())
                .equals(requested.get(receipt.listingId())));
    }

    private static OffsetDateTime utc(Instant value) {
        return value.atOffset(ZoneOffset.UTC);
    }

    private record ListingRow(UUID id, UUID storeId, UUID productId, boolean active, boolean visible,
                              Instant expiresAt, BigDecimal discountedPrice) {}

    private record Receipt(UUID listingId, int packages, String status) {}

    private record Booking(UUID slotId, String status) {}

    private record SellingStore(UUID owner, boolean selling) {}

    private record Slot(UUID storeId, Instant startsAt, Instant endsAt, PickupCapacity capacity) {}
}
