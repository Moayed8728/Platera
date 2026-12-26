package com.platera.cognitive;

import com.platera.marketplace.domain.BasketReceiver;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

/** Issues real quotes from current listings, so cart tests don't need the reasoning service. */
public final class TestQuotes {
    private TestQuotes() {}

    public static UUID issue(
            RecommendationQuotes quotes, JdbcTemplate jdbc, UUID customer, List<String> listings, int packages) {
        return issue(quotes, customer, listings.stream().map(id -> offer(jdbc, id, null)).toList(), packages);
    }

    /** A quote for a listing whose product has been swapped since. */
    public static UUID issueForAnotherProduct(
            RecommendationQuotes quotes, JdbcTemplate jdbc, UUID customer, String listing) {
        return issue(quotes, customer, List.of(offer(jdbc, listing, UUID.randomUUID())), 1);
    }

    private static UUID issue(
            RecommendationQuotes quotes, UUID customer, List<CognitiveSnapshot.Offer> offers, int packages) {
        var items = new ArrayList<BasketReceiver.Selection>();
        var total = BigDecimal.ZERO;
        for (var offer : offers) {
            items.add(new BasketReceiver.Selection(offer.id(), packages));
            total = total.add(new BigDecimal(offer.discountedPrice()).multiply(BigDecimal.valueOf(packages)));
        }
        var snapshot = new CognitiveSnapshot(
                Instant.now().toString(), "RM20 for two", List.of(), offers, List.of(), List.of());
        var candidate = new RecommendationClient.Candidate(UUID.randomUUID(), offers.getFirst().storeId(), items,
                total.toPlainString(), "Synthetic", true, List.of());
        return quotes.issue(customer, UUID.randomUUID(), candidate, snapshot).orElseThrow().id();
    }

    private static CognitiveSnapshot.Offer offer(JdbcTemplate jdbc, String listing, UUID otherProduct) {
        return jdbc.queryForObject("""
                SELECT l.id, l.store_id, p.id, p.ingredient_id, p.name, p.package_quantity, p.package_unit,
                       l.discounted_price, l.expires_at
                FROM listing l JOIN product p ON p.id = l.product_id WHERE l.id = ?::uuid
                """, (row, index) -> new CognitiveSnapshot.Offer(
                row.getObject(1, UUID.class), row.getObject(2, UUID.class),
                otherProduct == null ? row.getObject(3, UUID.class) : otherProduct, row.getObject(4, UUID.class),
                row.getString(5), row.getBigDecimal(6).toPlainString(), row.getString(7),
                row.getBigDecimal(8).toPlainString(), 2, row.getTimestamp(9).toInstant().toString()), listing);
    }
}
