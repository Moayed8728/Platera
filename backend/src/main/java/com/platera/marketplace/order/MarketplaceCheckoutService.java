package com.platera.marketplace.order;

import com.platera.cognitive.RecommendationQuotes;
import com.platera.marketplace.MarketplaceProblem;
import com.platera.marketplace.catalog.CatalogReadPort;
import com.platera.marketplace.catalog.PickupReadPort;
import com.platera.marketplace.domain.CartDraft;
import com.platera.merchant.ReservationOperations;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import static com.platera.marketplace.order.CheckoutDtos.*;

/** Java-owned cart, intent and order state. Merchant remains authoritative for stock and pickup writes. */
@Service
public class MarketplaceCheckoutService {
    private static final Duration INTENT_LIFETIME = Duration.ofHours(24);
    private static final Duration RECEIPT_LIFETIME = Duration.ofDays(30);
    private static final String CHECKOUT_OPERATION = "CHECKOUT";

    private final JdbcTemplate jdbc;
    private final CatalogReadPort catalog;
    private final PickupReadPort pickup;
    private final ObjectProvider<ReservationOperations> reservations;
    private final RecommendationQuotes quotes;
    private final Clock clock;

    public MarketplaceCheckoutService(
            JdbcTemplate jdbc,
            CatalogReadPort catalog,
            PickupReadPort pickup,
            ObjectProvider<ReservationOperations> reservations,
            RecommendationQuotes quotes,
            Clock clock) {
        this.jdbc = jdbc;
        this.catalog = catalog;
        this.pickup = pickup;
        this.reservations = reservations;
        this.quotes = quotes;
        this.clock = clock;
    }

    @Transactional
    public CartView getCart(UUID customerId) {
        var cart = lockCart(customerId);
        var lines = readCartLines(cart.id());
        return cartView(cart.revision(), lines);
    }

    @Transactional
    public CartView replaceCart(UUID customerId, List<LineChange> changes) {
        if (changes == null || changes.size() > 100) {
            throw badRequest("VALIDATION_FAILED", "Cart accepts at most 100 lines.");
        }
        if (changes.stream().map(LineChange::listingId).distinct().count() != changes.size()) {
            throw badRequest("DUPLICATE_LISTING", "Each listing may appear only once in the cart.");
        }

        var cart = lockCart(customerId);
        var snapshots = new ArrayList<CartLineSnapshot>();
        UUID storeId = null;
        for (var change : changes) {
            if (change.packages() < 1) {
                throw badRequest("INVALID_PACKAGE_COUNT", "Package counts must be positive whole numbers.");
            }
            var listing = currentListing(change.listingId(), change.packages());
            if (storeId == null) storeId = listing.listing().storeId();
            if (!storeId.equals(listing.listing().storeId())) {
                throw conflict("STORE_MISMATCH", "A cart can contain listings from one store only.");
            }
            snapshots.add(listing);
        }
        return saveCart(cart, storeId, snapshots);
    }

    /**
     * Replaces the cart with a recommendation the customer reviewed and confirmed. Everything in the quote is read
     * again here: one changed fact rejects it and leaves the cart as it was. Like any cart change it reserves nothing.
     */
    @Transactional
    public CartView confirmQuote(UUID customerId, UUID quoteId, UUID expectedCartRevision) {
        var quote = quotes.find(customerId, quoteId).orElseThrow(() ->
                notFound("CART_QUOTE_NOT_FOUND", "Refresh your recommendation before confirming."));
        var cart = lockCart(customerId);
        if (!cart.revision().equals(expectedCartRevision)) {
            throw conflict("CART_CHANGED", "Your cart changed. Review it before replacing its contents.");
        }
        var storeId = quote.view().storeId();
        var lines = new ArrayList<CartLineSnapshot>();
        for (var expected : quote.expectedLines()) {
            var current = currentListing(expected.listingId(), expected.packages());
            if (!sameProduct(storeId, expected, current.listing())) {
                throw conflict("LISTING_UNAVAILABLE", "A quoted product changed. Review a fresh quote.");
            }
            if (current.listing().discountedPrice().compareTo(new BigDecimal(expected.unitPrice())) != 0) {
                throw conflict("PRICE_CHANGED", "A quoted package price changed. Review a fresh quote.");
            }
            lines.add(current);
        }
        requireCollectable(storeId, lines);
        return saveCart(cart, storeId, lines);
    }

