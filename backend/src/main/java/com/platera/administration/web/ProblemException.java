package com.platera.administration.web;

import org.springframework.http.HttpStatus;

/** A rejected request mapped to {@code application/problem+json} with a stable {@code code}. */
public class ProblemException extends RuntimeException {
    private final HttpStatus status;
    private final String code;

    public ProblemException(HttpStatus status, String code, String detail) {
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
}
