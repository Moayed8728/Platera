package com.platera.merchant.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.platera.merchant.MerchantCatalog.Unit;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ProductDetailsTest {
    @Test
    void validatesAndNormalizesExistingProductFields() {
        var details = new ProductDetails(" Rice ", " Synthetic example ", " Grain ", new BigDecimal("500"), Unit.G);
        assertEquals("Rice", details.name());
        assertEquals("Synthetic example", details.description());
        assertEquals("Grain", details.category());
        assertEquals(new BigDecimal("500.000"), details.packageQuantity());
        var unknown = new ProductDetails("Product", null, null, BigDecimal.ONE, Unit.EACH);
        assertNull(unknown.description());
        assertNull(unknown.category());
    }

    @Test
    void acceptsExactTextLimitsIncludingSupplementaryUnicodeCharacters() {
        String name = "\uD83C\uDF4E".repeat(160);
        var details = new ProductDetails(name, "d".repeat(500), "c".repeat(80), BigDecimal.ONE, Unit.EACH);
        assertEquals(name, details.name());
        assertEquals(500, details.description().length());
        assertEquals(80, details.category().length());
    }

    @Test
    void rejectsMissingNamesBlankOptionalTextAndColumnOverflows() {
        for (String name : new String[] {null, "", " ", "n".repeat(161), "a\0b"}) {
            assertThrows(IllegalArgumentException.class,
                    () -> new ProductDetails(name, null, null, BigDecimal.ONE, Unit.EACH));
        }
        for (String description : new String[] {"", "\t", "d".repeat(501)}) {
            assertThrows(IllegalArgumentException.class,
                    () -> new ProductDetails("Name", description, null, BigDecimal.ONE, Unit.EACH));
        }
        for (String category : new String[] {" ", "c".repeat(81)}) {
            assertThrows(IllegalArgumentException.class,
                    () -> new ProductDetails("Name", null, category, BigDecimal.ONE, Unit.EACH));
        }
    }

    @Test
    void reusesExistingUnitsAndAllowsFractionsOnlyForMassAndVolume() {
        for (Unit unit : new Unit[] {Unit.G, Unit.ML}) {
            assertEquals(new BigDecimal("0.001"), product("0.001", unit).packageQuantity());
        }
        assertEquals(new BigDecimal("2.000"), product("2.0000", Unit.EACH).packageQuantity());
        assertThrows(IllegalArgumentException.class, () -> product("1.5", Unit.EACH));
        assertThrows(IllegalArgumentException.class, () -> product("1", null));
    }

    @Test
    void rejectsNonpositiveMissingAndUnrepresentablePackageQuantities() {
        for (String quantity : new String[] {"0", "-0.001", "0.0001", "1.2345", "1000000000", "1E+100"}) {
            assertThrows(IllegalArgumentException.class, () -> product(quantity, Unit.G));
        }
        assertThrows(IllegalArgumentException.class,
                () -> new ProductDetails("Product", null, null, null, Unit.G));
    }

    @Test
    void acceptsNumericColumnMaximumWithoutRoundingOrInferringUnits() {
        assertEquals(new BigDecimal("999999999.999"), product("999999999.999", Unit.G).packageQuantity());
        assertEquals(new BigDecimal("999999999.000"), product("999999999", Unit.EACH).packageQuantity());
        assertEquals(new BigDecimal("1.250"), product("1.25000", Unit.ML).packageQuantity());
    }

    @Test
    void misleadingNamesDescriptionsAndCategoriesNeverBecomeSafetyEvidence() {
        for (String name : new String[] {"Vegan milk", "Peanut-free peanut snack", "Halal chicken", "Allergen-free box"}) {
            var details = new ProductDetails(name, "Claims to be safe", "vegan", BigDecimal.ONE, Unit.EACH);
            assertEquals(ProductDetails.SafetyEvidence.UNKNOWN, details.dietaryEvidence());
            assertEquals(ProductDetails.SafetyEvidence.UNKNOWN, details.allergenEvidence());
        }
    }

    private ProductDetails product(String quantity, Unit unit) {
        return new ProductDetails("Synthetic product", null, null, new BigDecimal(quantity), unit);
    }
}
