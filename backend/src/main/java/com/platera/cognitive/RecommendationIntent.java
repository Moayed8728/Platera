package com.platera.cognitive;

import java.math.BigDecimal;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.Set;
import java.util.regex.Pattern;

/** Java's independent admission grammar for the purchase-only recommendation path. */
final class RecommendationIntent {
    private static final String MONEY = "RM *(?<budget>(?:0|[1-9][0-9]{0,9})(?:\\.[0-9]{1,2})?)";
    private static final List<String> NUMBER_WORDS =
            List.of("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten");
    private static final String SERVINGS = "(?<servings>[1-9][0-9]{0,2}|" + String.join("|", NUMBER_WORDS) + ")";
    private static final String MEAL = "(?:breakfast|lunch|dinner)";
    private static final List<Pattern> FORMS = List.of(
            form(MONEY + " +for +" + SERVINGS + "(?: +servings?)?"),
            form("I +have +" + MONEY + " +and +want +" + MEAL + " +for +" + SERVINGS),
            form(MEAL + " +for +" + SERVINGS + " +under +" + MONEY));

    private RecommendationIntent() {}

    static Optional<RecommendationClient.ConfirmedConstraints> parse(String text) {
        var bounded = text.strip();
        for (var form : FORMS) {
            var match = form.matcher(bounded);
            if (!match.matches()) continue;
            var budget = new BigDecimal(match.group("budget")).setScale(2);
            var count = match.group("servings").toLowerCase(Locale.ROOT);
            int servings = Character.isDigit(count.charAt(0))
                    ? Integer.parseInt(count) : NUMBER_WORDS.indexOf(count) + 1;
            if (budget.signum() <= 0 || servings > 100) return Optional.empty();
            return Optional.of(new RecommendationClient.ConfirmedConstraints(budget, servings, Set.of(), Set.of(), null));
        }
        return Optional.empty();
    }

    private static Pattern form(String expression) {
        return Pattern.compile(expression + "[.!?]?", Pattern.CASE_INSENSITIVE);
    }
}
