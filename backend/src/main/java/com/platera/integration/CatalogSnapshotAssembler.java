package com.platera.integration;

import com.platera.cognitive.CognitiveSnapshot;
import com.platera.cognitive.KnowledgeRepository;
import com.platera.merchant.MerchantCatalog;
import java.time.Instant;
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
        var offers = catalog.availableOffers(referenceTime).stream().map(offer -> new CognitiveSnapshot.Offer(
                offer.listingId(), offer.storeId(), offer.productId(), offer.ingredientId(), offer.name(),
                offer.packageQuantity().toPlainString(), offer.packageUnit().name(), offer.discountedPrice().toPlainString(),
                offer.availablePackages(), offer.expiresAt().toString())).toList();
        return CognitiveSnapshot.fromKnowledge(referenceTime, text, knowledge, offers);
    }
}
