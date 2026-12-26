package com.platera.administration.access;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import com.platera.cognitive.RecommendationQuotes;
import com.platera.cognitive.TestQuotes;
import jakarta.servlet.ServletInputStream;
import java.io.BufferedReader;
import java.io.UnsupportedEncodingException;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/**
 * ADR 0005 applied to the live recommendation, quote and photo routes: ended sessions, private text and photos.
 * {@link ContractAccessIntegrationTest} covers the role rules, and BasketImportIntegrationTest the quotes of others.
 */
@ExtendWith(OutputCaptureExtension.class)
class RecommendationAccessIntegrationTest extends PostgresIntegrationTest {
    private static final String STORE = "20000000-0000-4000-8000-000000000001";
    private static final String CHICKEN = "50000000-0000-4000-8000-000000000001";
    private static final String SECRET = "zzprivatezz";
    private static final String NEW_PASSWORD = "another long secret";

    @Autowired
    RecommendationQuotes quotes;

    @Test
    void aQuoteIsUselessToAnEndedSessionAndStillWorksForItsOwner() throws Exception {
        var slot = UUID.randomUUID();
        jdbc.update("INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity, reserved) VALUES (?, ?::uuid, ?, ?, 2, 0)",
                slot, STORE, Timestamp.from(Instant.now().plus(1, ChronoUnit.HOURS)),
                Timestamp.from(Instant.now().plus(2, ChronoUnit.HOURS)));
        try {
            var email = newCustomer();
            var stolen = signInToken(email, PASSWORD);
            var confirmation = "{\"recommendationQuoteId\":\"%s\",\"expectedCartRevision\":\"%s\",\"confirmed\":true}"
                    .formatted(TestQuotes.issue(quotes, jdbc, accountId(email), List.of(CHICKEN), 1), revision(stolen));

            send(stolen, post("/api/v1/users/me/password"), "{\"currentPassword\":\"%s\",\"newPassword\":\"%s\"}"
                    .formatted(PASSWORD, NEW_PASSWORD));
            assertThat(send(stolen, put("/api/v1/cart"), confirmation).getStatus()).isEqualTo(401);

            var current = signInToken(email, NEW_PASSWORD);
            mvc.perform(get("/api/v1/cart").header("Authorization", bearer(current)))
                    .andExpect(jsonPath("$.items").isEmpty());
            assertThat(send(current, put("/api/v1/cart"), confirmation).getStatus()).isEqualTo(200);

            var admin = signInToken("admin@example.invalid", DEMO_PASSWORD);
            assertThat(send(admin, patch("/api/v1/admin/users/" + accountId(email) + "/status"),
                    "{\"status\":\"DISABLED\",\"reason\":\"Synthetic access test\"}").getStatus()).isEqualTo(200);
            assertThat(send(current, put("/api/v1/cart"), confirmation).getStatus()).isEqualTo(401);
        } finally {
            jdbc.update("DELETE FROM pickup_slot WHERE id = ?", slot);
        }
    }

    /** The limit of one customer must not take quotes from another. The 33rd quote is refused, not swapped in. */
    @Test
    void aCustomerAtTheQuoteLimitDoesNotAffectOthers() throws Exception {
        var busy = accountId(newCustomer());
        var issued = new ArrayList<UUID>();
        for (int count = 0; count < 32; count++) {
            issued.add(TestQuotes.issue(quotes, jdbc, busy, List.of(CHICKEN), 1));
        }
        assertThatThrownBy(() -> TestQuotes.issue(quotes, jdbc, busy, List.of(CHICKEN), 1))
                .isInstanceOf(NoSuchElementException.class);

        var other = accountId(newCustomer());
        assertThat(quotes.find(other, TestQuotes.issue(quotes, jdbc, other, List.of(CHICKEN), 1))).isPresent();
        assertThat(issued).allMatch(quote -> quotes.find(busy, quote).isPresent())
                .noneMatch(quote -> quotes.find(other, quote).isPresent());
    }

