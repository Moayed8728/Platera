package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/**
 * Rechecks merchant capability and store ownership inside the caller's transaction, taking shared row locks in the
 * accepted commerce order: account, then store. The route gate already required an approved merchant token; this
 * repeats the check against locked rows so a concurrent suspension or disapproval cannot interleave with a write.
 */
@Component
class OwnedStoreLocks {
    private final JdbcClient jdbc;

    OwnedStoreLocks(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    /** Throws 403 for a merchant no longer active and approved; concealed 404 for a missing or foreign store. */
    @Transactional(propagation = Propagation.MANDATORY)
    void lockOwnedStore(AuthenticatedUser merchant, UUID storeId) {
        lockCapableMerchant(merchant);
        boolean owned = jdbc.sql("SELECT 1 FROM store WHERE id = :store AND merchant_id = :merchant FOR SHARE")
                .param("store", storeId).param("merchant", merchant.id())
                .query(Integer.class).optional().isPresent();
        if (!owned) {
            throw MerchantProblem.storeNotFound();
        }
    }

    /** Locks the account row and requires an active, approved merchant (403 otherwise). */
    @Transactional(propagation = Propagation.MANDATORY)
    void lockCapableMerchant(AuthenticatedUser merchant) {
        boolean capable = jdbc.sql("""
                        SELECT role = 'MERCHANT' AND status = 'ACTIVE' AND merchant_approval = 'APPROVED'
                        FROM app_user WHERE id = :id FOR SHARE
                        """)
                .param("id", merchant.id()).query(Boolean.class).optional().orElse(false);
        if (!capable) {
            throw MerchantProblem.forbidden();
        }
    }

    /** Ownership check for reads, without locks; the route gate already verified merchant capability. */
    void requireOwnedStore(AuthenticatedUser merchant, UUID storeId) {
        boolean owned = jdbc.sql("SELECT 1 FROM store WHERE id = :store AND merchant_id = :merchant")
                .param("store", storeId).param("merchant", merchant.id())
                .query(Integer.class).optional().isPresent();
        if (!owned) {
            throw MerchantProblem.storeNotFound();
        }
    }
}
