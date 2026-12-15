package com.platera.administration.auth;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import io.zonky.test.db.postgres.embedded.EmbeddedPostgres;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

/**
 * Runs Flyway migrations (including the dev seed), Hibernate schema validation and the full HTTP security chain
 * against an embedded PostgreSQL 17 server. Every test uses its own email addresses.
 */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("dev")
class AuthenticationIntegrationTest {
    static final String PASSWORD = "correct horse battery";
    static final EmbeddedPostgres POSTGRES;

    static {
        try {
            POSTGRES = EmbeddedPostgres.builder().start();
        } catch (IOException failure) {
            throw new UncheckedIOException(failure);
        }
    }

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", () -> POSTGRES.getJdbcUrl("postgres", "postgres"));
        registry.add("spring.datasource.username", () -> "postgres");
        registry.add("spring.datasource.password", () -> "");
        registry.add("platera.security.jwt.secret", () -> "test-only-jwt-secret-0123456789abcdef");
        registry.add("platera.cognitive.token", () -> "test-only-cognitive-token-0123456789");
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    PasswordEncoder passwords;

    @Test
    void migrationsApplyOnTopOfSeedData() {
        var versions = jdbc.queryForList(
                "SELECT coalesce(version, 'R') FROM flyway_schema_history WHERE success ORDER BY installed_rank",
                String.class);
        assertThat(versions).containsExactly("1", "2", "R");
        assertThat(jdbc.queryForObject(
                "SELECT status FROM app_user WHERE email = 'merchant@example.invalid'", String.class))
                .isEqualTo("ACTIVE");
    }

    @Test
    void registrationCreatesCustomerWithHashedPassword() throws Exception {
        register("  New.Customer@Example.Invalid ", PASSWORD)
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.email").value("new.customer@example.invalid"))
                .andExpect(jsonPath("$.role").value("CUSTOMER"))
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andExpect(jsonPath("$.password").doesNotExist());

        var hash = jdbc.queryForObject(
                "SELECT password_hash FROM app_user WHERE email = 'new.customer@example.invalid'", String.class);
        assertThat(hash).startsWith("{bcrypt}").doesNotContain(PASSWORD);
        assertThat(passwords.matches(PASSWORD, hash)).isTrue();
    }

    @Test
    void registrationIgnoresAnyClientSuppliedRole() throws Exception {
        mvc.perform(post("/api/v1/auth/register").contentType(MediaType.APPLICATION_JSON).content(
                        "{\"email\":\"escalate@example.invalid\",\"password\":\"" + PASSWORD + "\",\"role\":\"ADMIN\"}"))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.role").value("CUSTOMER"));
        assertThat(jdbc.queryForObject(
                "SELECT role FROM app_user WHERE email = 'escalate@example.invalid'", String.class))
                .isEqualTo("CUSTOMER");
    }

    @Test
    void duplicateEmailIsRejectedRegardlessOfCase() throws Exception {
        register("twin@example.invalid", PASSWORD).andExpect(status().isCreated());
        register("TWIN@example.invalid", PASSWORD)
                .andExpect(status().isConflict())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.type").value("about:blank"))
                .andExpect(jsonPath("$.title").value("Conflict"))
                .andExpect(jsonPath("$.status").value(409))
                .andExpect(jsonPath("$.detail").isNotEmpty())
                .andExpect(jsonPath("$.code").value("EMAIL_UNAVAILABLE"));
    }

    @Test
    void invalidRegistrationInputIsRejectedWithoutEchoingValues() throws Exception {
        register("not-an-email", PASSWORD)
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
                .andExpect(jsonPath("$.fields[0]").value("email"));
        register("short@example.invalid", "too-short")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fields[0]").value("password"))
                .andExpect(content().string(org.hamcrest.Matchers.not(
                        org.hamcrest.Matchers.containsString("too-short"))));
        register("multibyte@example.invalid", "é".repeat(40))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("PASSWORD_TOO_LONG"));
        mvc.perform(post("/api/v1/auth/register").contentType(MediaType.APPLICATION_JSON).content("{broken"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("MALFORMED_REQUEST"));
    }

