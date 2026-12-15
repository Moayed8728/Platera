package com.platera.administration.auth;

import java.util.List;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

/** Authentication whose principal is an {@link AuthenticatedUser} with one {@code ROLE_*} authority. */
public final class AccountAuthentication extends AbstractAuthenticationToken {
    private final AuthenticatedUser user;
    private final transient Jwt token;

    AccountAuthentication(AuthenticatedUser user, Jwt token) {
        super(List.of(new SimpleGrantedAuthority(user.role().authority())));
        this.user = user;
        this.token = token;
        setAuthenticated(true);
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
