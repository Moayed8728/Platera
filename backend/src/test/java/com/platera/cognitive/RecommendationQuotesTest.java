package com.platera.cognitive;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.platera.marketplace.domain.BasketReceiver;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.ArrayList;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class RecommendationQuotesTest {
    @Test
    void repeatedRequestsAcrossAccountsRetireOldQuotesAndKeepNewestActionable() {
        var clock = mock(Clock.class);
        var now = Instant.parse("2027-01-10T00:00:00Z");
        when(clock.instant()).thenReturn(now);
        var quotes = new RecommendationQuotes(clock);
        var store = UUID.randomUUID();
        var listing = UUID.randomUUID();
        var offer = new CognitiveSnapshot.Offer(listing, store, UUID.randomUUID(), UUID.randomUUID(), "Synthetic",
                "400", "G", "9.00", 2, now.plusSeconds(3600).toString());
        var snapshot = new CognitiveSnapshot(now.toString(), "RM20 for two", List.of(), List.of(offer), List.of(), List.of());
        var candidate = new RecommendationClient.Candidate(UUID.randomUUID(), store,
                List.of(new BasketReceiver.Selection(listing, 1)), "9.00", "Synthetic", true, List.of());
        var accounts = new ArrayList<UUID>();
        var newest = new ArrayList<RecommendationQuotes.View>();
        for (int account = 0; account < 65; account++) {
            var owner = UUID.randomUUID();
            accounts.add(owner);
            RecommendationQuotes.View first = null;
            RecommendationQuotes.View last = null;
            for (int request = 0; request < 33; request++) {
                last = quotes.issue(owner, UUID.randomUUID(), candidate, snapshot).orElseThrow();
                if (request == 0) first = last;
            }
            assertThat(quotes.find(owner, first.id())).isEmpty();
            assertThat(quotes.find(owner, last.id())).isPresent();
            assertThat(quotes.find(UUID.randomUUID(), last.id())).isEmpty();
            newest.add(last);
        }
        assertThat(quotes.find(accounts.getLast(), newest.getLast().id())).isPresent();
        when(clock.instant()).thenReturn(now.plusSeconds(600));
        for (int account = 0; account < accounts.size(); account++) {
            assertThat(quotes.find(accounts.get(account), newest.get(account).id())).isEmpty();
        }
        assertThat(quotes.issue(accounts.getFirst(), UUID.randomUUID(), candidate, snapshot)).isPresent();
    }

    @Test
    void manyOtherAccountsCannotPushOutACustomersOnlyQuote() {
        var clock = mock(Clock.class);
        var now = Instant.parse("2027-01-10T00:00:00Z");
        when(clock.instant()).thenReturn(now);
        var quotes = new RecommendationQuotes(clock);
        var store = UUID.randomUUID();
        var listing = UUID.randomUUID();
        var offer = new CognitiveSnapshot.Offer(listing, store, UUID.randomUUID(), UUID.randomUUID(), "Synthetic",
                "400", "G", "9.00", 2, now.plusSeconds(3600).toString());
        var snapshot = new CognitiveSnapshot(now.toString(), "RM20 for two", List.of(), List.of(offer), List.of(), List.of());
        var candidate = new RecommendationClient.Candidate(UUID.randomUUID(), store,
                List.of(new BasketReceiver.Selection(listing, 1)), "9.00", "Synthetic", true, List.of());
        var customer = UUID.randomUUID();
        var only = quotes.issue(customer, UUID.randomUUID(), candidate, snapshot).orElseThrow();
        for (int account = 0; account < 70; account++) {
            var owner = UUID.randomUUID();
            for (int index = 0; index < 32; index++) quotes.issue(owner, UUID.randomUUID(), candidate, snapshot);
        }
        assertThat(quotes.find(customer, only.id())).isPresent();
        // Even one quote for each of thousands of accounts stays inside the fixed capacity and evicts nobody's only one.
        for (int account = 0; account < 3000; account++) {
            quotes.issue(UUID.randomUUID(), UUID.randomUUID(), candidate, snapshot);
        }
        assertThat(quotes.find(customer, only.id())).isPresent();
        assertThat(quotes.issue(UUID.randomUUID(), UUID.randomUUID(), candidate, snapshot)).isEmpty();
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
