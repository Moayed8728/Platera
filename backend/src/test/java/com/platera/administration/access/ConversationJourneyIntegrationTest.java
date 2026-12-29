package com.platera.administration.access;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.DocumentContext;
import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.json.JsonMapper;

/** Remembered conversations with the real Python service, as Foundation runs it. All data is synthetic. */
@TestPropertySource(properties = "platera.cognitive.conversation-memory-enabled=true")
@EnabledIfEnvironmentVariable(named = "PLATERA_TEST_COGNITIVE_URL", matches = ".+")
class ConversationJourneyIntegrationTest extends PostgresIntegrationTest {
    private static final String CONVERSATIONS = "/api/v1/conversations";
    private static final String BROCCOLI = "30000000-0000-4000-8000-000000000002";
    private static final JsonMapper JSON = JsonMapper.builder().build();

    @DynamicPropertySource
    static void python(DynamicPropertyRegistry registry) {
        registry.add("platera.cognitive.url", () -> System.getenv("PLATERA_TEST_COGNITIVE_URL"));
    }

    private String token;

    @BeforeEach
    void customerWithMemory() throws Exception {
        var email = "journey." + UUID.randomUUID() + "@example.invalid";
        register(email, PASSWORD).andExpect(status().isCreated());
        token = signInToken(email, PASSWORD);
        send(patch("/api/v1/conversation-memory"), Map.of("enabled", true, "expectedVersion", 0), 200);
    }

    @Test
    void followUpsChangeOnlyWhatTheyMention() throws Exception {
        var id = confirmed("RM20 for 2 people");
        assertThat(search(id, 200).<String>read("$.outcome")).isNotEqualTo("NEEDS_CLARIFICATION");

        confirm(id, say(id, "without broccoli"));
        confirm(id, say(id, "make it RM30"));
        var facts = read(id);
        assertThat(facts.<String>read("$.facts.budget")).isEqualTo("30.00");
        assertThat(facts.<Integer>read("$.facts.servings")).isEqualTo(2);
        assertThat(facts.<List<String>>read("$.facts.excludedIngredientIds")).containsExactly(BROCCOLI);

        // The search really receives the excluded food.
        assertThat(search(id, 200).<List<String>>read("$.parsed.excludedIngredientIds")).containsExactly(BROCCOLI);
    }

    @Test
    void aRememberedAllergyLeavesTheOneMealSearch() throws Exception {
        var id = confirmed("RM20 for 2 people");
        confirm(id, say(id, "allergic to milk"));
        assertThat(read(id).<List<String>>read("$.facts.allergies")).containsExactly("milk");
        assertThat(search(id, 200).<String>read("$.outcome")).isEqualTo("NEEDS_CLARIFICATION");
        // Taking it back is a change that needs its own yes.
        var none = say(id, "no allergies");
        send(confirmation(id), body(none, false), 409);
        assertThat(read(id).<List<String>>read("$.facts.allergies")).containsExactly("milk");
    }

    /** No code exists for these, or Python does not know the wording. The old facts must not be searched. */
    @ParameterizedTest
    @ValueSource(strings = {"allergic to kiwi", "allergic to nuts", "saya alah kepada kiwi", "without dragonfruit",
            "skip peanuts", "taknak udang", "pantang telur", "i react to nuts", "not halal", "no longer allergic to milk"})
    void aRestrictionThatIsNotUnderstoodClosesTheSearch(String message) throws Exception {
        var id = confirmed("RM20 for 2 people");
        var turn = say(id, message);
        assertThat(turn.<List<String>>read("$.conversation.openRestrictions")).isNotEmpty();
        assertThat(search(id, 409).<String>read("$.code")).isEqualTo("RESTRICTION_OPEN");
    }

    /** No wording tells these apart from a restriction, so a clear message about something else must not reopen it. */
    @ParameterizedTest
    @ValueSource(strings = {"prawns give me hives", "never peanuts", "elak udang", "hello there"})
    void aLaterClearMessageDoesNotForgetTheUnclearOne(String message) throws Exception {
        var id = confirmed("RM20 for 2 people");
        say(id, message);
        confirm(id, say(id, "RM30"));
        assertThat(search(id, 409).<String>read("$.code")).isEqualTo("RESTRICTION_OPEN");
        // Only the customer's separate yes opens the search again.
        send(confirmation(id), drop(id, false), 400);
        search(id, 409);
        send(confirmation(id), drop(id, true), 200);
        assertThat(read(id).<String>read("$.facts.budget")).isEqualTo("30.00");
        search(id, 200);
    }

    @Test
    void answeringOneKindLeavesTheOthersOpenAfterAnUnclearMessage() throws Exception {
        var id = confirmed("RM20 for 2 people");
        say(id, "hello there");
        confirm(id, say(id, "allergic to milk"));
        assertThat(read(id).<List<String>>read("$.openRestrictions")).containsExactlyInAnyOrder("DIET", "EXCLUSION");
    }

    @Test
    void repeatingAKnownFactKeepsTheSearchOpen() throws Exception {
        var id = confirmed("RM20 for 2 people");
        assertThat(say(id, "RM20").<String>read("$.outcome")).isEqualTo("UNCHANGED");
        search(id, 200);
        // It does not settle an open question either.
        say(id, "allergic to kiwi");
        say(id, "RM20");
        search(id, 409);
    }

    private String confirmed(String text) throws Exception {
        var turn = send(post(CONVERSATIONS).header("Idempotency-Key", UUID.randomUUID()),
                Map.of("text", text, "consentVersion", 1), 201);
        var id = turn.<String>read("$.conversation.id");
        confirm(id, turn);
        return id;
    }

    private DocumentContext say(String id, String text) throws Exception {
        return send(post(CONVERSATIONS + "/{id}/turns", id), Map.of("text", text, "expectedRevision", revision(id)), 200);
    }

    private void confirm(String id, DocumentContext turn) throws Exception {
        send(confirmation(id), body(turn, false), 200);
    }

    private static MockHttpServletRequestBuilder confirmation(String id) {
        return post(CONVERSATIONS + "/{id}/confirmations", id).header("Idempotency-Key", UUID.randomUUID());
    }

    private static Map<String, Object> body(DocumentContext turn, boolean accepted) {
        return Map.of("proposalId", turn.read("$.proposal.id"), "expectedRevision", turn.read("$.conversation.revision"),
                "acceptSafetyChange", accepted);
    }

    private Map<String, Object> drop(String id, boolean accepted) throws Exception {
        return Map.of("dropOpenRestriction", true, "expectedRevision", revision(id), "acceptSafetyChange", accepted);
    }

    private DocumentContext search(String id, int expected) throws Exception {
        return send(post("/api/v1/recommendations"), Map.of("contractVersion", 3, "conversationId", id,
                "expectedRevision", revision(id)), expected);
    }

    private DocumentContext read(String id) throws Exception {
        return send(get(CONVERSATIONS + "/{id}", id), Map.of(), 200);
    }

    private int revision(String id) throws Exception {
        return read(id).read("$.revision");
    }

    private DocumentContext send(MockHttpServletRequestBuilder request, Object body, int expected) throws Exception {
        return JsonPath.parse(mvc.perform(request.header("Authorization", bearer(token))
                        .contentType(MediaType.APPLICATION_JSON).content(JSON.writeValueAsString(body)))
                .andExpect(status().is(expected)).andReturn().getResponse().getContentAsString());
    }
}
