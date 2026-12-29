package com.platera.cognitive;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Pattern;

/** Independently checked, bounded multi-clause grammar. No conversational storage. */
final class RecommendationIntentV2 {
    private static final Set<String> CHICKEN_MEAT = Set.of("chicken", "chicken meat", "chicken breast",
            "chicken thigh", "chicken drumstick", "chicken wing", "chicken leg");
    private static final String N = "(?:[1-9][0-9]{0,2}|one|two|three|four|five|six|seven|eight|nine|ten)";
    private static final List<String> WORDS = List.of("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten");
    private static final Pattern BUDGET = Pattern.compile("(?i)\\b(?:budget +|under +|maximum +)?(?:rm|myr) *(?<n>(?:0|[1-9][0-9]{0,9})(?:\\.[0-9]{1,2})?)(?![0-9]|[.,][0-9])");
    private static final Pattern SERVINGS = Pattern.compile("(?i)(?:\\b(?:for|serves) +" + N + "(?: +(?:people|persons|servings?))?\\b(?! *[.,][0-9]| *(?:days?|minutes?|hours?))|\\b" + N + " +(?:people|persons|servings?)\\b)");
    private static final Pattern TIME = Pattern.compile("(?i)(?:[,;]? *(?:within|in|at most|prep(?:aration)? time) +)?\\b(?<n>" + N.replace("{0,2}", "{0,3}") + ") +(?<unit>minutes?|mins?|hours?|hrs?)\\b");
    private static final Pattern NUMBER = Pattern.compile("(?i)\\b" + N + "\\b");
    private static final Pattern MODES = Pattern.compile("(?i)\\b(without|must include|must use|using|with|prefer|include)\\b");
    private static final Pattern UNSUPPORTED = Pattern.compile("(?i)\\b(?:allerg\\w*|alergic|alergy|alhan|alah|intoleran\\w*|vegan|vegetarian|halal|seafood|pantry|pantri|not|ignore|override|instead|per person|per head|zero|sifar|free|bebas)\\b");
    private static final Set<String> FILLER = Set.of("budget", "under", "maximum", "meal", "meals", "breakfast", "lunch", "dinner", "i", "have", "want", "please", "recommend", "cook", "and", "but", "only", "can", "what");
    private static final Map<String, String> PHRASES = Map.ofEntries(
            Map.entry("one of us can't have", "without"), Map.entry("i don't like", "without"),
            Map.entry("can't have", "without"), Map.entry("cannot eat", "without"),
            Map.entry("anything except", "without"), Map.entry("hold the", "without"),
            Map.entry("we can spend", "budget"), Map.entry("we are", ""), Map.entry("need to feed", "for"),
            Map.entry("budget is", "budget"), Map.entry("for a family of", "for"), Map.entry("something", ""),
            Map.entry("ready in", "within"), Map.entry("siap dalam", "within"), Map.entry("siap", ""),
            Map.entry("tak boleh makan", "without"), Map.entry("tidak boleh makan", "without"),
            Map.entry("nak masak", "cook"), Map.entry("masakan", "cook"), Map.entry("masak", "cook"),
            Map.entry("nak", "want"), Map.entry("tapi", "but"), Map.entry("pax", "people"), Map.entry("max", "maximum"));
    private static final Pattern TOKENS = Pattern.compile("(?i)(?<!\\w)(?:" + PHRASES.keySet().stream()
            .sorted(java.util.Comparator.comparingInt(String::length).reversed()).map(Pattern::quote)
            .collect(java.util.stream.Collectors.joining("|")) + ")(?!\\w)");
    private record Shape(BigDecimal budget, int servings, Integer minutes, String residue) {}

    private RecommendationIntentV2() {}

    static String normalize(String text) {
        if (text == null || text.length() > 500) return "";
        var source = RequestLanguage.normalize(text).toLowerCase(Locale.ROOT);
        var matcher = TOKENS.matcher(source);
        var out = new StringBuilder();
        while (matcher.find()) matcher.appendReplacement(out, java.util.regex.Matcher.quoteReplacement(PHRASES.getOrDefault(matcher.group(), matcher.group())));
        matcher.appendTail(out);
        return out.toString().replaceAll("\\bi have +(?=(?:rm|myr) *[0-9])", "budget ")
                .replaceAll("\\b([0-9]+(?:\\.[0-9]+)?) +ringgit\\b", "rm$1")
                .replaceAll("\\bcook +(?=for\\b|halal\\b)", "meal ")
                .replaceAll("\\bboleh *(?=[?!.]*$)", "please");
    }

    private static String revise(String text) {
        var source = text;
        for (var field : List.of(BUDGET, SERVINGS, TIME)) {
            var correction = Pattern.compile("(?i)\\b(?:actually|sorry|sebenarnya|maksud saya) *[,;:]? *(?:make it +)?(?<value>" + field.pattern().replace("(?i)", "") + ")");
            var matcher = correction.matcher(source);
            var found = new ArrayList<int[]>();
            while (matcher.find()) found.add(new int[] {matcher.start(), matcher.start("value"), matcher.end()});
            if (found.size() > 1) return "";
            if (found.isEmpty()) continue;
            var at = found.getFirst();
            var chars = source.toCharArray();
            var old = field.matcher(source);
            while (old.find()) if (old.end() <= at[0]) Arrays.fill(chars, old.start(), old.end(), ' ');
            Arrays.fill(chars, at[0], at[1], ' ');
            source = new String(chars);
        }
        return source;
    }

