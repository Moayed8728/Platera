package com.platera.cognitive;

import com.platera.core.config.CognitiveHttpClient;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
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
        var input = new Input(snapshot, operation, facts.catalog(), IntStream.range(0, spec.days())
                .mapToObj(day -> spec.first().plus(Duration.ofDays(day)).toString()).toList(), spec.servings(),
                cents(spec.budget()), spec.restrictions().allergies(), spec.restrictions().diets(),
                facts.lots().stream().map(Lot::from).toList(), facts.storage(),
                operation == Operation.REPAIR ? WireDraft.from(original) : null, change);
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
        if (reply.outcome() != Outcome.FEASIBLE) return new Proposal(reply.outcome(), null, reply.problems());
        try {
            var wire = reply.draft();
            var budget = change != null && change.budgetCents() != null ? BigDecimal.valueOf(change.budgetCents(), 2) : spec.budget();
            int servings = change != null && change.servings() != null ? change.servings() : spec.servings();
            var offers = index(facts.catalog().listings(), CognitiveSnapshot.Offer::id);
            var purchases = wire.items().stream().map(line -> new MealPlanStore.Purchase(line.listingId(), line.packages(),
                    new BigDecimal(offers.get(line.listingId()).discountedPrice()))).toList();
            var basket = wire.storeId() == null ? null : new MealPlanStore.Basket(wire.storeId(),
                    BigDecimal.valueOf(wire.totalCents(), 2), purchases);
            var draft = new MealPlanStore.Draft(null, snapshot, expiry, budget, servings, spec.restrictions(),
                    IntStream.range(0, wire.recipes().size())
                            .mapToObj(i -> new MealPlanStore.Meal(i + 1, wire.recipes().get(i))).toList(),
                    wire.allocations().stream().map(Use::allocation).toList(), spec.first(), basket);
            if (wire.recipes().size() != spec.days() || basket == null && (!purchases.isEmpty() || wire.totalCents() != 0)
                    || change != null && change.recipe() != null
                    && !wire.recipes().get(change.recipe().day() - 1).equals(change.recipe().recipeId())
                    || !valid(draft, facts)) throw new RecommendationClient.Failure("INVALID_RESPONSE");
            return new Proposal(reply.outcome(), draft, reply.problems());
        } catch (IllegalArgumentException | NullPointerException | MealPlanStore.Rejected failure) {
            throw new RecommendationClient.Failure("INVALID_RESPONSE");
        }
    }

    /** Recomputes quantities and prices from Java facts on proposal and again on confirmation. */
    boolean valid(MealPlanStore.Draft draft, MealPlanFacts.Facts facts) {
        if (draft.firstMealAt() == null || !draft.restrictions().allergies().isEmpty()
                || !draft.restrictions().diets().isEmpty()
                || draft.firstMealAt().isBefore(Instant.parse(facts.catalog().referenceTime()))) return false;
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
            for (var item : recipe.ingredients()) {
                var amount = allocated.remove(new Need(meal.day(), item.ingredientId(), item.unit()));
                if (amount == null || amount.multiply(BigDecimal.valueOf(recipe.baseServings())).compareTo(
                            new BigDecimal(item.quantity()).multiply(BigDecimal.valueOf(draft.servings()))) != 0) return false;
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
    record Change(Long budgetCents, Integer servings, Boolean includePantry, RecipeChoice recipe) {}
    record RecipeChoice(Integer day, UUID recipeId) {}
    record Proposal(Outcome outcome, MealPlanStore.Draft draft, List<String> problems) {}
    private record Input(UUID snapshotId, Operation operation, CognitiveSnapshot catalog, List<String> times,
                         int servings, long budgetCents, Set<String> allergies, Set<String> diets, List<Lot> pantry,
                         Map<UUID, Instant> offerStorage, WireDraft previous, Change change) {}
    private record Lot(UUID id, UUID ingredient, String unit, String quantity, String expiresAt, String storageUntil) {
        static Lot from(PantryStore.Entry entry) {
            return new Lot(entry.id(), entry.ingredient(), entry.unit().name(), entry.quantity().toPlainString(),
                    entry.expiry().toString(), entry.storageUntil() == null ? null : entry.storageUntil().toString());
        }
    }
    private record Reply(UUID snapshotId, Outcome outcome, WireDraft draft, List<String> problems) {}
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
