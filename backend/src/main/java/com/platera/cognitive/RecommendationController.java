package com.platera.cognitive;

import com.platera.administration.account.Role;
import com.platera.administration.auth.AuthenticatedUser;
import com.platera.marketplace.domain.BasketReceiver;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonUnwrapped;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.math.BigDecimal;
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
    private final RequestLimits limits;
    private final PantryStore pantry;
    private final PreferenceStore preferences;
    private final java.time.Clock clock;
    @org.springframework.beans.factory.annotation.Autowired(required = false)
    private ConversationSearch conversationSearch;

    RecommendationController(PublicRecommendations recommendations, RecommendationQuotes quotes, RequestLimits limits,
                                    PantryStore pantry, PreferenceStore preferences, java.time.Clock clock) {
        this.recommendations = recommendations;
        this.quotes = quotes;
        this.limits = limits;
        this.pantry = pantry;
        this.preferences = preferences;
        this.clock = clock;
    }

    @PostMapping(path = "/api/v1/recommendations", consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<?> recommend(@AuthenticationPrincipal AuthenticatedUser user, HttpServletRequest request) {
        if (user == null || !user.hasRole(Role.CUSTOMER)) {
            return problem(HttpStatus.FORBIDDEN, "FORBIDDEN", "A customer account is required.");
        }
        var input = read(request);
        // Both contract versions do the same work, so leaving out the version is not a way around the limit.
        if (!limits.allow(user.id(), RequestLimits.Kind.RECOMMENDATION)) {
            return problem(HttpStatus.TOO_MANY_REQUESTS, "RECOMMENDATION_RATE_LIMIT", "Wait one minute and try again.");
        }
        Object body = input.v2() ? evaluate(user.id(), input) : legacy(recommendations.recommend(input.text(), false));
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(body);
    }

    private static Request read(HttpServletRequest request) {
        try {
            byte[] content = request.getInputStream().readNBytes(BODY_LIMIT + 1);
            if (content.length > BODY_LIMIT) throw new InvalidRequest();
            var node = JSON.readTree(content);
            if (node == null || !node.isObject()) throw new InvalidRequest();
            if (node.path("contractVersion").isInt() && node.path("contractVersion").asInt() == 3) {
                if (!Set.of("contractVersion", "conversationId", "expectedRevision", "confirmedInputs")
                        .containsAll(node.propertyNames()) || !node.path("conversationId").isString()
                        || !node.path("expectedRevision").isInt() || node.path("expectedRevision").asInt() < 0) {
                    throw new InvalidRequest();
                }
                var base = versionedRequest(null, node.get("confirmedInputs"));
                try {
                    return new Request(null, true, base.hasSubstitutions(), base.pantry(),
                            UUID.fromString(node.path("conversationId").asString()), node.path("expectedRevision").asInt());
                } catch (IllegalArgumentException invalid) { throw new InvalidRequest(); }
            }
            if (!node.path("text").isString()) throw new InvalidRequest();
            String text = node.path("text").asString();
            if (text.isBlank() || text.codePointCount(0, text.length()) > 500) throw new InvalidRequest();
            var version = node.get("contractVersion");
            if (version == null) {
                if (node.size() != 1) throw new InvalidRequest();
                return new Request(text, false, false, List.of());
            }
            if (!version.isInt() || version.asInt() != 2 || !VERSIONED_FIELDS.containsAll(node.propertyNames())) {
                throw new InvalidRequest();
            }
            return versionedRequest(text, node.get("confirmedInputs"));
        } catch (IOException | JacksonException failure) {
            throw new InvalidRequest();
        }
    }

    private static Request versionedRequest(String text, JsonNode inputs) {
        if (inputs == null) return new Request(text, true, false, List.of());
        if (!inputs.isObject() || !INPUT_FIELDS.containsAll(inputs.propertyNames())) throw new InvalidRequest();
        var pantry = inputs.get("pantry");
        var hasPantry = hasEntries(pantry, 100);
        var hasSubstitutions = hasEntries(inputs.get("substitutions"), 50);
        var requested = new java.util.ArrayList<RecommendationClient.PantryAmount>();
        if (hasPantry) {
            for (var amount : pantry) {
                if (!amount.isObject() || amount.size() != 3 || !amount.path("ingredientId").isString()
                        || !amount.path("quantity").isString() || !amount.path("unit").isString()
                        || !Set.of("G", "ML", "EACH").contains(amount.path("unit").asString())
                        || !amount.path("quantity").asString().matches("(0|[1-9][0-9]{0,8})(\\.[0-9]{1,3})?")) {
                    throw new InvalidRequest();
                }
                try {
                    var parsed = JSON.treeToValue(amount, RecommendationClient.PantryAmount.class);
                    if (parsed.ingredientId() == null || new BigDecimal(parsed.quantity()).signum() <= 0) {
                        throw new InvalidRequest();
                    }
                    requested.add(parsed);
                } catch (JacksonException invalid) {
                    throw new InvalidRequest();
                }
            }
        }
        if (requested.stream().map(item -> item.ingredientId() + "/" + item.unit()).distinct().count() != requested.size()) {
            throw new InvalidRequest();
        }
        return new Request(text, true, hasSubstitutions, List.copyOf(requested));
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

    private QuoteResponse evaluate(UUID owner, Request input) {
        var context = input.conversationId() == null ? null : resolve(owner, input);
        var text = context == null ? input.text() : context.text();
        if (context != null && text == null) {
            context.stillCurrent().getAsBoolean();
            return versioned(owner, preferences.get(owner).consent().version(),
                    recommendations.evaluate("context requires clarification", true, java.util.Map.of(), List.of(), () -> true));
        }
        var state = preferences.get(owner);
        boolean admissible = !input.hasSubstitutions() && covers(owner, input.pantry());
        var assessment = recommendations.evaluate(text, !admissible, state.weights(), input.pantry(),
                () -> (context == null || context.stillCurrent().getAsBoolean())
                        && covers(owner, input.pantry()) && preferences.get(owner).consent().version() == state.consent().version());
        if (context != null) context.stillCurrent().getAsBoolean();
        return versioned(owner, state.consent().version(), assessment);
    }

    private ConversationSearch.Resolved resolve(UUID owner, Request input) {
        if (conversationSearch == null) throw new CognitiveRequest.Problem(HttpStatus.SERVICE_UNAVAILABLE, "CONVERSATION_UNAVAILABLE");
        return conversationSearch.resolve(owner, input.conversationId(), input.expectedRevision());
    }

    private boolean covers(UUID owner, List<RecommendationClient.PantryAmount> amounts) {
        if (amounts.isEmpty()) return true;
        var now = clock.instant();
        var lots = pantry.planningSources(owner, now);
        return amounts.stream().allMatch(input -> lots.stream()
                .filter(lot -> lot.ingredient().equals(input.ingredientId()) && lot.unit().name().equals(input.unit()))
                .filter(lot -> lot.storageUntil() != null && lot.storageUntil().isAfter(now))
                .map(PantryStore.Entry::quantity).reduce(BigDecimal.ZERO, BigDecimal::add)
                .compareTo(new BigDecimal(input.quantity())) >= 0);
    }

    private QuoteResponse versioned(UUID owner, int generation, PublicRecommendations.Assessment assessment) {
        var result = assessment.result();
        var candidates = result.results().stream().map(item -> {
            var quote = quotes.issue(owner, result.snapshotId(), item, assessment.verifiedSnapshot(), generation).orElse(null);
            return new QuoteCandidate(item, quote, quote == null ? null : quote.planId(),
                    quote == null ? null : quote.planVersion());
        }).toList();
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
        var response = ResponseEntity.status(status);
        if (status == HttpStatus.TOO_MANY_REQUESTS) response.header("Retry-After", "60");
        return response.contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .cacheControl(CacheControl.noStore()).body(body);
    }

    private record Request(String text, boolean v2, boolean hasSubstitutions,
                           List<RecommendationClient.PantryAmount> pantry, UUID conversationId, Integer expectedRevision) {
        Request(String text, boolean v2, boolean hasSubstitutions, List<RecommendationClient.PantryAmount> pantry) {
            this(text, v2, hasSubstitutions, pantry, null, null);
        }
    }
    record LegacyCandidate(UUID recipeId, UUID storeId, List<BasketReceiver.Selection> items,
                           String total, String explanation) {}
    record LegacyResponse(RecommendationClient.Outcome outcome, List<LegacyCandidate> results) {}
    @JsonInclude(JsonInclude.Include.NON_NULL)
    record QuoteCandidate(@JsonUnwrapped RecommendationClient.Candidate candidate, RecommendationQuotes.View cartQuote,
                          UUID recommendationId, Integer recommendationVersion) {}
    record QuoteResponse(int contractVersion, UUID snapshotId, String ruleVersion, String modelVersion,
                         String pantryVersion, String planVersion, RecommendationClient.Outcome outcome,
                         RecommendationClient.Parsed parsed, List<String> clarifications, List<QuoteCandidate> results) {}
    private static final class InvalidRequest extends RuntimeException {}
}