    @Test
    void signInReturnsBearerSessionAndProfileUsesIt() throws Exception {
        register("signin@example.invalid", PASSWORD).andExpect(status().isCreated());

        var token = signInToken("SignIn@example.invalid", PASSWORD);

        mvc.perform(get("/api/v1/users/me").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.email").value("signin@example.invalid"))
                .andExpect(jsonPath("$.role").value("CUSTOMER"));
    }

    @Test
    void wrongPasswordAndUnknownEmailGiveTheSameAnswer() throws Exception {
        register("guarded@example.invalid", PASSWORD).andExpect(status().isCreated());

        signIn("guarded@example.invalid", "wrong password!")
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("INVALID_CREDENTIALS"));
        signIn("nobody@example.invalid", PASSWORD)
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("INVALID_CREDENTIALS"));
    }

    @Test
    void seededAccountWithoutPasswordCannotSignIn() throws Exception {
        signIn("merchant@example.invalid", PASSWORD)
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("INVALID_CREDENTIALS"));
    }

    @Test
    void disablingAnAccountBlocksSignInAndExistingTokens() throws Exception {
        register("disabled@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("disabled@example.invalid", PASSWORD);

        jdbc.update("UPDATE app_user SET status = 'DISABLED' WHERE email = 'disabled@example.invalid'");

        signIn("disabled@example.invalid", PASSWORD)
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.code").value("ACCOUNT_DISABLED"));
        mvc.perform(get("/api/v1/users/me").header("Authorization", "Bearer " + token))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("UNAUTHENTICATED"));
    }

    @Test
    void missingOrInvalidTokenIsUnauthorized() throws Exception {
        mvc.perform(get("/api/v1/users/me"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string("WWW-Authenticate", "Bearer"))
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.code").value("UNAUTHENTICATED"));
        mvc.perform(get("/api/v1/users/me").header("Authorization", "Bearer not.a.token"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("UNAUTHENTICATED"));
    }

    @Test
    void adminRoutesRejectCustomersAndAdmitAdmins() throws Exception {
        register("plain.customer@example.invalid", PASSWORD).andExpect(status().isCreated());
        var customer = signInToken("plain.customer@example.invalid", PASSWORD);
        jdbc.update("INSERT INTO app_user (id, email, role, password_hash) VALUES (?, ?, 'ADMIN', ?)",
                UUID.randomUUID(), "admin@example.invalid", passwords.encode(PASSWORD));
        var admin = signInToken("admin@example.invalid", PASSWORD);

        mvc.perform(get("/api/v1/admin/statistics").header("Authorization", "Bearer " + customer))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.code").value("FORBIDDEN"));
        mvc.perform(get("/api/v1/admin/statistics").header("Authorization", "Bearer " + admin))
                .andExpect(status().isNotFound());
        mvc.perform(get("/api/v1/users/me").header("Authorization", "Bearer " + admin))
                .andExpect(jsonPath("$.role").value("ADMIN"));
    }

    @Test
    void roleChangesApplyToExistingTokensImmediately() throws Exception {
        register("promoted@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("promoted@example.invalid", PASSWORD);

        jdbc.update("UPDATE app_user SET role = 'MERCHANT' WHERE email = 'promoted@example.invalid'");

        mvc.perform(get("/api/v1/users/me").header("Authorization", "Bearer " + token))
                .andExpect(jsonPath("$.role").value("MERCHANT"));
    }

    @Test
    void unlistedRoutesStayClosedForSignedInUsers() throws Exception {
        register("explorer@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("explorer@example.invalid", PASSWORD);

        mvc.perform(get("/api/v1/orders").header("Authorization", "Bearer " + token))
                .andExpect(status().isForbidden());
    }

    private ResultActions register(String email, String password) throws Exception {
        return mvc.perform(post("/api/v1/auth/register").contentType(MediaType.APPLICATION_JSON)
                .content(credentials(email, password)));
    }

    private ResultActions signIn(String email, String password) throws Exception {
        return mvc.perform(post("/api/v1/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content(credentials(email, password)));
    }

    private String signInToken(String email, String password) throws Exception {
        var body = signIn(email, password)
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.tokenType").value("Bearer"))
                .andExpect(jsonPath("$.expiresIn").value(900))
                .andReturn().getResponse().getContentAsString();
        return JsonPath.read(body, "$.accessToken");
    }

    private static String credentials(String email, String password) {
        return "{\"email\":\"" + email + "\",\"password\":\"" + password + "\"}";
    }
}
