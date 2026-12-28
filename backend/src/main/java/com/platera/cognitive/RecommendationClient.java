package com.platera.cognitive;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.platera.core.config.CognitiveHttpClient;
import com.platera.marketplace.domain.BasketReceiver;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.MapperFeature;
import tools.jackson.databind.cfg.EnumFeature;
import tools.jackson.databind.json.JsonMapper;

/** Private v2 client for exact, purchase-only recommendations. Public callers need trusted constraints. */
@Component
public class RecommendationClient {
    private static final Pattern MONEY = Pattern.compile("(0|[1-9][0-9]{0,9})\\.[0-9]{2}");
    private static final Pattern QUANTITY = Pattern.compile("(0|[1-9][0-9]{0,8})(\\.[0-9]{1,3})?");
    private static final int MAX_RESPONSE_BYTES = 1024 * 1024;
    private static final JsonMapper JSON = JsonMapper.builder()
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
            .enable(EnumFeature.FAIL_ON_NUMBERS_FOR_ENUMS)
            .disable(MapperFeature.ALLOW_COERCION_OF_SCALARS)
            .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
            .build();
    private final RestClient client;

    public RecommendationClient(CognitiveHttpClient cognitive) {
        client = cognitive.rest();
    }

    public Result recommend(CognitiveSnapshot snapshot, UUID snapshotId, ConfirmedConstraints constraints) {
        return recommend(snapshot, snapshotId, constraints, Map.of(), List.of());
    }

    public Result recommend(CognitiveSnapshot snapshot, UUID snapshotId, ConfirmedConstraints constraints,
                            Map<UUID, Integer> weights, List<PantryAmount> pantry) {
        var body = new Request(2, snapshotId, snapshot.referenceTime(), snapshot.text(), snapshot.recipes(),
                snapshot.listings(), snapshot.ingredients(), snapshot.substitutions(), List.of(), weights,
                new ConfirmedInputs(pantry));
        try {
            var result = client.post().uri("/internal/v1/recommendations").contentType(MediaType.APPLICATION_JSON)
                    .body(body).exchange((request, response) -> {
                        int status = response.getStatusCode().value();
                        if (status == 413 || status == 422) throw new Failure("SNAPSHOT_REJECTED");
                        if (status != 200) throw new Failure("SERVICE_UNAVAILABLE");
                        require(MediaType.APPLICATION_JSON.isCompatibleWith(response.getHeaders().getContentType()));
                        byte[] payload = response.getBody().readNBytes(MAX_RESPONSE_BYTES + 1);
                        require(payload.length <= MAX_RESPONSE_BYTES);
                        return JSON.readValue(payload, Result.class);
                    });
            verify(snapshot, snapshotId, constraints, result, pantry);
            return result;
        } catch (ResourceAccessException failure) {
            throw new Failure("SERVICE_UNAVAILABLE");
        } catch (RestClientException | JacksonException | IllegalArgumentException | NullPointerException failure) {
            throw new Failure("INVALID_RESPONSE");
        }
    }

    static void verify(CognitiveSnapshot snapshot, UUID snapshotId, ConfirmedConstraints constraints, Result result) {
        verify(snapshot, snapshotId, constraints, result, List.of());
    }

