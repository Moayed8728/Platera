package com.platera.cognitive;

import com.platera.integration.CatalogSnapshotAssembler;
import com.platera.merchant.MerchantCatalog;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Component
class MealPlanFacts {
    private final JdbcClient jdbc;
    private final CatalogSnapshotAssembler catalogs;
    private final MerchantCatalog merchant;
    private final PantryStore pantry;

    MealPlanFacts(JdbcClient jdbc, CatalogSnapshotAssembler catalogs, MerchantCatalog merchant, PantryStore pantry) {
        this.jdbc = jdbc;
        this.catalogs = catalogs;
        this.merchant = merchant;
        this.pantry = pantry;
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Facts capture(UUID owner, Instant now, Instant firstMeal, Set<UUID> included) {
        return capture(owner, now, firstMeal, included, Set.of());
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Facts capture(UUID owner, Instant now, Instant firstMeal, Set<UUID> included, Set<UUID> priorPurchases) {
        var catalog = catalogs.assemble(now, "meal planning");
        var pickup = new HashMap<UUID, List<MerchantCatalog.PickupSlot>>();
        var offers = catalog.listings().stream().filter(offer ->
                pickup.computeIfAbsent(offer.storeId(), store -> merchant.pickupSlots(store, now)).stream().anyMatch(slot ->
                        slot.remaining() > 0 && !slot.endsAt().isAfter(firstMeal)
                                && slot.endsAt().isBefore(Instant.parse(offer.expiresAt())))).toList();
        var storage = new HashMap<UUID, Instant>();
        if (!offers.isEmpty()) {
            jdbc.sql("""
                    SELECT listing_id, valid_until FROM cognitive_listing_storage_evidence
                    WHERE listing_id IN (:listings) AND reviewed_at <= :now AND valid_until > :now
                    """).param("listings", offers.stream().map(CognitiveSnapshot.Offer::id).toList())
                    .param("now", now.atOffset(ZoneOffset.UTC)).query((row, index) -> Map.entry(
                            row.getObject("listing_id", UUID.class),
                            row.getObject("valid_until", OffsetDateTime.class).toInstant())).list()
                    .forEach(entry -> storage.put(entry.getKey(), entry.getValue()));
        }
        var lots = included != null && included.isEmpty() ? List.<PantryStore.Entry>of()
                : pantry.planningSources(owner, now).stream()
                        .filter(entry -> included == null || included.contains(entry.id())).toList();
        List<String> unavailable = List.of();
        if (!priorPurchases.isEmpty()) {
            var admitted = offers.stream().map(CognitiveSnapshot.Offer::id).collect(Collectors.toSet());
            // Only IDs in the authenticated customer's saved basket are rechecked.
            // These observations explain removal from the snapshot and never become purchasable offers.
            unavailable = priorPurchases.stream().filter(id -> !admitted.contains(id))
                    .map(id -> merchant.offer(id, now).map(offer -> switch (offer.eligibility()) {
                        case EXPIRED -> "EXPIRY_OR_STORAGE_CHANGED";
                        case OUT_OF_STOCK -> "OFFER_OR_STOCK_CHANGED";
                        default -> "OFFER_UNAVAILABLE";
                    }).orElse("OFFER_UNAVAILABLE"))
                    .distinct().sorted().toList();
        }
        return new Facts(new CognitiveSnapshot(catalog.referenceTime(), catalog.text(), catalog.recipes(), offers,
                catalog.ingredients(), catalog.substitutions()), lots, Map.copyOf(storage), unavailable);
    }

    record Facts(CognitiveSnapshot catalog, List<PantryStore.Entry> lots, Map<UUID, Instant> storage,
                 List<String> unavailablePurchaseReasons) {
        Facts withLots(Predicate<PantryStore.Entry> wanted) {
            return new Facts(catalog, lots.stream().filter(wanted).toList(), storage, unavailablePurchaseReasons);
        }
    }
}
