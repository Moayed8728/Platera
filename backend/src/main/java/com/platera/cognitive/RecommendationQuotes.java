package com.platera.cognitive;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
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
    private final Map<UUID, OwnedQuote> receipts = new HashMap<>();

    public RecommendationQuotes(Clock clock) {
        this.clock = clock;
    }

    /** Called only after the candidate has been checked against the same fresh snapshot. */
    synchronized Optional<View> issue(UUID customerId, UUID snapshotId, RecommendationClient.Candidate candidate,
                                      CognitiveSnapshot snapshot) {
        var now = clock.instant();
        prune(now);
        if (receipts.size() >= MAX_QUOTES
                || receipts.values().stream().filter(quote -> quote.customerId().equals(customerId)).count()
                    >= MAX_PER_CUSTOMER) {
            return Optional.empty();
        }
        var offers = snapshot.listings().stream().collect(
                Collectors.toMap(CognitiveSnapshot.Offer::id, Function.identity()));
        var expiresAt = candidate.items().stream()
                .map(item -> Instant.parse(offers.get(item.listingId()).expiresAt()))
                .filter(expiry -> expiry.isBefore(now.plus(LIFETIME)))
                .min(Instant::compareTo).orElse(now.plus(LIFETIME));
        if (!expiresAt.isAfter(now)) return Optional.empty();
        var expected = candidate.items().stream().map(item -> {
            var offer = offers.get(item.listingId());
            return new ExpectedLine(item.listingId(), item.packages(), offer.discountedPrice(), offer.productId(),
                    offer.ingredientId(), offer.packageQuantity(), offer.packageUnit());
        }).toList();
        var lines = expected.stream().map(line -> new Line(line.listingId(), line.packages(), line.unitPrice())).toList();
        var view = new View(UUID.randomUUID(), UUID.randomUUID(), 0, snapshotId, expiresAt.toString(),
                candidate.storeId(), lines, candidate.total());
        receipts.put(view.id(), new OwnedQuote(customerId, expiresAt, new Receipt(view, expected)));
        return Optional.of(view);
    }

    /** Marketplace supplies the authenticated customer and performs fresh checks in its own transaction. */
    public synchronized Optional<Receipt> find(UUID customerId, UUID quoteId) {
        prune(clock.instant());
        var quote = receipts.get(quoteId);
        return quote != null && quote.customerId().equals(customerId) ? Optional.of(quote.receipt()) : Optional.empty();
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
    private record OwnedQuote(UUID customerId, Instant expiresAt, Receipt receipt) {}
}
