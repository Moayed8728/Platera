package com.platera.administration.privacy;

import com.platera.cognitive.ConversationStorage.Change;
import com.platera.cognitive.ConversationStorage.Facts;
import com.platera.cognitive.ConversationStorage.Proposal;
import com.platera.cognitive.ConversationStorage.Restriction;
import java.util.ArrayList;
import java.util.Collection;
import java.util.EnumSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

/**
 * What a message means for the customer's safety, decided from the facts before and after it. The flags in Python's
 * answer can make the result stricter, never more relaxed.
 */
final class ConversationRules {
    static final String PROPOSED = "PROPOSED";
    static final String UNCHANGED = "UNCHANGED";
    static final String NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION";
    private static final String NO_ALLERGIES = "USER_STATED_NONE";
    /** An unclear answer about only these cannot hide an allergy, a diet or something to leave out. */
    private static final Set<String> HARMLESS =
            Set.of("budget", "servings", "planning_days", "preparation_minutes");

    private ConversationRules() {}

    /** The restrictions this message raised. Each stays open until the customer answers it. */
    static Set<Restriction> raised(Facts before, Proposal proposed) {
        var kinds = EnumSet.noneOf(Restriction.class);
        kinds.addAll(proposed.openRestrictions());
        if (proposes(before, proposed)) kinds.addAll(changedKinds(before, proposed.facts()));
        return kinds;
    }

    static boolean proposes(Facts before, Proposal proposed) {
        return PROPOSED.equals(proposed.outcome()) && !proposed.facts().equals(before);
    }

    /**
     * Whether a message that was not understood may still hold a restriction nobody recognised, such as "skip
     * peanuts". It then counts as unread, and the search stays closed.
     */
    static boolean mayHideRestriction(Facts before, Proposal proposed) {
        return !proposes(before, proposed) && !UNCHANGED.equals(proposed.outcome())
                && proposed.openRestrictions().isEmpty()
                && (proposed.clarifications().isEmpty() || proposed.clarifications().stream()
                        .anyMatch(code -> !HARMLESS.contains(code.split("\\.", 2)[0])));
    }

    /** The open questions that confirming answers. One that was open already needs a change of its own kind. */
    static Set<Restriction> answered(Facts before, Proposal proposed, Set<Restriction> openBefore) {
        var kinds = EnumSet.noneOf(Restriction.class);
        kinds.addAll(raised(before, proposed));
        var untouched = EnumSet.noneOf(Restriction.class);
        untouched.addAll(openBefore);
        untouched.removeAll(changedKinds(before, proposed.facts()));
        kinds.removeAll(untouched);
        return kinds;
    }

    /** "No allergies" after an allergy that was never settled gives that allergy up, though no code disappears. */
    static boolean dropsOpenAllergy(Facts before, Facts after, Set<Restriction> openBefore) {
        return openBefore.contains(Restriction.ALLERGY) && NO_ALLERGIES.equals(after.allergyStatement())
                && !NO_ALLERGIES.equals(before.allergyStatement());
    }

    static boolean relaxes(List<Change> changes) {
        return changes.stream().anyMatch(Change::relaxesRestriction);
    }

    static List<Change> changes(Facts before, Facts after, boolean dropsOpenAllergy) {
        var changes = new ArrayList<Change>();
        add(changes, "budget", before.budget(), after.budget(), false);
        add(changes, "servings", before.servings(), after.servings(), false);
        add(changes, "days", before.days(), after.days(), false);
        add(changes, "maximumMinutes", before.maximumMinutes(), after.maximumMinutes(), false);
        addAll(changes, "requiredIngredientIds", before.requiredIngredientIds(), after.requiredIngredientIds(), false);
        addAll(changes, "excludedIngredientIds", before.excludedIngredientIds(), after.excludedIngredientIds(), true);
        addAll(changes, "preferredIngredientIds", before.preferredIngredientIds(), after.preferredIngredientIds(), false);
        addAll(changes, "dietaryRestrictions", before.dietaryRestrictions(), after.dietaryRestrictions(), true);
        add(changes, "allergyStatement", before.allergyStatement(), after.allergyStatement(), dropsOpenAllergy);
        addAll(changes, "allergies", before.allergies(), after.allergies(), true);
        return List.copyOf(changes);
    }

    private static Set<Restriction> changedKinds(Facts before, Facts after) {
        var kinds = EnumSet.noneOf(Restriction.class);
        if (!before.allergies().equals(after.allergies())
                || !before.allergyStatement().equals(after.allergyStatement())) kinds.add(Restriction.ALLERGY);
        if (!before.dietaryRestrictions().equals(after.dietaryRestrictions())) kinds.add(Restriction.DIET);
        if (!before.excludedIngredientIds().equals(after.excludedIngredientIds())) kinds.add(Restriction.EXCLUSION);
        return kinds;
    }

    private static void add(List<Change> changes, String field, Object before, Object after, boolean relaxes) {
        if (!Objects.equals(before, after)) changes.add(new Change(field, before, after, relaxes));
    }

    private static void addAll(List<Change> changes, String field, Set<?> before, Set<?> after, boolean restriction) {
        add(changes, field, sorted(before), sorted(after), restriction && !after.containsAll(before));
    }

    private static List<String> sorted(Collection<?> values) {
        return values.stream().map(Object::toString).sorted().toList();
    }
}
