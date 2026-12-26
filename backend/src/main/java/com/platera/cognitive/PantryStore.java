package com.platera.cognitive;

import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.annotation.Isolation;

/** Owner-scoped pantry transactions. Provider activation requires the V12 schema. */
@Repository
public class PantryStore {
    private static final Duration REPLAY_WINDOW = Duration.ofHours(24);
    private static final String FIELDS = "id, ingredient_id, quantity, unit, expires_at, storage_until, last_confirmed_at, version";
    private static final Pattern QUANTITY = Pattern.compile("(0|[1-9][0-9]{0,8})(\\.[0-9]{1,3})?");
    private final JdbcClient jdbc;
    private final Clock clock;

    public PantryStore(JdbcClient jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Transactional
    public UUID issueCreateCapability(UUID owner) {
        var id = UUID.randomUUID();
        jdbc.sql("INSERT INTO pantry_create_capability (id, owner_id, expires_at) VALUES (?, ?, ?)")
                .params(id, owner, utc(clock.instant().plus(REPLAY_WINDOW))).update();
        return id;
    }

    /** The capability is the initial lot identity and cannot create a second lot. */
    @Transactional
    public UUID create(UUID owner, UUID capability, UUID key, Input input) {
        return createReceipt(owner, capability, key, input).id();
    }

    @Transactional
    public Entry createReceipt(UUID owner, UUID capability, UUID key, Input input) {
        Objects.requireNonNull(key);
        jdbc.sql("SELECT id FROM app_user WHERE id = ? FOR UPDATE").param(owner).query(UUID.class).single();
        var pending = jdbc.sql("""
                SELECT expires_at, consumed_key, command, created_at FROM pantry_create_capability
                WHERE id = ? AND owner_id = ? FOR UPDATE
                """).params(capability, owner).query((row, index) -> new Capability(
                instant(row, "expires_at"), row.getObject("consumed_key", UUID.class), row.getString("command"),
                instant(row, "created_at")))
                .optional().orElseThrow(() -> new Rejected("PANTRY_CAPABILITY_NOT_FOUND"));
        var now = clock.instant().truncatedTo(ChronoUnit.MICROS);
        if (!pending.expiry().isAfter(now)) throw new Rejected("PANTRY_CAPABILITY_NOT_FOUND");
        String command = input.ingredient() + "|" + input.amount().toPlainString() + "|" + input.unit()
                + "|" + input.expiry() + "|" + input.storageUntil();
        if (pending.consumedKey() != null) {
            if (pending.consumedKey().equals(key) && pending.command().equals(command)) {
                return initialEntry(capability, input, pending.createdAt());
            }
            throw new Rejected("IDEMPOTENCY_CONFLICT");
        }
        if (jdbc.sql("""
                SELECT id FROM pantry_create_capability WHERE owner_id = ? AND consumed_key = ? AND expires_at > ?
                """).params(owner, key, utc(now)).query(UUID.class).optional().isPresent()) {
            throw new Rejected("IDEMPOTENCY_CONFLICT");
        }
        validateIngredient(input.ingredient());
        jdbc.sql("""
                UPDATE pantry_create_capability SET consumed_key = ?, command = ?, created_at = ? WHERE id = ?
                """).params(key, command, utc(now), capability).update();
        jdbc.sql("""
                INSERT INTO pantry_entry (id, owner_id, ingredient_id, quantity, unit, expires_at, storage_until, last_confirmed_at, version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                """).param(capability).param(owner).param(input.ingredient()).param(input.amount())
                .param(input.unit().name()).param(utc(input.expiry())).param(utc(input.storageUntil())).param(utc(now)).update();
        return initialEntry(capability, input, now);
    }

    private static Entry initialEntry(UUID id, Input input, Instant at) {
        return new Entry(id, input.ingredient(), input.amount(), input.unit(), input.expiry(), at, 1, input.storageUntil());
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Page page(UUID owner, int page, int size) {
        var entries = list(owner, page, size);
        var total = jdbc.sql("SELECT count(*) FROM pantry_entry WHERE owner_id = ? AND quantity > 0")
                .param(owner).query(Long.class).single();
        return new Page(entries, total);
    }

    @Transactional(readOnly = true)
    public List<Entry> list(UUID owner, int page, int size) {
        if (page < 0 || size < 1 || size > 100) throw new Rejected("VALIDATION_FAILED");
        return jdbc.sql("SELECT " + FIELDS + """
                  FROM pantry_entry WHERE owner_id = ? AND quantity > 0
                ORDER BY ingredient_id, id LIMIT ? OFFSET ?
                """).params(owner, size, (long) page * size).query(PantryStore::entry).list();
    }

    @Transactional(readOnly = true)
    public Entry get(UUID owner, UUID id) {
        return select(owner, id, false);
    }

    /** Known-expiry lots only. The planner still requires authoritative storage evidence. */
    @Transactional(readOnly = true)
    public List<Entry> planningSources(UUID owner, Instant at) {
        var sources = jdbc.sql("SELECT " + FIELDS + """
                  FROM pantry_entry WHERE owner_id = ? AND quantity > 0 AND expires_at > ?
                    AND last_confirmed_at > ?
                ORDER BY ingredient_id, id LIMIT 101
                """).params(owner, utc(at), utc(at.minus(Duration.ofDays(90)))).query(PantryStore::entry).list();
        if (sources.size() > 100) throw new Rejected("PANTRY_SNAPSHOT_TOO_LARGE");
        return sources;
    }

    @Transactional
    public Entry correct(UUID owner, UUID id, int expectedVersion, Input input) {
        var previous = select(owner, id, true);
        checkVersion(previous, expectedVersion);
        validateIngredient(input.ingredient());
        jdbc.sql("""
                UPDATE pantry_entry SET ingredient_id = ?, quantity = ?, unit = ?, expires_at = ?, storage_until = ?,
                    last_confirmed_at = ?, version = version + 1 WHERE owner_id = ? AND id = ?
                """).param(input.ingredient()).param(input.amount()).param(input.unit().name())
                .param(utc(input.expiry())).param(utc(input.storageUntil())).param(utc(clock.instant())).param(owner).param(id).update();
        return select(owner, id, false);
    }

    @Transactional
    public void delete(UUID owner, UUID id, int expectedVersion) {
        checkVersion(select(owner, id, true), expectedVersion);
        jdbc.sql("DELETE FROM pantry_entry WHERE owner_id = ? AND id = ?").params(owner, id).update();
        jdbc.sql("DELETE FROM pantry_create_capability WHERE owner_id = ? AND id = ?").params(owner, id).update();
    }

    @Transactional
    public Consumption consume(UUID owner, UUID id, UUID key, int expectedVersion, String quantity, boolean confirmed) {
        if (!confirmed) throw new Rejected("VALIDATION_FAILED");
        var amount = amount(quantity);
        var row = select(owner, id, true);
        var now = clock.instant();
        var replay = jdbc.sql("""
                SELECT event_id, expected_version, amount, result_version, remaining_quantity, expires_at
                FROM pantry_consumption_receipt WHERE owner_id = ? AND entry_id = ? AND idempotency_key = ?
                """).params(owner, id, key).query((result, index) -> new Replay(
                result.getInt("expected_version"), result.getBigDecimal("amount"), instant(result, "expires_at"),
                new Consumption(result.getObject("event_id", UUID.class), id, result.getInt("result_version"),
                        result.getBigDecimal("remaining_quantity")))).optional();
        if (replay.isPresent()) {
            var previous = replay.orElseThrow();
            if (previous.expiry().isAfter(now) && previous.expectedVersion() == expectedVersion
                    && previous.amount().compareTo(amount) == 0) return previous.result();
            throw new Rejected("IDEMPOTENCY_CONFLICT");
        }
        checkVersion(row, expectedVersion);
        var remaining = row.quantity().subtract(amount);
        if (remaining.signum() < 0) throw new Rejected("PANTRY_INSUFFICIENT_QUANTITY");
        var result = new Consumption(UUID.randomUUID(), id, Math.addExact(row.version(), 1), remaining);
        jdbc.sql("UPDATE pantry_entry SET quantity = ?, version = ?, last_confirmed_at = ? WHERE owner_id = ? AND id = ?")
                .params(remaining, result.version(), utc(now), owner, id).update();
        jdbc.sql("""
                INSERT INTO pantry_consumption_receipt
                    (event_id, owner_id, entry_id, idempotency_key, expected_version, amount,
                     result_version, remaining_quantity, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """).params(result.eventId(), owner, id, key, expectedVersion, amount, result.version(), remaining,
                utc(now.plus(REPLAY_WINDOW))).update();
        return result;
    }

    private Entry select(UUID owner, UUID id, boolean lock) {
        return jdbc.sql("SELECT " + FIELDS + " FROM pantry_entry WHERE owner_id = ? AND id = ?" + (lock ? " FOR UPDATE" : ""))
                .params(owner, id).query(PantryStore::entry).optional()
                .orElseThrow(() -> new Rejected("PANTRY_ENTRY_NOT_FOUND"));
    }

    private void validateIngredient(UUID ingredient) {
        if (jdbc.sql("SELECT id FROM ingredient WHERE id = ?").param(ingredient).query(UUID.class).optional().isEmpty()) {
            throw new Rejected("VALIDATION_FAILED");
        }
    }

    private static void checkVersion(Entry entry, int version) {
        if (entry.version() != version) throw new Rejected("PANTRY_VERSION_CHANGED");
    }

    private static Entry entry(ResultSet row, int index) throws SQLException {
        return new Entry(row.getObject("id", UUID.class), row.getObject("ingredient_id", UUID.class),
                row.getBigDecimal("quantity"), Unit.valueOf(row.getString("unit")), instant(row, "expires_at"),
                instant(row, "last_confirmed_at"), row.getInt("version"), instant(row, "storage_until"));
    }

    private static BigDecimal amount(String text) {
        if (text == null || !QUANTITY.matcher(text).matches()) throw new Rejected("VALIDATION_FAILED");
        var amount = new BigDecimal(text);
        if (amount.signum() <= 0) throw new Rejected("VALIDATION_FAILED");
        return amount.stripTrailingZeros();
    }

    private static OffsetDateTime utc(Instant instant) {
        return instant == null ? null : instant.atOffset(ZoneOffset.UTC);
    }

    private static Instant instant(ResultSet row, String key) throws SQLException {
        var value = row.getObject(key, OffsetDateTime.class);
        return value == null ? null : value.toInstant();
    }

    public enum Unit { G, ML, EACH }
    public record Input(UUID ingredient, String quantity, Unit unit, Instant expiry, boolean confirmed, Instant storageUntil) {
        public Input(UUID ingredient, String quantity, Unit unit, Instant expiry, boolean confirmed) {
            this(ingredient, quantity, unit, expiry, confirmed, null);
        }
        public Input {
            if (ingredient == null || unit == null || !confirmed || (storageUntil != null
                    && (expiry == null || storageUntil.isAfter(expiry)))) throw new Rejected("VALIDATION_FAILED");
            PantryStore.amount(quantity);
        }

        BigDecimal amount() {
            return PantryStore.amount(quantity);
        }
    }
    public record Entry(UUID id, UUID ingredient, BigDecimal quantity, Unit unit, Instant expiry, Instant updatedAt,
                        int version, Instant storageUntil) {}
    public record Consumption(UUID eventId, UUID entryId, int version, BigDecimal remaining) {}
    public record Page(List<Entry> entries, long total) {}
    private record Capability(Instant expiry, UUID consumedKey, String command, Instant createdAt) {}
    private record Replay(int expectedVersion, BigDecimal amount, Instant expiry, Consumption result) {}

    public static final class Rejected extends RuntimeException {
        Rejected(String code) {
            super(Objects.requireNonNull(code));
        }
    }
}
