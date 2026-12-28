package com.platera.administration.access;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;

import com.jayway.jsonpath.JsonPath;
import jakarta.persistence.EntityManager;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.Function;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.junit.jupiter.api.extension.ExtendWith;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Phase 4 acceptance of ADR 0005 on the live HTTP routes, with PostgreSQL and the private reasoning service:
 * ownership, consent, deletion, replays, ended sessions and missing safety evidence.
 */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("dev")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_DB_URL", matches = ".+")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_COGNITIVE_URL", matches = ".+")
@ExtendWith(OutputCaptureExtension.class)
@Transactional
class CognitiveAcceptanceIntegrationTest {
    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final UUID STORE = UUID.fromString("20000000-0000-4000-8000-000000000001");
    private static final UUID BROCCOLI = UUID.fromString("30000000-0000-4000-8000-000000000002");
    private static final UUID CAULIFLOWER = UUID.fromString("30000000-0000-4000-8000-000000000003");
    private static final UUID CHICKEN = UUID.fromString("30000000-0000-4000-8000-000000000001");
    private static final UUID BROCCOLI_LISTING = UUID.fromString("50000000-0000-4000-8000-000000000002");
    private static final UUID SKILLET = UUID.fromString("60000000-0000-4000-8000-000000000001");
    private static final String PANTRY = "/api/v1/pantry";
    private static final String PLANS = "/api/v1/meal-plans";
    private static final String PREFERENCES = "/api/v1/cognitive-preferences";
    private static final String RECOMMENDATIONS = "/api/v1/recommendations";
    private static final String PASSWORD = "correct horse battery";
    private static final String SECRET = "zzprivatezz";

    @Autowired
    MockMvc mvc;
    @Autowired
    JdbcTemplate jdbc;
    @Autowired
    Clock clock;
    @Autowired
    ApplicationContext context;
    @Autowired
    EntityManager accounts;

    private Customer owner;
    private Customer stranger;

    @DynamicPropertySource
    static void services(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", () -> System.getenv("PLATERA_TEST_DB_URL"));
        registry.add("spring.datasource.username", () -> System.getenv("PLATERA_TEST_DB_USER"));
        registry.add("spring.datasource.password", () -> System.getenv("PLATERA_TEST_DB_PASSWORD"));
        registry.add("platera.cognitive.url", () -> System.getenv("PLATERA_TEST_COGNITIVE_URL"));
        registry.add("platera.cognitive.token", () -> System.getenv("PLATERA_TEST_COGNITIVE_TOKEN"));
        registry.add("platera.security.jwt.secret", () -> "test-only-jwt-secret-0123456789abcdef");
    }

    @BeforeEach
    void accountsAndPickup() throws Exception {
        owner = customer();
        stranger = customer();
        jdbc.update("INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity, reserved) VALUES (?, ?, ?, ?, 2, 0)",
                UUID.randomUUID(), STORE, Timestamp.from(clock.instant().plus(Duration.ofHours(1))),
                Timestamp.from(clock.instant().plus(Duration.ofHours(2))));
    }

    @Test
    void pantryOfAnotherCustomerLooksLikeNoPantryAtAll() throws Exception {
        var lot = pantryLot(owner);
        var consumption = Map.of("expectedVersion", 1, "quantity", "100", "confirmed", true);
        var correction = new HashMap<>(food());
        correction.put("expectedVersion", 1);

        sameAnswer(lot, "PANTRY_ENTRY_NOT_FOUND", id -> get(PANTRY + "/" + id), null);
        sameAnswer(lot, "PANTRY_ENTRY_NOT_FOUND", id -> patch(PANTRY + "/" + id), correction);
        sameAnswer(lot, "PANTRY_ENTRY_NOT_FOUND", id -> delete(PANTRY + "/" + id + "?expectedVersion=1"), null);
        sameAnswer(lot, "PANTRY_ENTRY_NOT_FOUND", id -> once(post(PANTRY + "/" + id + "/consumptions"),
                UUID.randomUUID()), consumption);
        // A create capability belongs to one account.
        var body = new HashMap<>(food());
        body.put("createCapabilityId", capability(owner));
        expect(send(stranger, once(post(PANTRY), UUID.randomUUID()), body), 404, "PANTRY_CAPABILITY_NOT_FOUND");

        assertThat(JsonPath.<Integer>read(json(send(stranger, get(PANTRY), null), 200), "$.total")).isZero();
        assertThat(JsonPath.<Integer>read(json(send(owner, get(PANTRY + "/" + lot), null), 200), "$.version")).isEqualTo(1);
    }

