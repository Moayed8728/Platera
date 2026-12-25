package com.platera.marketplace.domain;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.platera.marketplace.MarketplaceProblem;
import com.platera.marketplace.catalog.CatalogReadPort;
import com.platera.marketplace.catalog.PickupReadPort;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class MarketplaceFoundationsTest {
    private static final Instant NOW = Instant.parse("2027-01-10T00:00:00Z");
    private static final Clock CLOCK = Clock.fixed(NOW, ZoneOffset.UTC);
    private final UUID store = UUID.randomUUID();
    private final UUID listing = UUID.randomUUID();
    private final UUID customer = UUID.randomUUID();
    private final CatalogReadPort catalog = mock(CatalogReadPort.class);
    private final BasketReceiver receiver = new BasketReceiver(catalog, CLOCK);

    private CatalogReadPort.Listing offer(UUID storeId, int available, Instant expiry) {
        return new CatalogReadPort.Listing(listing, storeId, UUID.randomUUID(), UUID.randomUUID(), "Synthetic rice",
                new BigDecimal("8.00"), new BigDecimal("5.50"), expiry, new BigDecimal("1000"), "G", available);
    }

    private BasketReceiver.Candidate candidate(int packages, String total) {
        return new BasketReceiver.Candidate(store,
                List.of(new BasketReceiver.Selection(listing, packages)), new BigDecimal(total));
    }

    @Test
    void receivesWholePackagesAtAuthoritativePriceWithoutWritingInventory() {
        when(catalog.findListing(listing)).thenReturn(Optional.of(offer(store, 3, NOW.plusSeconds(60))));
        var cart = receiver.receive(customer, candidate(2, "11.00"));
        assertEquals(customer, cart.customerId());
        assertEquals(store, cart.storeId());
        assertEquals("MYR", cart.currency());
        assertEquals(new BigDecimal("11.00"), cart.total());
        verify(catalog).findListing(listing);
        verifyNoMoreInteractions(catalog);
        assertThrows(UnsupportedOperationException.class, () -> cart.items().clear());
    }

    @Test
    void rejectsStalePriceAndCrossStoreRecommendations() {
        when(catalog.findListing(listing)).thenReturn(Optional.of(offer(store, 3, NOW.plusSeconds(60))));
        assertEquals("PRICE_CHANGED", assertThrows(MarketplaceProblem.class,
                () -> receiver.receive(customer, candidate(1, "1.00"))).code());
        when(catalog.findListing(listing)).thenReturn(Optional.of(offer(UUID.randomUUID(), 3, NOW.plusSeconds(60))));
        assertEquals("STORE_MISMATCH", assertThrows(MarketplaceProblem.class,
                () -> receiver.receive(customer, candidate(1, "5.50"))).code());
    }

    @Test
    void rejectsMissingExpiredAndInsufficientStock() {
        when(catalog.findListing(listing)).thenReturn(Optional.empty());
        assertThrows(MarketplaceProblem.class, () -> receiver.receive(customer, candidate(1, "5.50")));
        when(catalog.findListing(listing)).thenReturn(Optional.of(offer(store, 3, NOW)));
        assertThrows(MarketplaceProblem.class, () -> receiver.receive(customer, candidate(1, "5.50")));
        when(catalog.findListing(listing)).thenReturn(Optional.of(offer(store, 1, NOW.plusSeconds(60))));
        assertThrows(MarketplaceProblem.class, () -> receiver.receive(customer, candidate(2, "11.00")));
    }

    @Test
    void boundsAndCopiesCandidateLinesAndRejectsDuplicateIds() {
        assertThrows(IllegalArgumentException.class, () -> new BasketReceiver.Selection(listing, 0));
        assertThrows(IllegalArgumentException.class, () -> new BasketReceiver.Candidate(store, List.of(), BigDecimal.ZERO));
        var line = new BasketReceiver.Selection(listing, 1);
        assertThrows(IllegalArgumentException.class, () -> new BasketReceiver.Candidate(store, List.of(line, line), BigDecimal.ONE));
        var tooMany = java.util.stream.IntStream.range(0, 101)
                .mapToObj(i -> new BasketReceiver.Selection(UUID.randomUUID(), 1)).toList();
        assertThrows(IllegalArgumentException.class, () -> new BasketReceiver.Candidate(store, tooMany, BigDecimal.ONE));
        var mutable = new ArrayList<>(List.of(line));
        var candidate = new BasketReceiver.Candidate(store, mutable, BigDecimal.ONE);
        mutable.clear();
        assertEquals(1, candidate.items().size());
    }

    @Test
    void cartEnforcesOneStoreUniqueLinesAndExactMoney() {
        var line = new CartDraft.Line(listing, store, 1, new BigDecimal("5.50"));
        assertThrows(IllegalArgumentException.class, () -> new CartDraft(customer, store, List.of(line, line)));
        assertThrows(IllegalArgumentException.class, () -> new CartDraft(customer, UUID.randomUUID(), List.of(line)));
        assertThrows(ArithmeticException.class, () -> new CartDraft.Line(listing, store, 1, new BigDecimal("1.001")));
        assertThrows(IllegalArgumentException.class, () -> new CartDraft.Line(listing, store, 0, BigDecimal.ONE));
        assertThrows(IllegalArgumentException.class, () -> new CartDraft.Line(listing, store, 2, new BigDecimal("9999999999.99")));
    }

    @Test
    void orderKeepsItsPriceSnapshotAndEnforcesTerminalStates() {
        var cart = new CartDraft(customer, store, List.of(new CartDraft.Line(listing, store, 1, new BigDecimal("5.50"))));
        var placed = new Order(UUID.randomUUID(), cart, UUID.randomUUID(), Order.Status.PLACED, NOW);
        var collected = placed.transition(Order.Status.READY_FOR_PICKUP).transition(Order.Status.COLLECTED);
        assertSame(cart, collected.cart());
        assertEquals(Order.Status.PLACED, placed.status());
        assertThrows(IllegalStateException.class, () -> collected.transition(Order.Status.CANCELLED));
        assertThrows(IllegalStateException.class, () -> placed.transition(Order.Status.COLLECTED));
        var cancelled = placed.transition(Order.Status.CANCELLED);
        assertThrows(IllegalStateException.class, () -> cancelled.transition(Order.Status.READY_FOR_PICKUP));
    }

    @Test
    void pickupBuildsMerchantHandoffButDoesNotReserveAnything() {
        var port = mock(PickupReadPort.class);
        var slot = UUID.randomUUID();
        var order = UUID.randomUUID();
        var cart = new CartDraft(customer, store, List.of(new CartDraft.Line(listing, store, 2, new BigDecimal("5.50"))));
        when(port.findPickupSlots(store)).thenReturn(Optional.of(List.of(
                new PickupReadPort.Slot(slot, store, NOW.plusSeconds(60), NOW.plusSeconds(120), 1))));
        var result = new PickupHandoff(port, CLOCK).prepare(order, cart, slot);
        assertEquals(order, result.orderId());
        assertEquals(slot, result.pickupSlotId());
        assertEquals(2, result.lines().getFirst().packages());
        assertEquals(new BigDecimal("5.50"), result.lines().getFirst().expectedPricePerPackage());
        verify(port).findPickupSlots(store);
        verifyNoMoreInteractions(port);
    }

    @Test
    void pickupRejectsMissingWrongStoreFullAndStartedWindows() {
        var port = mock(PickupReadPort.class);
        var slot = UUID.randomUUID();
        var cart = new CartDraft(customer, store, List.of(new CartDraft.Line(listing, store, 1, BigDecimal.ONE)));
        var handoff = new PickupHandoff(port, CLOCK);
        when(port.findPickupSlots(store)).thenReturn(Optional.empty());
        assertThrows(MarketplaceProblem.class, () -> handoff.prepare(UUID.randomUUID(), cart, slot));
        for (var invalid : List.of(
                new PickupReadPort.Slot(slot, UUID.randomUUID(), NOW.plusSeconds(1), NOW.plusSeconds(2), 1),
                new PickupReadPort.Slot(slot, store, NOW.plusSeconds(1), NOW.plusSeconds(2), 0),
                new PickupReadPort.Slot(slot, store, NOW, NOW.plusSeconds(2), 1))) {
            when(port.findPickupSlots(store)).thenReturn(Optional.of(List.of(invalid)));
            assertEquals("PICKUP_UNAVAILABLE", assertThrows(MarketplaceProblem.class,
                    () -> handoff.prepare(UUID.randomUUID(), cart, slot)).code());
        }
    }
}
