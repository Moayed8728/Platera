package com.platera.administration.merchant;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;

/** Merchant self-registration, administrator approval and approved-merchant route protection. */
class MerchantApprovalIntegrationTest extends PostgresIntegrationTest {
    static final String ADMIN = "admin@example.invalid";

    @Test
    void merchantRegistrationStartsPendingAndCanSignIn() throws Exception {
        registerMerchant("Shop.Owner@example.invalid", PASSWORD)
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.email").value("shop.owner@example.invalid"))
                .andExpect(jsonPath("$.role").value("MERCHANT"))
                .andExpect(jsonPath("$.merchantApproval").value("PENDING"));

        var token = signInToken("shop.owner@example.invalid", PASSWORD);
        mvc.perform(get("/api/v1/users/me").header("Authorization", bearer(token)))
                .andExpect(jsonPath("$.merchantApproval").value("PENDING"));
    }

    @Test
    void merchantRegistrationRejectsTakenEmailAndBadInput() throws Exception {
        registerMerchant("customer@example.invalid", PASSWORD)
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("EMAIL_UNAVAILABLE"));
        registerMerchant("not-an-email", "short")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fields.length()").value(2));
    }

    @Test
    void onlyApprovedMerchantsPassTheMerchantRouteGate() throws Exception {
        registerMerchant("waiting.shop@example.invalid", PASSWORD).andExpect(status().isCreated());
        var pending = signInToken("waiting.shop@example.invalid", PASSWORD);
        var approved = signInToken("merchant@example.invalid", DEMO_PASSWORD);
        var customer = signInToken("customer@example.invalid", DEMO_PASSWORD);
        var admin = signInToken(ADMIN, DEMO_PASSWORD);
        var path = "/api/v1/merchant/stores/20000000-0000-4000-8000-000000000001/listings";

        for (var refused : List.of(pending, customer, admin)) {
            mvc.perform(get(path).header("Authorization", bearer(refused)))
                    .andExpect(status().isForbidden())
                    .andExpect(jsonPath("$.code").value("FORBIDDEN"));
        }
        // MER-002 serves POST on this path; a GET that passes the gate reaches routing (405), not the 403 gate.
        mvc.perform(get(path).header("Authorization", bearer(approved))).andExpect(status().isMethodNotAllowed());
    }

    @Test
    void adminListsPendingMerchantsOldestFirst() throws Exception {
        registerMerchant("queue.one@example.invalid", PASSWORD).andExpect(status().isCreated());
        registerMerchant("queue.two@example.invalid", PASSWORD).andExpect(status().isCreated());
        var admin = signInToken(ADMIN, DEMO_PASSWORD);

        var body = mvc.perform(get("/api/v1/admin/merchants").param("size", "100")
                        .header("Authorization", bearer(admin)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.page").value(0))
                .andExpect(jsonPath("$.size").value(100))
                .andReturn().getResponse().getContentAsString();
        List<String> emails = JsonPath.read(body, "$.items[*].email");
        List<String> approvals = JsonPath.read(body, "$.items[*].approval");

        assertThat(emails).contains("pending.merchant@example.invalid", "queue.one@example.invalid",
                "queue.two@example.invalid");
        assertThat(emails.indexOf("queue.one@example.invalid")).isLessThan(emails.indexOf("queue.two@example.invalid"));
        assertThat(emails).doesNotContain("merchant@example.invalid", "customer@example.invalid");
        assertThat(approvals).containsOnly("PENDING");
        assertThat(body).doesNotContain("password");
    }

    @Test
    void approvalGrantsMerchantAccessToExistingTokens() throws Exception {
        var merchantId = registerAndReturnId("to.approve@example.invalid");
        var merchant = signInToken("to.approve@example.invalid", PASSWORD);
        var admin = signInToken(ADMIN, DEMO_PASSWORD);

        decide(admin, merchantId, "{\"status\":\"APPROVED\",\"reason\":\"  Documents verified  \"}")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.subjectId").value(merchantId.toString()))
                .andExpect(jsonPath("$.status").value("APPROVED"))
                .andExpect(jsonPath("$.updatedAt").isNotEmpty());

        mvc.perform(get("/api/v1/users/me").header("Authorization", bearer(merchant)))
                .andExpect(jsonPath("$.merchantApproval").value("APPROVED"));
        mvc.perform(get("/api/v1/merchant/anything").header("Authorization", bearer(merchant)))
                .andExpect(status().isNotFound());
        var adminId = jdbc.queryForObject("SELECT id FROM app_user WHERE email = ?", UUID.class, ADMIN);
        assertThat(jdbc.queryForMap(
                "SELECT merchant_decision_reason, merchant_decided_by FROM app_user WHERE id = ?", merchantId))
                .containsEntry("merchant_decision_reason", "Documents verified")
                .containsEntry("merchant_decided_by", adminId);
    }

    @Test
    void rejectedMerchantSeesTheReasonAndStaysBlocked() throws Exception {
        var merchantId = registerAndReturnId("to.reject@example.invalid");
        var admin = signInToken(ADMIN, DEMO_PASSWORD);

        decide(admin, merchantId, "{\"status\":\"REJECTED\",\"reason\":\"Store address could not be verified\"}")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("REJECTED"));

        var merchant = signInToken("to.reject@example.invalid", PASSWORD);
        mvc.perform(get("/api/v1/users/me").header("Authorization", bearer(merchant)))
                .andExpect(jsonPath("$.merchantApproval").value("REJECTED"));
        mvc.perform(get("/api/v1/merchant/anything").header("Authorization", bearer(merchant)))
                .andExpect(status().isForbidden());
        mvc.perform(get("/api/v1/admin/merchants").param("approval", "REJECTED")
                        .header("Authorization", bearer(admin)))
                .andExpect(jsonPath("$.items[?(@.email == 'to.reject@example.invalid')].decisionReason")
                        .value("Store address could not be verified"));
    }

    @Test
    void aDecisionCannotBeMadeTwice() throws Exception {
        var merchantId = registerAndReturnId("decided.once@example.invalid");
        var admin = signInToken(ADMIN, DEMO_PASSWORD);
        decide(admin, merchantId, "{\"status\":\"APPROVED\",\"reason\":\"ok\"}").andExpect(status().isOk());

        decide(admin, merchantId, "{\"status\":\"REJECTED\",\"reason\":\"changed my mind\"}")
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("ALREADY_DECIDED"));
    }

    @Test
    void decisionsNeedAPendingMerchantAndAValidBody() throws Exception {
        var admin = signInToken(ADMIN, DEMO_PASSWORD);
        var customerId = jdbc.queryForObject(
                "SELECT id FROM app_user WHERE email = 'customer@example.invalid'", UUID.class);
        var merchantId = registerAndReturnId("bad.request@example.invalid");

        decide(admin, UUID.randomUUID(), "{\"status\":\"APPROVED\",\"reason\":\"x\"}")
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("MERCHANT_NOT_FOUND"));
        decide(admin, customerId, "{\"status\":\"APPROVED\",\"reason\":\"x\"}")
                .andExpect(status().isNotFound());
        decide(admin, merchantId, "{\"status\":\"APPROVED\",\"reason\":\"   \"}")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fields[0]").value("reason"));
        decide(admin, merchantId, "{\"status\":\"PENDING\",\"reason\":\"x\"}")
                .andExpect(status().isBadRequest());
        decide(admin, merchantId, "{\"status\":\"APPROVED\",\"reason\":\"" + "x".repeat(501) + "\"}")
                .andExpect(status().isBadRequest());
        for (var unstorable : List.of("a\\u0000b", "a\\ud800b")) {
            decide(admin, merchantId, "{\"status\":\"APPROVED\",\"reason\":\"" + unstorable + "\"}")
                    .andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.fields[0]").value("reason"));
        }
        mvc.perform(get("/api/v1/admin/merchants").param("size", "500").header("Authorization", bearer(admin)))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
        mvc.perform(get("/api/v1/admin/merchants").param("approval", "MAYBE").header("Authorization", bearer(admin)))
                .andExpect(status().isBadRequest());
        assertThat(jdbc.queryForObject("SELECT merchant_approval FROM app_user WHERE id = ?", String.class,
                merchantId)).isEqualTo("PENDING");
    }

    @Test
    void aPageFarPastTheEndIsEmpty() throws Exception {
        registerAndReturnId("far.page@example.invalid");
        mvc.perform(get("/api/v1/admin/merchants").param("page", "2147483647").param("size", "100")
                        .header("Authorization", bearer(signInToken(ADMIN, DEMO_PASSWORD))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.items").isEmpty())
                .andExpect(jsonPath("$.total").value(org.hamcrest.Matchers.greaterThanOrEqualTo(1)));
    }

    @Test
    void onlyAdministratorsCanReviewMerchants() throws Exception {
        var merchantId = registerAndReturnId("self.approver@example.invalid");
        var self = signInToken("self.approver@example.invalid", PASSWORD);
        var approvedMerchant = signInToken("merchant@example.invalid", DEMO_PASSWORD);
        var customer = signInToken("customer@example.invalid", DEMO_PASSWORD);

        for (var token : List.of(self, approvedMerchant, customer)) {
            decide(token, merchantId, "{\"status\":\"APPROVED\",\"reason\":\"let me in\"}")
                    .andExpect(status().isForbidden());
            mvc.perform(get("/api/v1/admin/merchants").header("Authorization", bearer(token)))
                    .andExpect(status().isForbidden());
        }
        mvc.perform(patch("/api/v1/admin/merchants/" + merchantId + "/approval")
                        .contentType(MediaType.APPLICATION_JSON).content("{\"status\":\"APPROVED\",\"reason\":\"x\"}"))
                .andExpect(status().isUnauthorized());
        assertThat(jdbc.queryForObject("SELECT merchant_approval FROM app_user WHERE id = ?", String.class,
                merchantId)).isEqualTo("PENDING");
    }

    private UUID registerAndReturnId(String email) throws Exception {
        var body = registerMerchant(email, PASSWORD)
                .andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString();
        return UUID.fromString(JsonPath.read(body, "$.id"));
    }

    private ResultActions decide(String token, UUID merchantId, String json) throws Exception {
        return mvc.perform(patch("/api/v1/admin/merchants/" + merchantId + "/approval")
                .header("Authorization", bearer(token))
                .contentType(MediaType.APPLICATION_JSON)
                .content(json));
    }
}
