package com.platera.merchant.domain;

import com.platera.merchant.MerchantCatalog.Unit;
import java.math.BigDecimal;

/** Validated catalog values; this is neither a product entity nor a writable safety-claims schema. */
public record ProductDetails(String name, String description, String category,
                             BigDecimal packageQuantity, Unit packageUnit) {
    private static final BigDecimal MAXIMUM_QUANTITY = new BigDecimal("999999999.999");

    public ProductDetails {
        name = CatalogConstraints.requiredText(name, 160, "Product name");
        description = CatalogConstraints.optionalText(description, 500, "Product description");
        category = CatalogConstraints.optionalText(category, 80, "Category");
        packageQuantity = CatalogConstraints.positiveDecimal(packageQuantity, 3, MAXIMUM_QUANTITY,
                "Package quantity");
        if (packageUnit == null) {
            throw new IllegalArgumentException("Package unit is required");
        }
        if (packageUnit == Unit.EACH && packageQuantity.stripTrailingZeros().scale() > 0) {
            throw new IllegalArgumentException("EACH packages must contain a whole quantity");
        }
    }

    // The current product schema has no verified dietary/allergen evidence. Names are not evidence.
    public SafetyEvidence dietaryEvidence() {
        return SafetyEvidence.UNKNOWN;
    }

    public SafetyEvidence allergenEvidence() {
        return SafetyEvidence.UNKNOWN;
    }

    public enum SafetyEvidence { UNKNOWN }
}
