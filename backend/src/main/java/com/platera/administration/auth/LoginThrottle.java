package com.platera.administration.auth;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

/**
 * In-memory throttle for password checks. Keys are hashed before they are stored, so emails are neither kept in
 * plain form nor logged. State is per application instance and is lost on restart; see ADR 0004.
 *
 * <p>Unknown and known emails are throttled alike, so a lockout does not reveal whether an account exists.
 */
@Component
public class LoginThrottle {
    private static final Logger LOG = LoggerFactory.getLogger(LoginThrottle.class);

    private final LoginThrottleProperties settings;
    private final Clock clock;
    private final ConcurrentHashMap<String, Attempts> attempts = new ConcurrentHashMap<>();
    private final AtomicBoolean capacityWarned = new AtomicBoolean();

    @Autowired
    public LoginThrottle(LoginThrottleProperties settings) {
        this(settings, Clock.systemUTC());
    }

    LoginThrottle(LoginThrottleProperties settings, Clock clock) {
        this.settings = settings;
        this.clock = clock;
    }

    /** Fails with {@code 429 TOO_MANY_ATTEMPTS} while the key is locked; call before checking the password. */
    public void check(String key) {
        var now = clock.instant();
        var current = attempts.get(hash(key));
        if (current != null && current.lockedUntil != null && now.isBefore(current.lockedUntil)) {
            throw new LoginThrottledException(secondsUntil(now, current.lockedUntil));
        }
    }

    /** Records a wrong password and starts a lockout once the limit is reached within the window. */
    public void recordFailure(String key) {
        var now = clock.instant();
        var hashed = hash(key);
        if (!attempts.containsKey(hashed) && !hasRoomForNewKey(now)) {
            return;
        }
        attempts.compute(hashed, (ignored, previous) -> {
            var fresh = previous == null || previous.expired(now, settings);
            var failures = fresh ? 1 : previous.failures + 1;
            var windowStart = fresh ? now : previous.windowStart;
            var lockedUntil = failures >= settings.maxFailures() ? now.plus(settings.lockout()) : null;
            return new Attempts(failures, windowStart, lockedUntil);
        });
    }

    /** Clears the key after a correct password. */
    public void recordSuccess(String key) {
        attempts.remove(hash(key));
    }

    int trackedKeys() {
        return attempts.size();
    }

    private boolean hasRoomForNewKey(Instant now) {
        if (attempts.size() < settings.maxTrackedKeys()) {
            return true;
        }
        attempts.values().removeIf(entry -> entry.expired(now, settings));
        if (attempts.size() < settings.maxTrackedKeys()) {
            return true;
        }
        // Fail open for new keys rather than refuse every sign-in; keys already tracked stay locked.
        if (capacityWarned.compareAndSet(false, true)) {
            LOG.warn("Sign-in throttle is full ({} keys); new keys are not tracked until entries expire.",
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

    private record Attempts(int failures, Instant windowStart, Instant lockedUntil) {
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
