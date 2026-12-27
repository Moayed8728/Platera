package com.platera.administration.users;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

/** Audited account enable/disable and token revocation against real PostgreSQL. */
class AccountStatusIntegrationTest extends PostgresIntegrationTest {
    private static final String NEW_PASSWORD = "a brand new passphrase";

    @Autowired
    PasswordEncoder passwords;

    @Autowired
    JwtEncoder encoder;

    @Autowired
    PlatformTransactionManager transactions;

    String admin;

    @BeforeEach
    void signInAdmin() throws Exception {
        admin = signInToken("admin@example.invalid", DEMO_PASSWORD);
    }

    @Test
    void disableAndEnableAreAuditedAndNeverReviveOldTokens() throws Exception {
        var id = newCustomer("status.cycle@example.invalid");
        var oldToken = signInToken("status.cycle@example.invalid", PASSWORD);

        change(admin, id, "DISABLED", "  Repeated abuse reports  ")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(id.toString()))
                .andExpect(jsonPath("$.status").value("DISABLED"))
                .andExpect(jsonPath("$.hasPassword").value(true))
                .andExpect(jsonPath("$.tokenVersion").doesNotExist());
        profile(oldToken).andExpect(status().isUnauthorized());
        signIn("status.cycle@example.invalid", PASSWORD)
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.code").value("ACCOUNT_DISABLED"));

