package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.operations.MerchantCatalogDtos.StorageEvidence;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/**
 * How long one listed batch keeps, as its store read it on the package label. Meal plans buy a listing only while this
 * date outlasts the last meal. It is never derived from the sale deadline: without a merchant's own confirmed entry
 * the date stays unknown and planning refuses the listing.
 */
@Service
public class MerchantStorageEvidenceService {
    /** Kept with each row so a reviewer can tell who confirmed the label. Not exposed by any API. */
    private static final String SOURCE = "MERCHANT_LABEL_CHECK:";

    private final JdbcClient jdbc;
    private final OwnedStoreLocks stores;
    private final Clock clock;

    public MerchantStorageEvidenceService(JdbcClient jdbc, OwnedStoreLocks stores, Clock clock) {
        this.jdbc = jdbc;
        this.stores = stores;
        this.clock = clock;
    }

    @Transactional
    public StorageEvidence record(AuthenticatedUser merchant, UUID storeId, UUID listingId, Instant storageUntil) {
        Instant now = MerchantListingService.storagePrecision(clock.instant());
        Instant until = MerchantListingService.storagePrecision(storageUntil);
        lockOwnedListing(merchant, storeId, listingId);
        if (!until.isAfter(now)) {
            throw MerchantProblem.invalid("STORAGE_NOT_FUTURE", "The storage date must be in the future.");
        }
        jdbc.sql("""
                INSERT INTO cognitive_listing_storage_evidence (listing_id, valid_until, reviewed_at, source)
                VALUES (:listing, :until, :now, :source)
                ON CONFLICT (listing_id) DO UPDATE SET valid_until = excluded.valid_until,
                    reviewed_at = excluded.reviewed_at, source = excluded.source
                """)
                .param("listing", listingId).param("until", MerchantListingService.utc(until))
                .param("now", MerchantListingService.utc(now)).param("source", SOURCE + merchant.id())
                .update();
        return new StorageEvidence(listingId, until, now);
    }

    /** Safe to repeat: withdrawing a date that is already unknown succeeds. */
    @Transactional
    public void withdraw(AuthenticatedUser merchant, UUID storeId, UUID listingId) {
        lockOwnedListing(merchant, storeId, listingId);
        forget(listingId);
    }

    /** The caller holds the listing lock. Called when the listing may no longer describe the food that was checked. */
    @Transactional(propagation = Propagation.MANDATORY)
    void forget(UUID listingId) {
        jdbc.sql("DELETE FROM cognitive_listing_storage_evidence WHERE listing_id = :listing")
                .param("listing", listingId).update();
    }

    private void lockOwnedListing(AuthenticatedUser merchant, UUID storeId, UUID listingId) {
        stores.lockOwnedStore(merchant, storeId);
        jdbc.sql("SELECT 1 FROM listing WHERE id = :listing AND store_id = :store FOR UPDATE")
                .param("listing", listingId).param("store", storeId)
                .query(Integer.class).optional().orElseThrow(MerchantProblem::listingNotFound);
    }
}
