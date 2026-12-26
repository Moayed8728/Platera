package com.platera.integration;

import com.platera.cognitive.CognitiveSnapshot;
import com.platera.cognitive.KnowledgeRepository;
import com.platera.merchant.MerchantCatalog;
import java.time.Instant;
import java.util.Comparator;
import java.util.HashMap;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Component
public class CatalogSnapshotAssembler {
    private final MerchantCatalog catalog;
    private final KnowledgeRepository knowledge;

    public CatalogSnapshotAssembler(MerchantCatalog catalog, KnowledgeRepository knowledge) {
        this.catalog = catalog;
        this.knowledge = knowledge;
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public CognitiveSnapshot assemble(Instant referenceTime, String text) {
        return CognitiveSnapshot.fromKnowledge(referenceTime, text, knowledge,
                catalog.availableOffers(referenceTime).stream().map(CatalogSnapshotAssembler::project).toList());
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public CognitiveSnapshot assemblePurchasable(Instant referenceTime, String text) {
        var earliestPickupEnd = new HashMap<UUID, Instant>();
        var offers = catalog.availableOffers(referenceTime).stream()
                .filter(offer -> offer.expiresAt().isAfter(earliestPickupEnd.computeIfAbsent(offer.storeId(), store ->
                        catalog.pickupSlots(store, referenceTime).stream().filter(slot -> slot.remaining() > 0)
                                .map(MerchantCatalog.PickupSlot::endsAt).min(Comparator.naturalOrder()).orElse(Instant.MAX))))
                .map(CatalogSnapshotAssembler::project).toList();
        return CognitiveSnapshot.fromKnowledge(referenceTime, text, knowledge, offers);
    }

    private static CognitiveSnapshot.Offer project(MerchantCatalog.Offer offer) {
        return new CognitiveSnapshot.Offer(
                offer.listingId(), offer.storeId(), offer.productId(), offer.ingredientId(), offer.name(),
                offer.packageQuantity().toPlainString(), offer.packageUnit().name(), offer.discountedPrice().toPlainString(),
                offer.availablePackages(), offer.expiresAt().toString());
    }
}
