package com.platera.cognitive;

import com.platera.administration.auth.AuthenticatedUser;
import jakarta.servlet.http.HttpServletRequest;
import java.util.UUID;
import java.util.stream.Collectors;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PreferenceController {
    private final PreferenceStore store;
    private final RecommendationQuotes quotes;
    private final KnowledgeRepository knowledge;
    private final FeedbackPolicyClient policy;
    private final RequestLimits limits;

    PreferenceController(PreferenceStore store, RecommendationQuotes quotes, KnowledgeRepository knowledge,
                         FeedbackPolicyClient policy, RequestLimits limits) {
        this.store = store;
        this.quotes = quotes;
        this.knowledge = knowledge;
        this.policy = policy;
        this.limits = limits;
    }

    @GetMapping("/api/v1/cognitive-preferences")
    ResponseEntity<View> get(@AuthenticationPrincipal AuthenticatedUser actor) {
        return view(store.get(CognitiveRequest.customer(actor)));
    }

    @PatchMapping(path = "/api/v1/cognitive-preferences", consumes = "application/json")
    ResponseEntity<View> consent(@AuthenticationPrincipal AuthenticatedUser actor, HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var input = CognitiveRequest.body(request, Consent.class);
        if (input.enabled() == null) throw CognitiveRequest.invalid();
        return view(store.choose(owner, CognitiveRequest.version(input.expectedVersion(), 0), input.enabled()));
    }

    @DeleteMapping("/api/v1/cognitive-preferences")
    ResponseEntity<View> reset(@AuthenticationPrincipal AuthenticatedUser actor, @RequestParam int expectedVersion) {
        return view(store.reset(CognitiveRequest.customer(actor), CognitiveRequest.version(expectedVersion, 0)));
    }

    @PostMapping(path = "/api/v1/recommendations/{id}/feedback", consumes = "application/json")
    ResponseEntity<Void> feedback(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id,
                                  @RequestHeader("Idempotency-Key") UUID key, HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var input = CognitiveRequest.body(request, Feedback.class);
        var event = new PreferenceStore.Feedback(key, id, CognitiveRequest.version(input.recommendationVersion(), 0),
                input.event(), input.correction() == null ? null : input.correction().ingredientId());
        if (store.replayed(owner, event)) return ResponseEntity.noContent().build();
        limits.require(owner, RequestLimits.Kind.FEEDBACK);
        var grant = quotes.feedback(owner, id).orElseThrow(() ->
                new CognitiveRequest.Problem(HttpStatus.NOT_FOUND, "RECOMMENDATION_NOT_FOUND"));
        if (event.recommendationVersion() != grant.version()) {
            throw new CognitiveRequest.Problem(HttpStatus.CONFLICT, "RECOMMENDATION_VERSION_CHANGED");
        }
        var current = store.get(owner);
        current.consent().requireLearningAllowed();
        if (grant.generation() != current.consent().version()) {
            throw new CognitiveRequest.Problem(HttpStatus.CONFLICT, "PREFERENCES_VERSION_CHANGED");
        }
        var known = knowledge.ingredients().stream().map(KnowledgeRepository.Ingredient::id).collect(Collectors.toSet());
        if (grant.ingredients().isEmpty() || !known.containsAll(grant.ingredients())
                || (event.correction() != null && (!known.contains(event.correction())
                        || grant.ingredients().contains(event.correction())))) throw CognitiveRequest.invalid();
        var weights = policy.update(current.weights(), grant.ingredients(), known, event);
        store.record(owner, event, grant.generation(), current.learningRevision(), weights);
        return ResponseEntity.noContent().build();
    }

    private static ResponseEntity<View> view(PreferenceStore.State state) {
        var consent = state.consent();
        return ResponseEntity.ok().cacheControl(CacheControl.noStore())
                .body(new View(consent.enabled(), consent.version(), consent.hasLearnedState()));
    }

    record View(boolean enabled, int version, boolean hasLearnedState) {}
    record Consent(Integer expectedVersion, Boolean enabled) {}
    record Correction(UUID ingredientId) {}
    record Feedback(Integer recommendationVersion, PreferenceStore.Kind event, Correction correction) {}
}
