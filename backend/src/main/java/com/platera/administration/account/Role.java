package com.platera.administration.account;

/** Account roles stored in {@code app_user.role}. The role is always read from the database, never from a token. */
public enum Role {
    CUSTOMER,
    MERCHANT,
    ADMIN;

    /** Spring Security authority name, for example {@code ROLE_CUSTOMER}. */
    public String authority() {
        return "ROLE_" + name();
    }
}
