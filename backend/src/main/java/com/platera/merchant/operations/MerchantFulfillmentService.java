package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.ReservationOperations;
import com.platera.merchant.operations.MerchantCatalogDtos.Page;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Merchant side of Marketplace's order lifecycle ({@code listMerchantOrders}, {@code fulfillOrder},
 * {@code getMerchantStatistics}). Orders stay Marketplace's records (V10); this service adds no states and only
 * applies the accepted merchant transitions: PLACED to READY_FOR_PICKUP, and READY_FOR_PICKUP to COLLECTED, which
 * consumes reserved stock through {@link ReservationOperations#collect} in the same transaction. Cancellation is the
 * customer's operation.
 *
 * <p>Locks follow the commerce order: the order row first (as Marketplace's cancel does), then account and store.
 * A repeated request for the order's current state returns it unchanged, so a retried collection never consumes stock
 * twice.
 */
@Service
public class MerchantFulfillmentService {
    private final JdbcClient jdbc;
    private final OwnedStoreLocks stores;
    private final ReservationOperations reservations;

    public MerchantFulfillmentService(JdbcClient jdbc, OwnedStoreLocks stores, ReservationOperations reservations) {
        this.jdbc = jdbc;
        this.stores = stores;
        this.reservations = reservations;
    }

    public enum Status { PLACED, READY_FOR_PICKUP, COLLECTED, CANCELLED }

    public record Fulfillment(@jakarta.validation.constraints.NotNull Status status) {}

    public record OrderLine(UUID listingId, int packages) {}

    /** Contract schema Order. */
    public record MerchantOrder(UUID id, UUID storeId, UUID pickupSlotId, Status status, String total,
                                List<OrderLine> items, Instant createdAt) {}

    /** Contract schema Statistics. */
    public record Statistics(long ordersPlaced, long ordersCollected) {}

    /** Newest first; includes every state so the merchant sees cancellations too. */
    @Transactional(readOnly = true)
    public Page<MerchantOrder> list(AuthenticatedUser merchant, UUID storeId, int page, int size) {
        stores.requireOwnedStore(merchant, storeId);
        long total = jdbc.sql("SELECT count(*) FROM marketplace_order WHERE store_id = :store")
                .param("store", storeId).query(Long.class).single();
        var headers = jdbc.sql("""
                        SELECT id, store_id, pickup_slot_id, status, total, created_at FROM marketplace_order
                        WHERE store_id = :store ORDER BY created_at DESC, id LIMIT :limit OFFSET :offset
                        """)
                .param("store", storeId).param("limit", size).param("offset", (long) page * size)
                .query(MerchantFulfillmentService::header).list();
        return new Page<>(headers.stream().map(this::withLines).toList(), page, size, total);
    }

    @Transactional
    public MerchantOrder fulfill(AuthenticatedUser merchant, UUID storeId, UUID orderId, Fulfillment change) {
        var current = jdbc.sql("""
                        SELECT id, store_id, pickup_slot_id, status, total, created_at FROM marketplace_order
                        WHERE id = :order AND store_id = :store FOR UPDATE
                        """)
                .param("order", orderId).param("store", storeId)
                .query(MerchantFulfillmentService::header).optional();
        stores.lockOwnedStore(merchant, storeId);
        var order = current.orElseThrow(() -> new MerchantProblem(HttpStatus.NOT_FOUND, "ORDER_NOT_FOUND",
                "Order not found."));
        Status target = change.status();
        if (order.status() == target) {
            return withLines(order);
        }
        boolean allowed = (order.status() == Status.PLACED && target == Status.READY_FOR_PICKUP)
                || (order.status() == Status.READY_FOR_PICKUP && target == Status.COLLECTED);
        if (!allowed) {
            throw MerchantProblem.conflict("INVALID_TRANSITION",
                    "An order in this state cannot move to the requested state.");
        }
        if (target == Status.COLLECTED) {
            var result = reservations.collect(orderId);
            if (result != ReservationOperations.Result.APPLIED) {
                throw MerchantProblem.conflict("RESERVATION_STATE_CONFLICT",
                        "The order's reservation could not be collected.");
            }
        }
        jdbc.sql("UPDATE marketplace_order SET status = :status WHERE id = :order")
                .param("status", target.name()).param("order", orderId).update();
        return withLines(new MerchantOrder(order.id(), order.storeId(), order.pickupSlotId(), target, order.total(),
                List.of(), order.createdAt()));
    }

    @Transactional(readOnly = true)
    public Statistics statistics(AuthenticatedUser merchant, UUID storeId) {
        stores.requireOwnedStore(merchant, storeId);
        return jdbc.sql("""
                        SELECT count(*) AS placed, count(*) FILTER (WHERE status = 'COLLECTED') AS collected
                        FROM marketplace_order WHERE store_id = :store
                        """)
                .param("store", storeId)
                .query((row, index) -> new Statistics(row.getLong("placed"), row.getLong("collected"))).single();
    }

    /** Only the merchant-allowed targets are accepted from clients. */
    static boolean isMerchantTarget(Status status) {
        return status == Status.READY_FOR_PICKUP || status == Status.COLLECTED;
    }

    private MerchantOrder withLines(MerchantOrder order) {
        var lines = jdbc.sql("SELECT listing_id, packages FROM marketplace_order_line WHERE order_id = :order"
                        + " ORDER BY listing_id")
                .param("order", order.id())
                .query((row, index) -> new OrderLine(row.getObject("listing_id", UUID.class), row.getInt("packages")))
                .list();
        return new MerchantOrder(order.id(), order.storeId(), order.pickupSlotId(), order.status(), order.total(),
                lines, order.createdAt());
    }

    private static MerchantOrder header(ResultSet row, int index) throws SQLException {
        BigDecimal total = row.getBigDecimal("total");
        return new MerchantOrder(row.getObject("id", UUID.class), row.getObject("store_id", UUID.class),
                row.getObject("pickup_slot_id", UUID.class), Status.valueOf(row.getString("status")),
                total.setScale(2, RoundingMode.UNNECESSARY).toPlainString(), List.of(),
                row.getObject("created_at", OffsetDateTime.class).toInstant());
    }
}
