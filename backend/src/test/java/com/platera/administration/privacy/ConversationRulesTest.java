package com.platera.administration.privacy;

import static org.assertj.core.api.Assertions.assertThat;

import com.platera.cognitive.ConversationStorage.Change;
import com.platera.cognitive.ConversationStorage.Facts;
import com.platera.cognitive.ConversationStorage.Proposal;
import com.platera.cognitive.ConversationStorage.Restriction;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** Java decides what a change means for safety, also when Python's answer calls it harmless. */
class ConversationRulesTest {
    private static final UUID EGG = UUID.randomUUID();

    @Test
    void removingAnyRestrictionIsFlaggedWhateverPythonSays() {
        var before = facts(Set.of(EGG), Set.of("halal"), Set.of("milk", "eggs"));
        for (var after : List.of(facts(Set.of(), Set.of("halal"), Set.of("milk", "eggs")),
                facts(Set.of(EGG), Set.of(), Set.of("milk", "eggs")),
                // Swapping one code for another also removes one.
                facts(Set.of(EGG), Set.of("vegan"), Set.of("milk", "eggs")),
                facts(Set.of(EGG), Set.of("halal"), Set.of("milk", "peanuts")),
                facts(Set.of(EGG), Set.of("halal"), Set.of()))) {
            assertThat(ConversationRules.relaxes(ConversationRules.changes(before, after, false))).isTrue();
        }
        assertThat(ConversationRules.relaxes(ConversationRules.changes(Facts.empty(), before, false))).isFalse();
    }

    @Test
    void aChangedRestrictionIsOpenEvenIfPythonForgetsToSaySo() {
        var after = facts(Set.of(EGG), Set.of("halal"), Set.of("milk"));
        assertThat(ConversationRules.raised(Facts.empty(), proposed(after, Set.of())))
                .containsExactlyInAnyOrder(Restriction.values());
    }

    @Test
    void aConfirmationAnswersOnlyTheKindsItIsAbout() {
        var budget = new Facts("30.00", null, null, null, Set.of(), Set.of(), Set.of(), Set.of(), "UNPROVIDED", Set.of());
        assertThat(ConversationRules.answered(Facts.empty(), proposed(budget, Set.of()), Set.of(Restriction.ALLERGY)))
                .isEmpty();
        // Mentioned again without a change: the older question stays.
        assertThat(ConversationRules.answered(Facts.empty(), proposed(budget, Set.of(Restriction.ALLERGY)),
                Set.of(Restriction.ALLERGY))).isEmpty();
        assertThat(ConversationRules.answered(Facts.empty(), proposed(facts(Set.of(), Set.of(), Set.of("milk")),
                Set.of(Restriction.ALLERGY)), Set.of(Restriction.ALLERGY, Restriction.DIET)))
                .containsExactly(Restriction.ALLERGY);
    }

    @Test
    void sayingNoAllergiesAfterAnUnsettledAllergyNeedsItsOwnYes() {
        var none = new Facts(null, null, null, null, Set.of(), Set.of(), Set.of(), Set.of(), "USER_STATED_NONE", Set.of());
        assertThat(ConversationRules.dropsOpenAllergy(Facts.empty(), none, Set.of())).isFalse();
        assertThat(ConversationRules.dropsOpenAllergy(Facts.empty(), none, Set.of(Restriction.ALLERGY))).isTrue();
        assertThat(ConversationRules.changes(Facts.empty(), none, true))
                .containsExactly(new Change("allergyStatement", "UNPROVIDED", "USER_STATED_NONE", true));
    }

    /** "Skip peanuts" is not understood today and names no restriction. The search must stay closed. */
    @ParameterizedTest
    @CsvSource({"text.UNKNOWN, true", "dietary_requirements.UNSUPPORTED, true", "ingredients.UNKNOWN, true",
            "budget.CONFLICT, false", "servings.INVALID, false"})
    void onlyAnUnclearNumberIsHarmless(String clarification, boolean hidden) {
        assertThat(ConversationRules.mayHideRestriction(Facts.empty(), new Proposal("NEEDS_CLARIFICATION", Facts.empty(),
                List.of(), Set.of(), List.of(clarification)))).isEqualTo(hidden);
    }

    @Test
    void anUnclearAnswerWithoutAReasonIsNotTrusted() {
        assertThat(ConversationRules.mayHideRestriction(Facts.empty(),
                new Proposal("NEEDS_CLARIFICATION", Facts.empty(), List.of(), Set.of(), List.of()))).isTrue();
        assertThat(ConversationRules.mayHideRestriction(Facts.empty(),
                new Proposal("UNCHANGED", Facts.empty(), List.of(), Set.of(), List.of()))).isFalse();
    }

    private static Proposal proposed(Facts facts, Set<Restriction> open) {
        return new Proposal("PROPOSED", facts, List.of(), open, List.of());
    }

    private static Facts facts(Set<UUID> excluded, Set<String> diets, Set<String> allergies) {
        return new Facts(null, null, null, null, Set.of(), excluded, Set.of(), diets,
                allergies.isEmpty() ? "UNPROVIDED" : "REPORTED", allergies);
    }
}
