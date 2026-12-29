package com.platera.cognitive;

import com.platera.administration.auth.AuthenticatedUser;
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

/** Disabled until Administration supplies the reviewed storage/security implementation. */
@RestController
@ConditionalOnProperty(name = "platera.cognitive.conversation-memory-enabled", havingValue = "true")
class ConversationController {
    private final ObjectProvider<ConversationStorage> stores;
    private final ConversationPolicyClient policy;
    private final RequestLimits limits;
    ConversationController(ObjectProvider<ConversationStorage> stores, ConversationPolicyClient policy, RequestLimits limits) {
        this.stores = stores;
        this.policy = policy;
        this.limits = limits;
    }
    private ConversationStorage store() {
        var result = stores.getIfAvailable();
        if (result == null) throw new CognitiveRequest.Problem(HttpStatus.SERVICE_UNAVAILABLE, "CONVERSATION_UNAVAILABLE");
        return result;
    }
    @GetMapping("/api/v1/conversation-memory")
    ResponseEntity<?> setting(@AuthenticationPrincipal AuthenticatedUser actor) {
        return ok(store().setting(CognitiveRequest.customer(actor)));
    }
    @PatchMapping("/api/v1/conversation-memory")
    ResponseEntity<?> choose(@AuthenticationPrincipal AuthenticatedUser actor, HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var input = CognitiveRequest.body(request, Consent.class);
        if (input.enabled() == null) throw CognitiveRequest.invalid();
        return ok(store().choose(owner, CognitiveRequest.version(input.expectedVersion(), 0), input.enabled()));
    }
    @GetMapping("/api/v1/conversations")
    ResponseEntity<?> list(@AuthenticationPrincipal AuthenticatedUser actor) {
        return ok(Map.of("items", store().list(CognitiveRequest.customer(actor))));
    }
    @GetMapping("/api/v1/conversations/{id}")
    ResponseEntity<?> read(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id) {
        return ok(store().read(CognitiveRequest.customer(actor), id));
    }
    @DeleteMapping("/api/v1/conversations/{id}")
    ResponseEntity<?> delete(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id) {
        store().delete(CognitiveRequest.customer(actor), id);
        return ResponseEntity.noContent().cacheControl(CacheControl.noStore()).build();
    }
    @PostMapping("/api/v1/conversations")
    ResponseEntity<?> create(@AuthenticationPrincipal AuthenticatedUser actor,
                            @RequestHeader("Idempotency-Key") UUID key, HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var input = CognitiveRequest.body(request, Create.class);
        validText(input.text());
        int version = CognitiveRequest.version(input.consentVersion(), 0);
        var storage = store();
        var replay = storage.replayCreate(owner, key);
        if (replay != null) return ok(replay);
        var setting = storage.setting(owner);
        if (!setting.enabled() || setting.version() != version) {
            throw new CognitiveRequest.Problem(HttpStatus.CONFLICT, "CONSENT_REQUIRED");
        }
        limited(owner);
        var proposal = policy.propose(input.text(), ConversationStorage.Facts.empty());
        return ResponseEntity.status(HttpStatus.CREATED).cacheControl(CacheControl.noStore())
                .body(storage.create(owner, key, version, proposal));
    }
    @PostMapping("/api/v1/conversations/{id}/turns")
    ResponseEntity<?> turn(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id,
                          HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var input = CognitiveRequest.body(request, Message.class);
        validText(input.text());
        var storage = store();
        limited(owner);
        var before = storage.beginTurn(owner, id, CognitiveRequest.version(input.expectedRevision(), 0));
        var proposal = policy.propose(input.text(), before.conversation().facts());
        // Administration must recheck generation, revision and expiry after Python.
        return ok(storage.saveProposal(owner, id, before, proposal));
    }
    @PostMapping("/api/v1/conversations/{id}/confirmations")
    ResponseEntity<?> confirm(@AuthenticationPrincipal AuthenticatedUser actor, @PathVariable UUID id,
                             @RequestHeader("Idempotency-Key") UUID key, HttpServletRequest request) {
        var owner = CognitiveRequest.customer(actor);
        var input = CognitiveRequest.body(request, ConversationStorage.Confirmation.class);
        CognitiveRequest.version(input.expectedRevision(), 0);
        boolean drop = Boolean.TRUE.equals(input.dropOpenRestriction());
        if (input.acceptSafetyChange() == null || drop == (input.proposalId() != null)
                || drop && !input.acceptSafetyChange()) throw CognitiveRequest.invalid();
        return ok(store().confirm(owner, id, key, input));
    }
    private void limited(UUID owner) {
        if (!limits.allow(owner, RequestLimits.Kind.RECOMMENDATION)) {
            throw new CognitiveRequest.Problem(HttpStatus.TOO_MANY_REQUESTS, "RECOMMENDATION_RATE_LIMIT");
        }
    }
    private static void validText(String text) {
        if (text == null || text.isBlank() || text.codePointCount(0, text.length()) > 500
                || text.codePoints().anyMatch(c -> Character.isISOControl(c) && c != '\n' && c != '\r' && c != '\t')) {
            throw CognitiveRequest.invalid();
        }
    }
    private static ResponseEntity<?> ok(Object value) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(value);
    }
    record Consent(Boolean enabled, Integer expectedVersion) {}
    record Create(String text, Integer consentVersion) {}
    record Message(String text, Integer expectedRevision) {}
}
