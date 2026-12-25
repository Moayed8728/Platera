package com.platera.merchant.operations;

import org.springframework.http.HttpStatus;

/** A rejected merchant operation, returned as {@code application/problem+json} with a stable {@code code}. */
public class MerchantProblem extends RuntimeException {
    private final HttpStatus status;
    private final String code;

    public MerchantProblem(HttpStatus status, String code, String detail) {
        super(detail, null, false, false);
        this.status = status;
        this.code = code;
    }

    public HttpStatus status() {
        return status;
    }

    public String code() {
        return code;
    }

    static MerchantProblem storeNotFound() {
        return new MerchantProblem(HttpStatus.NOT_FOUND, "STORE_NOT_FOUND", "Store not found.");
    }

    static MerchantProblem listingNotFound() {
        return new MerchantProblem(HttpStatus.NOT_FOUND, "LISTING_NOT_FOUND", "Listing not found.");
    }

    static MerchantProblem productNotFound() {
        return new MerchantProblem(HttpStatus.NOT_FOUND, "PRODUCT_NOT_FOUND", "Product not found.");
    }

    static MerchantProblem forbidden() {
        return new MerchantProblem(HttpStatus.FORBIDDEN, "FORBIDDEN", "Your account cannot perform this action.");
    }

    static MerchantProblem invalid(String code, String detail) {
        return new MerchantProblem(HttpStatus.BAD_REQUEST, code, detail);
    }

    static MerchantProblem conflict(String code, String detail) {
        return new MerchantProblem(HttpStatus.CONFLICT, code, detail);
    }
}
