package com.platera.merchant.domain;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class ListingTermsTest {
    private static final Instant EXPIRY = Instant.parse("2027-01-10T00:00:00Z");

    @Test
    void normalizesPricesAndDerivesDiscountFromExactMoneyValues() {
        var terms = terms("16", "10.5000");
        assertEquals(new BigDecimal("16.00"), terms.originalPrice());
        assertEquals(new BigDecimal("10.50"), terms.discountedPrice());
        assertEquals(new BigDecimal("5.50"), terms.discountAmount());
        assertEquals(0, new BigDecimal("34.375").compareTo(terms.discountPercentage()));
        assertEquals(0, new BigDecimal("50").compareTo(terms("16", "8").discountPercentage()));
    }

    @Test
    void rejectsZeroNegativeAndMissingPrices() {
        for (String price : new String[] {"0", "-1", "-0.00"}) {
            assertThrows(IllegalArgumentException.class, () -> terms(price, "0.01"));
            assertThrows(IllegalArgumentException.class, () -> terms("10", price));
        }
        assertThrows(IllegalArgumentException.class, () -> new ListingTerms(null, BigDecimal.ONE, EXPIRY));
        assertThrows(IllegalArgumentException.class, () -> new ListingTerms(BigDecimal.TEN, null, EXPIRY));
    }

    @Test
    void enforcesStrictDiscountEvenWhenDecimalScalesDiffer() {
        assertThrows(IllegalArgumentException.class, () -> terms("10.0", "10.00"));
        assertThrows(IllegalArgumentException.class, () -> terms("10", "10.01"));
        assertEquals(new BigDecimal("0.01"), terms("0.02", "0.01").discountAmount());
    }

    @Test
    void pricesMustFitNumericTwelveTwoExactlyWithoutRounding() {
        for (String invalid : new String[] {"0.001", "1.005", "10000000000", "1E+100"}) {
            assertThrows(IllegalArgumentException.class, () -> terms(invalid, "0.01"));
            assertThrows(IllegalArgumentException.class, () -> terms("9999999999.99", invalid));
        }
        assertEquals(new BigDecimal("9999999999.99"), terms("9999999999.99", "9999999999.98").originalPrice());
    }

    @Test
    void repeatingPercentageIsBoundedAndDoesNotAlterMoney() {
        var terms = terms("3", "2");
        var percentage = terms.discountPercentage();
        assertEquals(34, percentage.precision());
        assertTrue(percentage.subtract(new BigDecimal("33.33333333333333333333333333333333")).abs()
                .compareTo(new BigDecimal("1E-30")) < 0);
        assertEquals(new BigDecimal("2.00"), terms.discountedPrice());
        assertEquals(new BigDecimal("1.00"), terms.discountAmount());
    }

    @Test
    void extremeValidDiscountsDoNotRoundToFreeOrNoDiscount() {
        assertTrue(terms("9999999999.99", "0.01").discountPercentage().compareTo(new BigDecimal("100")) < 0);
        assertTrue(terms("9999999999.99", "9999999999.98").discountPercentage().signum() > 0);
    }

    @Test
    void expiryIsStrictlyAfterEachExplicitReferenceTime() {
        var terms = terms("10", "5");
        assertDoesNotThrow(() -> terms.requireUnexpiredAt(EXPIRY.minusNanos(1)));
        assertThrows(IllegalArgumentException.class, () -> terms.requireUnexpiredAt(EXPIRY));
        assertThrows(IllegalArgumentException.class, () -> terms.requireUnexpiredAt(EXPIRY.plusNanos(1)));
    }

    @Test
    void expiryAndReferenceTimeAreRequired() {
        assertThrows(IllegalArgumentException.class, () -> new ListingTerms(BigDecimal.TEN, BigDecimal.ONE, null));
        assertThrows(IllegalArgumentException.class, () -> terms("10", "5").requireUnexpiredAt(null));
    }

    private ListingTerms terms(String original, String discounted) {
        return new ListingTerms(new BigDecimal(original), new BigDecimal(discounted), EXPIRY);
    }
}
