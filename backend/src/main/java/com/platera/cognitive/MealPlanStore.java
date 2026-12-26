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
        if (!confirmed) throw new Rejected("VALIDATION_FAILED");
        var header = owned(owner, plan, true);
        checkVersion(version, header.version());
        var proposed = readDraft(plan, draftId);
        var draft = proposed.draft();
        if (proposed.baseVersion() != version || !draft.snapshotId().equals(snapshotId)
                || !draft.validUntil().isAfter(clock.instant()) || !revalidate.test(draft)) {
            throw new Rejected("STALE_SNAPSHOT");
        }
        var nextVersion = Math.addExact(version, 1);
        selectDraft(plan, draft.id(), nextVersion);
        return new SavedPlan(plan, nextVersion, draft);
    }

    private Draft insert(UUID plan, int version, Draft draft) {
        var id = UUID.randomUUID();
        jdbc.sql("""
                INSERT INTO meal_plan_draft (id, plan_id, base_version, snapshot_id, valid_until, budget, servings, allergies, diets)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """).params(id, plan, version, draft.snapshotId(), utc(draft.validUntil()), draft.budget(), draft.servings(),
                encode(draft.restrictions().allergies()), encode(draft.restrictions().diets()))
                .update();
        draft.meals().forEach(meal -> jdbc.sql("INSERT INTO meal_plan_entry (draft_id, day, recipe_id) VALUES (?, ?, ?)")
                .params(id, meal.day(), meal.recipeId()).update());
        draft.allocations().forEach(row -> jdbc.sql("""
                INSERT INTO plan_allocation (draft_id, day, source_kind, source_id, ingredient_id, unit, quantity)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """).params(id, row.day(), row.kind().name(), row.sourceId(), row.ingredientId(),
                row.unit().name(), row.quantity()).update());
        return new Draft(id, draft.snapshotId(), draft.validUntil(), draft.budget(), draft.servings(),
                draft.restrictions(), draft.meals(), draft.allocations());
    }

    private Entry readDraft(UUID plan, UUID id) {
        var head = jdbc.sql("""
                SELECT base_version, snapshot_id, valid_until, budget, servings, allergies, diets
                FROM meal_plan_draft WHERE plan_id = ? AND id = ?
                """).params(plan, id).query((row, index) -> new DraftHeader(row.getInt("base_version"),
                row.getObject("snapshot_id", UUID.class), row.getObject("valid_until", OffsetDateTime.class).toInstant(),
                row.getBigDecimal("budget"), row.getInt("servings"),
                new Restrictions(decode(row.getString("allergies")), decode(row.getString("diets"))))).optional()
                .orElseThrow(() -> new Rejected("MEAL_PLAN_DRAFT_NOT_FOUND"));
        var meals = jdbc.sql("SELECT day, recipe_id FROM meal_plan_entry WHERE draft_id = ? ORDER BY day")
                .param(id).query((row, index) -> new Meal(row.getInt("day"), row.getObject("recipe_id", UUID.class))).list();
        var allocations = jdbc.sql("""
                SELECT day, source_kind, source_id, ingredient_id, unit, quantity
                FROM plan_allocation WHERE draft_id = ? ORDER BY day, source_kind, source_id, ingredient_id, unit
                """).param(id).query((row, index) -> new Allocation(row.getInt("day"), Source.valueOf(row.getString("source_kind")),
                row.getObject("source_id", UUID.class), row.getObject("ingredient_id", UUID.class),
                PantryStore.Unit.valueOf(row.getString("unit")), row.getBigDecimal("quantity"))).list();
        return new Entry(head.baseVersion(), new Draft(id, head.snapshotId(), head.validUntil(), head.budget(),
                head.servings(), head.restrictions(), meals, allocations));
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
        return value.atOffset(ZoneOffset.UTC);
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
                        Restrictions restrictions, List<Meal> meals, List<Allocation> allocations) {
        public Draft {
            meals = List.copyOf(meals);
            allocations = List.copyOf(allocations);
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
    public record SavedPlan(UUID id, int version, Draft selected) {}
    private record Entry(int baseVersion, Draft draft) {}
    private record Header(int version, UUID selected) {}
    private record DraftHeader(int baseVersion, UUID snapshotId, Instant validUntil, BigDecimal budget, int servings,
                               Restrictions restrictions) {}
    public static final class Rejected extends RuntimeException {
        Rejected(String code) { super(code); }
    }
}
