package com.platera.marketplace.domain;

import com.platera.marketplace.MarketplaceProblem;
import com.platera.marketplace.catalog.CatalogReadPort;
import java.math.BigDecimal;
import java.time.Clock;
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

/** Internal Java boundary for a customer-confirmed candidate; never trusts recommendation totals or stock. */
@Service
public class BasketReceiver {
    private final CatalogReadPort catalog;
    private final Clock clock;

    public BasketReceiver(CatalogReadPort catalog, Clock clock) {
        this.catalog = catalog;
        this.clock = clock;
    }

    /** customerId comes from verified Java identity at the future controller boundary, never from a basket body. */
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public CartDraft receive(UUID customerId, Candidate candidate) {
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(candidate);
        var at = clock.instant();
        var lines = candidate.items().stream().map(selection -> {
            var listing = catalog.findListing(selection.listingId()).orElseThrow(() ->
                    conflict("LISTING_UNAVAILABLE", "A selected listing is no longer available."));
            if (!listing.storeId().equals(candidate.storeId())) {
                throw conflict("STORE_MISMATCH", "All basket lines must belong to the selected store.");
            }
            if (!listing.expiresAt().isAfter(at) || listing.availablePackages() < selection.packages()) {
                throw conflict("LISTING_UNAVAILABLE", "A selected listing is no longer available.");
            }
            return new CartDraft.Line(listing.id(), listing.storeId(), selection.packages(), listing.discountedPrice());
        }).toList();
        var quote = new CartDraft(customerId, candidate.storeId(), lines);
        if (quote.total().compareTo(candidate.total()) != 0) {
            throw conflict("PRICE_CHANGED", "Review the basket at current prices before continuing.");
        }
        return quote;
    }

    private static MarketplaceProblem conflict(String code, String detail) {
        return new MarketplaceProblem(HttpStatus.CONFLICT, code, detail);
    }

    public record Selection(UUID listingId, int packages) {
        public Selection {
            Objects.requireNonNull(listingId);
            if (packages < 1) throw new IllegalArgumentException("Packages must be positive whole counts");
        }
    }

    /** Matches recommendation storeId, items[].listingId/packages and total; text/explanations are not executable. */
    public record Candidate(UUID storeId, List<Selection> items, BigDecimal total) {
        public Candidate {
            Objects.requireNonNull(storeId);
            items = List.copyOf(items);
            total = CartDraft.money(total);
            if (items.isEmpty() || items.size() > 100
                    || items.stream().map(Selection::listingId).distinct().count() != items.size()) {
                throw new IllegalArgumentException("A basket requires 1–100 unique listing IDs");
            }
        }
    }
}
