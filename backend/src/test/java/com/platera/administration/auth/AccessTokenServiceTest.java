package com.platera.administration.auth;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.platera.administration.account.UserAccount;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwtException;

class AccessTokenServiceTest {
    static final String SECRET = "test-only-jwt-secret-0123456789abcdef";
    static final Instant NOW = Instant.parse("2026-12-16T08:00:00Z");

    final AuthenticationConfiguration configuration = new AuthenticationConfiguration();
    final JwtProperties properties = properties(SECRET, "platera-api", "platera-mobile");
    final JwtDecoder decoder = configuration.jwtDecoder(properties);
    final UserAccount account = UserAccount.newCustomer("customer@example.invalid", "{noop}unused-hash-value", NOW);

    @Test
    void issuedTokenCarriesOnlyStandardClaimsAndItsVersion() {
        var issued = service(properties, Clock.systemUTC()).issue(account);

        var jwt = decoder.decode(issued.value());
        assertThat(jwt.getSubject()).isEqualTo(account.getId().toString());
        assertThat(jwt.getClaimAsString("iss")).isEqualTo("platera-api");
        assertThat(jwt.getAudience()).containsExactly("platera-mobile");
        assertThat(Duration.between(jwt.getIssuedAt(), jwt.getExpiresAt())).isEqualTo(Duration.ofMinutes(15));
        assertThat(jwt.getHeaders()).containsEntry("alg", "HS256");
        assertThat(jwt.getClaims()).doesNotContainKeys("role", "email", "scope");
        assertThat(jwt.<Long>getClaim("token_version")).isZero();
        assertThat(issued.expiresInSeconds()).isEqualTo(900);
    }

    @Test
    void expiredTokenIsRejected() {
        var issuedLongAgo = Clock.fixed(Instant.now().minus(Duration.ofMinutes(16)), ZoneOffset.UTC);
        var token = service(properties, issuedLongAgo).issue(account).value();

        assertThatThrownBy(() -> decoder.decode(token)).isInstanceOf(JwtException.class);
    }

    @Test
    void tokenSignedWithAnotherSecretIsRejected() {
        var forged = properties("another-secret-that-is-long-enough-000", "platera-api", "platera-mobile");
        var token = service(forged, Clock.systemUTC()).issue(account).value();

        assertThatThrownBy(() -> decoder.decode(token)).isInstanceOf(JwtException.class);
    }

    @Test
    void tokenForAnotherIssuerOrAudienceIsRejected() {
        var otherIssuer = service(properties(SECRET, "someone-else", "platera-mobile"), Clock.systemUTC());
        var otherAudience = service(properties(SECRET, "platera-api", "another-client"), Clock.systemUTC());

        assertThatThrownBy(() -> decoder.decode(otherIssuer.issue(account).value())).isInstanceOf(JwtException.class);
        assertThatThrownBy(() -> decoder.decode(otherAudience.issue(account).value())).isInstanceOf(JwtException.class);
    }

    @Test
    void tamperedPayloadIsRejected() {
        var parts = service(properties, Clock.systemUTC()).issue(account).value().split("\\.");
        var otherSubject = Base64.getUrlEncoder().withoutPadding().encodeToString(
                new String(Base64.getUrlDecoder().decode(parts[1]))
                        .replace(account.getId().toString(), UUID.randomUUID().toString()).getBytes());

        assertThatThrownBy(() -> decoder.decode(parts[0] + "." + otherSubject + "." + parts[2]))
                .isInstanceOf(JwtException.class);
    }

    @Test
    void unsignedTokenIsRejected() {
        var parts = service(properties, Clock.systemUTC()).issue(account).value().split("\\.");
        var none = Base64.getUrlEncoder().withoutPadding().encodeToString("{\"alg\":\"none\"}".getBytes());

        assertThatThrownBy(() -> decoder.decode(none + "." + parts[1] + ".")).isInstanceOf(JwtException.class);
    }

    @Test
    void tokenWithoutUuidSubjectOrExpiryIsRejected() {
        var encoder = configuration.jwtEncoder(properties);
        var notUuid = sign(encoder, base().subject("admin").expiresAt(Instant.now().plusSeconds(60)).build());
        var noExpiry = sign(encoder, base().subject(account.getId().toString()).build());

        assertThatThrownBy(() -> decoder.decode(notUuid)).isInstanceOf(JwtException.class);
        assertThatThrownBy(() -> decoder.decode(noExpiry)).isInstanceOf(JwtException.class);
    }

    @Test
    void shortSecretFailsStartupAndSecretIsNeverPrinted() {
        assertThatThrownBy(() -> properties("too-short", "platera-api", "platera-mobile"))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageNotContaining("too-short");
        assertThatThrownBy(() -> properties(null, "platera-api", "platera-mobile"))
                .isInstanceOf(IllegalStateException.class);
        assertThat(properties.toString()).doesNotContain(SECRET);
    }

    private AccessTokenService service(JwtProperties settings, Clock clock) {
        return new AccessTokenService(configuration.jwtEncoder(settings), settings, clock);
    }

    private static JwtClaimsSet.Builder base() {
        return JwtClaimsSet.builder().issuer("platera-api").audience(List.of("platera-mobile")).issuedAt(Instant.now());
    }

    private static String sign(JwtEncoder encoder, JwtClaimsSet claims) {
        var header = JwsHeader.with(AuthenticationConfiguration.ALGORITHM).build();
        return encoder.encode(JwtEncoderParameters.from(header, claims)).getTokenValue();
    }

    private static JwtProperties properties(String secret, String issuer, String audience) {
        return new JwtProperties(secret, issuer, audience, Duration.ofMinutes(15));
    }
}
