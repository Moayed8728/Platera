package com.platera.administration.auth;

import com.platera.administration.account.DisplayNames;
import com.platera.administration.account.EmailAddresses;
import com.platera.administration.account.UserAccount;
import com.platera.administration.account.UserAccountRepository;
import com.platera.administration.web.ProblemException;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Customer registration and password sign-in. */
@Service
public class AuthService {
    static final int MAX_PASSWORD_BYTES = 72;

    private final UserAccountRepository accounts;
    private final PasswordEncoder passwords;
    private final AccessTokenService tokens;
    private final LoginThrottle throttle;
    private final Clock clock;
    /** Compared against when no usable account exists, so response time does not reveal registered emails. */
    private final String unusedHash;

    @Autowired
    public AuthService(UserAccountRepository accounts, PasswordEncoder passwords, AccessTokenService tokens,
            LoginThrottle throttle) {
        this(accounts, passwords, tokens, throttle, Clock.systemUTC());
    }

    AuthService(UserAccountRepository accounts, PasswordEncoder passwords, AccessTokenService tokens,
            LoginThrottle throttle, Clock clock) {
        this.accounts = accounts;
        this.passwords = passwords;
        this.tokens = tokens;
        this.throttle = throttle;
        this.clock = clock;
        this.unusedHash = passwords.encode(UUID.randomUUID().toString());
    }

    @Transactional
    public UserAccount registerCustomer(String email, String password) {
        return register(email, password, UserAccount::newCustomer);
    }

    /** Creates a MERCHANT awaiting administrator approval; it gains merchant capability only once approved. */
    @Transactional
    public UserAccount registerMerchant(String email, String password) {
        return register(email, password, UserAccount::newPendingMerchant);
    }

    private UserAccount register(String email, String password, NewAccount factory) {
        requirePasswordWithinLimit(password);
        var normalized = EmailAddresses.normalize(email);
        if (accounts.existsByEmail(normalized)) {
            throw emailUnavailable();
        }
        var account = factory.create(normalized, passwords.encode(password), clock.instant());
        try {
            return accounts.saveAndFlush(account);
        } catch (DataIntegrityViolationException concurrentDuplicate) {
            throw emailUnavailable();
        }
    }

    /**
     * Throttled per normalised email, registered or not: a locked key gets {@code 429} before any password check, so
     * the lockout neither reveals whether the account exists nor costs a BCrypt comparison.
     */
    @Transactional(readOnly = true)
    public AuthDtos.Session signIn(String email, String password) {
        var normalized = EmailAddresses.normalize(email);
        var throttleKey = "sign-in:" + normalized;
        throttle.check(throttleKey);
        var account = accounts.findByEmail(normalized).orElse(null);
        var withinLimit = password.getBytes(StandardCharsets.UTF_8).length <= MAX_PASSWORD_BYTES;
        var hasHash = account != null && account.getPasswordHash() != null;
        var matches = withinLimit && passwords.matches(password, hasHash ? account.getPasswordHash() : unusedHash);
        if (!hasHash || !matches) {
            throttle.recordFailure(throttleKey);
            throw new ProblemException(HttpStatus.UNAUTHORIZED, "INVALID_CREDENTIALS", "Email or password is incorrect.");
        }
        throttle.recordSuccess(throttleKey);
        if (!account.isActive()) {
            throw new ProblemException(HttpStatus.FORBIDDEN, "ACCOUNT_DISABLED", "This account is disabled.");
        }
        return AuthDtos.Session.of(tokens.issue(account), account);
    }

    @Transactional(readOnly = true)
    public AuthDtos.Profile profile(AuthenticatedUser user) {
        return accounts.findById(user.id())
                .filter(UserAccount::isActive)
                .map(AuthDtos.Profile::of)
                .orElseThrow(() -> new ProblemException(
                        HttpStatus.UNAUTHORIZED, "UNAUTHENTICATED", "Sign in to continue."));
    }

    /**
     * Changes only the caller's display name. The row is locked, so a concurrent status or password change is kept; for
     * two name changes the last one wins.
     */
    @Transactional
    public AuthDtos.Profile updateProfile(AuthenticatedUser user, AuthDtos.ProfileChange change) {
        if (!change.hasDisplayName()) {
            throw invalidDisplayName();
        }
        var name = change.displayName() == null ? null
                : DisplayNames.normalize(change.displayName()).orElseThrow(AuthService::invalidDisplayName);
        var account = accounts.findByIdForUpdate(user.id())
                .filter(UserAccount::isActive)
                .orElseThrow(() -> new ProblemException(
                        HttpStatus.UNAUTHORIZED, "UNAUTHENTICATED", "Sign in to continue."));
        account.changeDisplayName(name);
        return AuthDtos.Profile.of(account);
    }

    private static ProblemException invalidDisplayName() {
        return new ProblemException(HttpStatus.BAD_REQUEST, "VALIDATION_FAILED",
                "displayName must have 1 to 80 characters, or be null to clear it.");
    }

    /**
     * Changes the signed-in user's password after checking the current one. Wrong current passwords are throttled per
     * account, so a stolen access token cannot be used to guess the password. Success revokes every existing token,
     * including the caller's, so the client signs in again; see ADR 0004.
     */
    @Transactional
    public void changePassword(AuthenticatedUser user, String currentPassword, String newPassword) {
        requirePasswordWithinLimit(newPassword);
        var throttleKey = "password-change:" + user.id();
        throttle.check(throttleKey);
        var account = accounts.findByIdForUpdate(user.id())
                .filter(UserAccount::isActive)
                .orElseThrow(() -> new ProblemException(
                        HttpStatus.UNAUTHORIZED, "UNAUTHENTICATED", "Sign in to continue."));
        var withinLimit = currentPassword.getBytes(StandardCharsets.UTF_8).length <= MAX_PASSWORD_BYTES;
        var hasHash = account.getPasswordHash() != null;
        if (!withinLimit || !hasHash || !passwords.matches(currentPassword, account.getPasswordHash())) {
            throttle.recordFailure(throttleKey);
            throw new ProblemException(HttpStatus.BAD_REQUEST, "CURRENT_PASSWORD_INCORRECT",
                    "The current password is incorrect.");
        }
        throttle.recordSuccess(throttleKey);
        if (passwords.matches(newPassword, account.getPasswordHash())) {
            throw new ProblemException(HttpStatus.BAD_REQUEST, "PASSWORD_UNCHANGED",
                    "Choose a password different from the current one.");
        }
        account.changePasswordHash(passwords.encode(newPassword));
    }

    private static void requirePasswordWithinLimit(String password) {
        if (password.getBytes(StandardCharsets.UTF_8).length > MAX_PASSWORD_BYTES) {
            throw new ProblemException(HttpStatus.BAD_REQUEST, "PASSWORD_TOO_LONG",
                    "Passwords are limited to " + MAX_PASSWORD_BYTES + " bytes.");
        }
    }

    @FunctionalInterface
    private interface NewAccount {
        UserAccount create(String normalizedEmail, String passwordHash, java.time.Instant now);
    }

    private static ProblemException emailUnavailable() {
        return new ProblemException(HttpStatus.CONFLICT, "EMAIL_UNAVAILABLE", "An account with this email already exists.");
    }
}
