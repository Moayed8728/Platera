package com.platera.cognitive;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.platera.administration.PostgresIntegrationTest;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Duration;
import java.sql.Timestamp;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.annotation.Transactional;

@Transactional
class MealPlanStorePostgresTest extends PostgresIntegrationTest {
    private static final UUID CUSTOMER = UUID.fromString("10000000-0000-4000-8000-000000000101");
    private static final UUID OTHER = UUID.fromString("10000000-0000-4000-8000-000000000103");
    private static final UUID RECIPE = UUID.fromString("60000000-0000-4000-8000-000000000001");
    private static final UUID BROCCOLI = UUID.fromString("30000000-0000-4000-8000-000000000002");
    @Autowired MealPlanStore plans;
    @Autowired Clock clock;
    @Autowired CognitiveRetention retention;

    @Test
    void retentionDeletesExpiredPlanAndEveryDependentDraft() {
        var plan = plans.create(CUSTOMER, draft("20.00"));
        plans.propose(CUSTOMER, plan.id(), 0, draft("18.00"));
        jdbc.update("UPDATE meal_plan SET expires_at = ? WHERE id = ?",
                Timestamp.from(clock.instant().minusSeconds(1)), plan.id());
        retention.expireRecords();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM meal_plan WHERE id = ?", Integer.class, plan.id())).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM meal_plan_draft WHERE plan_id = ?", Integer.class, plan.id())).isZero();
    }

    @Test
    void ownedDraftsRequireFreshExplicitConfirmationAndAdvanceVersionOnce() {
        var saved = plans.create(CUSTOMER, draft("20.00"));
        assertThat(plans.get(CUSTOMER, saved.id()).selected().id()).isEqualTo(saved.selected().id());
        assertThatThrownBy(() -> plans.get(OTHER, saved.id())).hasMessage("MEAL_PLAN_NOT_FOUND");

        var proposed = plans.propose(CUSTOMER, saved.id(), 0, draft("18.00"));
        var weakened = new MealPlanStore.Draft(null, proposed.snapshotId(), proposed.validUntil(), proposed.budget(),
                proposed.servings(), new MealPlanStore.Restrictions(Set.of(), Set.of()), proposed.meals(), proposed.allocations());
        assertThatThrownBy(() -> plans.propose(CUSTOMER, saved.id(), 0, weakened)).hasMessage("HARD_CONSTRAINT_CHANGED");
        assertThat(plans.get(CUSTOMER, saved.id()).selected().budget()).isEqualByComparingTo("20.00");
        assertThatThrownBy(() -> plans.confirm(CUSTOMER, saved.id(), 0, proposed.id(), proposed.snapshotId(), false,
                ignored -> true)).hasMessage("VALIDATION_FAILED");
        assertThatThrownBy(() -> plans.confirm(CUSTOMER, saved.id(), 0, proposed.id(), proposed.snapshotId(), true,
                ignored -> false)).hasMessage("STALE_SNAPSHOT");

        var confirmed = plans.confirm(CUSTOMER, saved.id(), 0, proposed.id(), proposed.snapshotId(), true,
                fresh -> fresh.allocations().size() == 2);
        assertThat(confirmed.version()).isEqualTo(1);
        assertThat(plans.get(CUSTOMER, saved.id()).selected().budget()).isEqualByComparingTo("18.00");
        assertThatThrownBy(() -> plans.confirm(CUSTOMER, saved.id(), 0, proposed.id(), proposed.snapshotId(), true,
                ignored -> true)).hasMessage("PLAN_VERSION_CHANGED");
    }

    private MealPlanStore.Draft draft(String budget) {
        var source = UUID.randomUUID();
        return new MealPlanStore.Draft(null, UUID.randomUUID(), clock.instant().plus(Duration.ofHours(1)),
                new BigDecimal(budget), 2, new MealPlanStore.Restrictions(Set.of("peanuts"), Set.of()),
                List.of(new MealPlanStore.Meal(1, RECIPE), new MealPlanStore.Meal(2, RECIPE)),
                List.of(allocation(1, source), allocation(2, source)));
    }

    private static MealPlanStore.Allocation allocation(int day, UUID source) {
        return new MealPlanStore.Allocation(day, MealPlanStore.Source.PANTRY, source, BROCCOLI,
                PantryStore.Unit.G, new BigDecimal("200"));
    }
}
