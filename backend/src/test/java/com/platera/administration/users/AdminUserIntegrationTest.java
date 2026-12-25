package com.platera.administration.users;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.everyItem;
import static org.hamcrest.Matchers.hasItem;
import static org.hamcrest.Matchers.not;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;

/** Admin account directory and self-service password change against real PostgreSQL. */
class AdminUserIntegrationTest extends PostgresIntegrationTest {
    private static final String NEW_PASSWORD = "a brand new passphrase";

    @Test
    void adminCanSearchAndFilterAccountsWithoutSecrets() throws Exception {
        register("directory.one@example.invalid", PASSWORD).andExpect(status().isCreated());
        registerMerchant("directory_two@example.invalid", PASSWORD).andExpect(status().isCreated());
        var admin = signInToken("admin@example.invalid", DEMO_PASSWORD);

        mvc.perform(get("/api/v1/admin/users").param("q", "DIRECTORY").header("Authorization", bearer(admin)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.total").value(2))
                .andExpect(jsonPath("$.items[?(@.email == 'directory_two@example.invalid')].role", hasItem("MERCHANT")))
                .andExpect(jsonPath("$.items[?(@.email == 'directory_two@example.invalid')].merchantApproval",
                        hasItem("PENDING")))
                .andExpect(jsonPath("$.items[?(@.email == 'directory.one@example.invalid')].role", hasItem("CUSTOMER")))
                .andExpect(jsonPath("$.items[?(@.email == 'directory.one@example.invalid')].merchantApproval",
                        org.hamcrest.Matchers.empty()))
                .andExpect(content().string(not(containsString("bcrypt"))))
                .andExpect(content().string(not(containsString("password"))));

        mvc.perform(get("/api/v1/admin/users").param("role", "MERCHANT").param("q", "directory")
                        .header("Authorization", bearer(admin)))
                .andExpect(jsonPath("$.total").value(1));
        mvc.perform(get("/api/v1/admin/users").param("role", "ADMIN").header("Authorization", bearer(admin)))
                .andExpect(jsonPath("$.items[*].role", everyItem(org.hamcrest.Matchers.is("ADMIN"))))
                .andExpect(jsonPath("$.items[*].email", hasItem("admin@example.invalid")));
    }

    @Test
    void searchTreatsWildcardsLiterally() throws Exception {
        register("wild%card@example.invalid", PASSWORD).andExpect(status().isCreated());
        register("wildxcard@example.invalid", PASSWORD).andExpect(status().isCreated());
        var admin = signInToken("admin@example.invalid", DEMO_PASSWORD);

        mvc.perform(get("/api/v1/admin/users").param("q", "wild%card").header("Authorization", bearer(admin)))
                .andExpect(jsonPath("$.total").value(1))
                .andExpect(jsonPath("$.items[0].email").value("wild%card@example.invalid"));
        mvc.perform(get("/api/v1/admin/users").param("q", "wild_card").header("Authorization", bearer(admin)))
                .andExpect(jsonPath("$.total").value(0));
    }

    @Test
    void detailShowsDecisionAndPasswordPresenceOnly() throws Exception {
        var admin = signInToken("admin@example.invalid", DEMO_PASSWORD);
        var id = jdbc.queryForObject("SELECT id FROM app_user WHERE email = 'merchant@example.invalid'", String.class);

        mvc.perform(get("/api/v1/admin/users/" + id).header("Authorization", bearer(admin)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.email").value("merchant@example.invalid"))
                .andExpect(jsonPath("$.status").value("ACTIVE"))
                .andExpect(jsonPath("$.merchantApproval").value("APPROVED"))
                .andExpect(jsonPath("$.hasPassword").value(true))
                .andExpect(jsonPath("$.passwordHash").doesNotExist());
        mvc.perform(get("/api/v1/admin/users/00000000-0000-0000-0000-000000000000")
                        .header("Authorization", bearer(admin)))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("USER_NOT_FOUND"));
        mvc.perform(get("/api/v1/admin/users/not-a-uuid").header("Authorization", bearer(admin)))
                .andExpect(status().isBadRequest());
    }

    @Test
    void directoryIsAdminOnly() throws Exception {
        register("nosy.customer@example.invalid", PASSWORD).andExpect(status().isCreated());
        var customer = signInToken("nosy.customer@example.invalid", PASSWORD);
        var merchant = signInToken("merchant@example.invalid", DEMO_PASSWORD);

        mvc.perform(get("/api/v1/admin/users")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/v1/admin/users").header("Authorization", bearer(customer)))
                .andExpect(status().isForbidden());
        mvc.perform(get("/api/v1/admin/users").header("Authorization", bearer(merchant)))
                .andExpect(status().isForbidden());
    }

    @Test
    void invalidDirectoryParametersAreRejected() throws Exception {
        var admin = signInToken("admin@example.invalid", DEMO_PASSWORD);
        mvc.perform(get("/api/v1/admin/users").param("size", "101").header("Authorization", bearer(admin)))
                .andExpect(status().isBadRequest());
        mvc.perform(get("/api/v1/admin/users").param("role", "ROOT").header("Authorization", bearer(admin)))
                .andExpect(status().isBadRequest());
        mvc.perform(get("/api/v1/admin/users").param("q", "x".repeat(255)).header("Authorization", bearer(admin)))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
        mvc.perform(get("/api/v1/admin/users").param("q", "a\0b").header("Authorization", bearer(admin)))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
    }

    @Test
    void userChangesOwnPasswordWithCurrentPassword() throws Exception {
        register("changer@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("changer@example.invalid", PASSWORD);

        changePassword(token, PASSWORD, NEW_PASSWORD).andExpect(status().isNoContent());

        signIn("changer@example.invalid", PASSWORD).andExpect(status().isUnauthorized());
        signIn("changer@example.invalid", NEW_PASSWORD).andExpect(status().isOk());
        assertThat(jdbc.queryForObject(
                "SELECT password_hash FROM app_user WHERE email = 'changer@example.invalid'", String.class))
                .startsWith("{bcrypt}");
    }

    @Test
    void passwordChangeRejectsWrongCurrentReuseAndBadInput() throws Exception {
        register("careful@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("careful@example.invalid", PASSWORD);

        changePassword(token, "not the password", NEW_PASSWORD)
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("CURRENT_PASSWORD_INCORRECT"));
        changePassword(token, PASSWORD, PASSWORD)
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("PASSWORD_UNCHANGED"));
        changePassword(token, PASSWORD, "short")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fields[0]").value("newPassword"));
        changePassword(token, PASSWORD, "é".repeat(40))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("PASSWORD_TOO_LONG"));
        mvc.perform(post("/api/v1/users/me/password").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"currentPassword\":\"" + PASSWORD + "\",\"newPassword\":\"" + NEW_PASSWORD + "\"}"))
                .andExpect(status().isUnauthorized());
        signIn("careful@example.invalid", PASSWORD).andExpect(status().isOk());
    }

    @Test
    void passwordChangeCannotTouchRoleOrApproval() throws Exception {
        registerMerchant("climber@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("climber@example.invalid", PASSWORD);

        mvc.perform(post("/api/v1/users/me/password").header("Authorization", bearer(token))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"currentPassword\":\"" + PASSWORD + "\",\"newPassword\":\"" + NEW_PASSWORD
                                + "\",\"role\":\"ADMIN\",\"merchantApproval\":\"APPROVED\",\"status\":\"ACTIVE\"}"))
                .andExpect(status().isNoContent());

        assertThat(jdbc.queryForObject(
                "SELECT role || ' ' || coalesce(merchant_approval, 'PENDING') FROM app_user "
                        + "WHERE email = 'climber@example.invalid'", String.class))
                .isEqualTo("MERCHANT PENDING");
    }

    @Test
    void repeatedWrongCurrentPasswordsAreThrottledPerAccount() throws Exception {
        register("token.thief@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("token.thief@example.invalid", PASSWORD);
        for (int attempt = 0; attempt < 5; attempt++) {
            changePassword(token, "guess number " + attempt, NEW_PASSWORD)
                    .andExpect(jsonPath("$.code").value("CURRENT_PASSWORD_INCORRECT"));
        }
        changePassword(token, PASSWORD, NEW_PASSWORD)
                .andExpect(status().isTooManyRequests())
                .andExpect(jsonPath("$.code").value("TOO_MANY_ATTEMPTS"));
        signIn("token.thief@example.invalid", PASSWORD).andExpect(status().isOk());
    }

    @Test
    void disabledAccountCannotChangePassword() throws Exception {
        register("frozen@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("frozen@example.invalid", PASSWORD);
        jdbc.update("UPDATE app_user SET status = 'DISABLED' WHERE email = 'frozen@example.invalid'");

        changePassword(token, PASSWORD, NEW_PASSWORD).andExpect(status().isUnauthorized());
    }

    private ResultActions changePassword(String token, String current, String next) throws Exception {
        var body = JsonPath.parse("{}").put("$", "currentPassword", current).put("$", "newPassword", next)
                .jsonString();
        return mvc.perform(post("/api/v1/users/me/password").header("Authorization", bearer(token))
                .contentType(MediaType.APPLICATION_JSON)
                .content(body));
    }
}
