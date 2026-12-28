package com.platera.integration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("dev")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_DB_URL", matches = ".+")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_COGNITIVE_URL", matches = ".+")
@Transactional
class CognitivePersistenceIntegrationTest {
    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final UUID STORE = UUID.fromString("20000000-0000-4000-8000-000000000001");
    private static final UUID CHICKEN = UUID.fromString("30000000-0000-4000-8000-000000000001");
    private static final UUID BROCCOLI = UUID.fromString("30000000-0000-4000-8000-000000000002");
    private static final UUID CHICKEN_LISTING = UUID.fromString("50000000-0000-4000-8000-000000000001");
    private static final UUID BROCCOLI_LISTING = UUID.fromString("50000000-0000-4000-8000-000000000002");
    private static final UUID SKILLET = UUID.fromString("60000000-0000-4000-8000-000000000001");
    private static final String PLANS = "/api/v1/meal-plans";
    private static final String PREFS = "/api/v1/cognitive-preferences";
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired Clock clock;

    @DynamicPropertySource
    static void services(DynamicPropertyRegistry registry) {
        PhaseTwoSnapshotIntegrationTest.configureServices(registry);
    }

    @Test
    void customerLanguageExamplesClarifyMissingFactsWithoutDiscardingRestrictions() throws Exception {
        var auth = customer();
        seedPickup();
        send(post("/api/v1/recommendations"), auth,
                Map.of("contractVersion", 2, "text", "I have RM20.0 and want dinner for two."))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("RECOMMENDED"));
        send(post("/api/v1/recommendations"), auth,
                Map.of("contractVersion", 2, "text", "I have RM15 for chicken and broccoli for 2."))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("RECOMMENDED"))
                .andExpect(jsonPath("$.results[0].total").value("13.50"));
        var examples = Map.of(
                "What can I cook using rice and eggs?", "CONFIRM_BUDGET_SERVINGS_AND_INGREDIENTS",
                "Recommend a meal without seafood.", "AUTHORITATIVE_EVIDENCE_REQUIRED",
                "Plan meals for three days under RM40.", "USE_MEAL_PLAN_WORKFLOW",
                "Use ingredients already in my pantry.", "CONFIRM_PANTRY_QUANTITIES",
                "Find a meal for someone with an allergy to broccoli.", "AUTHORITATIVE_EVIDENCE_REQUIRED");
        for (var example : examples.entrySet()) {
            send(post("/api/v1/recommendations"), auth, Map.of("contractVersion", 2, "text", example.getKey()))
                    .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("NEEDS_CLARIFICATION"))
                    .andExpect(jsonPath("$.results.length()").value(0))
                    .andExpect(jsonPath("$.clarifications[0]").value(example.getValue()));
        }
    }

    @Test
    void pantryContributesToSavedPlanAndRepairStaysPendingUntilConfirmed() throws Exception {
        var auth = customer();
        seedPickup();
        mvc.perform(get("/api/v1/recipes/{id}", SKILLET).header("Authorization", auth)).andExpect(status().isOk())
                .andExpect(jsonPath("$.name").value("Chicken and broccoli skillet"))
                .andExpect(jsonPath("$.ingredients.length()").value(2));
        mvc.perform(get("/api/v1/pantry/ingredients").header("Authorization", auth)).andExpect(status().isOk())
                .andExpect(jsonPath("$[0].id").value(CHICKEN.toString()))
                .andExpect(jsonPath("$[0].name").value("chicken breast"));
        var capability = id(mvc.perform(post("/api/v1/pantry/create-capabilities").header("Authorization", auth))
                .andExpect(status().isCreated()), "$.id");
        String expiry = clock.instant().plus(Duration.ofDays(4)).toString();
        var pantryBody = Map.of("createCapabilityId", capability, "ingredientId", CHICKEN, "quantity", "700", "unit", "G",
                "expiresAt", expiry, "storageUntil", expiry, "source", "MANUAL", "confirmed", true);
        var key = UUID.randomUUID();
        var lot = id(send(post("/api/v1/pantry").header("Idempotency-Key", key), auth, pantryBody)
                .andExpect(status().isCreated()), "$.id");
        assertThat(id(send(post("/api/v1/pantry").header("Idempotency-Key", key), auth, pantryBody)
                .andExpect(status().isCreated()), "$.id")).isEqualTo(lot);
        var confirmedPantry = Map.of("pantry", List.of(Map.of("ingredientId", CHICKEN, "quantity", "300", "unit", "G")));
        send(post("/api/v1/recommendations"), auth,
                Map.of("contractVersion", 2, "text", "RM20 for two using broccoli", "confirmedInputs", confirmedPantry))
                .andExpect(status().isOk()).andExpect(jsonPath("$.results[0].total").value("4.50"));
        send(post("/api/v1/recommendations"), auth, Map.of("contractVersion", 2, "text", "RM20 for two without broccoli"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("NO_FEASIBLE_RECIPE"));
        jdbc.update("""
                INSERT INTO cognitive_listing_storage_evidence(listing_id, valid_until, reviewed_at, source)
                VALUES (?, ?, ?, 'synthetic integration fixture')
                """, BROCCOLI_LISTING, Timestamp.from(clock.instant().plus(Duration.ofDays(4))),
                Timestamp.from(clock.instant().minus(Duration.ofHours(1))));
        var initial = send(post(PLANS), auth, Map.of("snapshotId", snapshot(auth), "days", 2, "servings", 2, "budget", "30.00",
                "allergyStatement", "USER_STATED_NONE", "allergies", List.of(), "dietaryRestrictions", List.of(),
                "acceptedStorageNoticeVersion", "allergy-storage-v1", "pantry", List.of(Map.of("entryId", lot, "version", 1))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("DRAFT"))
                .andExpect(jsonPath("$.drafts[0].basket.total").value("9.00"))
                .andExpect(jsonPath("$.drafts[0].entries[0].allocations[0].sourceId").value(lot.toString()));
        UUID plan = id(initial, "$.plan.planId");
        String path = PLANS + "/" + plan;
        send(post(path + "/alternatives"), auth, Map.of("snapshotId", snapshot(auth), "expectedVersion", 0,
                "change", Map.of("budget", "1.00"))).andExpect(status().isOk())
                .andExpect(jsonPath("$.outcome").value("INFEASIBLE"))
                .andExpect(jsonPath("$.reasons.length()").value(1))
                .andExpect(jsonPath("$.reasons[0]").value("BUDGET"))
                .andExpect(jsonPath("$.minimumFeasibleCost").value("9.00"));
        mvc.perform(get(PLANS).header("Authorization", auth)).andExpect(status().isOk())
                .andExpect(jsonPath("$[0].plan.planId").value(plan.toString()));
        var cartBefore = id(mvc.perform(get("/api/v1/cart").header("Authorization", auth)).andExpect(status().isOk()), "$.revision");
        jdbc.update("UPDATE listing SET discounted_price = 5.25 WHERE id = ?", BROCCOLI_LISTING);
        var refresh = snapshot(auth);
        var proposal = send(post(path + "/revalidate"), auth, Map.of("snapshotId", refresh, "expectedVersion", 0))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("CHANGED"))
                .andExpect(jsonPath("$.explanation.before.basket.total").value("9.00"))
                .andExpect(jsonPath("$.explanation.after.basket.total").value("10.50"));
        var draft = id(proposal, "$.drafts[0].draftId");
        send(post(path + "/alternatives"), auth, Map.of("snapshotId", refresh, "expectedVersion", 0,
                "change", Map.of("servings", 1))).andExpect(status().isOk())
                .andExpect(jsonPath("$.drafts[0].servings").value(1));
        send(post(path + "/alternatives"), auth, Map.of("snapshotId", refresh, "expectedVersion", 0,
                "change", Map.of("budget", "40.00"))).andExpect(status().isOk())
                .andExpect(jsonPath("$.drafts[0].budget").value("40.00"));
        send(post(path + "/alternatives"), auth, Map.of("snapshotId", refresh, "expectedVersion", 0,
                "change", Map.of("includePantry", true))).andExpect(status().isOk())
                .andExpect(jsonPath("$.drafts[0].basket.total").value("10.50"));
        var broccoliRecipe = UUID.randomUUID();
        oneIngredient(broccoliRecipe, BROCCOLI, "Alternative broccoli", 250);
        send(post(path + "/alternatives"), auth, Map.of("snapshotId", refresh, "expectedVersion", 0, "change",
                Map.of("recipe", Map.of("day", 2, "recipeId", broccoliRecipe))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.drafts[0].entries[1].recipeId").value(broccoliRecipe.toString()))
                .andExpect(jsonPath("$.drafts[0].entries[0].recipeId").value(SKILLET.toString()));
        mvc.perform(get(path).header("Authorization", auth)).andExpect(status().isOk())
                .andExpect(jsonPath("$.drafts[0].basket.total").value("9.00"));
        var confirm = Map.of("snapshotId", refresh, "expectedVersion", 0, "draftId", draft);
        var confirmBody = new HashMap<String, Object>(confirm);
        confirmBody.put("userConfirmed", false);
        var confirmReplay = UUID.randomUUID();
        send(post(path + "/confirm").header("Idempotency-Key", confirmReplay), auth, confirmBody)
                .andExpect(status().isBadRequest());
        confirmBody.put("userConfirmed", true);
        send(post(path + "/confirm").header("Idempotency-Key", confirmReplay), auth, confirmBody)
                .andExpect(status().isOk()).andExpect(jsonPath("$.plan.version").value(1))
                .andExpect(jsonPath("$.cartQuote.planId").value(plan.toString()))
                .andExpect(jsonPath("$.cartQuote.planVersion").value(1));
        send(post(path + "/confirm").header("Idempotency-Key", confirmReplay), auth, confirmBody)
                .andExpect(status().isOk()).andExpect(jsonPath("$.plan.version").value(1));
        assertThat(id(mvc.perform(get("/api/v1/cart").header("Authorization", auth)).andExpect(status().isOk()), "$.revision"))
                .isEqualTo(cartBefore);
        mvc.perform(delete(path).queryParam("expectedVersion", "1").header("Authorization", auth))
                .andExpect(status().isNoContent());
        mvc.perform(delete("/api/v1/pantry/{id}", lot).queryParam("expectedVersion", "1").header("Authorization", auth))
                .andExpect(status().isNoContent());
        assertThat(jdbc.queryForObject("SELECT count(*) FROM pantry_create_capability WHERE id = ?", Integer.class, capability)).isZero();
    }

    /** Nothing is inserted into the evidence table here: the store enters the dates through its own API. */
    @Test
    void aPlanBuysFoodOnlyWhileTheStoreHasConfirmedItsLabelDate() throws Exception {
        var auth = customer();
        seedPickup();
        assertRefused(plan(auth));

        var merchant = signIn(Map.of("email", "merchant@example.invalid", "password", "platera-demo-2026"));
        declare(merchant, CHICKEN_LISTING, Duration.ofDays(4));
        assertRefused(plan(auth));
        // Two dinners: the last one is about 30 hours away.
        declare(merchant, BROCCOLI_LISTING, Duration.ofHours(20));
        assertRefused(plan(auth));
        declare(merchant, BROCCOLI_LISTING, Duration.ofDays(4));

        var draft = plan(auth).andExpect(jsonPath("$.outcome").value("DRAFT"))
                .andExpect(jsonPath("$.drafts[0].basket.items.length()").value(2));
        String path = PLANS + "/" + id(draft, "$.plan.planId");
        var fresh = snapshot(auth);
        var current = send(post(path + "/revalidate"), auth, Map.of("snapshotId", fresh, "expectedVersion", 0))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("CURRENT"));
        var confirmed = send(post(path + "/confirm").header("Idempotency-Key", UUID.randomUUID()), auth,
                Map.of("snapshotId", fresh, "expectedVersion", 0, "draftId", id(current, "$.drafts[0].draftId"),
                        "userConfirmed", true)).andExpect(status().isOk());
        var revision = id(mvc.perform(get("/api/v1/cart").header("Authorization", auth)), "$.revision");
        send(put("/api/v1/cart"), auth, Map.of("recommendationQuoteId", id(confirmed, "$.cartQuote.id"),
                "expectedCartRevision", revision, "confirmed", true)).andExpect(status().isOk())
                .andExpect(jsonPath("$.items.length()").value(2));

        mvc.perform(delete(storage(BROCCOLI_LISTING)).header("Authorization", merchant))
                .andExpect(status().isNoContent());
        assertRefused(plan(auth));
    }

    private ResultActions plan(String auth) throws Exception {
        return send(post(PLANS), auth, Map.of("snapshotId", snapshot(auth), "days", 2, "servings", 2, "budget", "60.00",
                "allergyStatement", "USER_STATED_NONE", "allergies", List.of(), "dietaryRestrictions", List.of(),
                "acceptedStorageNoticeVersion", "allergy-storage-v1", "pantry", List.of())).andExpect(status().isOk());
    }

    private static void assertRefused(ResultActions plan) throws Exception {
        plan.andExpect(jsonPath("$.outcome").value("NEEDS_CLARIFICATION"))
                .andExpect(jsonPath("$.reasons[0]").value("STORAGE_UNVERIFIED"))
                .andExpect(jsonPath("$.drafts").isEmpty());
    }

    private void declare(String merchant, UUID listing, Duration keeps) throws Exception {
        send(put(storage(listing)), merchant, Map.of("storageUntil", clock.instant().plus(keeps).toString(),
                "confirmed", true)).andExpect(status().isOk());
    }

    private static String storage(UUID listing) {
        return "/api/v1/merchant/stores/" + STORE + "/listings/" + listing + "/storage-evidence";
    }

    @Test
    void feedbackChangesRankAndResetAndWithdrawalRestoreNeutralRanking() throws Exception {
        var auth = customer();
        var other = customer();
        seedPickup();
        jdbc.update("UPDATE listing SET discounted_price=4.50 WHERE id=?", CHICKEN_LISTING);
        var chickenRecipe = UUID.fromString("60000000-0000-4000-8000-000000000010");
        var vegRecipe = UUID.fromString("60000000-0000-4000-8000-000000000011");
        oneIngredient(chickenRecipe, CHICKEN, "Test chicken", 400);
        oneIngredient(vegRecipe, BROCCOLI, "Test broccoli", 250);
        assertTop(auth, chickenRecipe);
        send(patch(PREFS), auth, Map.of("expectedVersion", 0, "enabled", true)).andExpect(status().isOk())
                .andExpect(jsonPath("$.version").value(1));
        for (int index = 0; index < 4; index++) {
            var result = recommendation(auth);
            var veg = JSON.readTree(result).get("results").valueStream()
                    .filter(item -> vegRecipe.toString().equals(item.path("recipeId").asString())).findFirst().orElseThrow();
            var path = "/api/v1/recommendations/" + veg.path("recommendationId").asString() + "/feedback";
            var key = UUID.randomUUID();
            var body = Map.of("event", "ACCEPT", "recommendationVersion", veg.path("recommendationVersion").asInt());
            send(post(path).header("Idempotency-Key", key), other, body).andExpect(status().isNotFound());
            send(post(path).header("Idempotency-Key", key), auth, body).andExpect(status().isNoContent());
            send(post(path).header("Idempotency-Key", key), auth, body).andExpect(status().isNoContent());
        }
        assertTop(auth, vegRecipe);
        assertTop(other, chickenRecipe);
        mvc.perform(delete(PREFS).queryParam("expectedVersion", "1").header("Authorization", auth))
                .andExpect(status().isOk()).andExpect(jsonPath("$.hasLearnedState").value(false));
        assertTop(auth, chickenRecipe);
        send(patch(PREFS), auth, Map.of("expectedVersion", 2, "enabled", false)).andExpect(status().isOk())
                .andExpect(jsonPath("$.enabled").value(false));
        assertTop(auth, chickenRecipe);
    }

    @Test
    void multilingualCorrectionsAndSoftPreferencesUseLiveReasoningWithoutCreatingFeedback() throws Exception {
        var auth = customer();
        var owner = id(mvc.perform(get("/api/v1/users/me").header("Authorization", auth)).andExpect(status().isOk()), "$.id");
        seedPickup();
        var before = mvc.perform(get(PREFS).header("Authorization", auth)).andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        send(post("/api/v1/recommendations"), auth, Map.of("contractVersion", 2,
                "text", "Bajet RM10 untuk tiga orang; guna dada ayam; tanpa kubis bunga; prefer brokoli; dalam 30 minit; sebenarnya RM30; actually for two"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("RECOMMENDED"))
                .andExpect(jsonPath("$.parsed.budget").value("30.00"))
                .andExpect(jsonPath("$.parsed.servings").value(2))
                .andExpect(jsonPath("$.parsed.preferredIngredientIds[0]").value(BROCCOLI.toString()))
                .andExpect(jsonPath("$.results[0].requiresConfirmation").value(true));
        var after = mvc.perform(get(PREFS).header("Authorization", auth)).andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(after).isEqualTo(before);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM feedback_event WHERE owner_id = ?",
                Integer.class, owner)).isZero();
    }

    private void assertTop(String auth, UUID recipe) throws Exception {
        assertThat((String) JsonPath.read(recommendation(auth), "$.results[0].recipeId")).isEqualTo(recipe.toString());
    }

    private String recommendation(String auth) throws Exception {
        return send(post("/api/v1/recommendations"), auth, Map.of("contractVersion", 2, "text", "RM5 for two"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.outcome").value("RECOMMENDED"))
                .andReturn().getResponse().getContentAsString();
    }

    private String customer() throws Exception {
        var credentials = Map.of("email", UUID.randomUUID() + "@example.invalid", "password", "correct horse battery");
        send(post("/api/v1/auth/register"), null, credentials).andExpect(status().isCreated());
        return signIn(credentials);
    }

    private String signIn(Map<String, String> credentials) throws Exception {
        var auth = send(post("/api/v1/auth/login"), null, credentials).andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        return "Bearer " + JsonPath.read(auth, "$.accessToken");
    }

    private UUID snapshot(String auth) throws Exception {
        return id(mvc.perform(post("/api/v1/meal-plan-snapshots").header("Authorization", auth))
                .andExpect(status().isCreated()), "$.snapshotId");
    }

    private void seedPickup() {
        jdbc.update("""
                INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity, reserved) VALUES (?, ?, ?, ?, 2, 0)
                """, UUID.randomUUID(), STORE, Timestamp.from(clock.instant().plus(Duration.ofHours(1))),
                Timestamp.from(clock.instant().plus(Duration.ofHours(2))));
    }

    private void oneIngredient(UUID recipe, UUID ingredient, String name, int quantity) {
        jdbc.update("INSERT INTO recipe VALUES (?, ?, 2, 25, 'synthetic integration fixture')", recipe, name);
        jdbc.update("INSERT INTO recipe_ingredient VALUES (?, ?, ?, 'G')", recipe, ingredient, quantity);
    }

    private ResultActions send(MockHttpServletRequestBuilder request, String auth, Object body) throws Exception {
        if (auth != null) request.header("Authorization", auth);
        return mvc.perform(request.contentType(MediaType.APPLICATION_JSON).content(JSON.writeValueAsString(body)));
    }

    private static UUID id(ResultActions result, String path) throws Exception {
        return UUID.fromString(JsonPath.read(result.andReturn().getResponse().getContentAsString(), path));
    }
}