    @Test
    void aRepeatedConsumptionCountsOnceAndDeletionLeavesNoCopy() throws Exception {
        var lot = pantryLot(owner);
        var path = PANTRY + "/" + lot + "/consumptions";
        var key = UUID.randomUUID();
        var use = Map.of("expectedVersion", 1, "quantity", "100", "confirmed", true);
        var first = json(send(owner, once(post(path), key), use), 200);
        assertThat(json(send(owner, once(post(path), key), use), 200)).isEqualTo(first);
        assertThat(JsonPath.<String>read(first, "$.remainingQuantity")).startsWith("600");
        expect(send(owner, once(post(path), key), Map.of("expectedVersion", 1, "quantity", "200", "confirmed", true)),
                409, "IDEMPOTENCY_CONFLICT");
        expect(send(owner, once(post(path), UUID.randomUUID()),
                Map.of("expectedVersion", 2, "quantity", "100", "confirmed", false)), 400, "VALIDATION_FAILED");

        assertThat(send(owner, delete(PANTRY + "/" + lot + "?expectedVersion=2"), null).getStatus()).isEqualTo(204);
        for (var table : List.of("pantry_entry", "pantry_create_capability", "pantry_consumption_receipt")) {
            assertThat(rows(table, owner)).as(table).isZero();
        }
    }

    @Test
    void plansOfAnotherCustomerCannotBeReadChangedOrConfirmed() throws Exception {
        var plan = plan(owner);
        var foreign = snapshot(owner);
        var own = snapshot(stranger);
        var draft = JsonPath.<String>read(plan, "$.drafts[0].draftId");
        var id = UUID.fromString(JsonPath.read(plan, "$.plan.planId"));

        sameAnswer(id, "MEAL_PLAN_NOT_FOUND", plan1 -> get(PLANS + "/" + plan1), null);
        sameAnswer(id, "MEAL_PLAN_NOT_FOUND", plan1 -> delete(PLANS + "/" + plan1 + "?expectedVersion=0"), null);
        for (var action : List.of("revalidate", "repair")) {
            sameAnswer(id, "MEAL_PLAN_NOT_FOUND", plan1 -> post(PLANS + "/" + plan1 + "/" + action),
                    Map.of("snapshotId", own, "expectedVersion", 0));
        }
        sameAnswer(id, "MEAL_PLAN_NOT_FOUND", plan1 -> post(PLANS + "/" + plan1 + "/alternatives"),
                Map.of("snapshotId", own, "expectedVersion", 0, "change", Map.of("servings", 1)));
        for (var used : List.of(own, foreign)) {
            sameAnswer(id, "MEAL_PLAN_NOT_FOUND", plan1 -> once(post(PLANS + "/" + plan1 + "/confirm"), UUID.randomUUID()),
                    Map.of("snapshotId", used, "expectedVersion", 0, "draftId", draft, "userConfirmed", true));
        }
        // Neither the owner's snapshot nor pantry can be used for a new plan of the stranger.
        expect(send(stranger, post(PLANS), planRequest(foreign, List.of(), "USER_STATED_NONE", List.of())),
                409, "STALE_SNAPSHOT");
        var lot = jdbc.queryForObject("SELECT id FROM pantry_entry WHERE owner_id = ?", UUID.class, owner.id());
        expect(send(stranger, post(PLANS), planRequest(own, List.of(Map.of("entryId", lot, "version", 1)),
                "USER_STATED_NONE", List.of())), 409, "STALE_SNAPSHOT");

        assertThat(json(send(stranger, get(PLANS), null), 200)).isEqualTo("[]");
        assertThat(JsonPath.<Integer>read(json(send(owner, get(PLANS + "/" + id), null), 200), "$.plan.version")).isZero();
    }

