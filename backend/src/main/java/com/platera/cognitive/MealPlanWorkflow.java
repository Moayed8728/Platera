package com.platera.cognitive;

import com.platera.core.config.CognitiveHttpClient;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Optional;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
class MealPlanWorkflow {
    private final RestClient client;

    MealPlanWorkflow(CognitiveHttpClient http) { client = http.rest(); }

    Proposal propose(UUID snapshot, Instant expiry, Operation operation, MealPlanFacts.Facts facts, Spec spec,
                     MealPlanStore.Draft original, Change change) {
        var kept = original == null ? List.<MealPlanStore.Consent>of()
                : original.consents().stream().filter(consent -> current(consent, facts.catalog())).toList();
        var input = new Input(snapshot, operation, facts.catalog(), IntStream.range(0, spec.days())
                .mapToObj(day -> spec.first().plus(Duration.ofDays(day)).toString()).toList(), spec.servings(),
                cents(spec.budget()), spec.restrictions().allergies(), spec.restrictions().diets(),
                facts.lots().stream().map(Lot::from).toList(), facts.storage(),
                original == null ? null : WireDraft.from(original),
                change == null ? null : WireChange.from(change),
                kept.stream().map(WireConsent::from).toList());
        Reply reply;
        try {
            reply = client.post().uri("/internal/v1/meal-plan-workflow").contentType(MediaType.APPLICATION_JSON)
                    .body(input).exchange((request, response) -> CognitiveRequest.privateReply(response, Reply.class));
        } catch (RestClientException failure) {
            throw new RecommendationClient.Failure("SERVICE_UNAVAILABLE");
        }
        if (reply == null || !snapshot.equals(reply.snapshotId()) || reply.outcome() == null || reply.problems() == null
                || reply.problems().size() > 20 || (reply.outcome() == Outcome.FEASIBLE) != (reply.draft() != null)) {
            throw new RecommendationClient.Failure("INVALID_RESPONSE");
        }
        var minimum = reply.minimumFeasibleCents();
        var requestedBudget = change != null && change.budgetCents() != null ? change.budgetCents() : cents(spec.budget());
        if (minimum != null && (reply.outcome() != Outcome.INFEASIBLE || !reply.problems().contains("BUDGET_EXCEEDED")
                || minimum <= requestedBudget || minimum > 999999999999L)) {
            throw new RecommendationClient.Failure("INVALID_RESPONSE");
        }
        if (reply.outcome() != Outcome.FEASIBLE) return new Proposal(reply.outcome(), null, reply.problems(), minimum);
        try {
            var wire = reply.draft();
            var budget = change != null && change.budgetCents() != null ? BigDecimal.valueOf(change.budgetCents(), 2) : spec.budget();
            int servings = change != null && change.servings() != null ? change.servings() : spec.servings();
            var offers = index(facts.catalog().listings(), CognitiveSnapshot.Offer::id);
            var purchases = wire.items().stream().map(line -> new MealPlanStore.Purchase(line.listingId(), line.packages(),
                    new BigDecimal(offers.get(line.listingId()).discountedPrice()))).toList();
            var basket = wire.storeId() == null ? null : new MealPlanStore.Basket(wire.storeId(),
                    BigDecimal.valueOf(wire.totalCents(), 2), purchases);
            var requested = change == null ? null : change.substitution();
            var allocations = wire.allocations().stream().map(Use::allocation).toList();
            var draft = new MealPlanStore.Draft(null, snapshot, expiry, budget, servings, spec.restrictions(),
                    IntStream.range(0, wire.recipes().size())
                            .mapToObj(i -> new MealPlanStore.Meal(i + 1, wire.recipes().get(i))).toList(),
                    allocations, spec.first(), basket, used(kept, requested, wire.recipes(), allocations));
            if (wire.recipes().size() != spec.days() || basket == null && (!purchases.isEmpty() || wire.totalCents() != 0)
                    || change != null && change.recipe() != null
                    && !IntStream.range(0, wire.recipes().size()).allMatch(i -> wire.recipes().get(i).equals(
                            i + 1 == change.recipe().day() ? change.recipe().recipeId() : original.meals().get(i).recipeId()))
                    || requested != null && !draft.consents().contains(requested)
                    || !valid(draft, facts)) throw new RecommendationClient.Failure("INVALID_RESPONSE");
            return new Proposal(reply.outcome(), draft, reply.problems());
        } catch (IllegalArgumentException | NullPointerException | MealPlanStore.Rejected failure) {
            throw new RecommendationClient.Failure("INVALID_RESPONSE");
        }
    }

