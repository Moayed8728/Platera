package com.platera.administration.privacy;

import com.platera.cognitive.ConversationStorage;
import java.math.BigDecimal;
import java.sql.Array;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/**
 * Conversation memory behind the V16 schema (docs/contracts/CONVERSATION_PRIVACY_CONTRACT.md).
 *
 * <p>Every write first locks the customer's memory setting, then the conversation. Writes of one customer therefore
 * happen one after another, which makes the limit of three, retries and turning memory off safe. Python is never
 * called in here, so no lock is held while it works.
 *
 * <p>A conversation that is missing, expired or somebody else's gives the same answer. Nothing is logged.
 */
@Repository
class ConversationMemoryStore implements ConversationStorage {
    static final Duration IDLE = Duration.ofMinutes(30);
    static final Duration LIFETIME = Duration.ofHours(2);
    static final Duration PROPOSAL = Duration.ofMinutes(10);

    private static final String FACTS = """
            budget = :budget, servings = :servings, days = :days, maximum_minutes = :minutes,
            required_ingredient_ids = CAST(:required AS uuid[]), excluded_ingredient_ids = CAST(:excluded AS uuid[]),
            preferred_ingredient_ids = CAST(:preferred AS uuid[]), diets = CAST(:diets AS text[]),
            allergy_statement = :statement, allergies = CAST(:allergies AS text[])
            """;

    private final JdbcClient jdbc;
    private final Clock clock;

