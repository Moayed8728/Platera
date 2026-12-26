package com.platera.administration.access;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.platera.administration.PostgresIntegrationTest;
import com.platera.administration.privacy.PersonalizationConsent;
import com.platera.cognitive.MealPlanStore;
import com.platera.cognitive.PantryStore;
import com.platera.cognitive.PreferenceStore;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Duration;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.assertj.core.api.ThrowableAssert.ThrowingCallable;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.transaction.annotation.Transactional;

/**
 * ADR 0005 section 1 on the pantry, plan and preference storage: a second customer can neither change nor detect the
 * first customer's rows. The tables come from the owner's test schemas until V12 to V14 exist, and no endpoint uses
 * them yet, so the HTTP answers still need their own test.
 */
@Transactional
@Sql({"/pantry-storage-fixture.sql", "/meal-plan-storage-fixture.sql", "/preference-storage-fixture.sql"})
class CognitiveStorageIsolationIntegrationTest extends PostgresIntegrationTest {
    private static final UUID OWNER = UUID.fromString("10000000-0000-4000-8000-000000000101");
    private static final UUID STRANGER = UUID.fromString("10000000-0000-4000-8000-000000000103");
    private static final UUID RECIPE = UUID.fromString("60000000-0000-4000-8000-000000000001");
    private static final UUID BROCCOLI = UUID.fromString("30000000-0000-4000-8000-000000000002");

    @Autowired
    PantryStore pantry;
    @Autowired
    MealPlanStore plans;
    @Autowired
    PreferenceStore preferences;
    @Autowired
    Clock clock;

    @Test
    void pantryEntriesCannotBeChangedOrDetectedByOthers() {
        var id = pantry.create(OWNER, pantry.issueCreateCapability(OWNER), UUID.randomUUID(), food("300"));
        var key = UUID.randomUUID();
        pantry.consume(OWNER, id, key, 1, "100", true);
        var before = pantry.get(OWNER, id);

        // The same answer for a real and an invented identifier, even with the owner's own replay key.
        for (var target : List.of(id, UUID.randomUUID())) {
            refused("PANTRY_ENTRY_NOT_FOUND", () -> pantry.get(STRANGER, target));
            refused("PANTRY_ENTRY_NOT_FOUND", () -> pantry.correct(STRANGER, target, 2, food("1")));
            refused("PANTRY_ENTRY_NOT_FOUND", () -> pantry.delete(STRANGER, target, 2));
            refused("PANTRY_ENTRY_NOT_FOUND", () -> pantry.consume(STRANGER, target, key, 1, "100", true));
        }

        assertThat(pantry.get(OWNER, id)).isEqualTo(before);
        assertThat(pantry.planningSources(STRANGER, clock.instant())).isEmpty();
    }

    @Test
    void plansAndDraftsCannotBeChangedOrBorrowedByOthers() {
        var plan = plans.create(OWNER, draft());
        var proposal = plans.propose(OWNER, plan.id(), 0, draft());
        var own = plans.create(STRANGER, draft());

        for (var target : List.of(plan.id(), UUID.randomUUID())) {
            refused("MEAL_PLAN_NOT_FOUND", () -> plans.get(STRANGER, target));
            refused("MEAL_PLAN_NOT_FOUND", () -> plans.propose(STRANGER, target, 0, draft()));
            refused("MEAL_PLAN_NOT_FOUND", () -> confirm(target, proposal));
        }
        // Someone else's draft cannot be confirmed into one's own plan either.
        refused("MEAL_PLAN_DRAFT_NOT_FOUND", () -> confirm(own.id(), proposal));

        assertThat(plans.get(OWNER, plan.id())).isEqualTo(plan);
        assertThat(plans.get(STRANGER, own.id()).version()).isZero();
    }

    @Test
    void withdrawalAndResetEraseOnlyTheCallersLearning() {
        var feedback = new PreferenceStore.Feedback(UUID.randomUUID(), UUID.randomUUID(), 0,
                PreferenceStore.Kind.REJECT, null);
        for (var customer : List.of(OWNER, STRANGER)) {
            preferences.choose(customer, 0, true);
            // The same replay key in two accounts is two events.
            preferences.record(customer, feedback, 1, 0, Map.of(BROCCOLI, -1));
        }

        preferences.reset(STRANGER, 1);
        assertThat(learningRows(STRANGER)).isZero();
        assertThat(preferences.get(STRANGER).consent()).isEqualTo(new PersonalizationConsent(true, 2, false));
        preferences.choose(STRANGER, 2, false);

        assertThat(preferences.get(OWNER).consent()).isEqualTo(new PersonalizationConsent(true, 1, true));
        assertThat(preferences.get(OWNER).weights()).containsEntry(BROCCOLI, -1);
        assertThat(learningRows(OWNER)).isEqualTo(2);
    }

    @Test
    void feedbackWithoutConsentLeavesNoTrace() {
        refused("CONSENT_REQUIRED", () -> preferences.record(OWNER, new PreferenceStore.Feedback(UUID.randomUUID(),
                UUID.randomUUID(), 0, PreferenceStore.Kind.ACCEPT, null), 0, 0, Map.of(BROCCOLI, 1)));
        assertThat(learningRows(OWNER)).isZero();
        assertThat(preferences.get(OWNER).consent()).isEqualTo(PersonalizationConsent.notGiven());
    }

    private void confirm(UUID plan, MealPlanStore.Draft draft) {
        plans.confirm(STRANGER, plan, 0, draft.id(), draft.snapshotId(), true, current -> true);
    }

    private static void refused(String code, ThrowingCallable call) {
        assertThatThrownBy(call).hasMessage(code);
    }

    private int learningRows(UUID customer) {
        return jdbc.queryForObject("""
                SELECT (SELECT count(*) FROM feedback_event WHERE owner_id = ?)
                     + (SELECT count(*) FROM adaptive_preference_state WHERE owner_id = ?)
                """, Integer.class, customer, customer);
    }

    private static PantryStore.Input food(String quantity) {
        return new PantryStore.Input(BROCCOLI, quantity, PantryStore.Unit.G, null, true);
    }

    private MealPlanStore.Draft draft() {
        return new MealPlanStore.Draft(null, UUID.randomUUID(),
                clock.instant().plus(Duration.ofHours(1)).truncatedTo(ChronoUnit.SECONDS),
                new BigDecimal("20.00"), 2, new MealPlanStore.Restrictions(Set.of("peanuts"), Set.of()),
                List.of(new MealPlanStore.Meal(1, RECIPE), new MealPlanStore.Meal(2, RECIPE)), List.of());
    }
}
