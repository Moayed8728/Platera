package com.platera.marketplace;

import org.springframework.http.HttpStatus;

public class MarketplaceProblem extends RuntimeException {
    private final HttpStatus status;
    private final String code;

    public MarketplaceProblem(HttpStatus status, String code, String detail) {
        super(detail, null, false, false);
        this.status = status;
        this.code = code;
    }

    public HttpStatus status() { return status; }
    public String code() { return code; }
}
