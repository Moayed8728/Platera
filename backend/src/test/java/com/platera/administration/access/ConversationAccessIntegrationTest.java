package com.platera.administration.access;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import com.sun.net.httpserver.HttpServer;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.Function;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/**
 * Conversation memory over HTTP with the real security chain, controller, storage and PostgreSQL. A small local server
 * stands in for Python, so that a test decides what "the message meant". All data is synthetic.
 */
@TestPropertySource(properties = "platera.cognitive.conversation-memory-enabled=true")
@ExtendWith(OutputCaptureExtension.class)
class ConversationAccessIntegrationTest extends PostgresIntegrationTest {
    private static final String MEMORY = "/api/v1/conversation-memory";
    private static final String CONVERSATIONS = "/api/v1/conversations";
    private static final String FACTS = """
            {"budget":%s,"servings":2,"days":null,"maximumMinutes":null,"requiredIngredientIds":[],
             "excludedIngredientIds":[],"preferredIngredientIds":[],"dietaryRestrictions":[],
             "allergyStatement":"%s","allergies":[%s]}""";
    private static final HttpServer PYTHON;
    private static final List<String> RECEIVED = new CopyOnWriteArrayList<>();
    private static volatile Function<String, String> answer = request -> null;

    static {
        try {
            PYTHON = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        } catch (java.io.IOException failure) {
            throw new java.io.UncheckedIOException(failure);
        }
        PYTHON.createContext("/", exchange -> {
            var request = new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            RECEIVED.add(request);
            var body = answer.apply(request);
            var bytes = (body == null ? "" : body).getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(body == null ? 503 : 200, bytes.length == 0 ? -1 : bytes.length);
            exchange.getResponseBody().write(bytes);
            exchange.close();
        });
        PYTHON.start();
    }

    @DynamicPropertySource
    static void python(DynamicPropertyRegistry registry) {
        registry.add("platera.cognitive.url", () -> "http://127.0.0.1:" + PYTHON.getAddress().getPort());
    }

    @AfterAll
    static void stop() {
        PYTHON.stop(0);
    }

    private Person owner;
    private Person stranger;

    @BeforeEach
    void twoCustomers() throws Exception {
        owner = customer();
        stranger = customer();
        for (var person : List.of(owner, stranger)) {
            send(person.token(), patch(MEMORY), "{\"enabled\":true,\"expectedVersion\":0}").andExpect(status().isOk());
        }
        RECEIVED.clear();
        answer = request -> proposes("\"20.00\"", "UNPROVIDED", "");
    }

    @Test
    void onlyCustomersMayUseIt() throws Exception {
        var admin = signInToken("admin@example.invalid", DEMO_PASSWORD);
        var email = "memory.seller." + UUID.randomUUID() + "@example.invalid";
        registerMerchant(email, PASSWORD).andExpect(status().isCreated());
        jdbc.update("UPDATE app_user SET merchant_approval = 'APPROVED' WHERE email = ?", email);
        var merchant = signInToken(email, PASSWORD);
        var id = start(owner);

        for (var request : operations(id)) {
            mvc.perform(request.get().contentType(MediaType.APPLICATION_JSON).content("{}"))
                    .andExpect(status().isUnauthorized());
            for (var token : List.of(admin, merchant)) {
                send(token, request.get(), "{}").andExpect(status().isForbidden())
                        .andExpect(jsonPath("$.code").value("FORBIDDEN"));
            }
        }
        send(owner.token(), get(CONVERSATIONS + "/{id}", id), null).andExpect(status().isOk());
    }

    @Test
    void aStrangerGetsTheSameAnswerAsForAConversationThatDoesNotExist() throws Exception {
        var turn = turn(owner, "RM20 for 2");
        var id = JsonPath.<String>read(turn, "$.conversation.id");
        var confirmation = "{\"proposalId\":\"%s\",\"expectedRevision\":0,\"acceptSafetyChange\":true}"
                .formatted(JsonPath.<String>read(turn, "$.proposal.id"));

        for (var target : List.of(id, UUID.randomUUID().toString())) {
            for (var request : List.of(get(CONVERSATIONS + "/{id}", target), delete(CONVERSATIONS + "/{id}", target),
                    post(CONVERSATIONS + "/{id}/turns", target).content("{\"text\":\"RM1\",\"expectedRevision\":0}"),
                    post(CONVERSATIONS + "/{id}/confirmations", target).header("Idempotency-Key", UUID.randomUUID())
                            .content(confirmation),
                    post("/api/v1/recommendations").content(search(target, 0)))) {
                send(stranger.token(), request, null).andExpect(status().isNotFound())
                        .andExpect(jsonPath("$.code").value("CONVERSATION_NOT_FOUND"));
            }
        }
        send(stranger.token(), get(CONVERSATIONS), null).andExpect(jsonPath("$.items").isEmpty());
        send(owner.token(), get(CONVERSATIONS), null).andExpect(jsonPath("$.items[0].id").value(id))
                .andExpect(jsonPath("$.items[0].revision").value(0))
                .andExpect(header().string("Cache-Control", org.hamcrest.Matchers.containsString("no-store")));
    }

