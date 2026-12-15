package com.platera.administration.auth;

import com.platera.administration.account.Role;
import java.util.Objects;
import java.util.UUID;

/**
 * Trusted identity contract for every module. Obtain it with
 * {@code @AuthenticationPrincipal AuthenticatedUser user} in a controller. The id, role and merchant approval were
 * loaded from the database for this request after the token was verified; each module still enforces ownership of
 * its own resources.
 *
 * @param approvedMerchant true only for a MERCHANT whose application an administrator approved
 */
public record AuthenticatedUser(UUID id, Role role, boolean approvedMerchant) {
    /** Authority held by approved merchants; required for {@code /api/v1/merchant/**}. */
    public static final String APPROVED_MERCHANT_AUTHORITY = "MERCHANT_APPROVED";

    public AuthenticatedUser {
        Objects.requireNonNull(id);
        Objects.requireNonNull(role);
        if (approvedMerchant && role != Role.MERCHANT) {
            throw new IllegalArgumentException("Only merchants can be approved merchants");
        }
    }

    public boolean hasRole(Role expected) {
        return role == expected;
    }
}