    /** The curated rule behind a customer's choice, or empty when the catalog has no such rule for that recipe. */
    static Optional<MealPlanStore.Consent> consent(CognitiveSnapshot catalog, UUID recipe, UUID ingredient,
                                                   UUID replacement, String condition) {
        var inRecipe = catalog.recipes().stream().filter(row -> row.id().equals(recipe))
                .flatMap(row -> row.ingredients().stream()).filter(row -> row.ingredientId().equals(ingredient)).findFirst();
        return catalog.substitutions().stream().filter(rule -> rule.ingredientId().equals(ingredient)
                        && rule.replacementId().equals(replacement) && rule.condition().equals(condition)
                        && inRecipe.isPresent() && inRecipe.orElseThrow().unit().equals(rule.unit()))
                .map(rule -> new MealPlanStore.Consent(recipe, ingredient, replacement, rule.unit(),
                        new BigDecimal(rule.ratio()), rule.condition())).findFirst();
    }

    /** A confirmation counts only while the rule is exactly the one the customer saw. */
    static boolean current(MealPlanStore.Consent consent, CognitiveSnapshot catalog) {
        return consent(catalog, consent.recipeId(), consent.ingredientId(), consent.replacementId(), consent.condition())
                .filter(rule -> rule.unit().equals(consent.unit()) && rule.ratio().compareTo(consent.ratio()) == 0)
                .isPresent();
    }

    /** Only confirmations the plan really uses are saved with it. */
    private static List<MealPlanStore.Consent> used(List<MealPlanStore.Consent> kept, MealPlanStore.Consent requested,
                                                    List<UUID> recipes, List<MealPlanStore.Allocation> allocations) {
        var all = new ArrayList<>(kept);
        if (requested != null) {
            all.removeIf(old -> old.recipeId().equals(requested.recipeId())
                    && old.ingredientId().equals(requested.ingredientId()));
            all.add(requested);
        }
        return all.stream().filter(consent -> allocations.stream().anyMatch(row -> row.day() > 0
                && recipes.get(row.day() - 1).equals(consent.recipeId())
                && row.ingredientId().equals(consent.replacementId()))).toList();
    }

