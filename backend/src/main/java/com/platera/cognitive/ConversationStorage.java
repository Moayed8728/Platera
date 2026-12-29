package com.platera.cognitive;

import java.time.Instant;
import java.util.List;
import java.util.Set;
import java.util.UUID;

/** Administration implements transactional ownership, expiry, consent and revision checks.
 * No implementation or fallback store is supplied by Cognitive. */
public interface ConversationStorage {
    enum Reason {
        CONVERSATION_NOT_FOUND, CONVERSATION_CHANGED, PROPOSAL_EXPIRED, RESTRICTION_OPEN,
        CONVERSATION_LIMIT, CONVERSATION_MEMORY_VERSION_CHANGED, CONSENT_REQUIRED,
        IDEMPOTENCY_CONFLICT, CONVERSATION_UNAVAILABLE
    }
    final class Rejected extends RuntimeException {
        public Rejected(Reason reason) { super(reason.name()); }
    }
    Setting setting(UUID owner);
    Setting choose(UUID owner, int expectedVersion, boolean enabled);
    Turn replayCreate(UUID owner, UUID key);
    Turn create(UUID owner, UUID key, int consentVersion, Proposal proposed);
    List<View> list(UUID owner);
    View read(UUID owner, UUID id);
    /** Atomically gate searches while this message is unresolved, including Python failure.
     * No raw text is supplied or stored. Saving a result must match this revision/generation. */
    Loaded beginTurn(UUID owner, UUID id, int expectedRevision);
    Turn saveProposal(UUID owner, UUID id, Loaded before, Proposal proposed);
    View confirm(UUID owner, UUID id, UUID key, Confirmation confirmation);
    void delete(UUID owner, UUID id);
    Loaded loadForSearch(UUID owner, UUID id, int expectedRevision);
    void checkBeforeAnswer(UUID owner, UUID id, Loaded before);

    record Setting(boolean enabled, int version) {}
    record Facts(String budget, Integer servings, Integer days, Integer maximumMinutes,
                 Set<UUID> requiredIngredientIds, Set<UUID> excludedIngredientIds,
                 Set<UUID> preferredIngredientIds, Set<String> dietaryRestrictions,
                 String allergyStatement, Set<String> allergies) {
        public Facts {
            requiredIngredientIds = Set.copyOf(requiredIngredientIds);
            excludedIngredientIds = Set.copyOf(excludedIngredientIds);
            preferredIngredientIds = Set.copyOf(preferredIngredientIds);
            dietaryRestrictions = Set.copyOf(dietaryRestrictions);
            allergies = Set.copyOf(allergies);
            var codes = Set.of("celery", "cereals-containing-gluten", "crustaceans", "eggs", "fish", "lupin",
                    "milk", "molluscs", "mustard", "peanuts", "sesame", "soy", "sulphites", "tree-nuts");
            if (budget != null && !budget.matches("(0|[1-9][0-9]{0,9})\\.[0-9]{2}")
                    || servings != null && (servings < 1 || servings > 100)
                    || days != null && (days < 1 || days > 3)
                    || maximumMinutes != null && (maximumMinutes < 1 || maximumMinutes > 1440)
                    || requiredIngredientIds.size() > 100 || excludedIngredientIds.size() > 100
                    || preferredIngredientIds.size() > 100
                    || !Set.of("vegan", "vegetarian", "halal").containsAll(dietaryRestrictions)
                    || !codes.containsAll(allergies)
                    || !Set.of("UNPROVIDED", "USER_STATED_NONE", "REPORTED").contains(allergyStatement)
                    || !allergies.isEmpty() != "REPORTED".equals(allergyStatement)) {
                throw new IllegalArgumentException("Invalid context facts");
            }
        }
        public static Facts empty() {
            return new Facts(null, null, null, null, Set.of(), Set.of(), Set.of(), Set.of(), "UNPROVIDED", Set.of());
        }
    }
    enum Restriction { ALLERGY, DIET, EXCLUSION }
    record Change(String field, Object before, Object after, boolean relaxesRestriction) {}
    record Proposal(String outcome, Facts facts, List<Change> changes,
                    Set<Restriction> openRestrictions, List<String> clarifications) {}
    record Pending(UUID id, Instant expiresAt, List<Change> changes) {}
    record View(UUID id, int revision, Instant expiresAt, Facts facts, Set<Restriction> openRestrictions) {}
    record Turn(String outcome, View conversation, Pending proposal, List<String> clarifications) {}
    record Loaded(View conversation, int consentVersion) {}
    record Confirmation(UUID proposalId, Integer expectedRevision, Boolean acceptSafetyChange,
                        Boolean dropOpenRestriction) {}
}
