package com.platera.administration.auth;

import com.platera.administration.account.UserAccount;
import com.platera.administration.account.UserAccountRepository;
import java.util.UUID;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;

/**
 * Turns a verified JWT into an {@link AccountAuthentication} using the account's current database state. Unknown or
 * disabled accounts, and tokens issued before the last password change or disable, are rejected with 401, which tells
 * the client to discard its token.
 */
@Component
public class AccountJwtAuthenticationConverter implements Converter<Jwt, AbstractAuthenticationToken> {
    private final UserAccountRepository accounts;

    public AccountJwtAuthenticationConverter(UserAccountRepository accounts) {
        this.accounts = accounts;
    }

    @Override
    public AbstractAuthenticationToken convert(Jwt jwt) {
        var account = accounts.findById(UUID.fromString(jwt.getSubject()))
                .filter(UserAccount::isActive)
                .filter(current -> isCurrent(jwt, current))
                .orElseThrow(() -> new BadCredentialsException("Account unavailable"));
        var user = new AuthenticatedUser(account.getId(), account.getRole(), account.isApprovedMerchant());
        return new AccountAuthentication(user, jwt);
    }

    /** Tokens from before versions existed carry no claim and are refused, so their owners sign in again. */
    private static boolean isCurrent(Jwt jwt, UserAccount account) {
        return jwt.getClaim(AccessTokenService.VERSION_CLAIM) instanceof Long version
                && version == account.getTokenVersion();
    }
}
