package com.platera.administration.auth;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Sign-in throttling ({@code platera.security.login-throttle}). After {@code maxFailures} wrong passwords for one key
 * within {@code window}, that key is refused for {@code lockout}. {@code maxTrackedKeys} bounds memory.
 */
@ConfigurationProperties("platera.security.login-throttle")
public record LoginThrottleProperties(int maxFailures, Duration window, Duration lockout, int maxTrackedKeys) {
    public LoginThrottleProperties {
        if (maxFailures < 1) {
            throw new IllegalStateException("platera.security.login-throttle.max-failures must be at least 1.");
        }
        if (window == null || window.isNegative() || window.isZero()
                || lockout == null || lockout.isNegative() || lockout.isZero()) {
            throw new IllegalStateException("platera.security.login-throttle window and lockout must be positive.");
        }
        if (maxTrackedKeys < 1) {
            throw new IllegalStateException("platera.security.login-throttle.max-tracked-keys must be at least 1.");
        }
    }
}
