package com.platera.merchant.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PickupCapacityTest {
    @Test
    void rejectsInvalidCapacityAndReservationCounts() {
        assertThrows(IllegalArgumentException.class, () -> new PickupCapacity(0, 0));
        assertThrows(IllegalArgumentException.class, () -> new PickupCapacity(-1, 0));
        assertThrows(IllegalArgumentException.class, () -> new PickupCapacity(2, -1));
        assertThrows(IllegalArgumentException.class, () -> new PickupCapacity(2, 3));
    }

    @Test
    void aBookingConsumesOneCapacityPlaceAndRejectsOverbooking() {
        var initial = new PickupCapacity(2, 1);
        var full = initial.reserve();
        assertEquals(new PickupCapacity(2, 2), full);
        assertEquals(0, full.remaining());
        assertEquals(1, initial.remaining());
        assertThrows(IllegalArgumentException.class, full::reserve);
    }

    @Test
    void cancellationRestoresOnePlaceAndCannotReleaseAnEmptySlot() {
        var initial = new PickupCapacity(2, 1);
        assertEquals(initial, initial.reserve().release());
        assertEquals(new PickupCapacity(2, 0), initial.release());
        assertThrows(IllegalArgumentException.class, () -> new PickupCapacity(2, 0).release());
    }

    @Test
    void resizingPreservesBookingsAndRejectsDisplacement() {
        var initial = new PickupCapacity(5, 3);
        assertEquals(new PickupCapacity(3, 3), initial.resize(3));
        assertEquals(new PickupCapacity(8, 3), initial.resize(8));
        assertThrows(IllegalArgumentException.class, () -> initial.resize(2));
        assertThrows(IllegalArgumentException.class, () -> initial.resize(0));
        assertThrows(IllegalArgumentException.class, () -> initial.resize(-1));
        assertEquals(new PickupCapacity(5, 3), initial);
    }

    @Test
    void integerBoundariesCannotWrapCapacity() {
        var lastPlace = new PickupCapacity(Integer.MAX_VALUE, Integer.MAX_VALUE - 1);
        assertEquals(new PickupCapacity(Integer.MAX_VALUE, Integer.MAX_VALUE), lastPlace.reserve());
        assertThrows(IllegalArgumentException.class, () -> lastPlace.reserve().reserve());
    }

    @Test
    void exhaustiveSmallCapacitiesConserveBookingsThroughReservationAndCancellation() {
        for (int capacity = 1; capacity <= 20; capacity++) {
            for (int held = 0; held < capacity; held++) {
                var initial = new PickupCapacity(capacity, held);
                assertEquals(initial, initial.reserve().release());
                assertEquals(initial.remaining() - 1, initial.reserve().remaining());
            }
        }
    }
}
