package com.platera.administration.account;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/** A PLATERA account. Owned by the Administration module; other modules use {@code AuthenticatedUser}. */
@Entity
@Table(name = "app_user")
public class UserAccount {
    @Id
    private UUID id;

    @Column(nullable = false, updatable = false)
    private String email;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private Role role;

    @Column(name = "password_hash")
    private String passwordHash;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private AccountStatus status;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Enumerated(EnumType.STRING)
    @Column(name = "merchant_approval")
    private MerchantApproval merchantApproval;

    @Column(name = "merchant_decision_reason")
    private String merchantDecisionReason;

    @Column(name = "merchant_decided_at")
    private Instant merchantDecidedAt;

    @Column(name = "merchant_decided_by")
    private UUID merchantDecidedBy;

    @Column(name = "token_version", nullable = false)
    private long tokenVersion;

    @Column(name = "display_name")
    private String displayName;

    protected UserAccount() {}

    private UserAccount(UUID id, String email, Role role, String passwordHash, Instant createdAt) {
        this.id = Objects.requireNonNull(id);
        this.email = Objects.requireNonNull(email);
        this.role = Objects.requireNonNull(role);
        this.passwordHash = Objects.requireNonNull(passwordHash);
        this.status = AccountStatus.ACTIVE;
        this.createdAt = Objects.requireNonNull(createdAt);
    }

    /** Customer self-registration. */
    public static UserAccount newCustomer(String normalizedEmail, String passwordHash, Instant now) {
        return new UserAccount(UUID.randomUUID(), normalizedEmail, Role.CUSTOMER, passwordHash, now);
    }

    /** Merchant self-registration: the account can sign in but has no merchant capability until approved. */
    public static UserAccount newPendingMerchant(String normalizedEmail, String passwordHash, Instant now) {
        var account = new UserAccount(UUID.randomUUID(), normalizedEmail, Role.MERCHANT, passwordHash, now);
        account.merchantApproval = MerchantApproval.PENDING;
        return account;
    }

    /**
     * Records an administrator's decision. Only pending merchants can be decided; a decision is final here and
     * changing it later needs a separate, audited operation.
     */
    public void decideMerchantApproval(MerchantApproval decision, String reason, UUID adminId, Instant now) {
        if (decision == MerchantApproval.PENDING) {
            throw new IllegalArgumentException("A decision must approve or reject");
        }
        if (getMerchantApproval() != MerchantApproval.PENDING) {
            throw new IllegalStateException("Only pending merchants can be decided");
        }
        this.merchantApproval = decision;
        this.merchantDecisionReason = Objects.requireNonNull(reason);
        this.merchantDecidedBy = Objects.requireNonNull(adminId);
        this.merchantDecidedAt = Objects.requireNonNull(now);
    }

    /** Replaces the password hash and revokes every earlier token. The caller has verified the current password. */
    public void changePasswordHash(String newPasswordHash) {
        if (passwordHash == null) {
            throw new IllegalStateException("Accounts without a password cannot change it");
        }
        this.passwordHash = Objects.requireNonNull(newPasswordHash);
        this.tokenVersion++;
    }

    /** Expects a name from {@link DisplayNames#normalize(String)}, or {@code null} to clear it. */
    public void changeDisplayName(String normalizedName) {
        this.displayName = normalizedName;
    }

    /** Name the user chose for their profile, or {@code null}. */
    public String getDisplayName() {
        return displayName;
    }

    /** Approval state for merchants; {@code null} for customers and administrators. */
    public MerchantApproval getMerchantApproval() {
        if (role != Role.MERCHANT) {
            return null;
        }
        return merchantApproval == null ? MerchantApproval.PENDING : merchantApproval;
    }

    public boolean isApprovedMerchant() {
        return getMerchantApproval() == MerchantApproval.APPROVED;
    }

    public String getMerchantDecisionReason() {
        return merchantDecisionReason;
    }

    public Instant getMerchantDecidedAt() {
        return merchantDecidedAt;
    }

    public UUID getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public Role getRole() {
        return role;
    }

    public String getPasswordHash() {
        return passwordHash;
    }

    public AccountStatus getStatus() {
        return status;
    }

    /** Only tokens issued with this version are accepted. It never decreases. */
    public long getTokenVersion() {
        return tokenVersion;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public boolean isActive() {
        return status == AccountStatus.ACTIVE;
    }

    public boolean canSignIn() {
        return isActive() && passwordHash != null;
    }
}
