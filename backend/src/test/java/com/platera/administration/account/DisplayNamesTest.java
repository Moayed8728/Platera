package com.platera.administration.account;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class DisplayNamesTest {
    @Test
    void trimsOuterUnicodeWhitespaceOnly() {
        assertThat(DisplayNames.normalize("\u00a0\u3000 Nur  Aisyah \t\n")).contains("Nur  Aisyah");
        assertThat(DisplayNames.normalize("\u5c0f\u660e")).contains("\u5c0f\u660e");
    }

    @Test
    void countsCharactersNotUtf16Units() {
        var emoji = "\ud83c\udf5a";
        assertThat(DisplayNames.normalize(emoji.repeat(80))).isPresent();
        assertThat(DisplayNames.normalize(emoji.repeat(81))).isEmpty();
        assertThat(DisplayNames.normalize(" " + "x".repeat(80) + " ")).contains("x".repeat(80));
        assertThat(DisplayNames.normalize("x".repeat(81))).isEmpty();
    }

    @Test
    void refusesBlankAndUnstorableText() {
        for (var name : new String[] {"", "   ", "\u00a0\u3000", "a\0b", "a\ud83cb", "\udf5a"}) {
            assertThat(DisplayNames.normalize(name)).isEmpty();
        }
    }
}
