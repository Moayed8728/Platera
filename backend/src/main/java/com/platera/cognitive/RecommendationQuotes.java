package com.platera.cognitive;

import com.platera.marketplace.domain.BasketReceiver;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.stereotype.Service;

/** Bounded, transient quote receipts for the single Java instance. */
@Service
public class RecommendationQuotes {
    private static final Duration LIFETIME = Duration.ofMinutes(10);
    private static final int MAX_QUOTES = 2048;
    private static final int MAX_PER_CUSTOMER = 32;

    private final Clock clock;
    private final Map<UUID, OwnedQuote> receipts = new LinkedHashMap<>();

    public RecommendationQuotes(Clock clock) {
        this.clock = clock;
    }

    /** Called only after the candidate has been checked against the same fresh snapshot. */
    synchronized Optional<View> issue(UUID customerId, UUID snapshotId, RecommendationClient.Candidate candidate,
                                      CognitiveSnapshot snapshot) {
        return issue(customerId, snapshotId, candidate, snapshot, 0);
    }

    synchronized Optional<View> issue(UUID customerId, UUID snapshotId, RecommendationClient.Candidate candidate,
                                      CognitiveSnapshot snapshot, int generation) {
        var ingredients = snapshot.recipes().stream().filter(recipe -> recipe.id().equals(candidate.recipeId()))
                .flatMap(recipe -> recipe.ingredients().stream()).map(CognitiveSnapshot.Amount::ingredientId)
                .collect(Collectors.toUnmodifiableSet());
        return issue(customerId, UUID.randomUUID(), 0, snapshotId, snapshot, candidate.storeId(), candidate.items(),
                candidate.total(), new FeedbackGrant(0, generation, ingredients), Instant.MAX);
    }

    synchronized Optional<View> issuePlan(UUID owner, UUID snapshotId, MealPlanStore.SavedPlan plan,
                                          CognitiveSnapshot snapshot, Instant expiry) {
        var basket = plan.selected().basket();
        if (basket == null) return Optional.empty();
        var items = basket.items().stream().map(item -> new BasketReceiver.Selection(item.listingId(), item.packages())).toList();
        return issue(owner, plan.id(), plan.version(), snapshotId, snapshot, basket.storeId(), items,
                basket.total().toPlainString(), null, expiry);
    }

    private Optional<View> issue(UUID customerId, UUID planId, int planVersion, UUID snapshotId,
                                 CognitiveSnapshot snapshot, UUID storeId, List<BasketReceiver.Selection> items,
                                 String total, FeedbackGrant feedback, Instant maximumExpiry) {
        var now = clock.instant();
        prune(now);
        var offers = snapshot.listings().stream().collect(
                Collectors.toMap(CognitiveSnapshot.Offer::id, Function.identity()));
        var expiresAt = items.stream()
                .map(item -> Instant.parse(offers.get(item.listingId()).expiresAt()))
                .reduce(maximumExpiry.isBefore(now.plus(LIFETIME)) ? maximumExpiry : now.plus(LIFETIME),
                        (first, second) -> first.isBefore(second) ? first : second);
        if (!expiresAt.isAfter(now)) return Optional.empty();
        if (!makeRoom(customerId)) return Optional.empty();
        var expected = items.stream().map(item -> {
            var offer = offers.get(item.listingId());
            return new ExpectedLine(item.listingId(), item.packages(), offer.discountedPrice(), offer.productId(),
                    offer.ingredientId(), offer.packageQuantity(), offer.packageUnit());
        }).toList();
        var lines = expected.stream().map(line -> new Line(line.listingId(), line.packages(), line.unitPrice())).toList();
        var view = new View(UUID.randomUUID(), planId, planVersion, snapshotId, expiresAt.toString(),
                storeId, lines, total);
        receipts.put(view.id(), new OwnedQuote(customerId, expiresAt, new Receipt(view, expected), feedback));
        return Optional.of(view);
    }

    /** Marketplace supplies the authenticated customer and performs fresh checks in its own transaction. */
    public synchronized Optional<Receipt> find(UUID customerId, UUID quoteId) {
        prune(clock.instant());
        var quote = receipts.get(quoteId);
        return quote != null && quote.customerId().equals(customerId) ? Optional.of(quote.receipt()) : Optional.empty();
    }

    synchronized Optional<FeedbackGrant> feedback(UUID owner, UUID recommendationId) {
        prune(clock.instant());
        return receipts.values().stream().filter(quote -> quote.feedback() != null && quote.customerId().equals(owner)
                && quote.receipt().view().planId().equals(recommendationId)).map(OwnedQuote::feedback).findFirst();
    }

    /**
     * A customer's newest quote replaces their own oldest one at their limit. When the store is full, the customer
     * holding the most quotes gives up their oldest. Someone holding no more than the caller would is never touched,
     * so many accounts cannot push out a customer's only quote; the caller then gets a match without a quote.
     */
    private boolean makeRoom(UUID customerId) {
        var held = receipts.entrySet().stream().collect(Collectors.groupingBy(entry -> entry.getValue().customerId(),
                LinkedHashMap::new, Collectors.mapping(Map.Entry::getKey, Collectors.toList())));
        var own = held.getOrDefault(customerId, List.of());
        if (own.size() >= MAX_PER_CUSTOMER) {
            receipts.remove(own.getFirst());
        } else if (receipts.size() >= MAX_QUOTES) {
            var most = held.values().stream().max(Comparator.comparingInt(List::size)).orElseThrow();
            if (most.size() > own.size() + 1) {
                receipts.remove(most.getFirst());
            } else if (!own.isEmpty()) {
                receipts.remove(own.getFirst());
            } else {
                return false;
            }
        }
        return true;
    }

    private void prune(Instant now) {
        receipts.values().removeIf(quote -> !quote.expiresAt().isAfter(now));
    }

    public record Line(UUID listingId, int packages, String unitPrice) {}
    public record View(UUID id, UUID planId, int planVersion, UUID snapshotId, String expiresAt,
                       UUID storeId, List<Line> items, String total) {}
    public record ExpectedLine(UUID listingId, int packages, String unitPrice, UUID productId, UUID ingredientId,
                               String packageQuantity, String packageUnit) {}
    public record Receipt(View view, List<ExpectedLine> expectedLines) {}
    record FeedbackGrant(int version, int generation, Set<UUID> ingredients) {}
    private record OwnedQuote(UUID customerId, Instant expiresAt, Receipt receipt, FeedbackGrant feedback) {}
}