    @Test
    void anUnansweredAllergyOrAFailedMessageClosesTheSearch() throws Exception {
        var id = start(owner);
        answer = request -> """
                {"outcome":"NEEDS_CLARIFICATION","facts":%s,"changes":[],"openRestrictions":["ALLERGY"],
                 "clarifications":["allergies.UNKNOWN"]}""".formatted(FACTS.formatted("\"20.00\"", "UNPROVIDED", ""));
        say(id, 1, "allergic to kiwi").andExpect(status().isOk())
                .andExpect(jsonPath("$.conversation.openRestrictions[0]").value("ALLERGY"));
        closed(id);
        drop(id);

        // Python is down: the app cannot know what the message said, and neither can Java.
        answer = request -> null;
        int revision = revision(id);
        say(id, revision, "allergic to milk").andExpect(status().isServiceUnavailable());
        closed(id);
        // The same message again, with the revision the app still has.
        answer = request -> proposes("\"20.00\"", "REPORTED", "\"milk\"");
        say(id, revision, "allergic to milk").andExpect(status().isOk())
                .andExpect(jsonPath("$.proposal.changes[1].after[0]").value("milk"));
        closed(id);
    }

    @Test
    void theMessageIsStoredNowhereAndPythonLearnsNoIdentity(CapturedOutput output) throws Exception {
        var secret = "zebrafruit";
        answer = request -> proposes("\"20.00\"", "REPORTED", "\"milk\"");
        var turn = turn(owner, "allergic to milk and " + secret);
        var id = JsonPath.<String>read(turn, "$.conversation.id");
        say(id, 0, "again " + secret).andExpect(status().isOk());
        answer = request -> null;
        var failed = say(id, revision(id), secret + " once more").andExpect(status().isServiceUnavailable())
                .andReturn().getResponse().getContentAsString();

        assertThat(turn).doesNotContain(secret);
        assertThat(failed).doesNotContain(secret, "milk");
        for (var table : jdbc.queryForList("SELECT table_name FROM information_schema.tables "
                + "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'", String.class)) {
            assertThat(jdbc.queryForObject("SELECT count(*) FROM \"" + table + "\" AS t WHERE t::text ILIKE ?",
                    Integer.class, "%" + secret + "%")).as(table).isZero();
        }
        assertThat(RECEIVED).hasSize(3).allSatisfy(request -> assertThat(request).contains(secret)
                .doesNotContain(owner.id(), owner.email(), id));
        assertThat(output.getAll()).doesNotContain(secret, id, "[milk]");
        assertThat(jdbc.queryForObject("SELECT count(*) FROM admin_audit_event WHERE subject_id = ?::uuid",
                Integer.class, id)).isZero();
    }

    @Test
    void turningItOffDeletesEverythingAndADisabledAccountIsRefused() throws Exception {
        var id = start(owner);
        var kept = start(stranger);
        send(owner.token(), patch(MEMORY), "{\"enabled\":false,\"expectedVersion\":1}").andExpect(status().isOk())
                .andExpect(jsonPath("$.enabled").value(false));
        assertThat(conversations(owner)).isZero();
        send(owner.token(), get(CONVERSATIONS + "/{id}", id), null).andExpect(status().isNotFound());
        RECEIVED.clear();
        send(owner.token(), post(CONVERSATIONS).header("Idempotency-Key", UUID.randomUUID()),
                "{\"text\":\"RM20\",\"consentVersion\":2}").andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("CONSENT_REQUIRED"));
        assertThat(RECEIVED).isEmpty();

