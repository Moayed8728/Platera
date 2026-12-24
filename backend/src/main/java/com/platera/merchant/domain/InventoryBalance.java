package com.platera.merchant.domain;

/**
 * Whole-package arithmetic matching the existing inventory constraints.
 * A caller must lock and persist the authoritative row in its database transaction.
 * This value does not track orders or make repeated commands idempotent.
 */
public record InventoryBalance(int onHand, int reserved) {
    public InventoryBalance {
        if (onHand < 0 || reserved < 0 || reserved > onHand) {
            throw new IllegalArgumentException("Stock must satisfy 0 <= reserved <= on hand");
        }
    }

    public int available() {
        return onHand - reserved;
    }

    /** Reserves physical packages without consuming them. */
    public InventoryBalance reserve(int packages) {
        requirePositive(packages);
        if (packages > available()) {
            throw new IllegalArgumentException("Insufficient available stock");
        }
        return new InventoryBalance(onHand, reserved + packages);
    }

    /** Releases packages belonging to a reservation without changing physical stock. */
    public InventoryBalance release(int packages) {
        requireReserved(packages);
        return new InventoryBalance(onHand, reserved - packages);
    }

    /** Collection consumes both physical and reserved packages. */
    public InventoryBalance collect(int packages) {
        requireReserved(packages);
        return new InventoryBalance(onHand - packages, reserved - packages);
    }

    /** An absolute physical count must preserve all existing reservations. */
    public InventoryBalance recount(int physicalPackages) {
        return new InventoryBalance(physicalPackages, reserved);
    }

    private void requireReserved(int packages) {
        requirePositive(packages);
        if (packages > reserved) {
            throw new IllegalArgumentException("Insufficient reserved stock");
        }
    }

    private static void requirePositive(int packages) {
        if (packages <= 0) {
            throw new IllegalArgumentException("Package count must be positive");
        }
    }
}
