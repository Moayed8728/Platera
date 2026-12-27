package com.platera.administration.account;

import jakarta.persistence.LockModeType;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.transaction.annotation.Transactional;

public interface UserAccountRepository extends JpaRepository<UserAccount, UUID> {
    /** Expects an email already normalised with {@link EmailAddresses#normalize(String)}. */
    Optional<UserAccount> findByEmail(String normalizedEmail);

    boolean existsByEmail(String normalizedEmail);

    /** Locks the row so two administrators cannot decide the same merchant at once. */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT account FROM UserAccount account WHERE account.id = :id")
    Optional<UserAccount> findByIdForUpdate(UUID id);

    /**
     * Replaces the password only while the account is active and still has the password that was checked, and revokes
     * every token. The check and the change are one statement, so no row or connection is held while hashing.
     */
    @Transactional
    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
            UPDATE UserAccount account
            SET account.passwordHash = :replacement, account.tokenVersion = account.tokenVersion + 1
            WHERE account.id = :id AND account.passwordHash = :checked
              AND account.status = com.platera.administration.account.AccountStatus.ACTIVE
            """)
    int replacePassword(UUID id, String checked, String replacement);

    /** Merchants in one approval state; a stored NULL approval counts as PENDING. */
    @Query("""
            SELECT account FROM UserAccount account
            WHERE account.role = com.platera.administration.account.Role.MERCHANT
              AND (account.merchantApproval = :approval
                   OR (account.merchantApproval IS NULL
                       AND :approval = com.platera.administration.account.MerchantApproval.PENDING))
            """)
    Page<UserAccount> findMerchants(MerchantApproval approval, Pageable page);
}
