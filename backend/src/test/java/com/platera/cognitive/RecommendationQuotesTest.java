package com.platera.cognitive;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.platera.marketplace.domain.BasketReceiver;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class RecommendationQuotesTest {
    @Test
    void recommendationRateLimitIsScopedPerCustomerAndWindow() {
        var clock = mock(Clock.class);
        var now = Instant.parse("2027-01-10T00:00:00Z");
        when(clock.instant()).thenReturn(now);
        var quotes = new RecommendationQuotes(clock);
        var owner = UUID.randomUUID();
        for (int index = 0; index < 30; index++) assertThat(quotes.allowRequest(owner)).isTrue();
        assertThat(quotes.allowRequest(owner)).isFalse();
        assertThat(quotes.allowRequest(UUID.randomUUID())).isTrue();
        when(clock.instant()).thenReturn(now.plusSeconds(60));
        assertThat(quotes.allowRequest(owner)).isTrue();
    }

    @Test
    void quoteExpiresAtTheEarliestListingExpiryAndIsOnlyVisibleToTheOwner() {
        var clock = mock(Clock.class);
        var now = Instant.parse("2027-01-10T00:00:00Z");
        var offerExpiry = now.plusSeconds(120);
        when(clock.instant()).thenReturn(now);
        var quotes = new RecommendationQuotes(clock);
        var owner = UUID.randomUUID();
        var store = UUID.randomUUID();
        var ingredient = UUID.randomUUID();
        var listing = UUID.randomUUID();
        var snapshotId = UUID.randomUUID();
        var offer = new CognitiveSnapshot.Offer(listing, store, UUID.randomUUID(), ingredient, "Synthetic",
                "400.000", "G", "9.00", 2, offerExpiry.toString());
        var snapshot = new CognitiveSnapshot(now.toString(), "RM20 for two", List.of(), List.of(offer), List.of(), List.of());
        var candidate = new RecommendationClient.Candidate(UUID.randomUUID(), store,
                List.of(new BasketReceiver.Selection(listing, 2)), "18.00", "Synthetic", true, List.of());
        var quote = quotes.issue(owner, snapshotId, candidate, snapshot).orElseThrow();
        assertThat(quote.snapshotId()).isEqualTo(snapshotId);
        assertThat(quote.expiresAt()).isEqualTo(offerExpiry.toString());
        assertThat(quotes.find(UUID.randomUUID(), quote.id())).isEmpty();
        assertThat(quotes.find(owner, quote.id()).orElseThrow().expectedLines().getFirst().packageQuantity())
                .isEqualTo("400.000");
        when(clock.instant()).thenReturn(offerExpiry);
        assertThat(quotes.find(owner, quote.id())).isEmpty();
        assertThat(quotes.issue(owner, snapshotId, candidate, snapshot)).isEmpty();
    }
}
