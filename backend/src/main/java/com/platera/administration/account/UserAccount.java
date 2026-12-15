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

    protected UserAccount() {}

    private UserAccount(UUID id, String email, Role role, String passwordHash, Instant createdAt) {
        this.id = Objects.requireNonNull(id);
        this.email = Objects.requireNonNull(email);
        this.role = Objects.requireNonNull(role);
        this.passwordHash = Objects.requireNonNull(passwordHash);
        this.status = AccountStatus.ACTIVE;
        this.createdAt = Objects.requireNonNull(createdAt);
    }

    /** Public registration only ever creates customers. Privileged roles need an approved provisioning process. */
    public static UserAccount newCustomer(String normalizedEmail, String passwordHash, Instant now) {
        return new UserAccount(UUID.randomUUID(), normalizedEmail, Role.CUSTOMER, passwordHash, now);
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
