package com.platera.administration.auth;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

/**
 * In-memory throttle for password checks. Keys are hashed before they are stored, so emails are neither kept in
 * plain form nor logged. State is per application instance and is lost on restart; see ADR 0004.
 *
 * <p>An attempt counts from the moment it begins, so the limit also holds for requests sent at the same time. When the
 * table is full, the unlocked key with the fewest attempts, and among those the oldest, gives way: filling the table
 * neither frees a locked key nor switches the limit off for new ones.
 *
 * <p>Unknown and known emails are throttled alike, so a lockout does not reveal whether an account exists.
 */
@Component
public class LoginThrottle {
    private static final Logger LOG = LoggerFactory.getLogger(LoginThrottle.class);

    private final LoginThrottleProperties settings;
    private final Clock clock;
    private final Map<String, Attempts> attempts = new HashMap<>();
    private boolean capacityWarned;

    @Autowired
    public LoginThrottle(LoginThrottleProperties settings) {
        this(settings, Clock.systemUTC());
    }

    LoginThrottle(LoginThrottleProperties settings, Clock clock) {
        this.settings = settings;
        this.clock = clock;
    }

    /**
     * Counts one attempt, or fails with {@code 429 TOO_MANY_ATTEMPTS} while the key is locked. Call it before checking
     * the password; the attempt that reaches the limit is still allowed and locks the key for those after it.
     */
    public void begin(String key) {
        var hashed = hash(key);
        var now = clock.instant();
        synchronized (attempts) {
            var previous = attempts.get(hashed);
            if (previous != null && previous.expired(now, settings)) previous = null;
            if (previous != null && previous.lockedUntil != null) {
                throw new LoginThrottledException(secondsUntil(now, previous.lockedUntil));
            }
            if (previous == null && !attempts.containsKey(hashed) && !makeRoom(now)) return;
            var count = previous == null ? 1 : previous.count + 1;
            attempts.put(hashed, new Attempts(count, previous == null ? now : previous.windowStart,
                    count >= settings.maxFailures() ? now.plus(settings.lockout()) : null));
        }
    }

    /** Clears the key after a correct password. */
    public void recordSuccess(String key) {
        var hashed = hash(key);
        synchronized (attempts) {
            attempts.remove(hashed);
        }
    }

    /** Takes back one attempt whose password was never checked, for example because the database was unavailable. */
    public void release(String key) {
        var hashed = hash(key);
        synchronized (attempts) {
            attempts.computeIfPresent(hashed, (ignored, current) -> current.count <= 1 ? null
                    : new Attempts(current.count - 1, current.windowStart, null));
        }
    }

    int trackedKeys() {
        synchronized (attempts) {
            return attempts.size();
        }
    }

    private boolean makeRoom(Instant now) {
        if (attempts.size() < settings.maxTrackedKeys()) return true;
        attempts.values().removeIf(entry -> entry.expired(now, settings));
        if (attempts.size() < settings.maxTrackedKeys()) return true;
        var weakest = attempts.entrySet().stream().filter(entry -> entry.getValue().lockedUntil == null)
                .min(Comparator.comparingInt((Map.Entry<String, Attempts> entry) -> entry.getValue().count)
                        .thenComparing(entry -> entry.getValue().windowStart));
        if (weakest.isPresent()) {
            attempts.remove(weakest.get().getKey());
            return true;
        }
        // Every key is locked. Fail open for new keys rather than refuse every sign-in; the locked ones stay locked.
        if (!capacityWarned) {
            capacityWarned = true;
            LOG.warn("Sign-in throttle is full ({} locked keys); new keys are not tracked until entries expire.",
                    settings.maxTrackedKeys());
        }
        return false;
    }

    private static long secondsUntil(Instant now, Instant until) {
        var millis = Duration.between(now, until).toMillis();
        return Math.max(1, (millis + 999) / 1000);
    }

    private static String hash(String key) {
        try {
            var digest = MessageDigest.getInstance("SHA-256").digest(key.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    private record Attempts(int count, Instant windowStart, Instant lockedUntil) {
        boolean expired(Instant now, LoginThrottleProperties settings) {
            if (lockedUntil != null) {
                return !now.isBefore(lockedUntil);
            }
            return !now.isBefore(windowStart.plus(settings.window()));
        }
    }

    /** {@code 429 TOO_MANY_ATTEMPTS} with a {@code Retry-After} value in seconds. */
    public static final class LoginThrottledException extends com.platera.administration.web.ProblemException {
        private final long retryAfterSeconds;

        LoginThrottledException(long retryAfterSeconds) {
            super(org.springframework.http.HttpStatus.TOO_MANY_REQUESTS, "TOO_MANY_ATTEMPTS",
                    "Too many attempts. Try again later.");
            this.retryAfterSeconds = retryAfterSeconds;
        }

        public long retryAfterSeconds() {
            return retryAfterSeconds;
        }
    }
}
