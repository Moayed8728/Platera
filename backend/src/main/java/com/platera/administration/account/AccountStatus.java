package com.platera.administration.account;

/** Account status stored in {@code app_user.status}. Only active accounts can sign in or use a token. */
public enum AccountStatus {
    ACTIVE,
    DISABLED
}