    private static boolean sameProduct(
            UUID storeId, RecommendationQuotes.ExpectedLine expected, CatalogReadPort.Listing listing) {
        return storeId.equals(listing.storeId())
                && expected.productId().equals(listing.productId())
                && Objects.equals(expected.ingredientId(), listing.ingredientId())
                && expected.packageUnit().equals(listing.packageUnit())
                && listing.packageQuantity().compareTo(new BigDecimal(expected.packageQuantity())) == 0;
    }

    /** At least one open pickup time must end before every line expires. Checkout checks the chosen time again. */
    private void requireCollectable(UUID storeId, List<CartLineSnapshot> lines) {
        var now = clock.instant();
        var firstExpiry = lines.stream().map(line -> line.listing().expiresAt()).min(Comparator.naturalOrder()).orElseThrow();
        boolean collectable = pickup.findPickupSlots(storeId).orElse(List.of()).stream()
                .anyMatch(slot -> slot.remaining() > 0 && slot.startsAt().isAfter(now) && slot.endsAt().isBefore(firstExpiry));
        if (!collectable) {
            throw conflict("PICKUP_UNAVAILABLE", "No open pickup time suits everything in this basket.");
        }
    }

    private CartView saveCart(CartRow cart, UUID storeId, List<CartLineSnapshot> snapshots) {
        snapshots.sort(Comparator.comparing(line -> line.listing().id().toString()));

        var oldLines = readCartLines(cart.id());
        boolean contentChanged = !sameContent(cart.storeId(), oldLines, storeId, snapshots);
        UUID revision = contentChanged ? UUID.randomUUID() : cart.revision();
        jdbc.update("DELETE FROM marketplace_cart_line WHERE cart_id = ?", cart.id());
        for (var line : snapshots) insertCartLine(cart.id(), line);
        jdbc.update("UPDATE marketplace_cart SET store_id = ?, revision = ?, updated_at = ? WHERE id = ?",
                storeId, revision, Timestamp.from(clock.instant()), cart.id());
        return cartView(revision, snapshots);
    }

