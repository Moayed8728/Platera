package com.platera.administration.account;

import java.util.Locale;

/** Email normalisation matching the {@code app_user.email} check constraint: lowercase, no surrounding spaces. */
public final class EmailAddresses {
    private EmailAddresses() {}

    public static String normalize(String email) {
        return email == null ? "" : email.strip().toLowerCase(Locale.ROOT);
    }
}
