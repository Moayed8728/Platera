package com.platera.cognitive;

import com.platera.administration.privacy.PersonalizationConsent;
import java.util.Set;
import org.springframework.dao.DataAccessException;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.transaction.TransactionException;
import org.springframework.web.bind.MissingRequestValueException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

@RestControllerAdvice(basePackageClasses = PantryController.class)
class WorkflowProblems {
    private static final Set<String> INVALID = Set.of("VALIDATION_FAILED", "INVALID_POLICY_RESULT");

    @ExceptionHandler(CognitiveRequest.Problem.class)
    ResponseEntity<ProblemDetail> requested(CognitiveRequest.Problem failure) {
        return problem(failure.status(), failure.getMessage());
    }

    @ExceptionHandler({PantryStore.Rejected.class, MealPlanStore.Rejected.class, PreferenceStore.Rejected.class,
            PersonalizationConsent.Refused.class, ConversationStorage.Rejected.class})
    ResponseEntity<ProblemDetail> rejected(RuntimeException failure) {
        var code = failure instanceof PersonalizationConsent.Refused refused
                && refused.reason() == PersonalizationConsent.Reason.VERSION_CHANGED
                ? "PREFERENCES_VERSION_CHANGED" : failure.getMessage();
        var status = code.equals("CONVERSATION_UNAVAILABLE") ? HttpStatus.SERVICE_UNAVAILABLE
                : code.endsWith("_NOT_FOUND") ? HttpStatus.NOT_FOUND
                : INVALID.contains(code) ? HttpStatus.BAD_REQUEST : HttpStatus.CONFLICT;
        return problem(status, code);
    }

    @ExceptionHandler({MissingRequestValueException.class, MethodArgumentTypeMismatchException.class})
    ResponseEntity<ProblemDetail> invalid(Exception ignored) {
        return problem(HttpStatus.BAD_REQUEST, "VALIDATION_FAILED");
    }

    @ExceptionHandler({DataAccessException.class, TransactionException.class, RecommendationClient.Failure.class})
    ResponseEntity<ProblemDetail> unavailable(RuntimeException ignored) {
        return problem(HttpStatus.SERVICE_UNAVAILABLE, "COGNITIVE_UNAVAILABLE");
    }

    private static ResponseEntity<ProblemDetail> problem(HttpStatus status, String code) {
        var detail = switch (status) {
            case BAD_REQUEST -> "Check the request fields.";
            case FORBIDDEN -> "A customer account is required.";
            case NOT_FOUND -> "The requested resource is unavailable.";
            case TOO_MANY_REQUESTS -> "Wait one minute and try again.";
            case CONFLICT -> "The current state did not accept this change. Refresh and review.";
            default -> "The Cognitive operation is temporarily unavailable.";
        };
        var body = ProblemDetail.forStatusAndDetail(status, detail);
        body.setProperty("code", code);
        var response = ResponseEntity.status(status);
        if (status == HttpStatus.TOO_MANY_REQUESTS) response.header("Retry-After", "60");
        return response.contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .cacheControl(CacheControl.noStore()).body(body);
    }
}