    static void verify(CognitiveSnapshot snapshot, UUID snapshotId, ConfirmedConstraints constraints, Result result,
                       List<PantryAmount> pantry) {
        require(result != null && Integer.valueOf(2).equals(result.contractVersion()) && snapshotId.equals(result.snapshotId()));
        require(result.ruleVersion() != null && !result.ruleVersion().isBlank() && result.ruleVersion().length() <= 80);
        require(result.parsed() != null && result.parsed().allergyStatement() != null
                && result.parsed().observations() != null && result.parsed().observations().size() <= 100);
        require(result.clarifications() != null && result.clarifications().size() <= 25
                && result.clarifications().stream().allMatch(reason -> reason != null && !reason.isBlank() && reason.length() <= 80));
        var parsed = result.parsed();
        require(parsed.servings() == null || (parsed.servings() >= 1 && parsed.servings() <= 100));
        require(parsed.budget() == null || MONEY.matcher(parsed.budget()).matches());
        require(validOptionalVersion(result.modelVersion()) && validOptionalVersion(result.pantryVersion())
                && validOptionalVersion(result.planVersion()));
        var textLength = snapshot.text().codePointCount(0, snapshot.text().length());
        for (var observation : parsed.observations()) {
            var span = observation.span();
            require("TEXT".equals(observation.origin()) && observation.strength() != null
                    && observation.field() != null && !observation.field().isBlank() && observation.field().length() <= 80
                    && span != null && span.size() == 2 && span.getFirst() >= 0
                    && span.getFirst() < span.getLast() && span.getLast() <= textLength);
        }
        require(result.outcome() != null && result.results() != null && result.results().size() <= 10
                && (result.outcome() == Outcome.RECOMMENDED) == !result.results().isEmpty());
        var ingredients = new HashSet<UUID>();
        snapshot.ingredients().forEach(ingredient -> ingredients.add(ingredient.id()));
        requireKnown(parsed.requiredIngredientIds(), ingredients);
        requireKnown(parsed.preferredIngredientIds(), ingredients);
        requireKnown(parsed.excludedIngredientIds(), ingredients);
        if (result.outcome() != Outcome.RECOMMENDED) {
            return;
        }
        require((parsed.allergyStatement() == AllergyState.UNPROVIDED || parsed.allergyStatement() == AllergyState.USER_STATED_NONE)
                && constraints.servings().equals(parsed.servings())
                && constraints.budget().compareTo(decimal(parsed.budget(), MONEY)) == 0
                && constraints.required().equals(Set.copyOf(parsed.requiredIngredientIds()))
                && constraints.preferred().equals(Set.copyOf(parsed.preferredIngredientIds()))
                && constraints.excluded().equals(Set.copyOf(parsed.excludedIngredientIds())));
        require(parsed.observations().stream().noneMatch(observation -> Set.of(
                "allergies", "dietary_requirements", "pantry", "pantry_quantity").contains(observation.field())));
        var recipes = new HashMap<UUID, CognitiveSnapshot.Recipe>();
        snapshot.recipes().forEach(recipe -> recipes.put(recipe.id(), recipe));
        var offers = new HashMap<UUID, CognitiveSnapshot.Offer>();
        snapshot.listings().forEach(offer -> offers.put(offer.id(), offer));
        var recipeIds = new HashSet<UUID>();
        var reference = Instant.parse(snapshot.referenceTime());
        for (var resultItem : result.results()) {
            var recipe = recipes.get(resultItem.recipeId());
            require(recipe != null && recipeIds.add(recipe.id()) && Boolean.TRUE.equals(resultItem.requiresConfirmation())
                    && resultItem.explanation() != null && !resultItem.explanation().isBlank()
                    && resultItem.explanation().length() <= 500);
            var basket = resultItem.basket();
            require(constraints.maximumMinutes() == null || recipe.preparationMinutes() <= constraints.maximumMinutes());
            var evidence = new HashMap<UUID, Evidence>();
            require(resultItem.allocationEvidence() != null && resultItem.allocationEvidence().size() == basket.items().size());
            for (var item : resultItem.allocationEvidence()) {
                require(evidence.put(item.listingId(), item) == null && "EXACT".equals(item.method()));
            }
            var recipeUnits = new HashMap<UUID, String>();
            recipe.ingredients().forEach(ingredient -> recipeUnits.put(ingredient.ingredientId(), ingredient.unit()));
            require(recipeUnits.keySet().containsAll(constraints.required()));
            require(recipeUnits.keySet().stream().noneMatch(constraints.excluded()::contains));
            var supply = new HashMap<UUID, BigDecimal>();
            for (var item : pantry) {
                if (item.unit().equals(recipeUnits.get(item.ingredientId()))) {
                    supply.merge(item.ingredientId(), decimal(item.quantity(), QUANTITY), BigDecimal::add);
                }
            }
            var cost = BigDecimal.ZERO;
            for (var line : basket.items()) {
                var offer = offers.get(line.listingId());
                var allocation = evidence.get(line.listingId());
                require(offer != null && offer.ingredientId() != null && allocation != null
                        && basket.storeId().equals(offer.storeId()) && line.packages() <= offer.availablePackages()
                        && Instant.parse(offer.expiresAt()).isAfter(reference)
                        && offer.packageUnit().equals(recipeUnits.get(offer.ingredientId()))
                        && offer.ingredientId().equals(allocation.ingredientId())
                        && offer.packageUnit().equals(allocation.unit()));
                var count = BigDecimal.valueOf(line.packages());
                cost = cost.add(decimal(offer.discountedPrice(), MONEY).multiply(count));
                var provided = decimal(offer.packageQuantity(), QUANTITY).multiply(count);
                require(provided.compareTo(decimal(allocation.suppliedQuantity(), QUANTITY)) == 0);
                supply.merge(offer.ingredientId(), provided, BigDecimal::add);
            }
            require(cost.compareTo(basket.total()) == 0 && cost.compareTo(constraints.budget()) <= 0);
            for (var need : recipe.ingredients()) {
                var provided = supply.getOrDefault(need.ingredientId(), BigDecimal.ZERO)
                        .multiply(BigDecimal.valueOf(recipe.baseServings()));
                var required = decimal(need.quantity(), QUANTITY).multiply(BigDecimal.valueOf(constraints.servings()));
                require(provided.compareTo(required) >= 0);
            }
        }
    }

