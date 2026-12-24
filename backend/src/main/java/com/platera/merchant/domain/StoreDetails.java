package com.platera.merchant.domain;

/** Validated V1/V2 store text values, without identity, ownership or activation decisions. */
public record StoreDetails(String name, String city, String description, String pickupInstructions) {
    public StoreDetails {
        name = CatalogConstraints.requiredText(name, 120, "Store name");
        city = CatalogConstraints.requiredText(city, 100, "City");
        description = CatalogConstraints.optionalText(description, 500, "Store description");
        pickupInstructions = CatalogConstraints.optionalText(pickupInstructions, 500, "Pickup instructions");
    }
}