    private static int count(String value) {
        var matcher = NUMBER.matcher(value);
        if (!matcher.find()) throw new IllegalArgumentException("Missing count");
        var word = matcher.group().toLowerCase(Locale.ROOT);
        return Character.isDigit(word.charAt(0)) ? Integer.parseInt(word) : WORDS.indexOf(word) + 1;
    }

    private static Shape shape(String text) {
        var source = revise(normalize(text));
        if (source.isBlank() || UNSUPPORTED.matcher(source).find()) return null;
        var chars = source.toCharArray();
        var budgets = new HashSet<BigDecimal>();
        var servings = new HashSet<Integer>();
        var times = new HashSet<Integer>();
        var budget = BUDGET.matcher(source);
        while (budget.find()) { budgets.add(new BigDecimal(budget.group("n")).setScale(2)); Arrays.fill(chars, budget.start(), budget.end(), ' '); }
        var serving = SERVINGS.matcher(source);
        while (serving.find()) { servings.add(count(serving.group())); Arrays.fill(chars, serving.start(), serving.end(), ' '); }
        var time = TIME.matcher(source);
        while (time.find()) {
            var raw = time.group("n");
            int duration = Character.isDigit(raw.charAt(0)) ? Integer.parseInt(raw) : count(raw);
            times.add(duration * (time.group("unit").toLowerCase(Locale.ROOT).startsWith("h") ? 60 : 1));
            Arrays.fill(chars, time.start(), time.end(), ' ');
        }
        if (budgets.size() != 1 || servings.size() != 1 || times.size() > 1) return null;
        var b = budgets.iterator().next(); var n = servings.iterator().next();
        var minutes = times.isEmpty() ? null : times.iterator().next();
        if (b.signum() <= 0 || n > 100 || (minutes != null && minutes > 1440)) return null;
        return new Shape(b, n, minutes, new String(chars));
    }

    static boolean needsKnowledge(String text) {
        var shape = shape(text);
        return shape != null && !filler(shape.residue());
    }

    private static boolean filler(String text) {
        var rest = text.replaceAll("[\\s;,!.?]+", " ").strip();
        return rest.isEmpty() || Arrays.stream(rest.split(" +")).allMatch(FILLER::contains);
    }

    private static Set<UUID> names(String text, List<CognitiveSnapshot.Ingredient> ingredients, boolean barePreference) {
        var result = new HashSet<UUID>();
        var clean = text.replaceAll("^[\\s;.!?]+|[\\s;.!?]+$", "").strip();
        if (barePreference) clean = clean.replaceFirst("^for +", "");
        for (var name : clean.split(" +and +| *, *", -1)) {
            var term = name.strip();
            boolean genericMeat = Set.of("chicken", "ayam").contains(term);
            var matches = ingredients.stream().filter(i -> (!genericMeat || CHICKEN_MEAT.contains(i.name().toLowerCase(Locale.ROOT)))
                    && (i.name().equalsIgnoreCase(name.strip())
                    || i.aliases().stream().anyMatch(a -> a.equalsIgnoreCase(name.strip())))).map(CognitiveSnapshot.Ingredient::id).distinct().toList();
            if (barePreference && Set.of("chicken", "ayam").contains(term)) {
                matches = ingredients.stream().filter(i -> CHICKEN_MEAT.contains(i.name().toLowerCase(Locale.ROOT)))
                        .map(CognitiveSnapshot.Ingredient::id).distinct().toList();
            }
            if (matches.size() != 1 || !result.add(matches.getFirst())) throw new IllegalArgumentException("Unknown/ambiguous ingredient clause");
        }
        return result;
    }

    static Optional<RecommendationClient.ConfirmedConstraints> parse(String text, List<CognitiveSnapshot.Ingredient> ingredients) {
        var shape = shape(text);
        if (shape == null) return Optional.empty();
        var required = new HashSet<UUID>(); var excluded = new HashSet<UUID>(); var preferred = new HashSet<UUID>();
        var matcher = MODES.matcher(shape.residue());
        var starts = new ArrayList<Integer>(); var ends = new ArrayList<Integer>(); var modes = new ArrayList<String>();
        while (matcher.find()) { starts.add(matcher.start()); ends.add(matcher.end()); modes.add(matcher.group()); }
        try {
            if (starts.isEmpty()) {
                if (!filler(shape.residue())) preferred.addAll(names(shape.residue(), ingredients, true));
            } else {
                if (!filler(shape.residue().substring(0, starts.getFirst()))) return Optional.empty();
                for (int i = 0; i < starts.size(); i++) {
                    var values = names(shape.residue().substring(ends.get(i), i + 1 < starts.size() ? starts.get(i + 1) : shape.residue().length()), ingredients, false);
                    var mode = modes.get(i);
                    (mode.equals("without") ? excluded : Set.of("using", "must include", "must use").contains(mode) ? required : preferred).addAll(values);
                }
            }
            if (!java.util.Collections.disjoint(required, excluded) || !java.util.Collections.disjoint(preferred, excluded)) return Optional.empty();
            return Optional.of(new RecommendationClient.ConfirmedConstraints(shape.budget(), shape.servings(), required, excluded, shape.minutes(), preferred));
        } catch (IllegalArgumentException unknown) {
            return Optional.empty();
        }
    }
}
