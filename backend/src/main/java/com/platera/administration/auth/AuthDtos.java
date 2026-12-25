package com.platera.administration.auth;

import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonSetter;
import com.platera.administration.account.MerchantApproval;
import com.platera.administration.account.Role;
import com.platera.administration.account.UserAccount;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.UUID;

/** Request and response bodies matching the Credentials, Profile and Session schemas of the business contract. */
public final class AuthDtos {
    private AuthDtos() {}

    /**
     * Sign-up and sign-in body. There is deliberately no role field: public registration always creates a customer.
     * Passwords are limited to 72 UTF-8 bytes because BCrypt ignores anything longer; {@link AuthService} checks bytes.
     */
    public record Credentials(
            @NotBlank @Email @Size(max = 254) String email,
            @NotNull @Size(min = 10, max = 72) String password) {
        public Credentials {
            email = email == null ? null : email.strip();
        }

        @Override
        public String toString() {
            return "Credentials[email=<redacted>, password=<redacted>]";
        }
    }

    /**
     * Self-service password change. There is no role, status or approval field: those are never user-editable.
     * Both passwords are limited to 72 UTF-8 bytes; {@link AuthService} checks bytes.
     */
    public record PasswordChange(
            @NotNull @Size(max = 72) String currentPassword,
            @NotNull @Size(min = 10, max = 72) String newPassword) {
        @Override
        public String toString() {
            return "PasswordChange[currentPassword=<redacted>, newPassword=<redacted>]";
        }
    }

    /**
     * Contract schema ProfileChange. {@code null} clears the name; leaving it out is an error, so presence is kept.
     * Every other field is refused, including email, role, status and approval.
     */
    public static final class ProfileChange {
        private boolean hasDisplayName;
        private String displayName;

        @JsonSetter("displayName")
        void setDisplayName(Object value) {
            if (value != null && !(value instanceof String)) {
                throw new IllegalArgumentException("displayName must be text or null");
            }
            hasDisplayName = true;
            displayName = (String) value;
        }

        @JsonAnySetter
        void refuseUnknown(String field, Object value) {
            throw new IllegalArgumentException("Unknown field");
        }

        boolean hasDisplayName() {
            return hasDisplayName;
        }

        String displayName() {
            return displayName;
        }
    }

    /**
     * {@code merchantApproval} is present only for merchants: PENDING, APPROVED or REJECTED. {@code displayName} is
     * present only when the user has set one.
     */
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record Profile(UUID id, String email, Role role, MerchantApproval merchantApproval, String displayName) {
        static Profile of(UserAccount account) {
            return new Profile(account.getId(), account.getEmail(), account.getRole(), account.getMerchantApproval(),
                    account.getDisplayName());
        }
    }

    public record Session(String accessToken, String tokenType, long expiresIn, Profile profile) {
        static Session of(AccessTokenService.IssuedToken token, UserAccount account) {
            return new Session(token.value(), "Bearer", token.expiresInSeconds(), Profile.of(account));
        }

        @Override
        public String toString() {
            return "Session[accessToken=<redacted>, profile=" + profile + "]";
        }
    }
}