    @Test
    void aPlanNeedsConfirmationAndItsQuoteWorksOnlyForItsOwner() throws Exception {
        var plan = plan(owner);
        var path = PLANS + "/" + JsonPath.read(plan, "$.plan.planId");
        var refreshed = snapshot(owner);
        var proposal = json(send(owner, post(path + "/revalidate"), Map.of("snapshotId", refreshed, "expectedVersion", 0)), 200);
        var body = new HashMap<String, Object>(Map.of("snapshotId", refreshed, "expectedVersion", 0,
                "draftId", JsonPath.read(proposal, "$.drafts[0].draftId")));
        var key = UUID.randomUUID();
        expect(send(owner, once(post(path + "/confirm"), key), body), 400, "VALIDATION_FAILED");
        body.put("userConfirmed", false);
        expect(send(owner, once(post(path + "/confirm"), key), body), 400, "VALIDATION_FAILED");
        body.put("userConfirmed", true);
        expect(send(owner, post(path + "/confirm"), body), 400, "VALIDATION_FAILED");
        var confirmed = json(send(owner, once(post(path + "/confirm"), key), body), 200);
        assertThat(JsonPath.<Integer>read(confirmed, "$.plan.version")).isEqualTo(1);

        assertThat(cartSize(owner)).as("a confirmed plan does not fill the cart").isZero();
        onlyTheOwnerCanImport(JsonPath.read(confirmed, "$.cartQuote.id"));

        assertThat(send(owner, delete(path + "?expectedVersion=1"), null).getStatus()).isEqualTo(204);
        assertThat(rows("meal_plan", owner)).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM meal_plan_draft WHERE plan_id = ?::uuid", Integer.class,
                JsonPath.<String>read(plan, "$.plan.planId"))).isZero();
    }

    @Test
    void aConfirmedSwapIsSavedCarriedOnAndDroppedWhenItsRuleChanges() throws Exception {
        var plan = plan(owner);
        var path = PLANS + "/" + JsonPath.read(plan, "$.plan.planId");
        assertThat(JsonPath.<List<?>>read(plan, "$.drafts[0].substitutions")).isEmpty();
        pantryLot(owner, CAULIFLOWER);
        var condition = jdbc.queryForObject("SELECT condition FROM ingredient_substitution WHERE ingredient_id = ?",
                String.class, BROCCOLI);

        // Nothing is swapped without the exact rule, the customer's confirmation and ownership.
        expect(alternative(owner, path, 0, swap(condition, false)), 400, "VALIDATION_FAILED");
        expect(alternative(owner, path, 0, swap("another condition", true)), 409, "SUBSTITUTION_CHANGED");
        var reversed = new HashMap<>(swap(condition, true));
        reversed.put("ingredientId", CAULIFLOWER);
        reversed.put("replacementId", BROCCOLI);
        expect(alternative(owner, path, 0, reversed), 409, "SUBSTITUTION_CHANGED");
        expect(alternative(stranger, path, 0, swap(condition, true)), 404, "MEAL_PLAN_NOT_FOUND");
        assertThat(jdbc.queryForObject("SELECT count(*) FROM meal_plan_substitution_consent", Integer.class)).isZero();

        // The proposal shows the swap. The saved plan changes only when the customer accepts it.
        var proposal = json(alternative(owner, path, 0, swap(condition, true)), 200);
        assertThat(JsonPath.<String>read(proposal, "$.outcome")).isEqualTo("CHANGED");
        assertSwapped(proposal, condition);
        assertThat(JsonPath.<Object>read(proposal, "$.drafts[0].basket")).isNull();
        assertThat(json(send(owner, get(path), null), 200)).doesNotContain(CAULIFLOWER.toString());
        accept(path, 0, proposal);
        assertSwapped(json(send(owner, get(path), null), 200), condition);

        // Checking the plan and a later what-if keep the confirmed swap.
        var checked = json(send(owner, post(path + "/revalidate"),
                Map.of("snapshotId", snapshot(owner), "expectedVersion", 1)), 200);
        assertThat(JsonPath.<String>read(checked, "$.outcome")).isEqualTo("CURRENT");
        assertSwapped(checked, condition);
        assertSwapped(json(send(owner, post(path + "/alternatives"), Map.of("snapshotId", snapshot(owner),
                "expectedVersion", 1, "change", Map.of("servings", 1))), 200), condition);

        // A draft made before the curated rule changed can no longer be saved, and a repair does not reuse the consent.
        jdbc.update("UPDATE ingredient_substitution SET ratio = 1.5 WHERE ingredient_id = ?", BROCCOLI);
        var old = new HashMap<String, Object>(Map.of("snapshotId", JsonPath.read(checked, "$.snapshotId"),
                "expectedVersion", 1, "draftId", JsonPath.read(checked, "$.drafts[0].draftId"), "userConfirmed", true));
        expect(send(owner, once(post(path + "/confirm"), UUID.randomUUID()), old), 409, "STALE_SNAPSHOT");
        var repaired = json(send(owner, post(path + "/repair"),
                Map.of("snapshotId", snapshot(owner), "expectedVersion", 1)), 200);
        assertThat(JsonPath.<String>read(repaired, "$.outcome")).isEqualTo("CHANGED");
        assertThat(JsonPath.<List<String>>read(repaired, "$.reasons")).containsExactly("UNVERIFIED_FACT");
        assertThat(JsonPath.<List<?>>read(repaired, "$.drafts[0].substitutions")).isEmpty();
        assertThat(JsonPath.<List<String>>read(repaired, "$.drafts[0].entries[*].allocations[*].ingredientId"))
                .contains(BROCCOLI.toString()).doesNotContain(CAULIFLOWER.toString());

        assertThat(send(owner, delete(path + "?expectedVersion=1"), null).getStatus()).isEqualTo(204);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM meal_plan_substitution_consent", Integer.class)).isZero();
    }

    @Test
    void aSwapNeverGetsPastAnAllergyWithoutCheckedFacts() throws Exception {
        // No allergen facts exist, so a plan with a reported allergy is refused before any swap can be tried.
        storageEvidence();
        var request = planRequest(snapshot(owner), List.of(Map.of("entryId", pantryLot(owner), "version", 1)),
                "REPORTED", List.of());
        request.put("allergies", List.of("celery"));
        var answer = json(send(owner, post(PLANS), request), 200);
        assertThat(JsonPath.<String>read(answer, "$.outcome")).isEqualTo("NEEDS_CLARIFICATION");
        assertThat(rows("meal_plan", owner)).isZero();
    }

    @Test
    void privateWorkIsLimitedPerCustomerAndMinute() throws Exception {
        for (var route : List.of("/api/v1/meal-plan-snapshots", PANTRY + "/create-capabilities")) {
            var last = send(owner, post(route), null);
            for (int index = 1; index < 31; index++) last = send(owner, post(route), null);
            expect(last, 429, "REQUEST_RATE_LIMIT");
            assertThat(last.getHeader("Retry-After")).isEqualTo("60");
            assertThat(send(stranger, post(route), null).getStatus()).isEqualTo(201);
        }
        assertThat(rows("meal_plan_snapshot", owner)).isEqualTo(30);
        // One recommendation accepts many feedback events, so they need a limit of their own.
        consent(owner, 0, true);
        var feedback = feedbackPath(recommendation(owner));
        MockHttpServletResponse answer = null;
        for (int index = 0; index < 31; index++) {
            answer = send(owner, once(post(feedback), UUID.randomUUID()), Map.of("event", "ACCEPT", "recommendationVersion", 0));
        }
        expect(answer, 429, "REQUEST_RATE_LIMIT");
        assertThat(rows("feedback_event", owner)).isEqualTo(30);
        // Leaving out the contract version is no way around the recommendation limit.
        MockHttpServletResponse last = null;
        for (int index = 0; index < 31; index++) {
            last = send(owner, post(RECOMMENDATIONS), Map.of("text", "RM20 for two"));
        }
        expect(last, 429, "RECOMMENDATION_RATE_LIMIT");
    }

    @Test
    void aRecommendationReachesOnlyItsOwnersCart() throws Exception {
        onlyTheOwnerCanImport(JsonPath.read(recommendation(owner), "$.results[0].cartQuote.id"));
    }

    @Test
    void feedbackNeedsConsentOwnershipAndTheRightVersionAndCountsOnce() throws Exception {
        var before = feedbackPath(recommendation(owner));
        var accept = Map.of("event", "ACCEPT", "recommendationVersion", 0);
        expect(send(owner, once(post(before), UUID.randomUUID()), accept), 409, "CONSENT_REQUIRED");
        assertThat(learning(owner)).isZero();

        consent(owner, 0, true);
        consent(stranger, 0, true);
        assertThat(jdbc.queryForObject("SELECT updated_at FROM adaptation_consent WHERE owner_id = ?", Timestamp.class,
                owner.id()).toInstant()).isBetween(clock.instant().minusSeconds(60), clock.instant().plusSeconds(1));
        expect(send(owner, once(post(before), UUID.randomUUID()), accept), 409, "PREFERENCES_VERSION_CHANGED");

        var path = feedbackPath(recommendation(owner));
        var key = UUID.randomUUID();
        expect(send(stranger, once(post(path), key), accept), 404, "RECOMMENDATION_NOT_FOUND");
        expect(send(owner, once(post(path), key), Map.of("event", "ACCEPT", "recommendationVersion", 1)),
                409, "RECOMMENDATION_VERSION_CHANGED");
        for (int repeat = 0; repeat < 3; repeat++) {
            assertThat(send(owner, once(post(path), key), accept).getStatus()).isEqualTo(204);
        }
        expect(send(owner, once(post(path), key), Map.of("event", "REJECT", "recommendationVersion", 0)),
                409, "REPLAY_CONFLICT");
        assertThat(jdbc.queryForList("SELECT DISTINCT weight FROM adaptive_preference_state WHERE owner_id = ?",
                Integer.class, owner.id())).containsExactly(1);
        assertThat(rows("feedback_event", owner)).isEqualTo(1);

        // Reset erases the learning, and neither the old key nor the old recommendation can bring it back.
        assertThat(JsonPath.<Boolean>read(json(send(stranger, get(PREFERENCES), null), 200), "$.hasLearnedState")).isFalse();
        assertThat(send(stranger, delete(PREFERENCES + "?expectedVersion=1"), null).getStatus()).isEqualTo(200);
        assertThat(learning(owner)).as("a stranger's reset").isPositive();
        assertThat(send(owner, delete(PREFERENCES + "?expectedVersion=1"), null).getStatus()).isEqualTo(200);
        assertThat(learning(owner)).isZero();
        expect(send(owner, once(post(path), key), accept), 409, "PREFERENCES_VERSION_CHANGED");

        var latest = feedbackPath(recommendation(owner));
        assertThat(send(owner, once(post(latest), UUID.randomUUID()), accept).getStatus()).isEqualTo(204);
        assertThat(learning(owner)).isPositive();
        consent(owner, 2, false);
        assertThat(learning(owner)).as("after withdrawal").isZero();
        expect(send(owner, once(post(latest), UUID.randomUUID()), accept), 409, "CONSENT_REQUIRED");
    }

    @Test
    void endedSessionsReachNoPrivateData() throws Exception {
        var plan = PLANS + "/" + JsonPath.read(plan(owner), "$.plan.planId");
        var routes = List.of(PANTRY, plan, PLANS, PREFERENCES);
        for (var route : routes) {
            assertThat(send(owner, get(route), null).getStatus()).isEqualTo(200);
        }
        send(owner, post("/api/v1/users/me/password"),
                Map.of("currentPassword", PASSWORD, "newPassword", "another long secret"));
        for (var route : routes) {
            assertThat(send(owner, get(route), null).getStatus()).as("revoked " + route).isEqualTo(401);
        }
        var current = new Customer(owner.id(), owner.email(), token(owner.email(), "another long secret"));
        assertThat(send(current, get(plan), null).getStatus()).isEqualTo(200);

        var admin = new Customer(null, null, token("admin@example.invalid", "platera-demo-2026"));
        for (var route : routes) {
            assertThat(send(admin, get(route), null).getStatus()).as("administrator " + route).isEqualTo(403);
        }
        assertThat(send(admin, patch("/api/v1/admin/users/" + owner.id() + "/status"),
                Map.of("status", "DISABLED", "reason", "Synthetic access test")).getStatus()).isEqualTo(200);
        // Real requests don't share this test's transaction, so none of them sees the account cached above.
        accounts.clear();
        for (var route : routes) {
            assertThat(send(current, get(route), null).getStatus()).as("disabled " + route).isEqualTo(401);
        }
        assertThat(send(current, delete(plan + "?expectedVersion=0"), null).getStatus()).isEqualTo(401);
        assertThat(rows("meal_plan", owner)).isEqualTo(1);
    }

    /** Every product is UNKNOWN today, so an allergy or diet must never lead to a meal, a plan or a stored code. */
    @Test
    void missingSafetyEvidenceNeverBecomesARecommendation() throws Exception {
        for (var text : List.of("RM20 for two, allergic to peanut", "RM20 for two without seafood",
                "RM20 for two using broccoli, I have a milk allergy")) {
            var answer = json(send(owner, post(RECOMMENDATIONS), Map.of("contractVersion", 2, "text", text)), 200);
            assertThat(JsonPath.<String>read(answer, "$.outcome")).as(text).isEqualTo("NEEDS_CLARIFICATION");
            assertThat(JsonPath.<List<?>>read(answer, "$.results")).as(text).isEmpty();
        }
        storageEvidence();
        var lots = List.<Object>of(Map.of("entryId", pantryLot(owner), "version", 1));
        var allergy = planRequest(snapshot(owner), lots, "REPORTED", List.of());
        allergy.put("allergies", List.of("peanuts"));
        for (var request : List.of(allergy, planRequest(snapshot(owner), lots, "USER_STATED_NONE", List.of("vegan")))) {
            var answer = json(send(owner, post(PLANS), request), 200);
            assertThat(JsonPath.<String>read(answer, "$.outcome")).isEqualTo("NEEDS_CLARIFICATION");
            assertThat(JsonPath.<List<String>>read(answer, "$.reasons"))
                    .containsExactly(request == allergy ? "ALLERGEN_UNVERIFIED" : "DIET_UNVERIFIED");
            assertThat(JsonPath.<List<?>>read(answer, "$.drafts")).isEmpty();
        }
        assertThat(rows("meal_plan", owner)).isZero();
        // The same request works without the restriction, so the refusal above is about the evidence.
        assertThat(JsonPath.<String>read(json(send(owner, post(PLANS), planRequest(snapshot(owner), lots,
                "USER_STATED_NONE", List.of())), 200), "$.outcome")).isEqualTo("DRAFT");
        // Without a reviewed storage date the shop's food is not planned over several days.
        jdbc.update("DELETE FROM cognitive_listing_storage_evidence");
        assertThat(JsonPath.<List<?>>read(json(send(owner, post(PLANS), planRequest(snapshot(owner), lots,
                "USER_STATED_NONE", List.of())), 200), "$.drafts")).isEmpty();
    }

    @Test
    void expiredPrivateRowsAreDeletedAndCurrentOnesKept() throws Exception {
        var expired = JsonPath.<String>read(plan(owner), "$.plan.planId");
        plan(stranger);
        for (var customer : List.of(owner, stranger)) {
            consent(customer, 0, true);
            assertThat(send(customer, once(post(feedbackPath(recommendation(customer))), UUID.randomUUID()),
                    Map.of("event", "ACCEPT", "recommendationVersion", 0)).getStatus()).isEqualTo(204);
        }
        for (var table : List.of("meal_plan", "meal_plan_snapshot", "pantry_create_capability", "feedback_event")) {
            assertThat(rows(table, owner)).as(table).isPositive();
            jdbc.update("UPDATE " + table + " SET expires_at = ? WHERE owner_id = ?",
                    Timestamp.from(clock.instant().minusSeconds(1)), owner.id());
        }
        expect(send(owner, get(PLANS + "/" + expired), null), 404, "MEAL_PLAN_NOT_FOUND");

        ReflectionTestUtils.invokeMethod(context.getBean("cognitiveRetention"), "expireRecords");

        for (var table : List.of("meal_plan", "meal_plan_snapshot", "pantry_create_capability", "feedback_event")) {
            assertThat(rows(table, owner)).as("expired " + table).isZero();
            assertThat(rows(table, stranger)).as("current " + table).isPositive();
        }
    }

    /** Unknown fields, free text and broken values are refused, and neither the answer nor the log repeats them. */
    @Test
    void privateInputReachesNeitherTheAnswerNorTheLog(CapturedOutput output) throws Exception {
        var plan = PLANS + "/" + JsonPath.read(plan(owner), "$.plan.planId");
        var allergy = planRequest(snapshot(owner), List.of(), "REPORTED", List.of());
        allergy.put("allergies", List.of(SECRET));
        var food = new HashMap<>(food());
        food.put("createCapabilityId", capability(owner));
        food.put("note", SECRET);
        var answers = List.of(
                send(owner, post(PLANS), allergy),
                send(owner, once(post(PANTRY), UUID.randomUUID()), food),
                send(owner, get(PANTRY + "/" + SECRET), null),
                send(owner, post(plan + "/alternatives"), Map.of("snapshotId", snapshot(owner), "expectedVersion", 0,
                        "change", Map.of("preferences", List.of(SECRET)))),
                send(owner, patch(PREFERENCES), Map.of("expectedVersion", 0, "enabled", SECRET)));
        for (var answer : answers) {
            assertThat(answer.getStatus()).isEqualTo(400);
            assertThat(answer.getContentAsString()).doesNotContain(SECRET);
            assertThat(answer.getHeader("Cache-Control")).contains("no-store");
        }
        for (var route : List.of(PANTRY, plan, PLANS, PREFERENCES)) {
            assertThat(send(owner, get(route), null).getHeader("Cache-Control")).as(route).contains("no-store");
        }
        LoggerFactory.getLogger(getClass()).warn("the log is captured");
        assertThat(output.getAll()).contains("the log is captured").doesNotContain(SECRET, owner.token(), owner.email());
    }

    @Test
    void recipeDetailsArePublicAndIngredientChoicesAreNot() throws Exception {
        assertThat(send(null, get("/api/v1/recipes/" + SKILLET), null).getStatus()).isEqualTo(200);
        assertThat(send(null, get("/api/v1/recipes/" + UUID.randomUUID()), null).getStatus()).isEqualTo(404);
        assertThat(send(null, get(PANTRY + "/ingredients"), null).getStatus()).isEqualTo(401);
        assertThat(send(null, delete("/api/v1/recipes/" + SKILLET), null).getStatus()).isIn(401, 403);
        expect(send(owner, once(post(PANTRY), UUID.randomUUID()), camera()), 503, "RECOGNITION_UNAVAILABLE");
    }

    private Map<String, Object> camera() throws Exception {
        var body = new HashMap<>(food());
        body.put("createCapabilityId", capability(owner));
        body.put("source", "CAMERA_CONFIRMED");
        return body;
    }

    private void onlyTheOwnerCanImport(String quote) throws Exception {
        for (var id : List.of(quote, UUID.randomUUID().toString())) {
            assertThat(send(stranger, put("/api/v1/cart"), basket(stranger, id)).getStatus()).isEqualTo(404);
        }
        assertThat(cartSize(stranger)).isZero();
        assertThat(send(owner, put("/api/v1/cart"), basket(owner, quote)).getStatus()).isEqualTo(200);
        assertThat(cartSize(owner)).isPositive();
    }

    private Map<String, Object> basket(Customer customer, String quote) throws Exception {
        var revision = JsonPath.<String>read(json(send(customer, get("/api/v1/cart"), null), 200), "$.revision");
        return Map.of("recommendationQuoteId", quote, "expectedCartRevision", revision, "confirmed", true);
    }

    private int cartSize(Customer customer) throws Exception {
        return JsonPath.<List<?>>read(json(send(customer, get("/api/v1/cart"), null), 200), "$.items").size();
    }

    /** The stranger gets the same answer for a real and an invented identifier. */
    private void sameAnswer(UUID real, String code, Function<UUID, MockHttpServletRequestBuilder> route, Object body)
            throws Exception {
        for (var id : List.of(real, UUID.randomUUID())) {
            expect(send(stranger, route.apply(id), body), 404, code);
        }
    }

    private void expect(MockHttpServletResponse answer, int status, String code) throws Exception {
        assertThat(answer.getStatus()).as(answer.getContentAsString()).isEqualTo(status);
        assertThat(JsonPath.<String>read(answer.getContentAsString(), "$.code")).isEqualTo(code);
    }

    private String recommendation(Customer customer) throws Exception {
        var answer = json(send(customer, post(RECOMMENDATIONS), Map.of("contractVersion", 2, "text", "RM20 for two")), 200);
        assertThat(JsonPath.<String>read(answer, "$.outcome")).isEqualTo("RECOMMENDED");
        return answer;
    }

    private static String feedbackPath(String recommendation) {
        return RECOMMENDATIONS + "/" + JsonPath.read(recommendation, "$.results[0].recommendationId") + "/feedback";
    }

    private void consent(Customer customer, int version, boolean enabled) throws Exception {
        json(send(customer, patch(PREFERENCES), Map.of("expectedVersion", version, "enabled", enabled)), 200);
    }

    private int learning(Customer customer) {
        return rows("adaptive_preference_state", customer) + rows("feedback_event", customer);
    }

    /** A two-day plan that uses the customer's chicken and buys broccoli. */
    private String plan(Customer customer) throws Exception {
        storageEvidence();
        var lots = List.<Object>of(Map.of("entryId", pantryLot(customer), "version", 1));
        var answer = json(send(customer, post(PLANS), planRequest(snapshot(customer), lots, "USER_STATED_NONE", List.of())), 200);
        assertThat(JsonPath.<String>read(answer, "$.outcome")).isEqualTo("DRAFT");
        return answer;
    }

    private static HashMap<String, Object> planRequest(UUID snapshot, List<?> pantry, String allergyStatement, List<String> diets) {
        return new HashMap<>(Map.of("snapshotId", snapshot, "days", 2, "servings", 2, "budget", "30.00",
                "allergyStatement", allergyStatement, "allergies", List.of(), "dietaryRestrictions", diets,
                "acceptedStorageNoticeVersion", "allergy-storage-v1", "pantry", pantry));
    }

    private void storageEvidence() {
        jdbc.update("""
                INSERT INTO cognitive_listing_storage_evidence (listing_id, valid_until, reviewed_at, source)
                VALUES (?, ?, ?, 'synthetic acceptance fixture') ON CONFLICT DO NOTHING
                """, BROCCOLI_LISTING, Timestamp.from(clock.instant().plus(Duration.ofDays(4))),
                Timestamp.from(clock.instant().minus(Duration.ofHours(1))));
    }

    private UUID snapshot(Customer customer) throws Exception {
        return UUID.fromString(JsonPath.read(json(send(customer, post("/api/v1/meal-plan-snapshots"), null), 201), "$.snapshotId"));
    }

    private UUID capability(Customer customer) throws Exception {
        return UUID.fromString(JsonPath.read(json(send(customer, post(PANTRY + "/create-capabilities"), null), 201), "$.id"));
    }

    private static Map<String, Object> swap(String condition, boolean confirmed) {
        return Map.of("recipeId", SKILLET, "ingredientId", BROCCOLI, "replacementId", CAULIFLOWER,
                "condition", condition, "confirmed", confirmed);
    }

    private MockHttpServletResponse alternative(Customer customer, String path, int version, Map<String, Object> swap)
            throws Exception {
        return send(customer, post(path + "/alternatives"), Map.of("snapshotId", snapshot(customer),
                "expectedVersion", version, "change", Map.of("substitution", swap)));
    }

    private void accept(String path, int version, String proposal) throws Exception {
        json(send(owner, once(post(path + "/confirm"), UUID.randomUUID()), Map.of("snapshotId",
                JsonPath.read(proposal, "$.snapshotId"), "expectedVersion", version, "draftId",
                JsonPath.read(proposal, "$.drafts[0].draftId"), "userConfirmed", true)), 200);
    }

    private static void assertSwapped(String answer, String condition) {
        assertThat(JsonPath.<String>read(answer, "$.drafts[0].substitutions[0].replacementId"))
                .isEqualTo(CAULIFLOWER.toString());
        assertThat(JsonPath.<String>read(answer, "$.drafts[0].substitutions[0].condition")).isEqualTo(condition);
        assertThat(JsonPath.<List<String>>read(answer, "$.drafts[0].entries[*].allocations[*].ingredientId"))
                .contains(CAULIFLOWER.toString()).doesNotContain(BROCCOLI.toString());
    }

    private UUID pantryLot(Customer customer) throws Exception { return pantryLot(customer, CHICKEN); }

    private UUID pantryLot(Customer customer, UUID ingredient) throws Exception {
        var body = new HashMap<>(food());
        body.put("ingredientId", ingredient);
        body.put("createCapabilityId", capability(customer));
        return UUID.fromString(JsonPath.read(json(send(customer, once(post(PANTRY), UUID.randomUUID()), body), 201), "$.id"));
    }

    private Map<String, Object> food() {
        var until = clock.instant().plus(Duration.ofDays(4)).toString();
        return Map.of("ingredientId", CHICKEN, "quantity", "700", "unit", "G", "expiresAt", until, "storageUntil", until,
                "source", "MANUAL", "confirmed", true);
    }

    private int rows(String table, Customer customer) {
        return jdbc.queryForObject("SELECT count(*) FROM " + table + " WHERE owner_id = ?", Integer.class, customer.id());
    }

    private Customer customer() throws Exception {
        var email = "accept." + UUID.randomUUID() + "@example.invalid";
        assertThat(send(null, post("/api/v1/auth/register"), Map.of("email", email, "password", PASSWORD)).getStatus())
                .isEqualTo(201);
        return new Customer(jdbc.queryForObject("SELECT id FROM app_user WHERE email = ?", UUID.class, email), email,
                token(email, PASSWORD));
    }

    private String token(String email, String password) throws Exception {
        return JsonPath.read(json(send(null, post("/api/v1/auth/login"), Map.of("email", email, "password", password)), 200),
                "$.accessToken");
    }

    private static MockHttpServletRequestBuilder once(MockHttpServletRequestBuilder request, UUID key) {
        return request.header("Idempotency-Key", key);
    }

    private static String json(MockHttpServletResponse answer, int status) throws Exception {
        assertThat(answer.getStatus()).as(answer.getContentAsString()).isEqualTo(status);
        return answer.getContentAsString();
    }

    private MockHttpServletResponse send(Customer customer, MockHttpServletRequestBuilder request, Object body) throws Exception {
        if (customer != null) {
            request.header("Authorization", "Bearer " + customer.token());
        }
        if (body != null) {
            request.contentType(MediaType.APPLICATION_JSON).content(JSON.writeValueAsString(body));
        }
        return mvc.perform(request).andReturn().getResponse();
    }

    private record Customer(UUID id, String email, String token) {}
}
