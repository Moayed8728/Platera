package com.platera.administration.web;

import com.platera.administration.auth.LoginThrottle;
import java.net.URI;
import java.util.List;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.transaction.CannotCreateTransactionException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.HandlerMethodValidationException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

/**
 * Maps Administration errors to the shared problem schema: type, title, status, detail and code. Field errors list
 * field names only; submitted values such as passwords are never echoed.
 */
@RestControllerAdvice(basePackages = "com.platera.administration")
public class AdministrationProblemHandler {
    private static final URI ABOUT_BLANK = URI.create("about:blank");

    @ExceptionHandler(ProblemException.class)
    ResponseEntity<ProblemDetail> handle(ProblemException problem) {
        return respond(problem.status(), problem.code(), problem.getMessage());
    }

    @ExceptionHandler(LoginThrottle.LoginThrottledException.class)
    ResponseEntity<ProblemDetail> handle(LoginThrottle.LoginThrottledException throttled) {
        var problem = respond(throttled.status(), throttled.code(), throttled.getMessage()).getBody();
        return ResponseEntity.status(throttled.status())
                .header(HttpHeaders.RETRY_AFTER, Long.toString(throttled.retryAfterSeconds()))
                .body(problem);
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

    /** Only an outage. A broken constraint is a defect and must not be reported as one. */
    @ExceptionHandler({DataAccessResourceFailureException.class, TransientDataAccessException.class,
            CannotCreateTransactionException.class})
    ResponseEntity<ProblemDetail> unavailable(Exception failure) {
        return respond(HttpStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE", "PLATERA is temporarily unavailable. Try again soon.");
    }

    static ResponseEntity<ProblemDetail> respond(HttpStatus status, String code, String detail) {
        var problem = ProblemDetail.forStatusAndDetail(status, detail);
        problem.setType(ABOUT_BLANK);
        problem.setProperty("code", code);
        return ResponseEntity.status(status).body(problem);
    }
}