    ConversationMemoryStore(JdbcClient jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Override
    @Transactional(readOnly = true)
    public Setting setting(UUID owner) {
        return readSetting(owner, "");
    }

    @Override
    @Transactional
    public Setting choose(UUID owner, int expectedVersion, boolean enabled) {
        jdbc.sql("INSERT INTO conversation_memory_setting (owner_id, updated_at) VALUES (?, ?) ON CONFLICT DO NOTHING")
                .params(owner, utc(now())).update();
        var current = lockSetting(owner);
        if (current.version() != expectedVersion) throw new Rejected(Reason.CONVERSATION_MEMORY_VERSION_CHANGED);
        if (current.enabled() == enabled) return current;
        // Used keys stay for their two hours: they hold no content and stop a late retry from starting again.
        jdbc.sql("DELETE FROM conversation WHERE owner_id = ?").param(owner).update();
        var next = new Setting(enabled, Math.addExact(expectedVersion, 1));
        jdbc.sql("UPDATE conversation_memory_setting SET enabled = ?, version = ?, updated_at = ? WHERE owner_id = ?")
                .params(next.enabled(), next.version(), utc(now()), owner).update();
        return next;
    }

    @Override
    @Transactional(readOnly = true)
    public Turn replayCreate(UUID owner, UUID key) {
        return replayedCreate(owner, key, now()).orElse(null);
    }

    @Override
    @Transactional
    public Turn create(UUID owner, UUID key, int consentVersion, Proposal proposed) {
        var now = now();
        var setting = lockSetting(owner);
        var replay = replayedCreate(owner, key, now);
        if (replay.isPresent()) return replay.orElseThrow();
        if (!setting.enabled() || setting.version() != consentVersion) throw new Rejected(Reason.CONSENT_REQUIRED);

        jdbc.sql("DELETE FROM conversation WHERE owner_id = ? AND expires_at <= ?").params(owner, utc(now)).update();
        var place = jdbc.sql("""
                SELECT place FROM generate_series(1, 3) AS free(place)
                WHERE place NOT IN (SELECT c.place FROM conversation c WHERE c.owner_id = ?) ORDER BY place LIMIT 1
                """).param(owner).query(Integer.class).optional()
                .orElseThrow(() -> new Rejected(Reason.CONVERSATION_LIMIT));
        var id = UUID.randomUUID();
        jdbc.sql("""
                INSERT INTO conversation (id, owner_id, place, consent_version, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """).params(id, owner, place, consentVersion, utc(now), utc(now.plus(IDLE))).update();
        remember(owner, key, "CREATE", id, null, 0, now);
        return apply(owner, active(owner, id, now, true), proposed, now);
    }

    @Override
    @Transactional(readOnly = true)
    public List<View> list(UUID owner) {
        return jdbc.sql(SELECT + " ORDER BY c.created_at, c.id").param("owner", owner).param("id", null)
                .param("now", utc(now())).query(ConversationMemoryStore::row).list().stream().map(Row::view).toList();
    }

    @Override
    @Transactional(readOnly = true)
    public View read(UUID owner, UUID id) {
        return active(owner, id, now(), false).view();
    }

    /**
     * Closes the search before Python reads the message. The higher revision names this message, so the answer to an
     * older one no longer matches. The facts are unchanged, so an app that never got an answer may send its message
     * again with the revision it knows.
     */
    @Override
    @Transactional
    public Loaded beginTurn(UUID owner, UUID id, int expectedRevision) {
        var now = now();
        var setting = consented(owner);
        var row = active(owner, id, now, true);
        if (expectedRevision < row.factsRevision() || expectedRevision > row.revision()) {
            throw new Rejected(Reason.CONVERSATION_CHANGED);
        }
        deleteProposal(id);
        jdbc.sql("UPDATE conversation SET revision = ?, unread = true, expires_at = ? WHERE id = ?")
                .params(Math.addExact(row.revision(), 1), utc(row.extended(now)), id).update();
        return new Loaded(active(owner, id, now, false).view(), setting.version());
    }

    /**
     * Saves Python's answer. When a newer message or confirmation came first, the answer is refused, but a restriction
     * it found still closes the search: a late answer may only make the conversation stricter.
     */
    @Override
    @Transactional(noRollbackFor = Rejected.class)
    public Turn saveProposal(UUID owner, UUID id, Loaded before, Proposal proposed) {
        var now = now();
        var setting = consented(owner);
        if (setting.version() != before.consentVersion()) throw new Rejected(Reason.CONSENT_REQUIRED);
        var row = active(owner, id, now, true);
        if (row.unread() && row.revision() == before.conversation().revision()) return apply(owner, row, proposed, now);

        var raised = ConversationRules.raised(before.conversation().facts(), proposed);
        if (!raised.isEmpty()) {
            open(id, union(row.open(), raised));
            if (!row.unread()) {
                deleteProposal(id);
                jdbc.sql("UPDATE conversation SET revision = revision + 1 WHERE id = ?").param(id).update();
            }
        }
        throw new Rejected(Reason.CONVERSATION_CHANGED);
    }

    @Override
    @Transactional
    public View confirm(UUID owner, UUID id, UUID key, Confirmation confirmation) {
        var now = now();
        consented(owner);
        var row = active(owner, id, now, true);
        boolean drop = Boolean.TRUE.equals(confirmation.dropOpenRestriction());
        boolean accepted = Boolean.TRUE.equals(confirmation.acceptSafetyChange());
        var operation = drop ? "DROP" : "CONFIRM";
        int next = Math.addExact(confirmation.expectedRevision(), 1);

        var used = usedKey(owner, key, now);
        if (used.isPresent()) {
            if (!used.orElseThrow().equals(new UsedKey(operation, id, confirmation.proposalId(), next))) {
                throw new Rejected(Reason.IDEMPOTENCY_CONFLICT);
            }
            if (row.revision() != next) throw new Rejected(Reason.CONVERSATION_CHANGED);
            return row.view();
        }
        if (row.revision() != confirmation.expectedRevision()) throw new Rejected(Reason.CONVERSATION_CHANGED);

        if (drop) {
            // Gives up only what was never answered. Every confirmed restriction stays.
            if (row.view().openRestrictions().isEmpty()) throw new Rejected(Reason.CONVERSATION_CHANGED);
            if (!accepted) throw new Rejected(Reason.RESTRICTION_OPEN);
            open(id, Set.of());
        } else {
            var pending = pending(id, now).filter(proposal -> proposal.id().equals(confirmation.proposalId())
                    && proposal.baseRevision() == row.revision())
                    .orElseThrow(() -> new Rejected(Reason.PROPOSAL_EXPIRED));
            if (ConversationRules.relaxes(pending.changes(row.facts())) && !accepted) {
                throw new Rejected(Reason.RESTRICTION_OPEN);
            }
            jdbc.sql("UPDATE conversation SET " + FACTS + " WHERE id = :conversation")
                    .params(parameters(pending.facts())).param("conversation", id).update();
            var open = union(row.open(), Set.of());
            open.removeAll(pending.answers());
            open(id, open);
        }
        deleteProposal(id);
        jdbc.sql("UPDATE conversation SET revision = ?, facts_revision = ?, unread = false, expires_at = ? WHERE id = ?")
                .params(next, next, utc(row.extended(now)), id).update();
        remember(owner, key, operation, id, confirmation.proposalId(), next, now);
        return active(owner, id, now, false).view();
    }

    @Override
    @Transactional
    public void delete(UUID owner, UUID id) {
        lockSetting(owner);
        if (jdbc.sql("DELETE FROM conversation WHERE owner_id = ? AND id = ? AND expires_at > ?")
                .params(owner, id, utc(now())).update() == 0) {
            throw new Rejected(Reason.CONVERSATION_NOT_FOUND);
        }
    }

    @Override
    @Transactional
    public Loaded loadForSearch(UUID owner, UUID id, int expectedRevision) {
        var now = now();
        var setting = consented(owner);
        var row = active(owner, id, now, true);
        requireSearchable(row, expectedRevision);
        jdbc.sql("UPDATE conversation SET expires_at = ? WHERE id = ?").params(utc(row.extended(now)), id).update();
        return new Loaded(active(owner, id, now, false).view(), setting.version());
    }

    @Override
    @Transactional(readOnly = true)
    public void checkBeforeAnswer(UUID owner, UUID id, Loaded before) {
        var setting = readSetting(owner, "");
        if (!setting.enabled() || setting.version() != before.consentVersion()) {
            throw new Rejected(Reason.CONSENT_REQUIRED);
        }
        requireSearchable(active(owner, id, now(), false), before.conversation().revision());
    }

    private static void requireSearchable(Row row, int expectedRevision) {
        if (row.revision() != expectedRevision) throw new Rejected(Reason.CONVERSATION_CHANGED);
        if (!row.view().openRestrictions().isEmpty()) throw new Rejected(Reason.RESTRICTION_OPEN);
    }

    /** Stores what a message proposes and which questions it leaves open. The confirmed facts do not change. */
    private Turn apply(UUID owner, Row row, Proposal proposed, Instant now) {
        var before = row.facts();
        boolean proposes = ConversationRules.proposes(before, proposed);
        // Before the first write: saveProposal commits what was written even when it refuses.
        if (proposes) requireKnownIngredients(proposed.facts());
        open(row.id(), union(row.open(), ConversationRules.raised(before, proposed)));
        jdbc.sql("UPDATE conversation SET unread = ? WHERE id = ?")
                .params(ConversationRules.mayHideRestriction(before, proposed), row.id()).update();
        Pending pending = null;
        if (proposes) {
            deleteProposal(row.id());
            jdbc.sql("""
                    INSERT INTO conversation_proposal (conversation_id, id, base_revision, answers, drops_open, expires_at,
                        budget, servings, days, maximum_minutes, required_ingredient_ids, excluded_ingredient_ids,
                        preferred_ingredient_ids, diets, allergy_statement, allergies)
                    VALUES (:conversation, :id, :revision, CAST(:answers AS text[]), :drops, :expires,
                        :budget, :servings, :days, :minutes, CAST(:required AS uuid[]), CAST(:excluded AS uuid[]),
                        CAST(:preferred AS uuid[]), CAST(:diets AS text[]), :statement, CAST(:allergies AS text[]))
                    """).params(parameters(proposed.facts())).param("conversation", row.id()).param("id", UUID.randomUUID())
                    .param("revision", row.revision())
                    .param("answers", array(ConversationRules.answered(before, proposed, row.open())))
                    .param("drops", ConversationRules.dropsOpenAllergy(before, proposed.facts(), row.open()))
                    .param("expires", utc(earlier(now.plus(PROPOSAL), row.expiresAt()))).update();
            pending = pending(row.id(), now).orElseThrow().view(before);
        }
        var outcome = pending != null ? ConversationRules.PROPOSED
                : ConversationRules.UNCHANGED.equals(proposed.outcome()) ? ConversationRules.UNCHANGED
                : ConversationRules.NEEDS_CLARIFICATION;
        return new Turn(outcome, active(owner, row.id(), now, false).view(), pending, List.copyOf(proposed.clarifications()));
    }

    /** The conversation an earlier create with this key made, as it is now. Never a new one. */
    private Optional<Turn> replayedCreate(UUID owner, UUID key, Instant now) {
        return usedKey(owner, key, now).map(used -> {
            if (!used.operation().equals("CREATE")) throw new Rejected(Reason.IDEMPOTENCY_CONFLICT);
            var row = active(owner, used.conversation(), now, false);
            var pending = pending(row.id(), now).map(proposal -> proposal.view(row.facts())).orElse(null);
            var outcome = pending != null ? ConversationRules.PROPOSED : row.view().openRestrictions().isEmpty()
                    ? ConversationRules.UNCHANGED : ConversationRules.NEEDS_CLARIFICATION;
            return new Turn(outcome, row.view(), pending, List.of());
        });
    }

    private Optional<UsedKey> usedKey(UUID owner, UUID key, Instant now) {
        return jdbc.sql("""
                SELECT operation, conversation_id, proposal_id, result_revision FROM conversation_used_key
                WHERE owner_id = ? AND idempotency_key = ? AND expires_at > ?
                """).params(owner, key, utc(now)).query((row, index) -> new UsedKey(row.getString("operation"),
                row.getObject("conversation_id", UUID.class), row.getObject("proposal_id", UUID.class),
                row.getInt("result_revision"))).optional();
    }

    private void remember(UUID owner, UUID key, String operation, UUID conversation, UUID proposal, int revision,
                          Instant now) {
        jdbc.sql("DELETE FROM conversation_used_key WHERE owner_id = ? AND expires_at <= ?")
                .params(owner, utc(now)).update();
        jdbc.sql("""
                INSERT INTO conversation_used_key
                    (owner_id, idempotency_key, operation, conversation_id, proposal_id, result_revision, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """).param(owner).param(key).param(operation).param(conversation).param(proposal).param(revision)
                .param(utc(now.plus(LIFETIME))).update();
    }

    private Setting consented(UUID owner) {
        var setting = lockSetting(owner);
        if (!setting.enabled()) throw new Rejected(Reason.CONSENT_REQUIRED);
        return setting;
    }

    private Setting lockSetting(UUID owner) {
        return readSetting(owner, " FOR UPDATE");
    }

    private Setting readSetting(UUID owner, String lock) {
        return jdbc.sql("SELECT enabled, version FROM conversation_memory_setting WHERE owner_id = ?" + lock)
                .param(owner).query((row, index) -> new Setting(row.getBoolean("enabled"), row.getInt("version")))
                .optional().orElse(new Setting(false, 0));
    }

    private static final String SELECT = """
            SELECT c.* FROM conversation c JOIN conversation_memory_setting s ON s.owner_id = c.owner_id
            WHERE c.owner_id = :owner AND (CAST(:id AS uuid) IS NULL OR c.id = :id) AND c.expires_at > :now
              AND s.enabled AND s.version = c.consent_version
            """;

    private Row active(UUID owner, UUID id, Instant now, boolean lock) {
        if (id == null) throw new Rejected(Reason.CONVERSATION_NOT_FOUND);
        return jdbc.sql(SELECT + (lock ? " FOR UPDATE OF c" : "")).param("owner", owner).param("id", id)
                .param("now", utc(now)).query(ConversationMemoryStore::row).optional()
                .orElseThrow(() -> new Rejected(Reason.CONVERSATION_NOT_FOUND));
    }

    private Optional<StoredProposal> pending(UUID conversation, Instant now) {
        return jdbc.sql("SELECT * FROM conversation_proposal WHERE conversation_id = ? AND expires_at > ?")
                .params(conversation, utc(now)).query((row, index) -> new StoredProposal(row.getObject("id", UUID.class),
                        row.getInt("base_revision"), facts(row), kinds(row.getArray("answers")),
                        row.getBoolean("drops_open"), instant(row, "expires_at"))).optional();
    }

    private void deleteProposal(UUID conversation) {
        jdbc.sql("DELETE FROM conversation_proposal WHERE conversation_id = ?").param(conversation).update();
    }

    private void open(UUID conversation, Set<Restriction> kinds) {
        jdbc.sql("UPDATE conversation SET open_restrictions = CAST(:kinds AS text[]) WHERE id = :id")
                .param("kinds", array(kinds)).param("id", conversation).update();
    }

    private void requireKnownIngredients(Facts facts) {
        var ids = new LinkedHashSet<UUID>(facts.requiredIngredientIds());
        ids.addAll(facts.excludedIngredientIds());
        ids.addAll(facts.preferredIngredientIds());
        if (jdbc.sql("SELECT count(*) FROM ingredient WHERE id = ANY (CAST(:ids AS uuid[]))").param("ids", array(ids))
                .query(Integer.class).single() != ids.size()) {
            throw new Rejected(Reason.CONVERSATION_UNAVAILABLE);
        }
    }

    private static Map<String, Object> parameters(Facts facts) {
        var values = new HashMap<String, Object>();
        values.put("budget", facts.budget() == null ? null : new BigDecimal(facts.budget()));
        values.put("servings", facts.servings());
        values.put("days", facts.days());
        values.put("minutes", facts.maximumMinutes());
        values.put("required", array(facts.requiredIngredientIds()));
        values.put("excluded", array(facts.excludedIngredientIds()));
        values.put("preferred", array(facts.preferredIngredientIds()));
        values.put("diets", array(facts.dietaryRestrictions()));
        values.put("statement", facts.allergyStatement());
        values.put("allergies", array(facts.allergies()));
        return values;
    }

    private static Row row(ResultSet row, int index) throws SQLException {
        return new Row(row.getObject("id", UUID.class), row.getInt("revision"), row.getInt("facts_revision"), facts(row),
                kinds(row.getArray("open_restrictions")), row.getBoolean("unread"), instant(row, "created_at"),
                instant(row, "expires_at"));
    }

    private static Facts facts(ResultSet row) throws SQLException {
        var budget = row.getBigDecimal("budget");
        return new Facts(budget == null ? null : budget.toPlainString(), row.getObject("servings", Integer.class),
                row.getObject("days", Integer.class), row.getObject("maximum_minutes", Integer.class),
                values(row.getArray("required_ingredient_ids"), UUID::fromString),
                values(row.getArray("excluded_ingredient_ids"), UUID::fromString),
                values(row.getArray("preferred_ingredient_ids"), UUID::fromString),
                values(row.getArray("diets"), Function.identity()), row.getString("allergy_statement"),
                values(row.getArray("allergies"), Function.identity()));
    }

    private static Set<Restriction> kinds(Array column) throws SQLException {
        return values(column, Restriction::valueOf);
    }

    private static <T> Set<T> values(Array column, Function<String, T> type) throws SQLException {
        return Arrays.stream((Object[]) column.getArray()).map(value -> type.apply(value.toString()))
                .collect(Collectors.toUnmodifiableSet());
    }

    /** Sorted, so that the order says nothing about how the customer wrote it. */
    private static String[] array(Collection<?> values) {
        return values.stream().map(Object::toString).sorted().toArray(String[]::new);
    }

    private static Set<Restriction> union(Set<Restriction> first, Set<Restriction> second) {
        var kinds = EnumSet.noneOf(Restriction.class);
        kinds.addAll(first);
        kinds.addAll(second);
        return kinds;
    }

    /** Whole microseconds, as PostgreSQL keeps them. */
    private Instant now() {
        return clock.instant().truncatedTo(ChronoUnit.MICROS);
    }

    private static Instant instant(ResultSet row, String column) throws SQLException {
        return row.getObject(column, OffsetDateTime.class).toInstant();
    }

    private static Instant earlier(Instant first, Instant second) {
        return first.isBefore(second) ? first : second;
    }

    private static OffsetDateTime utc(Instant value) {
        return value.atOffset(ZoneOffset.UTC);
    }

    private record Row(UUID id, int revision, int factsRevision, Facts facts, Set<Restriction> open, boolean unread,
                       Instant createdAt, Instant expiresAt) {
        /** Nobody knows what an unread message holds, so every kind of restriction counts as open. */
        View view() {
            var kinds = unread ? EnumSet.allOf(Restriction.class) : union(open, Set.of());
            return new View(id, revision, expiresAt, facts, Collections.unmodifiableSet(kinds));
        }

        Instant extended(Instant now) {
            return earlier(now.plus(IDLE), createdAt.plus(LIFETIME));
        }
    }

    private record StoredProposal(UUID id, int baseRevision, Facts facts, Set<Restriction> answers, boolean dropsOpen,
                                  Instant expiresAt) {
        List<Change> changes(Facts before) {
            return ConversationRules.changes(before, facts, dropsOpen);
        }

        Pending view(Facts before) {
            return new Pending(id, expiresAt, changes(before));
        }
    }

    private record UsedKey(String operation, UUID conversation, UUID proposal, int revision) {}
}