    /** Recomputes quantities and prices from Java facts on proposal and again on confirmation. */
    boolean valid(MealPlanStore.Draft draft, MealPlanFacts.Facts facts) {
        if (draft.firstMealAt() == null || !draft.restrictions().allergies().isEmpty()
                || !draft.restrictions().diets().isEmpty()
                || draft.firstMealAt().isBefore(Instant.parse(facts.catalog().referenceTime()))
                || draft.consents().stream().anyMatch(consent -> !current(consent, facts.catalog()))) return false;
        var last = draft.firstMealAt().plus(Duration.ofDays(draft.meals().size() - 1L));
        var sources = new HashMap<SourceKey, Supply>();
        for (var lot : facts.lots()) {
            if (lot.expiry().isAfter(last) && lot.storageUntil() != null && lot.storageUntil().isAfter(last)) {
                sources.put(new SourceKey(MealPlanStore.Source.PANTRY, lot.id()),
                        new Supply(lot.ingredient(), lot.unit().name(), lot.quantity()));
            }
        }
        if (!verifyPurchases(draft, facts, last, sources)) return false;
        var used = new HashMap<SourceKey, BigDecimal>();
        var allocated = new HashMap<Need, BigDecimal>();
        var seen = new HashSet<DailySource>();
        for (var row : draft.allocations()) {
            var key = new SourceKey(row.kind(), row.sourceId());
            var available = sources.get(key);
            if (available == null || !available.ingredient().equals(row.ingredientId())
                    || !available.unit().equals(row.unit().name()) || !seen.add(new DailySource(row.day(), key))) return false;
            used.merge(key, row.quantity(), BigDecimal::add);
            if (row.day() > 0) {
                allocated.merge(new Need(row.day(), row.ingredientId(), row.unit().name()), row.quantity(), BigDecimal::add);
            }
        }
        if (used.entrySet().stream().anyMatch(entry -> entry.getValue().compareTo(sources.get(entry.getKey()).quantity()) != 0)
                || sources.keySet().stream().anyMatch(key -> key.kind() == MealPlanStore.Source.LISTING && !used.containsKey(key))) {
            return false;
        }
        var recipes = index(facts.catalog().recipes(), CognitiveSnapshot.Recipe::id);
        for (var meal : draft.meals()) {
            var recipe = recipes.get(meal.recipeId());
            if (recipe == null) return false;
            var needed = new HashMap<Need, BigDecimal>();
            for (var item : recipe.ingredients()) {
                var need = new Need(meal.day(), item.ingredientId(), item.unit());
                var quantity = new BigDecimal(item.quantity()).multiply(BigDecimal.valueOf(draft.servings()));
                var swap = draft.consents().stream().filter(consent -> consent.recipeId().equals(recipe.id())
                        && consent.ingredientId().equals(item.ingredientId())).findFirst();
                // Without a confirmed swap only the recipe's own ingredient counts.
                if (swap.isPresent() && !allocated.containsKey(need)) {
                    need = new Need(meal.day(), swap.orElseThrow().replacementId(), item.unit());
                    quantity = quantity.multiply(swap.orElseThrow().ratio());
                }
                needed.merge(need, quantity, BigDecimal::add);
            }
            for (var need : needed.entrySet()) {
                var amount = allocated.remove(need.getKey());
                if (amount == null || amount.multiply(BigDecimal.valueOf(recipe.baseServings()))
                        .compareTo(need.getValue()) != 0) return false;
            }
        }
        return allocated.isEmpty();
    }

    private static boolean verifyPurchases(MealPlanStore.Draft draft, MealPlanFacts.Facts facts, Instant last,
                                           Map<SourceKey, Supply> sources) {
        var basket = draft.basket();
        if (basket == null) return true;
        if (basket.items().isEmpty() || basket.items().size() > 100) return false;
        var offers = index(facts.catalog().listings(), CognitiveSnapshot.Offer::id);
        var total = BigDecimal.ZERO;
        for (var item : basket.items()) {
            var offer = offers.get(item.listingId());
            var storage = facts.storage().get(item.listingId());
            if (offer == null || !basket.storeId().equals(offer.storeId()) || storage == null || !storage.isAfter(last)
                    || !Instant.parse(offer.expiresAt()).isAfter(last) || item.packages() < 1
                    || item.packages() > offer.availablePackages()
                    || item.unitPrice().compareTo(new BigDecimal(offer.discountedPrice())) != 0) return false;
            var count = BigDecimal.valueOf(item.packages());
            var supply = new Supply(offer.ingredientId(), offer.packageUnit(), new BigDecimal(offer.packageQuantity()).multiply(count));
            if (sources.putIfAbsent(new SourceKey(MealPlanStore.Source.LISTING, item.listingId()), supply) != null) return false;
            total = total.add(item.unitPrice().multiply(count));
        }
        return basket.total().compareTo(total) == 0 && total.compareTo(draft.budget()) <= 0;
    }

    private static <T> Map<UUID, T> index(List<T> values, Function<T, UUID> key) {
        return values.stream().collect(Collectors.toMap(key, Function.identity()));
    }

