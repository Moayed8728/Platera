package com.platera.cognitive;

import com.platera.administration.privacy.PersonalizationConsent;
import java.time.Clock;
import java.time.Duration;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.UUID;
import java.util.function.UnaryOperator;
import java.util.stream.Collectors;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

/** Owner-scoped consent and feedback storage behind the V14 schema boundary. */
@Repository
public class PreferenceStore {
    private final JdbcClient jdbc;
    private final Clock clock;

    public PreferenceStore(JdbcClient jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public State get(UUID owner) {
        return read(owner, false);
    }

    @Transactional
    public State choose(UUID owner, int generation, boolean enabled) {
        return change(owner, consent -> consent.choose(generation, enabled));
    }

    @Transactional
    public State reset(UUID owner, int generation) {
        return change(owner, consent -> consent.reset(generation));
    }

    @Transactional(readOnly = true)
    public boolean replayed(UUID owner, Feedback event) {
        return repeat(owner, event, OffsetDateTime.ofInstant(clock.instant(), ZoneOffset.UTC));
    }

    /**
     * Commit the result of the existing policy after the caller independently validates the
     * recommendation receipt and derives weights from the exact observed state revision.
     */
    @Transactional
    public State record(UUID owner, Feedback event, int generation, long expectedLearningRevision,
                        Map<UUID, Integer> policyWeights) {
        var current = lock(owner);
        current.consent().requireLearningAllowed();
        var now = OffsetDateTime.ofInstant(clock.instant(), ZoneOffset.UTC);
        if (generation != current.consent().version()) throw new Rejected("PREFERENCES_VERSION_CHANGED");
        if (repeat(owner, event, now)) return current;
        if (current.learningRevision() != expectedLearningRevision) throw new Rejected("PREFERENCES_VERSION_CHANGED");
        validateWeights(policyWeights);
        if (event.correction() != null) validateIngredient(event.correction());

        jdbc.sql("DELETE FROM adaptive_preference_state WHERE owner_id = ?").param(owner).update();
        policyWeights.forEach((ingredient, weight) -> {
            if (weight != 0) {
                jdbc.sql("INSERT INTO adaptive_preference_state (owner_id, ingredient_id, weight) VALUES (?, ?, ?)")
                        .params(owner, ingredient, weight).update();
            }
        });
        jdbc.sql("""
                INSERT INTO feedback_event
                    (owner_id, idempotency_key, recommendation_id, recommendation_version, kind, correction,
                     replay_until, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """).param(owner).param(event.key()).param(event.recommendation()).param(event.recommendationVersion())
                .param(event.kind().name()).param(event.correction()).param(now.plus(Duration.ofHours(24)))
                .param(now.plus(Duration.ofDays(30))).update();
        jdbc.sql("UPDATE adaptation_consent SET learning_revision = learning_revision + 1 WHERE owner_id = ?")
                .param(owner).update();
        return read(owner, false);
    }

    private boolean repeat(UUID owner, Feedback event, OffsetDateTime now) {
        var replay = jdbc.sql("""
                SELECT recommendation_id, recommendation_version, kind, correction, replay_until
                FROM feedback_event WHERE owner_id = ? AND idempotency_key = ?
                """).params(owner, event.key()).query((row, index) -> new Replay(
                new Feedback(event.key(), row.getObject("recommendation_id", UUID.class),
                        row.getInt("recommendation_version"), Kind.valueOf(row.getString("kind")),
                        row.getObject("correction", UUID.class)), row.getObject("replay_until", OffsetDateTime.class)))
                .optional();
        if (replay.isPresent()) {
            var previous = replay.orElseThrow();
            if (previous.event().equals(event) && previous.deadline().isAfter(now)) return true;
            throw new Rejected("REPLAY_CONFLICT");
        }
        return false;
    }

    private State change(UUID owner, UnaryOperator<PersonalizationConsent> update) {
        var previous = lock(owner);
        var consent = update.apply(previous.consent());
        if (consent.erasesLearningOf(previous.consent())) {
            jdbc.sql("DELETE FROM feedback_event WHERE owner_id = ?").param(owner).update();
            jdbc.sql("DELETE FROM adaptive_preference_state WHERE owner_id = ?").param(owner).update();
            jdbc.sql("""
                    UPDATE adaptation_consent SET enabled = ?, version = ?, learning_revision = 0, updated_at = ? WHERE owner_id = ?
                    """).params(consent.enabled(), consent.version(), OffsetDateTime.ofInstant(clock.instant(), ZoneOffset.UTC), owner).update();
        }
        return read(owner, false);
    }

    private State lock(UUID owner) {
        jdbc.sql("INSERT INTO adaptation_consent (owner_id) VALUES (?) ON CONFLICT DO NOTHING")
                .param(owner).update();
        return read(owner, true);
    }

    private State read(UUID owner, boolean lock) {
        var row = jdbc.sql("SELECT enabled, version, learning_revision FROM adaptation_consent WHERE owner_id = ?"
                        + (lock ? " FOR UPDATE" : ""))
                .param(owner).query((rs, index) -> new ConsentRow(rs.getBoolean("enabled"), rs.getInt("version"),
                        rs.getLong("learning_revision"))).optional();
        if (row.isEmpty()) return new State(PersonalizationConsent.notGiven(), 0, Map.of());
        var consent = row.orElseThrow();
        var weights = consent.enabled() ? jdbc.sql("""
                SELECT ingredient_id, weight FROM adaptive_preference_state WHERE owner_id = ?
                """).param(owner).query((rs, index) -> Map.entry(rs.getObject("ingredient_id", UUID.class),
                rs.getInt("weight"))).list().stream().collect(Collectors.toUnmodifiableMap(Map.Entry::getKey,
                Map.Entry::getValue)) : Map.<UUID, Integer>of();
        return new State(new PersonalizationConsent(consent.enabled(), consent.generation(), !weights.isEmpty()),
                consent.revision(), weights);
    }

    private void validateWeights(Map<UUID, Integer> weights) {
        if (weights.size() > 500 || weights.values().stream().anyMatch(weight -> weight == null || weight < -5 || weight > 5)) {
            throw new Rejected("INVALID_POLICY_RESULT");
        }
        if (!weights.isEmpty()) {
            var known = jdbc.sql("SELECT id FROM ingredient WHERE id IN (:ids)")
                    .param("ids", weights.keySet()).query(UUID.class).set();
            if (!known.equals(weights.keySet())) throw new Rejected("INVALID_POLICY_RESULT");
        }
    }

    private void validateIngredient(UUID id) {
        if (id == null || jdbc.sql("SELECT id FROM ingredient WHERE id = ?").param(id).query(UUID.class).optional().isEmpty()) {
            throw new Rejected("INVALID_POLICY_RESULT");
        }
    }

    public enum Kind { ACCEPT, REJECT, CORRECT }
    public record Feedback(UUID key, UUID recommendation, int recommendationVersion, Kind kind, UUID correction) {
        public Feedback {
            if (key == null || recommendation == null || recommendationVersion < 0 || kind == null
                    || ((kind == Kind.CORRECT) != (correction != null))) throw new Rejected("VALIDATION_FAILED");
        }
    }
    public record State(PersonalizationConsent consent, long learningRevision, Map<UUID, Integer> weights) {}
    private record ConsentRow(boolean enabled, int generation, long revision) {}
    private record Replay(Feedback event, OffsetDateTime deadline) {}

    public static final class Rejected extends RuntimeException {
        Rejected(String code) { super(code); }
    }
}
