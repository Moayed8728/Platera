package com.platera.merchant.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class InventoryBalanceTest {
    @Test
    void rejectsInvalidPhysicalAndReservedBalances() {
        assertThrows(IllegalArgumentException.class, () -> new InventoryBalance(-1, 0));
        assertThrows(IllegalArgumentException.class, () -> new InventoryBalance(1, -1));
        assertThrows(IllegalArgumentException.class, () -> new InventoryBalance(1, 2));
        assertEquals(0, new InventoryBalance(0, 0).available());
    }

    @Test
    void reservationReducesAvailabilityButPreservesPhysicalStock() {
        var initial = new InventoryBalance(10, 2);
        var updated = initial.reserve(8);
        assertEquals(new InventoryBalance(10, 10), updated);
        assertEquals(0, updated.available());
        assertEquals(new InventoryBalance(10, 2), initial);
        assertThrows(IllegalArgumentException.class, () -> updated.reserve(1));
    }

    @Test
    void cancellationRestoresAvailabilityWithoutConsumingStock() {
        var initial = new InventoryBalance(10, 2);
        assertEquals(initial, initial.reserve(3).release(3));
        assertEquals(new InventoryBalance(10, 0), initial.release(2));
        assertThrows(IllegalArgumentException.class, () -> initial.release(3));
    }

    @Test
    void collectionConsumesReservedPhysicalPackagesAndPreservesAvailability() {
        var initial = new InventoryBalance(10, 4);
        var collected = initial.collect(3);
        assertEquals(new InventoryBalance(7, 1), collected);
        assertEquals(initial.available(), collected.available());
        assertEquals(new InventoryBalance(6, 0), initial.collect(4));
        assertThrows(IllegalArgumentException.class, () -> initial.collect(5));
        assertThrows(IllegalArgumentException.class, () -> new InventoryBalance(10, 0).collect(1));
    }

    @Test
    void rejectsNonpositiveMutationsWithoutChangingTheOriginalBalance() {
        var initial = new InventoryBalance(10, 2);
        for (int packages : new int[] {0, -1, Integer.MIN_VALUE}) {
            assertThrows(IllegalArgumentException.class, () -> initial.reserve(packages));
            assertThrows(IllegalArgumentException.class, () -> initial.release(packages));
            assertThrows(IllegalArgumentException.class, () -> initial.collect(packages));
        }
        assertEquals(new InventoryBalance(10, 2), initial);
    }

    @Test
    void physicalRecountsCannotConsumeReservedStock() {
        var initial = new InventoryBalance(10, 4);
        assertEquals(new InventoryBalance(4, 4), initial.recount(4));
        assertEquals(new InventoryBalance(12, 4), initial.recount(12));
        assertThrows(IllegalArgumentException.class, () -> initial.recount(3));
        assertThrows(IllegalArgumentException.class, () -> initial.recount(-1));
        assertEquals(new InventoryBalance(0, 0), new InventoryBalance(2, 0).recount(0));
    }

    @Test
    void integerBoundariesCannotWrapIntoNegativeStock() {
        var initial = new InventoryBalance(Integer.MAX_VALUE, 1);
        assertEquals(new InventoryBalance(Integer.MAX_VALUE, Integer.MAX_VALUE),
                initial.reserve(Integer.MAX_VALUE - 1));
        assertThrows(IllegalArgumentException.class, () -> initial.reserve(Integer.MAX_VALUE));
        assertEquals(new InventoryBalance(0, 0),
                new InventoryBalance(Integer.MAX_VALUE, Integer.MAX_VALUE).collect(Integer.MAX_VALUE));
    }

    @Test
    void exhaustiveSmallBalancesConservePackagesThroughReserveReleaseAndCollection() {
        for (int physical = 0; physical <= 20; physical++) {
            for (int held = 0; held <= physical; held++) {
                var initial = new InventoryBalance(physical, held);
                for (int count = 1; count <= initial.available(); count++) {
                    var reserved = initial.reserve(count);
                    assertEquals(initial, reserved.release(count));
                    var collected = reserved.collect(count);
                    assertEquals(physical - count, collected.onHand());
                    assertEquals(held, collected.reserved());
                    assertEquals(initial.available() - count, collected.available());
                }
            }
        }
    }
}