    static long cents(BigDecimal value) { return value.movePointRight(2).longValueExact(); }

    enum Operation { PLAN, REPAIR, ALTERNATIVES }
    enum Outcome { FEASIBLE, NEEDS_CLARIFICATION, INFEASIBLE, INCOMPLETE }
    record Spec(int days, Instant first, int servings, BigDecimal budget, MealPlanStore.Restrictions restrictions) {}
    record Change(Long budgetCents, Integer servings, Boolean includePantry, RecipeChoice recipe,
                  MealPlanStore.Consent substitution) {}
    record RecipeChoice(Integer day, UUID recipeId) {}
    record Proposal(Outcome outcome, MealPlanStore.Draft draft, List<String> problems, Long minimumFeasibleCents) {
        Proposal(Outcome outcome, MealPlanStore.Draft draft, List<String> problems) {
            this(outcome, draft, problems, null);
        }
    }
    private record Input(UUID snapshotId, Operation operation, CognitiveSnapshot catalog, List<String> times,
                         int servings, long budgetCents, Set<String> allergies, Set<String> diets, List<Lot> pantry,
                         Map<UUID, Instant> offerStorage, WireDraft previous, WireChange change,
                         List<WireConsent> consents) {}
    private record WireChange(Long budgetCents, Integer servings, Boolean includePantry, RecipeChoice recipe,
                              WireConsent substitution) {
        static WireChange from(Change change) {
            return new WireChange(change.budgetCents(), change.servings(), change.includePantry(), change.recipe(),
                    change.substitution() == null ? null : WireConsent.from(change.substitution()));
        }
    }
    private record WireConsent(UUID recipeId, UUID ingredientId, UUID replacementId, String condition, boolean confirmed) {
        static WireConsent from(MealPlanStore.Consent row) {
            return new WireConsent(row.recipeId(), row.ingredientId(), row.replacementId(), row.condition(), true);
        }
    }
    private record Lot(UUID id, UUID ingredient, String unit, String quantity, String expiresAt, String storageUntil) {
        static Lot from(PantryStore.Entry entry) {
            return new Lot(entry.id(), entry.ingredient(), entry.unit().name(), entry.quantity().toPlainString(),
                    entry.expiry().toString(), entry.storageUntil() == null ? null : entry.storageUntil().toString());
        }
    }
    private record Reply(UUID snapshotId, Outcome outcome, WireDraft draft, List<String> problems, Long minimumFeasibleCents) {}
    private record WireDraft(List<UUID> recipes, List<Use> allocations, UUID storeId, List<Line> items, long totalCents) {
        static WireDraft from(MealPlanStore.Draft draft) {
            var basket = draft.basket();
            return new WireDraft(draft.meals().stream().map(MealPlanStore.Meal::recipeId).toList(),
                    draft.allocations().stream().map(Use::from).toList(), basket == null ? null : basket.storeId(),
                    basket == null ? List.of() : basket.items().stream().map(row -> new Line(row.listingId(), row.packages())).toList(),
                    basket == null ? 0 : cents(basket.total()));
        }
    }
    private record Line(UUID listingId, int packages) {}
    private record Use(int day, MealPlanStore.Source kind, UUID sourceId, UUID ingredientId, PantryStore.Unit unit,
                       String quantity) {
        MealPlanStore.Allocation allocation() {
            return new MealPlanStore.Allocation(day, kind, sourceId, ingredientId, unit, new BigDecimal(quantity));
        }

        static Use from(MealPlanStore.Allocation row) {
            return new Use(row.day(), row.kind(), row.sourceId(), row.ingredientId(), row.unit(), row.quantity().toPlainString());
        }
    }
    private record SourceKey(MealPlanStore.Source kind, UUID id) {}
    private record Supply(UUID ingredient, String unit, BigDecimal quantity) {}
    private record Need(int day, UUID ingredient, String unit) {}
    private record DailySource(int day, SourceKey key) {}
}
