package com.platera.administration.account;

import java.util.Optional;

/** Optional profile names: outer Unicode whitespace is removed and 1 to 80 characters (code points) must remain. */
public final class DisplayNames {
    static final int MAX_LENGTH = 80;

    private DisplayNames() {}

    /** The trimmed name, or empty when it is blank, too long, or has a NUL or half of a surrogate pair. */
    public static Optional<String> normalize(String name) {
        int start = 0;
        int end = name.length();
        while (start < end && isSpace(name.charAt(start))) {
            start++;
        }
        while (end > start && isSpace(name.charAt(end - 1))) {
            end--;
        }
        var trimmed = name.substring(start, end);
        var length = trimmed.codePointCount(0, trimmed.length());
        var storable = trimmed.codePoints()
                .noneMatch(point -> point == 0 || Character.getType(point) == Character.SURROGATE);
        return length >= 1 && length <= MAX_LENGTH && storable ? Optional.of(trimmed) : Optional.empty();
    }

    private static boolean isSpace(char character) {
        return Character.isWhitespace(character) || Character.isSpaceChar(character) || character == '\uFEFF';
    }
}
