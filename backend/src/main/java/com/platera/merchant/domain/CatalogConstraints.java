package com.platera.merchant.domain;

import java.math.BigDecimal;
import java.math.RoundingMode;

/** Shared validation for the existing V1/V2 text and numeric columns; no persistence. */
final class CatalogConstraints {
    private CatalogConstraints() {}

    static String requiredText(String value, int maximum, String field) {
        if (value == null || value.indexOf('\0') >= 0) {
            throw new IllegalArgumentException(field + " is required and cannot contain NUL");
        }
        // Match PostgreSQL btrim's outer ASCII spaces; count characters, not UTF-16 code units.
        int start = 0;
        int end = value.length();
        while (start < end && value.charAt(start) == ' ') start++;
        while (end > start && value.charAt(end - 1) == ' ') end--;
        String normalized = value.substring(start, end);
        if (normalized.isBlank() || normalized.codePointCount(0, normalized.length()) > maximum) {
            throw new IllegalArgumentException(field + " must contain 1 to " + maximum + " characters");
        }
        return normalized;
    }

    static String optionalText(String value, int maximum, String field) {
        return value == null ? null : requiredText(value, maximum, field);
    }

    static BigDecimal positiveDecimal(BigDecimal value, int scale, BigDecimal maximum, String field) {
        if (value == null || value.signum() <= 0 || value.compareTo(maximum) > 0
                || value.stripTrailingZeros().scale() > scale) {
            throw new IllegalArgumentException(field + " must be positive and fit its decimal column exactly");
        }
        return value.setScale(scale, RoundingMode.UNNECESSARY);
    }
}
