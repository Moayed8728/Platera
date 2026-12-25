package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.MerchantCatalog;
import com.platera.merchant.MerchantCatalog.Eligibility;
import com.platera.merchant.domain.StoreDetails;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantStore;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantStoreSummary;
import com.platera.merchant.operations.MerchantCatalogDtos.Page;
import com.platera.merchant.operations.MerchantCatalogDtos.StoreChange;
import com.platera.merchant.operations.MerchantCatalogDtos.StoreInput;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Owned stores ({@code listOwnedStores}, {@code createStore}, {@code getOwnedStore}, {@code updateStore}) and the
 * live store summary for the merchant dashboard. The owner is always the authenticated merchant. Store activation is
 * merchant intent; customers still see a store only while its owner is active and approved.
 */
@Service
public class MerchantStoreService {
    /** Active, unexpired listings with 1 to this many unreserved packages count as low stock. */
    static final int LOW_STOCK_MAXIMUM = 3;
    static final Duration EXPIRING_SOON = Duration.ofHours(24);

    private static final String COLUMNS = "id, name, city, description, pickup_instructions, active";

    private final JdbcClient jdbc;
    private final OwnedStoreLocks locks;
    private final MerchantCatalog catalog;
    private final Clock clock;

    public MerchantStoreService(JdbcClient jdbc, OwnedStoreLocks locks, MerchantCatalog catalog, Clock clock) {
        this.jdbc = jdbc;
        this.locks = locks;
        this.catalog = catalog;
        this.clock = clock;
    }

    @Transactional(readOnly = true)
    public Page<MerchantStore> list(AuthenticatedUser merchant, int page, int size) {
        long total = jdbc.sql("SELECT count(*) FROM store WHERE merchant_id = :merchant")
                .param("merchant", merchant.id()).query(Long.class).single();
        var items = jdbc.sql("SELECT " + COLUMNS + " FROM store WHERE merchant_id = :merchant"
                        + " ORDER BY lower(name), id LIMIT :limit OFFSET :offset")
                .param("merchant", merchant.id()).param("limit", size).param("offset", (long) page * size)
                .query(MerchantStoreService::map).list();
        return new Page<>(items, page, size, total);
    }

    @Transactional(readOnly = true)
    public MerchantStore get(AuthenticatedUser merchant, UUID storeId) {
        return jdbc.sql("SELECT " + COLUMNS + " FROM store WHERE id = :store AND merchant_id = :merchant")
                .param("store", storeId).param("merchant", merchant.id())
                .query(MerchantStoreService::map).optional().orElseThrow(MerchantProblem::storeNotFound);
    }

    @Transactional
    public MerchantStore create(AuthenticatedUser merchant, StoreInput input) {
        locks.lockCapableMerchant(merchant);
        var details = details(input.name(), input.city(), input.description(), input.pickupInstructions());
        UUID id = UUID.randomUUID();
        jdbc.sql("""
                INSERT INTO store (id, merchant_id, name, city, description, pickup_instructions, active)
                VALUES (:id, :merchant, :name, :city, :description, :instructions, true)
                """)
                .param("id", id).param("merchant", merchant.id()).param("name", details.name())
                .param("city", details.city()).param("description", details.description())
                .param("instructions", details.pickupInstructions())
                .update();
        return get(merchant, id);
    }

    @Transactional
    public MerchantStore update(AuthenticatedUser merchant, UUID storeId, StoreChange change) {
        locks.lockCapableMerchant(merchant);
        jdbc.sql("SELECT 1 FROM store WHERE id = :store AND merchant_id = :merchant FOR UPDATE")
                .param("store", storeId).param("merchant", merchant.id())
                .query(Integer.class).optional().orElseThrow(MerchantProblem::storeNotFound);
        var details = details(change.name(), change.city(), change.description(), change.pickupInstructions());
        jdbc.sql("""
                UPDATE store SET name = :name, city = :city, description = :description,
                       pickup_instructions = :instructions, active = :active
                WHERE id = :store
                """)
                .param("name", details.name()).param("city", details.city())
                .param("description", details.description()).param("instructions", details.pickupInstructions())
                .param("active", change.active()).param("store", storeId)
                .update();
        return get(merchant, storeId);
    }

    /** Live counts computed from authoritative rows at one instant; nothing is cached or estimated. */
    @Transactional(readOnly = true)
    public MerchantStoreSummary summary(AuthenticatedUser merchant, UUID storeId) {
        locks.requireOwnedStore(merchant, storeId);
        Instant now = clock.instant();
        Map<UUID, ListingFlags> flags = jdbc.sql("SELECT id, active, moderation_status FROM listing WHERE store_id = :store")
                .param("store", storeId)
                .query((row, index) -> new ListingFlags(row.getObject("id", UUID.class), row.getBoolean("active"),
                        "HIDDEN".equals(row.getString("moderation_status"))))
                .list().stream().collect(Collectors.toMap(ListingFlags::id, flag -> flag));

        int active = 0, purchasable = 0, low = 0, out = 0, expiring = 0, expired = 0, hidden = 0;
        long onHand = 0, reserved = 0, available = 0;
        for (var offer : catalog.storeOffers(storeId, now)) {
            var flag = flags.get(offer.listingId());
            if (flag == null) {
                continue;
            }
            if (flag.hidden()) hidden++;
            if (offer.eligibility() == Eligibility.AVAILABLE) purchasable++;
            if (!flag.active()) continue;
            active++;
            if (!offer.expiresAt().isAfter(now)) {
                expired++;
                continue;
            }
            int unreserved = offer.onHand() - offer.reserved();
            onHand += offer.onHand();
            reserved += offer.reserved();
            available += offer.availablePackages();
            if (unreserved == 0) out++;
            else if (unreserved <= LOW_STOCK_MAXIMUM) low++;
            if (offer.expiresAt().isBefore(now.plus(EXPIRING_SOON))) expiring++;
        }
        var pickup = jdbc.sql("""
                        SELECT count(*) AS slots, COALESCE(sum(capacity), 0) AS capacity,
                               COALESCE(sum(reserved), 0) AS booked
                        FROM pickup_slot WHERE store_id = :store AND starts_at > :now
                        """)
                .param("store", storeId).param("now", now.atOffset(ZoneOffset.UTC))
                .query((row, index) -> new long[] {row.getLong("slots"), row.getLong("capacity"), row.getLong("booked")})
                .single();
        return new MerchantStoreSummary(storeId, now, active, purchasable, onHand, reserved, available, low, out,
                expiring, expired, hidden, (int) pickup[0], pickup[1], pickup[2]);
    }

    private static StoreDetails details(String name, String city, String description, String instructions) {
        try {
            return new StoreDetails(name, city, description, instructions);
        } catch (IllegalArgumentException invalid) {
            throw MerchantProblem.invalid("INVALID_STORE", invalid.getMessage() + ".");
        }
    }

    private static MerchantStore map(ResultSet row, int index) throws SQLException {
        return new MerchantStore(row.getObject("id", UUID.class), row.getString("name"), row.getString("city"),
                row.getString("description"), row.getString("pickup_instructions"), row.getBoolean("active"));
    }

    private record ListingFlags(UUID id, boolean active, boolean hidden) {}
}