        send(stranger.token(), get(CONVERSATIONS + "/{id}", kept), null).andExpect(status().isOk());
        send(signInToken("admin@example.invalid", DEMO_PASSWORD), patch("/api/v1/admin/users/{id}/status", stranger.id()),
                "{\"status\":\"DISABLED\",\"reason\":\"Synthetic test\"}").andExpect(status().isOk());
        send(stranger.token(), get(CONVERSATIONS + "/{id}", kept), null).andExpect(status().isUnauthorized());
        send(stranger.token(), get(MEMORY), null).andExpect(status().isUnauthorized());
    }

    @Test
    void deletingAndTurningOffAreNeverRateLimited() throws Exception {
        var id = start(owner);
        int limited = 0;
        for (int i = 0; i < 31; i++) {
            limited += say(id, revision(id), "RM20").andReturn().getResponse().getStatus() == 429 ? 1 : 0;
        }
        assertThat(limited).isPositive();
        send(owner.token(), delete(CONVERSATIONS + "/{id}", id), null).andExpect(status().isNoContent());
        send(owner.token(), patch(MEMORY), "{\"enabled\":false,\"expectedVersion\":1}").andExpect(status().isOk());
    }

    @Test
    void theWebAppMayCallEveryOperation() throws Exception {
        for (var call : Map.of(MEMORY, "PATCH", CONVERSATIONS, "POST", CONVERSATIONS + "/" + UUID.randomUUID(), "DELETE",
                CONVERSATIONS + "/" + UUID.randomUUID() + "/turns", "POST",
                CONVERSATIONS + "/" + UUID.randomUUID() + "/confirmations", "POST").entrySet()) {
            mvc.perform(options(call.getKey()).header("Origin", "http://localhost:7357")
                            .header("Access-Control-Request-Method", call.getValue())
                            .header("Access-Control-Request-Headers", "authorization,content-type"
                                    + (call.getValue().equals("POST") && !call.getKey().endsWith("turns")
                                    ? ",idempotency-key" : "")))
                    .andExpect(status().isOk());
        }
    }

    private String start(Person person) throws Exception {
        var turn = turn(person, "RM20 for 2");
        var id = JsonPath.<String>read(turn, "$.conversation.id");
        send(person.token(), post(CONVERSATIONS + "/{id}/confirmations", id).header("Idempotency-Key", UUID.randomUUID()),
                "{\"proposalId\":\"%s\",\"expectedRevision\":0,\"acceptSafetyChange\":false}"
                        .formatted(JsonPath.<String>read(turn, "$.proposal.id")))
                .andExpect(status().isOk()).andExpect(jsonPath("$.facts.budget").value("20.00"));
        return id;
    }

    private String turn(Person person, String text) throws Exception {
        return send(person.token(), post(CONVERSATIONS).header("Idempotency-Key", UUID.randomUUID()),
                "{\"text\":\"" + text + "\",\"consentVersion\":1}").andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString();
    }

    private ResultActions say(String id, int revision, String text) throws Exception {
        return send(owner.token(), post(CONVERSATIONS + "/{id}/turns", id),
                "{\"text\":\"" + text + "\",\"expectedRevision\":" + revision + "}");
    }

    private void drop(String id) throws Exception {
        send(owner.token(), post(CONVERSATIONS + "/{id}/confirmations", id).header("Idempotency-Key", UUID.randomUUID()),
                "{\"dropOpenRestriction\":true,\"expectedRevision\":" + revision(id) + ",\"acceptSafetyChange\":true}")
                .andExpect(status().isOk()).andExpect(jsonPath("$.openRestrictions").isEmpty());
    }

    private void closed(String id) throws Exception {
        send(owner.token(), post("/api/v1/recommendations"), search(id, revision(id))).andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("RESTRICTION_OPEN"));
    }

    private int revision(String id) throws Exception {
        return JsonPath.read(send(owner.token(), get(CONVERSATIONS + "/{id}", id), null).andReturn().getResponse()
                .getContentAsString(), "$.revision");
    }

    private int conversations(Person person) {
        return jdbc.queryForObject("SELECT count(*) FROM conversation WHERE owner_id = ?::uuid", Integer.class, person.id());
    }

    private static String search(String id, int revision) {
        return "{\"contractVersion\":3,\"conversationId\":\"" + id + "\",\"expectedRevision\":" + revision + "}";
    }

    private static String proposes(String budget, String statement, String allergies) {
        return "{\"outcome\":\"PROPOSED\",\"facts\":" + FACTS.formatted(budget, statement, allergies)
                + ",\"changes\":[],\"openRestrictions\":[],\"clarifications\":[]}";
    }

    private static List<java.util.function.Supplier<MockHttpServletRequestBuilder>> operations(String id) {
        return List.of(() -> get(MEMORY), () -> patch(MEMORY), () -> get(CONVERSATIONS), () -> post(CONVERSATIONS),
                () -> get(CONVERSATIONS + "/{id}", id), () -> delete(CONVERSATIONS + "/{id}", id),
                () -> post(CONVERSATIONS + "/{id}/turns", id), () -> post(CONVERSATIONS + "/{id}/confirmations", id));
    }

    private Person customer() throws Exception {
        var email = "memory." + UUID.randomUUID() + "@example.invalid";
        var body = register(email, PASSWORD).andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        var id = jdbc.queryForObject("SELECT id FROM app_user WHERE email = ?", UUID.class, email).toString();
        assertThat(body).isNotEmpty();
        return new Person(id, email, signInToken(email, PASSWORD));
    }

    private ResultActions send(String token, MockHttpServletRequestBuilder request, String body) throws Exception {
        request.header("Authorization", bearer(token)).contentType(MediaType.APPLICATION_JSON);
        return mvc.perform(body == null ? request : request.content(body));
    }

    private record Person(String id, String email, String token) {}
}
