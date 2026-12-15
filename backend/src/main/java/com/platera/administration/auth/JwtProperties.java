package com.platera.administration.auth;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Access-token settings. The signing secret comes from the {@code PLATERA_JWT_SECRET} environment variable and is
 * never logged. Startup fails when it is missing or shorter than 32 bytes (the HS256 minimum).
 */
@ConfigurationProperties("platera.security.jwt")
public record JwtProperties(String secret, String issuer, String audience, Duration accessTokenTtl) {
    static final int MINIMUM_SECRET_BYTES = 32;

    public JwtProperties {
        if (secret == null || secret.getBytes(StandardCharsets.UTF_8).length < MINIMUM_SECRET_BYTES) {
            throw new IllegalStateException(
                    "Set PLATERA_JWT_SECRET to a random value of at least " + MINIMUM_SECRET_BYTES + " bytes.");
        }
        if (issuer == null || issuer.isBlank() || audience == null || audience.isBlank()) {
            throw new IllegalStateException("platera.security.jwt.issuer and audience are required.");
        }
        if (accessTokenTtl == null || accessTokenTtl.isNegative() || accessTokenTtl.isZero()) {
            throw new IllegalStateException("platera.security.jwt.access-token-ttl must be positive.");
        }
    }

    byte[] secretBytes() {
        return secret.getBytes(StandardCharsets.UTF_8);
    }

    @Override
    public String toString() {
        return "JwtProperties[issuer=" + issuer + ", audience=" + audience + ", accessTokenTtl=" + accessTokenTtl + "]";
    }
}