        change(admin, id, "ACTIVE", "Appeal accepted")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("ACTIVE"));
        profile(oldToken).andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("UNAUTHENTICATED"));
        profile(signInToken("status.cycle@example.invalid", PASSWORD)).andExpect(status().isOk());

        assertThat(auditOf(id)).containsExactly(
                "ACCOUNT_DISABLED:ACCOUNT:Repeated abuse reports", "ACCOUNT_ENABLED:ACCOUNT:Appeal accepted");
        mvc.perform(get("/api/v1/admin/audit").header("Authorization", bearer(admin)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.items[0].action").value("ACCOUNT_ENABLED"))
                .andExpect(jsonPath("$.items[0].subjectType").value("ACCOUNT"))
                .andExpect(jsonPath("$.items[0].actorEmail").value("admin@example.invalid"));
    }

    @Test
    void conflictsAndUnknownAccountsChangeNothing() throws Exception {
        var id = newCustomer("status.conflict@example.invalid");
        var self = idOf("admin@example.invalid");

        change(admin, id, "ACTIVE", "Already on").andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("STATUS_UNCHANGED"));
        change(admin, self, "DISABLED", "Me").andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("SELF_CHANGE"));
        change(admin, UUID.randomUUID(), "DISABLED", "Nobody").andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("USER_NOT_FOUND"));

        assertThat(auditOf(id)).isEmpty();
        assertThat(auditOf(self)).isEmpty();
        profile(admin).andExpect(status().isOk());
    }

    @Test
    void invalidBodiesAreRefused() throws Exception {
        var id = newCustomer("status.invalid@example.invalid");
        for (var body : List.of(
                "{\"status\":\"DISABLED\"}",
                "{\"reason\":\"No status\"}",
                "{\"status\":\"DISABLED\",\"reason\":\"   \"}",
                "{\"status\":\"DISABLED\",\"reason\":\"a\\u0000b\"}",
                "{\"status\":\"DISABLED\",\"reason\":\"a\\ud800b\"}",
                "{\"status\":\"DISABLED\",\"reason\":\"" + "x".repeat(501) + "\"}",
                "{\"status\":\"DELETED\",\"reason\":\"Unknown status\"}",
                "{\"status\":\"DISABLED\",\"reason\":\"Extra\",\"role\":\"ADMIN\"}")) {
            send(admin, id, body).andExpect(status().isBadRequest());
        }
        assertThat(statusOf(id)).isEqualTo("ACTIVE");
        assertThat(auditOf(id)).isEmpty();
    }

    @Test
    void onlyAdministratorsCanChangeStatus() throws Exception {
        var id = newCustomer("status.target@example.invalid");
        newCustomer("status.nosy@example.invalid");
        var customer = signInToken("status.nosy@example.invalid", PASSWORD);
        var merchant = signInToken("merchant@example.invalid", DEMO_PASSWORD);

        change(customer, id, "DISABLED", "No").andExpect(status().isForbidden());
        change(merchant, id, "DISABLED", "No").andExpect(status().isForbidden());
        mvc.perform(patch("/api/v1/admin/users/{id}/status", id).contentType(MediaType.APPLICATION_JSON)
                        .content(body("DISABLED", "No")))
                .andExpect(status().isUnauthorized());
        assertThat(statusOf(id)).isEqualTo("ACTIVE");
    }

    @Test
    void statusStaysWhenTheAuditRowCannotBeWritten() throws Exception {
        var id = newCustomer("status.rollback@example.invalid");
        var token = signInToken("status.rollback@example.invalid", PASSWORD);
        jdbc.execute("ALTER TABLE admin_audit_event ADD CONSTRAINT test_audit_failure "
                + "CHECK (reason <> 'force audit failure') NOT VALID");
        try {
            assertThatThrownBy(() -> change(admin, id, "DISABLED", "force audit failure"))
                    .hasStackTraceContaining("test_audit_failure");
        } finally {
            jdbc.execute("ALTER TABLE admin_audit_event DROP CONSTRAINT test_audit_failure");
        }
        assertThat(statusOf(id)).isEqualTo("ACTIVE");
        profile(token).andExpect(status().isOk());
    }

    /**
     * Both requests are authenticated while the administrator rows are locked, so each has passed the security chain
     * before either can change anything. Exactly one may win.
     */
    @Test
    void administratorsCannotDisableEachOtherAtOnce() throws Exception {
        var first = newAdmin("status.first.admin@example.invalid");
        var second = newAdmin("status.second.admin@example.invalid");
        var firstToken = signInToken("status.first.admin@example.invalid", PASSWORD);
        var secondToken = signInToken("status.second.admin@example.invalid", PASSWORD);

        try (var threads = Executors.newFixedThreadPool(2)) {
            var results = new TransactionTemplate(transactions).execute(held -> {
                jdbc.queryForList("SELECT id FROM app_user WHERE role = 'ADMIN' ORDER BY id FOR UPDATE");
                Callable<Integer> one = () -> change(firstToken, second, "DISABLED", "Race").andReturn()
                        .getResponse().getStatus();
                Callable<Integer> two = () -> change(secondToken, first, "DISABLED", "Race").andReturn()
                        .getResponse().getStatus();
                var submitted = List.of(threads.submit(one), threads.submit(two));
                awaitBlockedStatusChanges(2);
                return submitted;
            });
            assertThat(List.of(results.get(0).get(30, TimeUnit.SECONDS), results.get(1).get(30, TimeUnit.SECONDS)))
                    .containsExactlyInAnyOrder(200, 401);
        }

        assertThat(List.of(statusOf(first), statusOf(second))).containsExactlyInAnyOrder("ACTIVE", "DISABLED");
        assertThat(auditOf(first).size() + auditOf(second).size()).isEqualTo(1);
    }

    /** The password change passed the security chain first, then waits for the row that is being disabled. */
    @Test
    void aWaitingPasswordChangeCannotUndoADisable() throws Exception {
        var id = newCustomer("status.waiting@example.invalid");
        var token = signInToken("status.waiting@example.invalid", PASSWORD);

        try (var threads = Executors.newSingleThreadExecutor()) {
            var waiting = new TransactionTemplate(transactions).execute(held -> {
                jdbc.update("UPDATE app_user SET status = 'DISABLED', token_version = token_version + 1 WHERE id = ?", id);
                var submitted = threads.submit(() -> changePassword(token, PASSWORD).andReturn().getResponse().getStatus());
                awaitBlockedStatusChanges(1);
                return submitted;
            });
            assertThat(waiting.get(30, TimeUnit.SECONDS)).isEqualTo(401);
        }

        assertThat(jdbc.queryForObject("SELECT status || ' ' || token_version FROM app_user WHERE id = ?",
                String.class, id)).isEqualTo("DISABLED 1");
    }

    /** The statement is the one documented under "Administrator provisioning" in docs/modules/administration.md. */
    @Test
    void documentedProvisioningPromotesOneSignedUpCustomer() throws Exception {
        newCustomer("status.promoted@example.invalid");
        var customerToken = signInToken("status.promoted@example.invalid", PASSWORD);
        var promote = """
                UPDATE app_user SET role = 'ADMIN', token_version = token_version + 1
                WHERE email = ? AND role = 'CUSTOMER' AND status = 'ACTIVE' AND password_hash IS NOT NULL
                """;

        assertThat(jdbc.update(promote, "status.promoted@example.invalid")).isEqualTo(1);
        profile(customerToken).andExpect(status().isUnauthorized());
        profile(signInToken("status.promoted@example.invalid", PASSWORD)).andExpect(jsonPath("$.role").value("ADMIN"));

        assertThat(jdbc.update(promote, "status.promoted@example.invalid")).isZero();
        assertThat(jdbc.update(promote, "merchant@example.invalid")).isZero();
        change(admin, idOf("status.promoted@example.invalid"), "DISABLED", "Test over").andExpect(status().isOk());
    }

    @Test
    void passwordChangeRevokesEveryExistingToken() throws Exception {
        newCustomer("status.password@example.invalid");
        var phone = signInToken("status.password@example.invalid", PASSWORD);
        var laptop = signInToken("status.password@example.invalid", PASSWORD);

        changePassword(phone, "not the password").andExpect(status().isBadRequest());
        profile(phone).andExpect(status().isOk());

        changePassword(phone, PASSWORD).andExpect(status().isNoContent());
        profile(phone).andExpect(status().isUnauthorized());
        profile(laptop).andExpect(status().isUnauthorized());
        profile(signInToken("status.password@example.invalid", NEW_PASSWORD)).andExpect(status().isOk());
    }

    @Test
    void tokensWithoutTheCurrentVersionAreRefused() throws Exception {
        var id = newCustomer("status.legacy@example.invalid");

        profile(sign(id, null)).andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("UNAUTHENTICATED"));
        profile(sign(id, 1L)).andExpect(status().isUnauthorized());
        profile(sign(id, "0")).andExpect(status().isUnauthorized());
        profile(sign(id, 0L)).andExpect(status().isOk());
    }

    private String sign(UUID id, Object version) {
        var now = Instant.now();
        var claims = JwtClaimsSet.builder().issuer("platera-api").audience(List.of("platera-mobile"))
                .subject(id.toString()).issuedAt(now).expiresAt(now.plusSeconds(60));
        if (version != null) {
            claims.claim("token_version", version);
        }
        return encoder.encode(JwtEncoderParameters.from(JwsHeader.with(MacAlgorithm.HS256).build(), claims.build()))
                .getTokenValue();
    }

    private void awaitBlockedStatusChanges(int expected) {
        for (int attempt = 0; attempt < 200; attempt++) {
            // Statistics are otherwise cached for the whole transaction.
            jdbc.execute("SELECT pg_stat_clear_snapshot()");
            if (jdbc.queryForObject("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock' "
                    + "AND (query ILIKE '%for no key update%' OR query ILIKE 'update app_user%')", Integer.class) == expected) {
                return;
            }
            try {
                Thread.sleep(50);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                break;
            }
        }
        throw new AssertionError("Status changes did not reach the lock");
    }

    private UUID newCustomer(String email) throws Exception {
        register(email, PASSWORD).andExpect(status().isCreated());
        return idOf(email);
    }

    private UUID newAdmin(String email) {
        jdbc.update("INSERT INTO app_user (id, email, role, password_hash) VALUES (?, ?, 'ADMIN', ?)",
                UUID.randomUUID(), email, passwords.encode(PASSWORD));
        return idOf(email);
    }

    private UUID idOf(String email) {
        return jdbc.queryForObject("SELECT id FROM app_user WHERE email = ?", UUID.class, email);
    }

    private String statusOf(UUID id) {
        return jdbc.queryForObject("SELECT status FROM app_user WHERE id = ?", String.class, id);
    }

    private List<String> auditOf(UUID id) {
        return jdbc.queryForList("SELECT action || ':' || subject_type || ':' || reason FROM admin_audit_event "
                + "WHERE subject_id = ? ORDER BY occurred_at", String.class, id);
    }

    private ResultActions profile(String token) throws Exception {
        return mvc.perform(get("/api/v1/users/me").header("Authorization", bearer(token)));
    }

    private ResultActions changePassword(String token, String current) throws Exception {
        return mvc.perform(post("/api/v1/users/me/password").header("Authorization", bearer(token))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"currentPassword\":\"" + current + "\",\"newPassword\":\"" + NEW_PASSWORD + "\"}"));
    }

    private ResultActions change(String token, UUID id, String status, String reason) throws Exception {
        return send(token, id, body(status, reason));
    }

    private ResultActions send(String token, UUID id, String body) throws Exception {
        return mvc.perform(patch("/api/v1/admin/users/{id}/status", id).header("Authorization", bearer(token))
                .contentType(MediaType.APPLICATION_JSON)
                .content(body));
    }

    private static String body(String status, String reason) {
        return JsonPath.parse("{}").put("$", "status", status).put("$", "reason", reason).jsonString();
    }
}
