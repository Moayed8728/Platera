package com.platera.cognitive;

import java.util.Comparator;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/** Closed lexical grammar only: unrecognized/ambiguous text is retained for clarification. */
final class RequestLanguage {
    private static final Map<String, String> PHRASES = Map.ofEntries(
            Map.entry("must use", "must use"), Map.entry("use", "using"),
            Map.entry("saya alah kepada", "allergic to"), Map.entry("alah kepada", "allergic to"),
            Map.entry("saya tidak mahu", "without"), Map.entry("saya tak mahu", "without"),
            Map.entry("tidak mahu", "without"), Map.entry("tak mahu", "without"), Map.entry("tak nak", "without"),
            Map.entry("jangan letak", "without"), Map.entry("jangan guna", "without"),
            Map.entry("kacang tanah", "peanut"), Map.entry("telur", "egg"), Map.entry("susu", "milk"),
            Map.entry("tauhu", "tofu"), Map.entry("beras", "rice"), Map.entry("udang", "prawn"),
            Map.entry("makan tengah hari", "lunch"), Map.entry("makan malam", "dinner"),
            Map.entry("sarapan", "breakfast"), Map.entry("saya sudah ada", "i have"),
            Map.entry("saya ada", "i have"), Map.entry("saya mahu", "i want"),
            Map.entry("mesti gunakan", "must use"), Map.entry("mesti guna", "must use"),
            Map.entry("alergi kepada", "allergic to"), Map.entry("tiada alahan", "no allergies"),
            Map.entry("bajet", "budget"), Map.entry("untuk", "for"), Map.entry("orang", "people"),
            Map.entry("seorang", "one people"), Map.entry("hidangan", "servings"),
            Map.entry("tanpa", "without"), Map.entry("elakkan", "avoid"), Map.entry("jangan", "avoid"),
            Map.entry("gunakan", "using"), Map.entry("guna", "using"), Map.entry("dengan", "with"),
            Map.entry("dan", "and"), Map.entry("mahu", "want"), Map.entry("minit", "minutes"),
            Map.entry("jam", "hours"), Map.entry("hari", "days"), Map.entry("alahan", "allergy"),
            Map.entry("alergi", "allergic"), Map.entry("pantri", "pantry"), Map.entry("dalam", "within"),
            Map.entry("tidak", "not"), Map.entry("bukan", "not"), Map.entry("satu", "one"),
            Map.entry("dua", "two"), Map.entry("tiga", "three"), Map.entry("empat", "four"),
            Map.entry("lima", "five"), Map.entry("enam", "six"), Map.entry("tujuh", "seven"),
            Map.entry("lapan", "eight"), Map.entry("sembilan", "nine"), Map.entry("sepuluh", "ten"),
            Map.entry("dada ayam", "chicken breast"), Map.entry("brokoli", "broccoli"),
            Map.entry("kubis bunga", "cauliflower"), Map.entry("makanan laut", "seafood"));
    private static final Pattern TOKENS = Pattern.compile("(?<![\\p{L}\\p{N}_])(?:"
            + PHRASES.keySet().stream().sorted(Comparator.comparingInt(String::length).reversed())
                    .map(Pattern::quote).collect(Collectors.joining("|")) + ")(?![\\p{L}\\p{N}_])",
            Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);

    private RequestLanguage() {}

    static String normalize(String text) {
        if (text == null || text.length() > 500) return "";
        var matcher = TOKENS.matcher(text);
        var result = new StringBuilder();
        while (matcher.find()) {
            matcher.appendReplacement(result, Matcher.quoteReplacement(
                    PHRASES.getOrDefault(matcher.group().toLowerCase(Locale.ROOT), matcher.group())));
        }
        matcher.appendTail(result);
        return result.toString();
    }
}
