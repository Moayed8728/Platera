package com.platera.integration;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.platera.marketplace.catalog.CatalogReadPort;
import com.platera.merchant.MerchantCatalog;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class MerchantMarketplaceAdapterTest {
    final UUID store = UUID.randomUUID();
    final Instant now = Instant.parse("2027-01-10T00:00:00Z");
    final MerchantCatalog merchant = mock(MerchantCatalog.class);
    final MerchantMarketplaceAdapter adapter = new MerchantMarketplaceAdapter(merchant, Clock.fixed(now, ZoneOffset.UTC));

    MerchantCatalog.Offer offer(int id, String name, String price, int expiry) {
        return new MerchantCatalog.Offer(new UUID(0, id), store, UUID.randomUUID(), null, name,
                new BigDecimal("500"), MerchantCatalog.Unit.G, new BigDecimal("20.00"), new BigDecimal(price),
                now.plusSeconds(expiry), 4, 1, MerchantCatalog.Eligibility.AVAILABLE);
    }

    void visible() {
        when(merchant.activeStores()).thenReturn(List.of(new MerchantCatalog.Store(store, UUID.randomUUID(),
                "Synthetic store", "Johor Bahru", null, null, true)));
    }

    @Test
    void filtersAndOrdersBeforePagingWithUuidTieBreaks() {
        visible();
        when(merchant.storeOffers(store, now)).thenReturn(List.of(
                offer(3, "Rice", "5.50", 30), offer(2, "rice", "5.50", 20), offer(1, "Carrot", "2.00", 20)));
        var price = adapter.findListings(store, 1, 1, null, null, CatalogReadPort.Sort.PRICE_ASC).orElseThrow();
        assertEquals(new UUID(0, 2), price.items().getFirst().id());
        assertEquals(3, price.total());
        var expiry = adapter.findListings(store, 0, 20, null, null, CatalogReadPort.Sort.EXPIRY_ASC).orElseThrow();
        assertEquals(List.of(new UUID(0, 1), new UUID(0, 2), new UUID(0, 3)),
                expiry.items().stream().map(CatalogReadPort.Listing::id).toList());
        var filtered = adapter.findListings(store, 0, 20, " RICE ", new BigDecimal("5.50"), null).orElseThrow();
        assertEquals(List.of(new UUID(0, 2), new UUID(0, 3)), filtered.items().stream().map(CatalogReadPort.Listing::id).toList());
        assertTrue(adapter.findListings(store, Integer.MAX_VALUE, 100, null, null, null).orElseThrow().items().isEmpty());
        assertTrue(adapter.findListings(store, 0, 20, "missing", null, null).orElseThrow().items().isEmpty());
    }

    @Test
    void groupsBeforePagingAndRetainsAlternativesWithTheirOwnTerms() {
        visible();
        var early = offer(1, "Rice", "7.00", 20);
        var later = new MerchantCatalog.Offer(new UUID(0, 2), store, early.productId(), null, "Rice",
                new BigDecimal("500"), MerchantCatalog.Unit.G, new BigDecimal("20.00"), new BigDecimal("5.00"),
                now.plusSeconds(40), 9, 0, MerchantCatalog.Eligibility.AVAILABLE);
        var variant = offer(3, "Rice", "8.00", 30);
        when(merchant.storeOffers(store, now)).thenReturn(List.of(later, variant, early));
        var page = adapter.findListings(store, 0, 1, null, null, CatalogReadPort.Sort.EXPIRY_ASC).orElseThrow();
        assertEquals(2, page.total());
        assertEquals(early.listingId(), page.items().getFirst().id());
        var alternative = adapter.alternateBatches(page.items().getFirst()).getFirst();
        assertEquals(later.listingId(), alternative.id());
        assertEquals(new BigDecimal("5.00"), alternative.discountedPrice());
        assertEquals(9, alternative.availablePackages());
        var cheaper = adapter.findListings(store, 0, 1, null, new BigDecimal("5.00"), null).orElseThrow();
        assertEquals(later.listingId(), cheaper.items().getFirst().id());
    }

    @Test
    void missingOrInvisibleStoreIsNotAnEmptyExistingStore() {
        when(merchant.activeStores()).thenReturn(List.of());
        assertTrue(adapter.findListings(store, 0, 20, null, null, null).isEmpty());
        assertTrue(adapter.findPickupSlots(store).isEmpty());
        verify(merchant, never()).storeOffers(any(), any());
    }

    @Test
    void detailUsesMerchantEligibilityAndPickupExcludesFullWindows() {
        visible();
        var listing = offer(1, "Rice", "5.50", 10);
        when(merchant.offer(listing.listingId(), now)).thenReturn(Optional.of(listing));
        assertEquals(3, adapter.findListing(listing.listingId()).orElseThrow().availablePackages());
        when(merchant.pickupSlots(store, now)).thenReturn(List.of(
                new MerchantCatalog.PickupSlot(new UUID(0, 1), store, now.plusSeconds(1), now.plusSeconds(2), 2, 2),
                new MerchantCatalog.PickupSlot(new UUID(0, 2), store, now.plusSeconds(3), now.plusSeconds(4), 2, 1)));
        assertEquals(List.of(new UUID(0, 2)), adapter.findPickupSlots(store).orElseThrow().stream().map(value -> value.id()).toList());
    }
}