    private static void requireKnown(List<UUID> ids, Set<UUID> known) {
        require(ids != null && ids.size() <= 100 && new HashSet<>(ids).size() == ids.size() && known.containsAll(ids));
    }

    private static boolean validOptionalVersion(String version) {
        return version == null || (!version.isBlank() && version.length() <= 80);
    }

    private static BigDecimal decimal(String value, Pattern pattern) {
        require(value != null && pattern.matcher(value).matches());
        return new BigDecimal(value);
    }

    private static void require(boolean valid) {
        if (!valid) throw new Failure("INVALID_RESPONSE");
    }

    /** Values must come from Java-confirmed inputs, independently of the Python reply. */
    public record ConfirmedConstraints(BigDecimal budget, Integer servings, Set<UUID> required,
                                       Set<UUID> excluded, Integer maximumMinutes, Set<UUID> preferred) {
        public ConfirmedConstraints(BigDecimal budget, Integer servings, Set<UUID> required, Set<UUID> excluded, Integer maximumMinutes) {
            this(budget, servings, required, excluded, maximumMinutes, Set.of());
        }
        public ConfirmedConstraints {
            if (budget == null || budget.signum() <= 0 || servings == null || servings < 1 || servings > 100
                    || (maximumMinutes != null && maximumMinutes < 1)) {
                throw new IllegalArgumentException("Invalid confirmed constraints");
            }
            required = Set.copyOf(required);
            excluded = Set.copyOf(excluded);
            preferred = Set.copyOf(preferred);
        }
    }

    private record Request(int contractVersion, UUID snapshotId, String referenceTime, String text,
                           List<CognitiveSnapshot.Recipe> recipes, List<CognitiveSnapshot.Offer> listings,
                           List<CognitiveSnapshot.Ingredient> ingredients, List<CognitiveSnapshot.Substitution> substitutions,
                           List<Object> safetyFacts, Map<UUID, Integer> preferences, ConfirmedInputs confirmedInputs) {}
    private record ConfirmedInputs(List<PantryAmount> pantry) {}
    public record PantryAmount(UUID ingredientId, String quantity, String unit) {}

    public enum Outcome { RECOMMENDED, NEEDS_CLARIFICATION, NO_FEASIBLE_RECIPE, INCOMPLETE }
    public enum AllergyState { UNPROVIDED, USER_STATED_NONE, REPORTED, UNRESOLVED, CONFLICT }
    public enum Strength { HARD, SOFT }
    public record Result(Integer contractVersion, UUID snapshotId, String ruleVersion,
                         String modelVersion, String pantryVersion, String planVersion, Outcome outcome,
                         Parsed parsed, List<String> clarifications, List<Candidate> results) {}
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record Parsed(AllergyState allergyStatement, String budget, Integer servings, List<UUID> requiredIngredientIds,
                         List<UUID> preferredIngredientIds, List<UUID> excludedIngredientIds, List<Observation> observations) {}
    public record Observation(String field, Strength strength, String origin, List<Integer> span) {}
    public record Candidate(UUID recipeId, UUID storeId, List<BasketReceiver.Selection> items, String total,
                            String explanation, Boolean requiresConfirmation, List<Evidence> allocationEvidence) {
        public BasketReceiver.Candidate basket() {
            return new BasketReceiver.Candidate(storeId, items, decimal(total, MONEY));
        }
    }
    public record Evidence(UUID ingredientId, UUID listingId, String suppliedQuantity, String unit, String method) {}

    public static final class Failure extends RuntimeException {
        public Failure(String code) {
            super(code);
        }
    }
}
