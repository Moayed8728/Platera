package com.platera.administration.auth;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.platera.administration.PostgresIntegrationTest;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.security.crypto.password.PasswordEncoder;

/** Registration, sign-in, profile and route protection against real PostgreSQL. */
class AuthenticationIntegrationTest extends PostgresIntegrationTest {
    @Autowired
    PasswordEncoder passwords;

    @Test
    void migrationsApplyOnTopOfSeedData() {
        var versions = jdbc.queryForList(
                "SELECT coalesce(version, 'R') FROM flyway_schema_history WHERE success ORDER BY installed_rank",
                String.class);
        assertThat(versions).containsExactly("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11",
                "12", "13", "14", "15", "16", "R", "R", "R", "R");
        assertThat(jdbc.queryForObject(
                "SELECT status || ' ' || merchant_approval FROM app_user WHERE email = 'merchant@example.invalid'",
                String.class))
                .isEqualTo("ACTIVE APPROVED");
    }

    @Test
    void demoAccountsCanSignInWithTheirRoles() throws Exception {
        for (var account : new String[][] {
                {"customer@example.invalid", "CUSTOMER"}, {"merchant@example.invalid", "MERCHANT"},
                {"market@example.invalid", "MERCHANT"},
                {"pending.merchant@example.invalid", "MERCHANT"}, {"admin@example.invalid", "ADMIN"}}) {
            signIn(account[0], DEMO_PASSWORD)
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.profile.role").value(account[1]));
        }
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

        signIn("SignIn@example.invalid", PASSWORD)
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.tokenType").value("Bearer"))
                .andExpect(jsonPath("$.expiresIn").value(900))
                .andExpect(jsonPath("$.profile.merchantApproval").doesNotExist());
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
    void accountWithoutPasswordCannotSignIn() throws Exception {
        jdbc.update("INSERT INTO app_user (id, email, role) VALUES (?, 'no.password@example.invalid', 'CUSTOMER')",
                UUID.randomUUID());
        signIn("no.password@example.invalid", PASSWORD)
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
                UUID.randomUUID(), "second.admin@example.invalid", passwords.encode(PASSWORD));
        var admin = signInToken("second.admin@example.invalid", PASSWORD);

        mvc.perform(get("/api/v1/admin/statistics").header("Authorization", "Bearer " + customer))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.code").value("FORBIDDEN"));
        mvc.perform(get("/api/v1/admin/statistics").header("Authorization", "Bearer " + admin))
                .andExpect(status().isOk());
        mvc.perform(get("/api/v1/users/me").header("Authorization", "Bearer " + admin))
                .andExpect(jsonPath("$.role").value("ADMIN"));
    }

    @Test
    void customerCommerceRoutesRefuseOtherRolesBeforeAnyController() throws Exception {
        for (var email : new String[] {"admin@example.invalid", "merchant@example.invalid"}) {
            var token = signInToken(email, DEMO_PASSWORD);
            // The last path has no controller: 403 instead of 404 shows that the route rule itself refuses the role.
            for (var path : new String[] {"/api/v1/cart", "/api/v1/orders", "/api/v1/orders/" + UUID.randomUUID(),
                    "/api/v1/checkout/not-a-route"}) {
                mvc.perform(get(path).header("Authorization", "Bearer " + token))
                        .andExpect(status().isForbidden())
                        .andExpect(jsonPath("$.code").value("FORBIDDEN"));
            }
        }
        var customer = signInToken("customer@example.invalid", DEMO_PASSWORD);
        mvc.perform(get("/api/v1/orders").header("Authorization", "Bearer " + customer)).andExpect(status().isOk());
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

        for (var request : java.util.List.of(get("/api/v1/not-a-route"), post("/api/v1/users/me"),
                get("/api/v1/users"), get("/actuator/env"))) {
            mvc.perform(request.header("Authorization", "Bearer " + token)).andExpect(status().isForbidden());
        }
    }

    @Test
    void repeatedWrongPasswordsLockTheEmailEvenForTheRightPassword() throws Exception {
        register("throttled@example.invalid", PASSWORD).andExpect(status().isCreated());
        for (int attempt = 0; attempt < 5; attempt++) {
            signIn("throttled@example.invalid", "wrong password " + attempt)
                    .andExpect(status().isUnauthorized())
                    .andExpect(jsonPath("$.code").value("INVALID_CREDENTIALS"));
        }

        signIn("Throttled@Example.invalid", PASSWORD)
                .andExpect(status().isTooManyRequests())
                .andExpect(header().string("Retry-After", org.hamcrest.Matchers.matchesPattern("[1-9][0-9]*")))
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.code").value("TOO_MANY_ATTEMPTS"))
                .andExpect(content().string(org.hamcrest.Matchers.not(
                        org.hamcrest.Matchers.containsString("throttled@example.invalid"))));

        register("unthrottled@example.invalid", PASSWORD).andExpect(status().isCreated());
        signIn("unthrottled@example.invalid", PASSWORD).andExpect(status().isOk());
    }

    @Test
    void unknownEmailsAreThrottledLikeRegisteredOnes() throws Exception {
        for (int attempt = 0; attempt < 5; attempt++) {
            signIn("ghost@example.invalid", PASSWORD).andExpect(status().isUnauthorized());
        }
        signIn("ghost@example.invalid", PASSWORD)
                .andExpect(status().isTooManyRequests())
                .andExpect(jsonPath("$.code").value("TOO_MANY_ATTEMPTS"));
    }

    @Test
    void successfulSignInResetsTheFailureCount() throws Exception {
        register("forgetful@example.invalid", PASSWORD).andExpect(status().isCreated());
        for (int attempt = 0; attempt < 4; attempt++) {
            signIn("forgetful@example.invalid", "wrong password!").andExpect(status().isUnauthorized());
        }
        signIn("forgetful@example.invalid", PASSWORD).andExpect(status().isOk());
        for (int attempt = 0; attempt < 4; attempt++) {
            signIn("forgetful@example.invalid", "wrong password!").andExpect(status().isUnauthorized());
        }
        signIn("forgetful@example.invalid", PASSWORD).andExpect(status().isOk());
    }

}
