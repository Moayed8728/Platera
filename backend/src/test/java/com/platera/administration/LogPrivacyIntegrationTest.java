package com.platera.administration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowable;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.classic.spi.ThrowableProxyUtil;
import ch.qos.logback.core.read.ListAppender;
import java.util.ArrayList;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

/** ADR 0004 decision 7: application logs and error answers carry no credentials, tokens or private request content. */
class LogPrivacyIntegrationTest extends PostgresIntegrationTest {
    private static final String EMAIL = "log.privacy@example.invalid";

    @Autowired
    PlatformTransactionManager transactions;

    private final Logger root = (Logger) LoggerFactory.getLogger(org.slf4j.Logger.ROOT_LOGGER_NAME);
    private final ListAppender<ILoggingEvent> events = new ListAppender<>();

    @BeforeEach
    void capture() {
        events.start();
        root.addAppender(events);
    }

    @AfterEach
    void release() {
        root.detachAppender(events);
    }

    @Test
    void failedAndSuccessfulRequestsLeaveNoPrivateContent() throws Exception {
        var answers = new ArrayList<String>();
        register(EMAIL, PASSWORD).andExpect(status().isCreated());
        answers.add(register(EMAIL, PASSWORD).andExpect(status().isConflict()).andReturn().getResponse()
                .getContentAsString());
        answers.add(signIn(EMAIL, "wrong-secret-guess").andExpect(status().isUnauthorized()).andReturn().getResponse()
                .getContentAsString());
        answers.add(register("not-an-email-secret", "tinysecre").andExpect(status().isBadRequest()).andReturn()
                .getResponse().getContentAsString());
        var token = signInToken(EMAIL, PASSWORD);
        answers.add(send(token, patch("/api/v1/users/me"), "{\"displayName\":\"Private Name\",\"role\":\"ADMIN\"}"));
        answers.add(send(token, post("/api/v1/users/me/password"),
                "{\"currentPassword\":\"wrong-secret-guess\",\"newPassword\":\"next-secret-phrase\"}"));
        answers.add(send(token + "x", get("/api/v1/users/me"), ""));

        assertThat(applicationLog()).doesNotContain(EMAIL, PASSWORD, "wrong-secret-guess", "not-an-email-secret",
                "tinysecre", "next-secret-phrase", "Private Name", token);
        assertThat(answers).noneMatch(answer -> answer.contains(EMAIL) || answer.contains(PASSWORD)
                || answer.contains("secre") || answer.contains("Private Name") || answer.contains(token));
    }

    /** PostgreSQL reports the duplicate, not the earlier lookup, when both sign-ups pass the lookup. */
    @Test
    void simultaneousSignUpsDoNotLogTheEmail() throws Exception {
        var email = "log.race@example.invalid";
        try (var threads = Executors.newSingleThreadExecutor()) {
            var second = new TransactionTemplate(transactions).execute(held -> {
                jdbc.update("INSERT INTO app_user (id, email, role) VALUES (?, ?, 'CUSTOMER')", UUID.randomUUID(), email);
                var submitted = threads.submit(() -> register(email, PASSWORD));
                awaitBlockedInsert();
                return submitted;
            });
            second.get(30, TimeUnit.SECONDS).andExpect(status().isConflict())
                    .andExpect(jsonPath("$.code").value("EMAIL_UNAVAILABLE"));
        }
        assertThat(applicationLog()).contains("app_user_email_key").doesNotContain(email);
    }

    @Test
    void databaseErrorsDoNotQuoteTheRow() {
        var failure = catchThrowable(() -> jdbc.update(
                "INSERT INTO app_user (id, email, role) VALUES (?, 'log.row@example.invalid', 'NOBODY')",
                UUID.randomUUID()));
        assertThat(failure).isNotNull().rootCause().message().contains("violates check constraint")
                .doesNotContain("Detail", "log.row@example.invalid");
    }

    private String send(String token, MockHttpServletRequestBuilder request, String body) throws Exception {
        return mvc.perform(request.header("Authorization", bearer(token)).contentType(MediaType.APPLICATION_JSON)
                .content(body)).andExpect(status().is4xxClientError()).andReturn().getResponse().getContentAsString();
    }

    private void awaitBlockedInsert() {
        for (int attempt = 0; attempt < 200; attempt++) {
            jdbc.execute("SELECT pg_stat_clear_snapshot()");
            if (jdbc.queryForObject("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock' "
                    + "AND query ILIKE 'insert into app_user%'", Integer.class) == 1) {
                return;
            }
            try {
                Thread.sleep(50);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                break;
            }
        }
        throw new AssertionError("The second sign-up did not reach the unique index");
    }

    /** Everything but the embedded test database's own server log, which the application does not write. */
    private String applicationLog() {
        return new ArrayList<>(events.list).stream()
                .filter(event -> !event.getLoggerName().startsWith("io.zonky"))
                .map(event -> event.getFormattedMessage()
                        + (event.getThrowableProxy() == null ? "" : ThrowableProxyUtil.asString(event.getThrowableProxy())))
                .collect(Collectors.joining("\n"));
    }
}
