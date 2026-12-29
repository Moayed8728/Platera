package com.platera.administration;

import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import io.zonky.test.db.postgres.embedded.EmbeddedPostgres;
import java.io.IOException;
import java.io.UncheckedIOException;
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

/**
 * Full application against one embedded PostgreSQL 17 server shared by all subclasses: Flyway migrations
 * (including dev seed data), Hibernate schema validation and the real HTTP security chain. Tests must use their own
 * email addresses because the database is shared.
 */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("dev")
public abstract class PostgresIntegrationTest {
    protected static final String PASSWORD = "correct horse battery";
    /** Password of the dev-profile demo accounts in {@code R__administration_demo_accounts.sql}. */
    protected static final String DEMO_PASSWORD = "platera-demo-2026";

    private static final EmbeddedPostgres POSTGRES;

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
        // The real one when Foundation runs the Python service next to the tests.
        registry.add("platera.cognitive.token", () -> System.getenv()
                .getOrDefault("PLATERA_TEST_COGNITIVE_TOKEN", "test-only-cognitive-token-0123456789"));
    }

    @Autowired
    protected MockMvc mvc;

    @Autowired
    protected JdbcTemplate jdbc;

    protected ResultActions register(String email, String password) throws Exception {
        return post("/api/v1/auth/register", email, password);
    }

    protected ResultActions registerMerchant(String email, String password) throws Exception {
        return post("/api/v1/auth/register/merchant", email, password);
    }

    protected ResultActions signIn(String email, String password) throws Exception {
        return post("/api/v1/auth/login", email, password);
    }

    protected String signInToken(String email, String password) throws Exception {
        var body = signIn(email, password).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return JsonPath.read(body, "$.accessToken");
    }

    protected static String bearer(String token) {
        return "Bearer " + token;
    }

    private ResultActions post(String path, String email, String password) throws Exception {
        return mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post(path)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"" + email + "\",\"password\":\"" + password + "\"}"));
    }
}
