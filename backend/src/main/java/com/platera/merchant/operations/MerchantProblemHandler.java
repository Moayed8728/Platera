package com.platera.merchant.operations;

import java.net.URI;
import java.util.List;
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.transaction.TransactionException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.HandlerMethodValidationException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

/** Maps merchant operation errors to the shared problem schema. Submitted values are never echoed. */
@RestControllerAdvice(basePackages = "com.platera.merchant.operations")
public class MerchantProblemHandler {
    @ExceptionHandler(MerchantProblem.class)
    ResponseEntity<ProblemDetail> handle(MerchantProblem problem) {
        return respond(problem.status(), problem.code(), problem.getMessage());
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handle(MethodArgumentNotValidException invalid) {
        List<String> fields = invalid.getBindingResult().getFieldErrors().stream()
                .map(error -> error.getField())
                .distinct()
                .sorted()
                .toList();
        var response = respond(HttpStatus.BAD_REQUEST, "VALIDATION_FAILED", "One or more fields are invalid.");
        response.getBody().setProperty("fields", fields);
        return response;
    }

    @ExceptionHandler({HandlerMethodValidationException.class, MethodArgumentTypeMismatchException.class})
    ResponseEntity<ProblemDetail> handleParameters(Exception invalid) {
        return respond(HttpStatus.BAD_REQUEST, "VALIDATION_FAILED", "One or more parameters are invalid.");
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> handle(HttpMessageNotReadableException unreadable) {
        return respond(HttpStatus.BAD_REQUEST, "MALFORMED_REQUEST", "The request body could not be read.");
    }

    @ExceptionHandler({DataAccessException.class, TransactionException.class})
    ResponseEntity<ProblemDetail> unavailable(Exception failure) {
        return respond(HttpStatus.SERVICE_UNAVAILABLE, "MERCHANT_UNAVAILABLE",
                "Merchant operations are temporarily unavailable.");
    }

    private static ResponseEntity<ProblemDetail> respond(HttpStatus status, String code, String detail) {
        var problem = ProblemDetail.forStatusAndDetail(status, detail);
        problem.setType(URI.create("about:blank"));
        problem.setProperty("code", code);
        return ResponseEntity.status(status).contentType(MediaType.APPLICATION_PROBLEM_JSON).body(problem);
    }
}