    /** Allergies and diets are health data. Neither the log nor an error may repeat what the customer wrote. */
    @Test
    void requestTextReachesNeitherTheLogNorTheAnswer(CapturedOutput output) throws Exception {
        var token = signInToken(newCustomer(), PASSWORD);
        var answers = new ArrayList<MockHttpServletResponse>();
        for (var body : List.of(
                "{\"text\":\"RM20 for two; allergic to peanut; %s\",\"contractVersion\":2}",
                "{\"text\":\"RM20 for two; allergic to peanut; %s\"}",
                "{\"text\":\"RM20 for two\",\"contractVersion\":2,\"confirmedInputs\":{\"pantry\":[\"%s\"]}}",
                "{\"text\":\"RM20 for two\",\"customerId\":\"%s\"}",
                "{\"text\":\"%s")) {
            answers.add(send(token, post("/api/v1/recommendations"), body.formatted(SECRET)));
        }
        assertThat(answers).extracting(MockHttpServletResponse::getStatus).containsExactly(200, 200, 200, 400, 400);
        // This one passes Java's own check and goes on to the private service, which this test does not run.
        answers.add(send(token, post("/api/v1/recommendations"), "{\"text\":\"RM19.37 for two\"}"));

        for (var answer : answers) {
            assertThat(answer.getContentAsString()).doesNotContain(SECRET, "peanut");
            assertThat(answer.getHeader("Cache-Control")).contains("no-store");
        }
        LoggerFactory.getLogger(getClass()).warn("the log is captured");
        assertThat(output.getAll()).contains("the log is captured")
                .doesNotContain(SECRET, "peanut", "19.37", token);
    }

    /** While recognition is withheld, Java must answer without touching the photo, whoever sends it. */
    @Test
    void aPhotoIsNeverReadWhileRecognitionIsOff() throws Exception {
        var customer = signInToken("customer@example.invalid", DEMO_PASSWORD);
        var merchant = signInToken("merchant@example.invalid", DEMO_PASSWORD);
        for (var type : List.of(MediaType.IMAGE_JPEG_VALUE, MediaType.IMAGE_PNG_VALUE)) {
            var answer = sendPhoto(customer, type);
            assertThat(answer.getStatus()).isEqualTo(503);
            assertThat(JsonPath.<String>read(answer.getContentAsString(), "$.code")).isEqualTo("RECOGNITION_UNAVAILABLE");
            assertThat(sendPhoto(merchant, type).getStatus()).isEqualTo(403);
            assertThat(sendPhoto(null, type).getStatus()).isEqualTo(401);
        }
        assertThat(sendPhoto(customer, "image/svg+xml").getStatus()).isEqualTo(415);
    }

    private MockHttpServletResponse sendPhoto(String token, String type) throws Exception {
        var reads = new AtomicInteger();
        var response = mvc.perform(context -> {
            var request = new MockHttpServletRequest(context, "POST", "/api/v1/ingredient-recognitions") {
                @Override
                public ServletInputStream getInputStream() {
                    reads.incrementAndGet();
                    return super.getInputStream();
                }

                @Override
                public BufferedReader getReader() throws UnsupportedEncodingException {
                    reads.incrementAndGet();
                    return super.getReader();
                }
            };
            request.setPathInfo(request.getRequestURI());
            request.setContentType(type);
            request.setContent(SECRET.getBytes());
            if (token != null) {
                request.addHeader("Authorization", bearer(token));
            }
            return request;
        }).andReturn().getResponse();
        assertThat(reads).as("reads of the photo").hasValue(0);
        return response;
    }

    private String newCustomer() throws Exception {
        var email = "quote." + UUID.randomUUID() + "@example.invalid";
        register(email, PASSWORD).andExpect(status().isCreated());
        return email;
    }

    private UUID accountId(String email) {
        return jdbc.queryForObject("SELECT id FROM app_user WHERE email = ?", UUID.class, email);
    }

    private String revision(String token) throws Exception {
        return JsonPath.read(mvc.perform(get("/api/v1/cart").header("Authorization", bearer(token)))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString(), "$.revision");
    }

    private MockHttpServletResponse send(String token, MockHttpServletRequestBuilder request, String json)
            throws Exception {
        return mvc.perform(request.header("Authorization", bearer(token)).contentType(MediaType.APPLICATION_JSON)
                .content(json)).andReturn().getResponse();
    }
}
