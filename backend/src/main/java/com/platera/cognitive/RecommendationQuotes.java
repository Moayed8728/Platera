package com.platera.cognitive;

import com.platera.marketplace.domain.BasketReceiver;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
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
    private static final int MAX_REQUESTS_PER_MINUTE = 30;
    private static final int MAX_REQUEST_WINDOWS = 4096;

    private final Clock clock;
    private final Map<UUID, OwnedQuote> receipts = new LinkedHashMap<>();
    private final Map<UUID, RequestWindow> requests = new LinkedHashMap<>();

    public RecommendationQuotes(Clock clock) {
        this.clock = clock;
    }

    synchronized boolean allowRequest(UUID owner) {
        var now = clock.instant();
        requests.values().removeIf(window -> !window.expiresAt().isAfter(now));
        var window = requests.get(owner);
        if (window == null) {
            if (requests.size() >= MAX_REQUEST_WINDOWS) return false;
            requests.put(owner, new RequestWindow(now.plusSeconds(60), 1));
        } else {
            if (window.count() >= MAX_REQUESTS_PER_MINUTE) return false;
            requests.put(owner, new RequestWindow(window.expiresAt(), window.count() + 1));
        }
        return true;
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
        var owned = receipts.entrySet().stream().filter(entry -> entry.getValue().customerId().equals(customerId))
                .map(Map.Entry::getKey).toList();
        if (owned.size() >= MAX_PER_CUSTOMER) receipts.remove(owned.getFirst());
        if (receipts.size() >= MAX_QUOTES) receipts.remove(receipts.keySet().iterator().next());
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
    private record RequestWindow(Instant expiresAt, int count) {}
}
