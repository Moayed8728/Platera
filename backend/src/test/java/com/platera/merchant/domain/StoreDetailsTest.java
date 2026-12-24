package com.platera.merchant.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class StoreDetailsTest {
    @Test
    void requiredTextIsTrimmedAndOptionalFieldsCanRemainUnknown() {
        var details = new StoreDetails(" Example store ", " Johor Bahru ", null, null);
        assertEquals("Example store", details.name());
        assertEquals("Johor Bahru", details.city());
        assertNull(details.description());
        assertNull(details.pickupInstructions());
    }

    @Test
    void acceptsExactColumnLimitsAndSingleCharacterFields() {
        var maximum = new StoreDetails("n".repeat(120), "c".repeat(100), "d".repeat(500), "p".repeat(500));
        assertEquals(120, maximum.name().length());
        assertEquals(100, maximum.city().length());
        assertEquals(500, maximum.description().length());
        assertEquals(500, maximum.pickupInstructions().length());
        assertEquals("x", new StoreDetails("x", "y", "z", "p").name());
    }

    @Test
    void rejectsMissingOrBlankRequiredFields() {
        for (String invalid : new String[] {null, "", " ", "\t\n"}) {
            assertThrows(IllegalArgumentException.class, () -> new StoreDetails(invalid, "City", null, null));
            assertThrows(IllegalArgumentException.class, () -> new StoreDetails("Store", invalid, null, null));
        }
    }

    @Test
    void rejectsEveryColumnOverflowAndBlankOptionalText() {
        assertThrows(IllegalArgumentException.class,
                () -> new StoreDetails("n".repeat(121), "City", null, null));
        assertThrows(IllegalArgumentException.class,
                () -> new StoreDetails("Store", "c".repeat(101), null, null));
        assertThrows(IllegalArgumentException.class,
                () -> new StoreDetails("Store", "City", "d".repeat(501), null));
        assertThrows(IllegalArgumentException.class,
                () -> new StoreDetails("Store", "City", null, "p".repeat(501)));
        assertThrows(IllegalArgumentException.class, () -> new StoreDetails("Store", "City", " ", null));
        assertThrows(IllegalArgumentException.class, () -> new StoreDetails("Store", "City", null, ""));
    }

    @Test
    void unicodeLimitsCountPostgresCharactersAndSpacesDoNotHideOverflow() {
        String character = "\uD83C\uDF4E";
        assertEquals(character.repeat(120), new StoreDetails(" " + character.repeat(120) + " ", "City", null, null).name());
        assertThrows(IllegalArgumentException.class,
                () -> new StoreDetails(" " + character.repeat(121) + " ", "City", null, null));
    }

    @Test
    void rejectsNulWhichPostgresTextCannotStore() {
        assertThrows(IllegalArgumentException.class, () -> new StoreDetails("a\0b", "City", null, null));
        assertThrows(IllegalArgumentException.class, () -> new StoreDetails("Store", "City", null, "a\0b"));
    }
}
