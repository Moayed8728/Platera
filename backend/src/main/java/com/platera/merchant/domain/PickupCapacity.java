package com.platera.merchant.domain;

/**
 * Booking arithmetic matching the existing pickup_slot constraints.
 * One reservation uses one booking, regardless of its number of product packages.
 * Persist alongside stock and order changes in the caller's locked transaction.
 */
public record PickupCapacity(int capacity, int reserved) {
    public PickupCapacity {
        if (capacity <= 0 || reserved < 0 || reserved > capacity) {
            throw new IllegalArgumentException("Pickup must satisfy 0 <= reserved <= positive capacity");
        }
    }

    public int remaining() {
        return capacity - reserved;
    }

    public PickupCapacity reserve() {
        if (remaining() == 0) {
            throw new IllegalArgumentException("Pickup slot is full");
        }
        return new PickupCapacity(capacity, reserved + 1);
    }

    /** Cancellation frees one booking; collection policy belongs to the reviewed order contract. */
    public PickupCapacity release() {
        if (reserved == 0) {
            throw new IllegalArgumentException("Pickup slot has no reservation to release");
        }
        return new PickupCapacity(capacity, reserved - 1);
    }

    /** Existing bookings cannot be displaced by reducing the configured capacity. */
    public PickupCapacity resize(int newCapacity) {
        return new PickupCapacity(newCapacity, reserved);
    }
}