    @Transactional
    public CheckoutIntentView createIntent(UUID customerId) {
        var cart = lockCart(customerId);
        var lines = readCartLines(cart.id());
        if (lines.isEmpty() || cart.storeId() == null) {
            throw conflict("CART_EMPTY", "Add available packages before starting checkout.");
        }

        var current = new ArrayList<CartLineSnapshot>();
        for (var line : lines) {
            var listing = currentListing(line.listingId(), line.packages());
            if (!cart.storeId().equals(listing.listing().storeId())) {
                throw conflict("STORE_MISMATCH", "Cart listings no longer belong to one store.");
            }
            if (!line.matches(listing)) {
                throw conflict("PRICE_CHANGED", "A listing changed. Review the cart and try again.");
            }
            current.add(listing);
        }
        var total = total(current);
        var intentId = UUID.randomUUID();
        var now = clock.instant();
        var expiresAt = now.plus(INTENT_LIFETIME);
        jdbc.update("""
                INSERT INTO checkout_intent
                    (id, cart_id, customer_id, cart_revision, store_id, total, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, intentId, cart.id(), customerId, cart.revision(), cart.storeId(), total,
                Timestamp.from(now), Timestamp.from(expiresAt));
        for (var line : current) insertIntentLine(intentId, line);
        return new CheckoutIntentView(intentId, cart.revision(), expiresAt.toString());
    }

    @Transactional
    public CheckoutResult checkout(UUID customerId, UUID idempotencyKey, CheckoutRequest request) {
        String fingerprint = fingerprint(request);
        var intents = jdbc.query("""
                SELECT id, cart_id, cart_revision, store_id, total, expires_at
                FROM checkout_intent WHERE id = ? AND customer_id = ? FOR UPDATE
                """, (rs, row) -> new Intent(
                rs.getObject("id", UUID.class), rs.getObject("cart_id", UUID.class),
                rs.getObject("cart_revision", UUID.class), rs.getObject("store_id", UUID.class),
                rs.getBigDecimal("total"), rs.getTimestamp("expires_at").toInstant()),
                request.intentId(), customerId);
        if (intents.isEmpty()) throw notFound("CHECKOUT_INTENT_NOT_FOUND", "Checkout intent was not found.");
        var intent = intents.getFirst();
        lockCustomer(customerId);
        lockIdempotencyKey(customerId, idempotencyKey);

        var receipts = jdbc.query("""
                SELECT request_fingerprint, order_id FROM checkout_receipt
                WHERE customer_id = ? AND operation = ? AND idempotency_key = ? FOR UPDATE
                """, (rs, row) -> new Receipt(rs.getString(1), rs.getObject(2, UUID.class)),
                customerId, CHECKOUT_OPERATION, idempotencyKey);
        if (!receipts.isEmpty()) {
            var receipt = receipts.getFirst();
            if (!MessageDigest.isEqual(receipt.fingerprint().getBytes(StandardCharsets.US_ASCII),
                    fingerprint.getBytes(StandardCharsets.US_ASCII))) {
                throw conflict("IDEMPOTENCY_CONFLICT", "This idempotency key was used for a different checkout.");
            }
            return new CheckoutResult(loadOrder(customerId, receipt.orderId()), true);
        }

        if (!intent.expiresAt().isAfter(clock.instant())) {
            throw new MarketplaceProblem(HttpStatus.GONE, "CHECKOUT_INTENT_EXPIRED", "Checkout intent has expired.");
        }
        if (!intent.total().equals(new BigDecimal(request.expectedTotal()))) {
            throw conflict("PRICE_CHANGED", "The expected total no longer matches the checkout intent.");
        }
        if (!jdbc.query("SELECT id FROM marketplace_order WHERE checkout_intent_id = ? FOR UPDATE",
                (rs, row) -> rs.getObject(1, UUID.class), intent.id()).isEmpty()) {
            throw conflict("INTENT_CONSUMED", "This checkout intent has already been used.");
        }

        var cart = lockCart(customerId);
        if (!cart.id().equals(intent.cartId()) || !cart.revision().equals(intent.cartRevision())) {
            throw conflict("CART_CHANGED", "The cart changed. Start checkout again.");
        }
        var lines = readIntentLines(intent.id());
        if (lines.isEmpty()) throw conflict("CART_CHANGED", "The checkout intent has no package lines.");
        for (var line : lines) {
            var listing = currentListing(line.listing().id(), line.packages());
            if (!line.matches(listing)) {
                throw conflict("PRICE_CHANGED", "A listing changed. Review the cart and try again.");
            }
        }
        var slots = pickup.findPickupSlots(intent.storeId());
        var slot = slots.flatMap(values -> values.stream()
                .filter(candidate -> candidate.id().equals(request.pickupSlotId()))
                .filter(candidate -> candidate.storeId().equals(intent.storeId()))
                .filter(candidate -> candidate.remaining() > 0)
                .filter(candidate -> candidate.startsAt().isAfter(clock.instant()))
                .findFirst());
        if (slot.isEmpty()) {
            throw conflict("PICKUP_UNAVAILABLE", "That pickup time is no longer available.");
        }

        var reservationPort = reservations.getIfAvailable();
        if (reservationPort == null) {
            throw new MarketplaceProblem(HttpStatus.SERVICE_UNAVAILABLE,
                    "CHECKOUT_UNAVAILABLE", "The reservation service is not available.");
        }

        UUID orderId = UUID.randomUUID();
        Instant createdAt = clock.instant();
        jdbc.update("""
                INSERT INTO marketplace_order
                    (id, customer_id, store_id, pickup_slot_id, checkout_intent_id, status, total, created_at)
                VALUES (?, ?, ?, ?, ?, 'PLACED', ?, ?)
                """, orderId, customerId, intent.storeId(), request.pickupSlotId(), intent.id(), intent.total(),
                Timestamp.from(createdAt));
        for (var line : lines) insertOrderLine(orderId, line);

        var reservation = new ReservationOperations.Reservation(
                orderId, intent.storeId(), request.pickupSlotId(), createdAt,
                lines.stream().map(line -> new ReservationOperations.Line(
                        line.listing().id(), line.packages(), line.listing().discountedPrice())).toList());
        var result = reservationPort.reserve(reservation);
        if (result != ReservationOperations.Result.APPLIED) {
            throw reservationProblem(result);
        }

        jdbc.update("""
                INSERT INTO checkout_receipt
                    (customer_id, operation, idempotency_key, request_fingerprint, order_id, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """, customerId, CHECKOUT_OPERATION, idempotencyKey, fingerprint, orderId,
                Timestamp.from(createdAt), Timestamp.from(createdAt.plus(RECEIPT_LIFETIME)));
        jdbc.update("DELETE FROM marketplace_cart_line WHERE cart_id = ?", cart.id());
        jdbc.update("UPDATE marketplace_cart SET store_id = NULL, revision = ?, updated_at = ? WHERE id = ?",
                UUID.randomUUID(), Timestamp.from(createdAt), cart.id());
        return new CheckoutResult(loadOrder(customerId, orderId), false);
    }

    @Transactional(readOnly = true)
    public OrderPage listOrders(UUID customerId, int page, int size) {
        validatePage(page, size);
        long total = jdbc.queryForObject("SELECT count(*) FROM marketplace_order WHERE customer_id = ?",
                Long.class, customerId);
        long offset = (long) page * size;
        var headers = jdbc.query("""
                SELECT id FROM marketplace_order WHERE customer_id = ?
                ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?
                """, (rs, row) -> rs.getObject(1, UUID.class), customerId, size, offset);
        return new OrderPage(headers.stream().map(id -> loadOrder(customerId, id)).toList(), page, size, total);
    }

    @Transactional(readOnly = true)
    public OrderView getOrder(UUID customerId, UUID orderId) {
        return loadOrder(customerId, orderId);
    }

    @Transactional
    public OrderView cancelOrder(UUID customerId, UUID orderId) {
        var headers = jdbc.query("""
                SELECT id, store_id, pickup_slot_id, status FROM marketplace_order
                WHERE id = ? AND customer_id = ? FOR UPDATE
                """, (rs, row) -> new OrderHeader(rs.getObject("id", UUID.class),
                rs.getObject("store_id", UUID.class), rs.getObject("pickup_slot_id", UUID.class),
                rs.getString("status")), orderId, customerId);
        if (headers.isEmpty()) throw notFound("ORDER_NOT_FOUND", "Order was not found.");
        var order = headers.getFirst();
        lockCustomer(customerId);
        if (!"PLACED".equals(order.status())) {
            throw conflict("ORDER_STATE_CONFLICT", "Only a placed order can be cancelled.");
        }
        var reservationPort = reservations.getIfAvailable();
        if (reservationPort == null) {
            throw new MarketplaceProblem(HttpStatus.SERVICE_UNAVAILABLE,
                    "CHECKOUT_UNAVAILABLE", "The reservation service is not available.");
        }
        var result = reservationPort.release(orderId);
        if (result != ReservationOperations.Result.APPLIED) throw reservationProblem(result);
        jdbc.update("UPDATE marketplace_order SET status = 'CANCELLED' WHERE id = ?", orderId);
        return loadOrder(customerId, orderId);
    }

    private CartRow lockCart(UUID customerId) {
        jdbc.update("""
                INSERT INTO marketplace_cart (id, customer_id, revision)
                VALUES (?, ?, ?) ON CONFLICT (customer_id) DO NOTHING
                """, UUID.randomUUID(), customerId, UUID.randomUUID());
        var rows = jdbc.query("""
                SELECT id, store_id, revision FROM marketplace_cart WHERE customer_id = ? FOR UPDATE
                """, (rs, row) -> new CartRow(rs.getObject("id", UUID.class), rs.getObject("store_id", UUID.class),
                rs.getObject("revision", UUID.class)), customerId);
        if (rows.isEmpty()) throw notFound("CUSTOMER_NOT_FOUND", "Customer was not found.");
        return rows.getFirst();
    }

    private void lockCustomer(UUID customerId) {
        // The account may have been disabled while this request waited. NO KEY: foreign keys to app_user must not wait.
        if (jdbc.query("""
                SELECT id FROM app_user WHERE id = ? AND status = 'ACTIVE' AND role = 'CUSTOMER' FOR NO KEY UPDATE
                """, (rs, row) -> rs.getObject(1, UUID.class), customerId).isEmpty()) {
            throw new MarketplaceProblem(HttpStatus.UNAUTHORIZED, "UNAUTHENTICATED", "Sign in to continue.");
        }
    }

    private void lockIdempotencyKey(UUID customerId, UUID key) {
        jdbc.queryForObject("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))",
                Object.class, customerId + ":" + CHECKOUT_OPERATION + ":" + key);
    }

    private List<CartLineSnapshot> readCartLines(UUID cartId) {
        return jdbc.query("""
                SELECT c.listing_id, cart.store_id, c.product_id, c.ingredient_id, c.product_name AS name,
                       c.package_quantity, c.package_unit, c.original_price, c.unit_price AS discounted_price, c.packages
                FROM marketplace_cart_line c
                JOIN marketplace_cart cart ON cart.id = c.cart_id
                WHERE c.cart_id = ? ORDER BY c.listing_id
                """, lineMapper(), cartId);
    }

    private List<CartLineSnapshot> readIntentLines(UUID intentId) {
        return jdbc.query("""
                SELECT line.listing_id, intent.store_id, line.product_id, line.ingredient_id,
                       line.product_name AS name, line.package_quantity, line.package_unit,
                       line.original_price, line.unit_price AS discounted_price, line.packages
                FROM checkout_intent_line line JOIN checkout_intent intent ON intent.id = line.intent_id
                WHERE line.intent_id = ? ORDER BY line.listing_id
                """, lineMapper(), intentId);
    }

    private CartLineSnapshot currentListing(UUID listingId, int packages) {
        var found = catalog.findListing(listingId);
        if (found.isEmpty()) throw conflict("LISTING_UNAVAILABLE", "A cart listing is no longer available.");
        var listing = found.get();
        if (packages > listing.availablePackages()) {
            throw conflict("LISTING_UNAVAILABLE", "The requested package count is no longer available.");
        }
        try {
            CartDraft.money(listing.originalPrice());
            CartDraft.money(listing.discountedPrice());
            var line = new CartDraft.Line(listing.id(), listing.storeId(), packages, listing.discountedPrice());
            return new CartLineSnapshot(listing, packages, line.subtotal());
        } catch (ArithmeticException | IllegalArgumentException invalid) {
            throw badRequest("INVALID_CATALOG_PRICE", "A catalog price is outside the supported MYR format.");
        }
    }

    private void insertCartLine(UUID cartId, CartLineSnapshot line) {
        var listing = line.listing();
        jdbc.update("""
                INSERT INTO marketplace_cart_line
                    (cart_id, listing_id, packages, product_id, ingredient_id, product_name,
                     package_quantity, package_unit, original_price, unit_price)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, cartId, listing.id(), line.packages(), listing.productId(), line.ingredientId(),
                listing.name(), listing.packageQuantity(), listing.packageUnit(), listing.originalPrice(), listing.discountedPrice());
    }

    private void insertIntentLine(UUID intentId, CartLineSnapshot line) {
        var listing = line.listing();
        jdbc.update("""
                INSERT INTO checkout_intent_line
                    (intent_id, listing_id, product_id, ingredient_id, product_name, package_quantity,
                     package_unit, packages, original_price, unit_price)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, intentId, listing.id(), listing.productId(), line.ingredientId(), listing.name(),
                listing.packageQuantity(), listing.packageUnit(), line.packages(), listing.originalPrice(), listing.discountedPrice());
    }

    private void insertOrderLine(UUID orderId, CartLineSnapshot line) {
        var listing = line.listing();
        jdbc.update("""
                INSERT INTO marketplace_order_line
                    (order_id, listing_id, product_id, ingredient_id, product_name, package_quantity,
                     package_unit, packages, original_price, unit_price)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, orderId, listing.id(), listing.productId(), line.ingredientId(), listing.name(),
                listing.packageQuantity(), listing.packageUnit(), line.packages(), listing.originalPrice(), listing.discountedPrice());
    }

    private CartView cartView(UUID revision, List<CartLineSnapshot> lines) {
        return new CartView(lines.stream().map(line -> new CartLine(line.listing().id(), line.packages())).toList(),
                total(lines).toPlainString(), "MYR", revision);
    }

    private OrderView loadOrder(UUID customerId, UUID orderId) {
        var headers = jdbc.query("""
                SELECT id, store_id, pickup_slot_id, status, total, created_at
                FROM marketplace_order WHERE id = ? AND customer_id = ?
                """, (rs, row) -> new OrderHeader(
                rs.getObject("id", UUID.class), rs.getObject("store_id", UUID.class),
                rs.getObject("pickup_slot_id", UUID.class), rs.getString("status"),
                rs.getBigDecimal("total"), rs.getTimestamp("created_at").toInstant()), orderId, customerId);
        if (headers.isEmpty()) throw notFound("ORDER_NOT_FOUND", "Order was not found.");
        var header = headers.getFirst();
        var lines = jdbc.query("""
                SELECT listing_id, packages FROM marketplace_order_line
                WHERE order_id = ? ORDER BY listing_id
                """, (rs, row) -> new OrderLine(rs.getObject("listing_id", UUID.class), rs.getInt("packages")), orderId);
        return new OrderView(header.id(), header.storeId(), header.pickupSlotId(), header.status(),
                header.total().toPlainString(), lines, header.createdAt().toString());
    }

    private static boolean sameContent(
            UUID oldStore, List<CartLineSnapshot> oldLines, UUID newStore, List<CartLineSnapshot> newLines) {
        if (!Objects.equals(oldStore, newStore) || oldLines.size() != newLines.size()) return false;
        for (int i = 0; i < oldLines.size(); i++) {
            var oldLine = oldLines.get(i);
            var newLine = newLines.get(i);
            if (!oldLine.listing().id().equals(newLine.listing().id()) || oldLine.packages() != newLine.packages()) {
                return false;
            }
        }
        return true;
    }

    private static BigDecimal total(List<CartLineSnapshot> lines) {
        return lines.stream().map(CartLineSnapshot::subtotal)
                .reduce(new BigDecimal("0.00"), BigDecimal::add).setScale(2);
    }

    private static RowMapper<CartLineSnapshot> lineMapper() {
        return (rs, row) -> {
            var listing = new CatalogReadPort.Listing(
                    rs.getObject("listing_id", UUID.class), rs.getObject("store_id", UUID.class),
                    rs.getObject("product_id", UUID.class), rs.getObject("ingredient_id", UUID.class), rs.getString("name"),
                    rs.getBigDecimal("original_price"), rs.getBigDecimal("discounted_price"),
                    Instant.EPOCH, rs.getBigDecimal("package_quantity"), rs.getString("package_unit"), Integer.MAX_VALUE);
            return new CartLineSnapshot(listing, rs.getInt("packages"));
        };
    }

    private static String fingerprint(CheckoutRequest request) {
        String canonical = request.intentId() + "\n" + request.pickupSlotId() + "\n"
                + new BigDecimal(request.expectedTotal()).movePointRight(2).longValueExact();
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                    .digest(canonical.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is required by the Java platform", impossible);
        }
    }

    private static MarketplaceProblem reservationProblem(ReservationOperations.Result result) {
        return switch (result) {
            case PRICE_CHANGED -> conflict("PRICE_CHANGED", "A listing price changed. Review the cart.");
            case LISTING_UNAVAILABLE -> conflict("LISTING_UNAVAILABLE", "A requested listing is unavailable.");
            case PICKUP_UNAVAILABLE -> conflict("PICKUP_UNAVAILABLE", "That pickup time is no longer available.");
            case STORE_MISMATCH -> conflict("STORE_MISMATCH", "All order lines must belong to one store.");
            case ALREADY_APPLIED -> conflict("RESERVATION_STATE_CONFLICT", "Reservation state did not match this checkout.");
            case RESERVATION_NOT_FOUND, STATE_CONFLICT -> conflict("RESERVATION_STATE_CONFLICT", "Reservation state changed.");
            case APPLIED -> throw new IllegalArgumentException("APPLIED is not a failure");
        };
    }

    private static void validatePage(int page, int size) {
        if (page < 0 || size < 1 || size > 100) throw badRequest("VALIDATION_FAILED", "Page bounds are invalid.");
    }

    private static MarketplaceProblem badRequest(String code, String detail) {
        return new MarketplaceProblem(HttpStatus.BAD_REQUEST, code, detail);
    }

    private static MarketplaceProblem conflict(String code, String detail) {
        return new MarketplaceProblem(HttpStatus.CONFLICT, code, detail);
    }

    private static MarketplaceProblem notFound(String code, String detail) {
        return new MarketplaceProblem(HttpStatus.NOT_FOUND, code, detail);
    }

    private record CartRow(UUID id, UUID storeId, UUID revision) {}
    private record Receipt(String fingerprint, UUID orderId) {}
    private record Intent(UUID id, UUID cartId, UUID cartRevision, UUID storeId, BigDecimal total, Instant expiresAt) {}
    private record OrderHeader(UUID id, UUID storeId, UUID pickupSlotId, String status, BigDecimal total, Instant createdAt) {
        private OrderHeader(UUID id, UUID storeId, UUID pickupSlotId, String status) {
            this(id, storeId, pickupSlotId, status, null, null);
        }
    }
    private record CartLineSnapshot(CatalogReadPort.Listing listing, int packages, BigDecimal subtotal) {
        private CartLineSnapshot(CatalogReadPort.Listing listing, int packages) {
            this(listing, packages, listing.discountedPrice().multiply(BigDecimal.valueOf(packages)));
        }
        private UUID ingredientId() { return listing.ingredientId(); }
        private UUID listingId() { return listing.id(); }
        private boolean matches(CatalogReadPort.Listing other) {
            return listing.id().equals(other.id()) && listing.storeId().equals(other.storeId())
                    && listing.productId().equals(other.productId())
                    && listing.name().equals(other.name())
                    && listing.packageQuantity().compareTo(other.packageQuantity()) == 0
                    && listing.packageUnit().equals(other.packageUnit())
                    && listing.originalPrice().compareTo(other.originalPrice()) == 0
                    && listing.discountedPrice().compareTo(other.discountedPrice()) == 0;
        }
        private boolean matches(CartLineSnapshot other) { return matches(other.listing()); }
    }

    public record CheckoutResult(OrderView order, boolean replay) {}
}
