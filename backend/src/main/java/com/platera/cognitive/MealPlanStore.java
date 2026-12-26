package com.platera.cognitive;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.function.Predicate;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

/** Saved plan versioning and draft confirmation behind the V13 schema boundary. */
@Repository
public class MealPlanStore {
    private final JdbcClient jdbc;
    private final Clock clock;

    public MealPlanStore(JdbcClient jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Transactional
    public Snapshot issueSnapshot(UUID owner) {
        var snapshot = new Snapshot(UUID.randomUUID(), clock.instant().plus(Duration.ofMinutes(10)));
        jdbc.sql("INSERT INTO meal_plan_snapshot(id,owner_id,expires_at) VALUES (?,?,?)")
                .params(snapshot.id(), owner, utc(snapshot.expiry())).update();
        return snapshot;
    }

    @Transactional(readOnly = true)
    public Snapshot snapshot(UUID owner, UUID id) {
        if (id == null) throw new Rejected("VALIDATION_FAILED");
        return jdbc.sql("SELECT expires_at FROM meal_plan_snapshot WHERE owner_id = ? AND id = ? AND expires_at > ?")
                .params(owner, id, utc(clock.instant())).query((row, index) -> new Snapshot(id,
                        row.getObject("expires_at", OffsetDateTime.class).toInstant())).optional()
                .orElseThrow(() -> new Rejected("STALE_SNAPSHOT"));
    }

    @Transactional
    public SavedPlan create(UUID owner, Draft draft) {
        var now = clock.instant();
        validateExpiry(draft, now);
        var plan = UUID.randomUUID();
        jdbc.sql("INSERT INTO meal_plan (id, owner_id, version, expires_at) VALUES (?, ?, 0, ?)")
                .params(plan, owner, utc(now.plus(Duration.ofDays(30)))).update();
        var saved = insert(plan, 0, draft);
        selectDraft(plan, saved.id(), 0);
        return new SavedPlan(plan, 0, saved);
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public SavedPlan get(UUID owner, UUID plan) {
        var header = owned(owner, plan, false);
        return new SavedPlan(plan, header.version(), readDraft(plan, header.selected()).draft());
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public List<SavedPlan> list(UUID owner, int page, int size) {
        if (page < 0 || size < 1 || size > 100) throw new Rejected("VALIDATION_FAILED");
        return jdbc.sql("""
                SELECT id FROM meal_plan WHERE owner_id = ? AND expires_at > ?
                ORDER BY expires_at DESC, id LIMIT ? OFFSET ?
                """).params(owner, utc(clock.instant()), size, (long) page * size).query(UUID.class).list()
                .stream().map(id -> get(owner, id)).toList();
    }

    @Transactional
    public void delete(UUID owner, UUID plan, int version) {
        checkVersion(version, owned(owner, plan, true).version());
        jdbc.sql("DELETE FROM meal_plan WHERE id = ? AND owner_id = ?").params(plan, owner).update();
    }

    @Transactional
    public Draft propose(UUID owner, UUID plan, int expectedVersion, Draft change) {
        var header = owned(owner, plan, true);
        checkVersion(expectedVersion, header.version());
        validateExpiry(change, clock.instant());
        if (!readDraft(plan, header.selected()).draft().restrictions().equals(change.restrictions())) {
            throw new Rejected("HARD_CONSTRAINT_CHANGED");
        }
        return insert(plan, expectedVersion, change);
    }

    /** The supplied Java verifier must accept the draft against current authoritative facts. */
    @Transactional
    public SavedPlan confirm(UUID owner, UUID plan, int version, UUID draftId, UUID snapshotId, boolean confirmed,
                             Predicate<Draft> revalidate) {
        return confirm(owner, plan, version, draftId, snapshotId, confirmed, null, revalidate);
    }

    @Transactional
    public SavedPlan confirm(UUID owner, UUID plan, int version, UUID draftId, UUID snapshotId, boolean confirmed,
                             UUID replayKey, Predicate<Draft> revalidate) {
        if (!confirmed) throw new Rejected("VALIDATION_FAILED");
        var header = owned(owner, plan, true);
        if (replayKey != null) {
            var replay = jdbc.sql("""
                    SELECT draft_id, snapshot_id, base_version, expires_at FROM meal_plan_confirmation
                    WHERE plan_id = ? AND idempotency_key = ?
                    """).params(plan, replayKey).query((row, i) -> new Confirmation(
                    row.getObject("draft_id", UUID.class), row.getObject("snapshot_id", UUID.class),
                    row.getInt("base_version"), row.getObject("expires_at", OffsetDateTime.class).toInstant()))
                    .optional();
            if (replay.isPresent()) {
                var saved = replay.orElseThrow();
                if (!saved.expires().isAfter(clock.instant()) || !saved.draft().equals(draftId)
                        || !saved.snapshot().equals(snapshotId) || saved.baseVersion() != version) {
                    throw new Rejected("REPLAY_CONFLICT");
                }
                return new SavedPlan(plan, version + 1, readDraft(plan, draftId).draft());
            }
        }
        checkVersion(version, header.version());
        var proposed = readDraft(plan, draftId);
        var draft = proposed.draft();
        if (proposed.baseVersion() != version || !draft.snapshotId().equals(snapshotId)
                || !draft.validUntil().isAfter(clock.instant()) || !revalidate.test(draft)) {
            throw new Rejected("STALE_SNAPSHOT");
        }
        var nextVersion = Math.addExact(version, 1);
        selectDraft(plan, draft.id(), nextVersion);
        if (replayKey != null) {
            jdbc.sql("""
                    INSERT INTO meal_plan_confirmation(plan_id,idempotency_key,draft_id,snapshot_id,base_version,expires_at)
                    VALUES (?,?,?,?,?,?)
                    """).params(plan, replayKey, draftId, snapshotId, version, utc(clock.instant().plus(Duration.ofHours(24)))).update();
        }
        return new SavedPlan(plan, nextVersion, draft);
    }

    private Draft insert(UUID plan, int version, Draft draft) {
        var id = UUID.randomUUID();
        jdbc.sql("""
                INSERT INTO meal_plan_draft (id, plan_id, base_version, snapshot_id, valid_until, budget, servings, allergies,
                    diets, first_meal_at, store_id, total)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """).param(id).param(plan).param(version).param(draft.snapshotId()).param(utc(draft.validUntil()))
                .param(draft.budget()).param(draft.servings()).param(encode(draft.restrictions().allergies()))
                .param(encode(draft.restrictions().diets())).param(utc(draft.firstMealAt()))
                .param(draft.basket() == null ? null : draft.basket().storeId())
                .param(draft.basket() == null ? null : draft.basket().total())
                .update();
        draft.meals().forEach(meal -> jdbc.sql("INSERT INTO meal_plan_entry (draft_id, day, recipe_id) VALUES (?, ?, ?)")
                .params(id, meal.day(), meal.recipeId()).update());
        draft.allocations().forEach(row -> jdbc.sql("""
                INSERT INTO plan_allocation (draft_id, day, source_kind, source_id, ingredient_id, unit, quantity)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """).params(id, row.day(), row.kind().name(), row.sourceId(), row.ingredientId(),
                row.unit().name(), row.quantity()).update());
        if (draft.basket() != null) {
            draft.basket().items().forEach(line -> jdbc.sql("""
                    INSERT INTO meal_plan_purchase(draft_id,listing_id,packages,unit_price) VALUES (?,?,?,?)
                    """).params(id, line.listingId(), line.packages(), line.unitPrice()).update());
        }
        draft.consents().forEach(row -> jdbc.sql("""
                INSERT INTO meal_plan_substitution_consent
                    (draft_id, recipe_id, ingredient_id, replacement_id, unit, ratio, condition)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """).params(id, row.recipeId(), row.ingredientId(), row.replacementId(), row.unit(), row.ratio(),
                row.condition()).update());
        return new Draft(id, draft.snapshotId(), draft.validUntil(), draft.budget(), draft.servings(),
                draft.restrictions(), draft.meals(), draft.allocations(), draft.firstMealAt(), draft.basket(),
                draft.consents());
    }

    private Entry readDraft(UUID plan, UUID id) {
        var head = jdbc.sql("""
                SELECT base_version, snapshot_id, valid_until, budget, servings, allergies, diets, first_meal_at, store_id, total
                FROM meal_plan_draft WHERE plan_id = ? AND id = ?
                """).params(plan, id).query((row, index) -> new DraftHeader(row.getInt("base_version"),
                row.getObject("snapshot_id", UUID.class), row.getObject("valid_until", OffsetDateTime.class).toInstant(),
                row.getBigDecimal("budget"), row.getInt("servings"),
                new Restrictions(decode(row.getString("allergies")), decode(row.getString("diets"))),
                row.getObject("first_meal_at", OffsetDateTime.class), row.getObject("store_id", UUID.class),
                row.getBigDecimal("total"))).optional()
                .orElseThrow(() -> new Rejected("MEAL_PLAN_DRAFT_NOT_FOUND"));
        var meals = jdbc.sql("SELECT day, recipe_id FROM meal_plan_entry WHERE draft_id = ? ORDER BY day")
                .param(id).query((row, index) -> new Meal(row.getInt("day"), row.getObject("recipe_id", UUID.class))).list();
        var allocations = jdbc.sql("""
                SELECT day, source_kind, source_id, ingredient_id, unit, quantity
                FROM plan_allocation WHERE draft_id = ? ORDER BY day, source_kind, source_id, ingredient_id, unit
                """).param(id).query((row, index) -> new Allocation(row.getInt("day"), Source.valueOf(row.getString("source_kind")),
                row.getObject("source_id", UUID.class), row.getObject("ingredient_id", UUID.class),
                PantryStore.Unit.valueOf(row.getString("unit")), row.getBigDecimal("quantity"))).list();
        var basket = head.storeId() == null ? null : new Basket(head.storeId(), head.total(), jdbc.sql("""
                SELECT listing_id, packages, unit_price FROM meal_plan_purchase WHERE draft_id = ? ORDER BY listing_id
                """).param(id).query((row, index) -> new Purchase(row.getObject("listing_id", UUID.class),
                row.getInt("packages"), row.getBigDecimal("unit_price"))).list());
        var consents = jdbc.sql("""
                SELECT recipe_id, ingredient_id, replacement_id, unit, ratio, condition
                FROM meal_plan_substitution_consent WHERE draft_id = ? ORDER BY recipe_id, ingredient_id
                """).param(id).query((row, index) -> new Consent(row.getObject("recipe_id", UUID.class),
                row.getObject("ingredient_id", UUID.class), row.getObject("replacement_id", UUID.class),
                row.getString("unit"), row.getBigDecimal("ratio"), row.getString("condition"))).list();
        return new Entry(head.baseVersion(), new Draft(id, head.snapshotId(), head.validUntil(), head.budget(),
                head.servings(), head.restrictions(), meals, allocations,
                head.first() == null ? null : head.first().toInstant(), basket, consents));
    }

    private Header owned(UUID owner, UUID plan, boolean lock) {
        return jdbc.sql("""
                SELECT version, selected_draft_id FROM meal_plan
                WHERE owner_id = ? AND id = ? AND expires_at > ?
                """ + (lock ? " FOR UPDATE" : "")).params(owner, plan, utc(clock.instant()))
                .query((row, index) -> new Header(row.getInt("version"), row.getObject("selected_draft_id", UUID.class)))
                .optional().orElseThrow(() -> new Rejected("MEAL_PLAN_NOT_FOUND"));
    }

    private void selectDraft(UUID plan, UUID draft, int version) {
        jdbc.sql("UPDATE meal_plan SET selected_draft_id = ?, version = ? WHERE id = ?")
                .params(draft, version, plan).update();
    }

    private static void checkVersion(int expected, int current) {
        if (expected != current) throw new Rejected("PLAN_VERSION_CHANGED");
    }

    private static void validateExpiry(Draft draft, Instant now) {
        if (!draft.validUntil().isAfter(now) || draft.validUntil().isAfter(now.plus(Duration.ofHours(24)))) {
            throw new Rejected("STALE_SNAPSHOT");
        }
    }

    private static OffsetDateTime utc(Instant value) {
        return value == null ? null : value.atOffset(ZoneOffset.UTC);
    }

    private static String encode(Set<String> codes) {
        return String.join(",", codes.stream().sorted().toList());
    }

    private static Set<String> decode(String text) {
        return text.isEmpty() ? Set.of() : Set.of(text.split(","));
    }

    public enum Source { PANTRY, LISTING }
    public record Meal(int day, UUID recipeId) {}
    /** Day zero records unused quantity, positive days record meal consumption. */
    public record Allocation(int day, Source kind, UUID sourceId, UUID ingredientId,
                             PantryStore.Unit unit, BigDecimal quantity) {}
    public record Restrictions(Set<String> allergies, Set<String> diets) {
        private static final Set<String> ALLERGY_CODES = Set.of("celery", "cereals-containing-gluten", "crustaceans",
                "eggs", "fish", "lupin", "milk", "molluscs", "mustard", "peanuts", "sesame", "soy", "sulphites", "tree-nuts");
        private static final Set<String> DIET_CODES = Set.of("vegetarian", "vegan", "halal", "gluten-free", "dairy-free");

        public Restrictions {
            allergies = Set.copyOf(allergies);
            diets = Set.copyOf(diets);
            if (!ALLERGY_CODES.containsAll(allergies) || !DIET_CODES.containsAll(diets)) {
                throw new Rejected("VALIDATION_FAILED");
            }
        }
    }
    public record Draft(UUID id, UUID snapshotId, Instant validUntil, BigDecimal budget, int servings,
                        Restrictions restrictions, List<Meal> meals, List<Allocation> allocations,
                        Instant firstMealAt, Basket basket, List<Consent> consents) {
        public Draft(UUID id, UUID snapshotId, Instant validUntil, BigDecimal budget, int servings,
                     Restrictions restrictions, List<Meal> meals, List<Allocation> allocations) {
            this(id, snapshotId, validUntil, budget, servings, restrictions, meals, allocations, null, null, List.of());
        }
        public Draft {
            meals = List.copyOf(meals);
            allocations = List.copyOf(allocations);
            consents = List.copyOf(consents);
            int dayCount = meals.size();
            var days = new HashSet<Integer>();
            if (snapshotId == null || validUntil == null || restrictions == null || budget == null || budget.signum() <= 0
                    || budget.scale() > 2 || budget.compareTo(new BigDecimal("9999999999.99")) > 0
                    || servings < 1 || servings > 20 || dayCount < 2 || dayCount > 3 || allocations.size() > 400
                    || meals.stream().anyMatch(meal -> meal.recipeId() == null || meal.day() < 1
                            || meal.day() > dayCount || !days.add(meal.day()))
                    || allocations.stream().anyMatch(row -> row.day() < 0 || row.day() > dayCount
                            || row.kind() == null || row.sourceId() == null || row.ingredientId() == null
                            || row.unit() == null || row.quantity() == null || row.quantity().signum() <= 0
                            || row.quantity().scale() > 3 || row.quantity().compareTo(new BigDecimal("999999999.999")) > 0)) {
                throw new Rejected("VALIDATION_FAILED");
            }
        }
    }
    /** The exact curated rule the customer confirmed for one recipe. */
    public record Consent(UUID recipeId, UUID ingredientId, UUID replacementId, String unit, BigDecimal ratio,
                          String condition) {}
    public record Purchase(UUID listingId, int packages, BigDecimal unitPrice) {}
    public record Basket(UUID storeId, BigDecimal total, List<Purchase> items) {
        public Basket { items = List.copyOf(items); }
    }
    public record SavedPlan(UUID id, int version, Draft selected) {}
    public record Snapshot(UUID id, Instant expiry) {}
    private record Entry(int baseVersion, Draft draft) {}
    private record Header(int version, UUID selected) {}
    private record DraftHeader(int baseVersion, UUID snapshotId, Instant validUntil, BigDecimal budget, int servings,
                               Restrictions restrictions, OffsetDateTime first, UUID storeId, BigDecimal total) {}
    private record Confirmation(UUID draft, UUID snapshot, int baseVersion, Instant expires) {}
    public static final class Rejected extends RuntimeException {
        Rejected(String code) { super(code); }
    }
}
