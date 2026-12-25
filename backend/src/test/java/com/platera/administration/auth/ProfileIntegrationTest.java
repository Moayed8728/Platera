package com.platera.administration.auth;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.platera.administration.PostgresIntegrationTest;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;

/** Editing the caller's own profile against real PostgreSQL. */
class ProfileIntegrationTest extends PostgresIntegrationTest {
    @Test
    void userSetsAndClearsTheirOwnNameOnly() throws Exception {
        register("profile.mine@example.invalid", PASSWORD).andExpect(status().isCreated())
                .andExpect(jsonPath("$.displayName").doesNotExist());
        register("profile.other@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("profile.mine@example.invalid", PASSWORD);

        change(token, "{\"displayName\":\"  Nur Aisyah \\uD83C\\uDF5A \"}")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.email").value("profile.mine@example.invalid"))
                .andExpect(jsonPath("$.displayName").value("Nur Aisyah \uD83C\uDF5A"));
        mvc.perform(get("/api/v1/users/me").header("Authorization", bearer(token)))
                .andExpect(jsonPath("$.displayName").value("Nur Aisyah \uD83C\uDF5A"));
        signIn("profile.mine@example.invalid", PASSWORD)
                .andExpect(jsonPath("$.profile.displayName").value("Nur Aisyah \uD83C\uDF5A"));
        assertThat(nameOf("profile.other@example.invalid")).isNull();

        change(token, "{\"displayName\":null}").andExpect(status().isOk())
                .andExpect(jsonPath("$.displayName").doesNotExist());
        assertThat(nameOf("profile.mine@example.invalid")).isNull();
    }

    @Test
    void invalidOrPrivilegedChangesLeaveTheProfileUnchanged() throws Exception {
        registerMerchant("profile.climber@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("profile.climber@example.invalid", PASSWORD);
        change(token, "{\"displayName\":\"Kept\"}").andExpect(status().isOk());

        for (var body : List.of(
                "{}", "[]", "null", "",
                "{\"displayName\":\"   \"}",
                "{\"displayName\":\"a\\u0000b\"}",
                "{\"displayName\":\"" + "x".repeat(81) + "\"}",
                "{\"displayName\":7}",
                "{\"displayName\":{\"first\":\"x\"}}",
                "{\"displayName\":\"Boss\",\"role\":\"ADMIN\"}",
                "{\"displayName\":\"Boss\",\"merchantApproval\":\"APPROVED\"}",
                "{\"email\":\"other@example.invalid\"}")) {
            change(token, body).andExpect(status().isBadRequest());
        }

        assertThat(jdbc.queryForObject("SELECT display_name || ' ' || role || ' ' || merchant_approval FROM app_user "
                + "WHERE email = 'profile.climber@example.invalid'", String.class)).isEqualTo("Kept MERCHANT PENDING");
    }

    @Test
    void signedOutAndDisabledUsersCannotEdit() throws Exception {
        register("profile.disabled@example.invalid", PASSWORD).andExpect(status().isCreated());
        var token = signInToken("profile.disabled@example.invalid", PASSWORD);
        mvc.perform(patch("/api/v1/users/me").contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Nobody\"}")).andExpect(status().isUnauthorized());
        jdbc.update("UPDATE app_user SET status = 'DISABLED' WHERE email = 'profile.disabled@example.invalid'");
        change(token, "{\"displayName\":\"Nobody\"}").andExpect(status().isUnauthorized());
        assertThat(nameOf("profile.disabled@example.invalid")).isNull();
    }

    private String nameOf(String email) {
        return jdbc.queryForObject("SELECT display_name FROM app_user WHERE email = ?", String.class, email);
    }

    private ResultActions change(String token, String body) throws Exception {
        return mvc.perform(patch("/api/v1/users/me").header("Authorization", bearer(token))
                .contentType(MediaType.APPLICATION_JSON).characterEncoding(StandardCharsets.UTF_8).content(body));
    }
}
