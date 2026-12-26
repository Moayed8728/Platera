package com.platera.cognitive;

import com.platera.administration.account.Role;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.marketplace.domain.BasketReceiver;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonUnwrapped;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@RestController
public class RecommendationController {
    private static final int BODY_LIMIT = 8192;
    private static final Set<String> VERSIONED_FIELDS = Set.of("text", "contractVersion", "confirmedInputs");
    private static final Set<String> INPUT_FIELDS = Set.of("pantry", "substitutions");
    private static final JsonMapper JSON = JsonMapper.builder()
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS, DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY)
            .build();

    private final PublicRecommendations recommendations;
    private final RecommendationQuotes quotes;

    public RecommendationController(PublicRecommendations recommendations, RecommendationQuotes quotes) {
        this.recommendations = recommendations;
        this.quotes = quotes;
    }

    @PostMapping(path = "/api/v1/recommendations", consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<?> recommend(@AuthenticationPrincipal AuthenticatedUser user, HttpServletRequest request) {
        if (user == null || !user.hasRole(Role.CUSTOMER)) {
            return problem(HttpStatus.FORBIDDEN, "FORBIDDEN", "A customer account is required.");
        }
        var input = read(request);
        Object body = input.v2() ? versioned(user.id(), recommendations.evaluate(input.text(), input.hasConfirmedInputs()))
                : legacy(recommendations.recommend(input.text(), input.hasConfirmedInputs()));
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(body);
    }

    private static Request read(HttpServletRequest request) {
        try {
            byte[] content = request.getInputStream().readNBytes(BODY_LIMIT + 1);
            if (content.length > BODY_LIMIT) throw new InvalidRequest();
            var node = JSON.readTree(content);
            if (node == null || !node.isObject() || !node.path("text").isString()) throw new InvalidRequest();
            String text = node.path("text").asString();
            if (text.isBlank() || text.codePointCount(0, text.length()) > 500) throw new InvalidRequest();
            var version = node.get("contractVersion");
            if (version == null) {
                if (node.size() != 1) throw new InvalidRequest();
                return new Request(text, false, false);
            }
            if (!version.isInt() || version.asInt() != 2 || !VERSIONED_FIELDS.containsAll(node.propertyNames())) {
                throw new InvalidRequest();
            }
            return new Request(text, true, hasConfirmedInputs(node.get("confirmedInputs")));
        } catch (IOException | JacksonException failure) {
            throw new InvalidRequest();
        }
    }

    private static boolean hasConfirmedInputs(JsonNode inputs) {
        if (inputs == null) return false;
        if (!inputs.isObject() || !INPUT_FIELDS.containsAll(inputs.propertyNames())) throw new InvalidRequest();
        var hasPantry = hasEntries(inputs.get("pantry"), 100);
        var hasSubstitutions = hasEntries(inputs.get("substitutions"), 50);
        return hasPantry || hasSubstitutions;
    }

    private static boolean hasEntries(JsonNode values, int max) {
        if (values == null) return false;
        if (!values.isArray() || values.size() > max) throw new InvalidRequest();
        return !values.isEmpty();
    }

    private static LegacyResponse legacy(RecommendationClient.Result result) {
        var outcome = result.outcome() == RecommendationClient.Outcome.INCOMPLETE
                ? RecommendationClient.Outcome.NEEDS_CLARIFICATION : result.outcome();
        return new LegacyResponse(outcome, result.results().stream().map(item ->
                new LegacyCandidate(item.recipeId(), item.storeId(), item.items(), item.total(), item.explanation())).toList());
    }

    private QuoteResponse versioned(UUID owner, PublicRecommendations.Assessment assessment) {
        var result = assessment.result();
        var candidates = result.results().stream().map(item -> new QuoteCandidate(item,
                quotes.issue(owner, result.snapshotId(), item, assessment.verifiedSnapshot()).orElse(null))).toList();
        return new QuoteResponse(result.contractVersion(), result.snapshotId(), result.ruleVersion(), result.modelVersion(),
                result.pantryVersion(), result.planVersion(), result.outcome(), result.parsed(), result.clarifications(),
                candidates);
    }

    @ExceptionHandler(InvalidRequest.class)
    ResponseEntity<ProblemDetail> invalid() {
        return problem(HttpStatus.BAD_REQUEST, "VALIDATION_FAILED", "Send a valid recommendation request within the limits.");
    }

    @ExceptionHandler(RecommendationClient.Failure.class)
    ResponseEntity<ProblemDetail> unavailable() {
        return problem(HttpStatus.SERVICE_UNAVAILABLE, "COGNITIVE_UNAVAILABLE", "Recommendations are temporarily unavailable.");
    }

    private static ResponseEntity<ProblemDetail> problem(HttpStatus status, String code, String detail) {
        var body = ProblemDetail.forStatusAndDetail(status, detail);
        body.setProperty("code", code);
        return ResponseEntity.status(status).contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .cacheControl(CacheControl.noStore()).body(body);
    }

    private record Request(String text, boolean v2, boolean hasConfirmedInputs) {}
    record LegacyCandidate(UUID recipeId, UUID storeId, List<BasketReceiver.Selection> items,
                           String total, String explanation) {}
    record LegacyResponse(RecommendationClient.Outcome outcome, List<LegacyCandidate> results) {}
    @JsonInclude(JsonInclude.Include.NON_NULL)
    record QuoteCandidate(@JsonUnwrapped RecommendationClient.Candidate candidate, RecommendationQuotes.View cartQuote) {}
    record QuoteResponse(int contractVersion, UUID snapshotId, String ruleVersion, String modelVersion,
                         String pantryVersion, String planVersion, RecommendationClient.Outcome outcome,
                         RecommendationClient.Parsed parsed, List<String> clarifications, List<QuoteCandidate> results) {}
    private static final class InvalidRequest extends RuntimeException {}
}
