package com.platera.administration.auth;

import java.util.List;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

/**
 * Authentication whose principal is an {@link AuthenticatedUser}. Authorities: one {@code ROLE_*}, plus
 * {@code MERCHANT_APPROVED} for approved merchants.
 */
public final class AccountAuthentication extends AbstractAuthenticationToken {
    private final AuthenticatedUser user;
    private final transient Jwt token;

    AccountAuthentication(AuthenticatedUser user, Jwt token) {
        super(authorities(user));
        this.user = user;
        this.token = token;
        setAuthenticated(true);
    }

    private static List<SimpleGrantedAuthority> authorities(AuthenticatedUser user) {
        var role = new SimpleGrantedAuthority(user.role().authority());
        return user.approvedMerchant()
                ? List.of(role, new SimpleGrantedAuthority(AuthenticatedUser.APPROVED_MERCHANT_AUTHORITY))
                : List.of(role);
    }

    @Override
    public AuthenticatedUser getPrincipal() {
        return user;
    }

    @Override
    public Object getCredentials() {
        return token;
    }

    @Override
    public String getName() {
        return user.id().toString();
    }
}
