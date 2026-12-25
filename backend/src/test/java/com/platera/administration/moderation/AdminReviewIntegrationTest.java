package com.platera.administration.moderation;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.platera.administration.PostgresIntegrationTest;
import com.platera.merchant.MerchantCatalog;
import com.platera.merchant.MerchantCatalog.Eligibility;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;

class AdminReviewIntegrationTest extends PostgresIntegrationTest {
    private static final Instant NOW = Instant.parse("2027-01-10T00:00:00Z");

    @Autowired
    MerchantCatalog catalog;

    String admin;

    @BeforeEach
    void signInAdmin() throws Exception {
        admin = signInToken("admin@example.invalid", DEMO_PASSWORD);
    }

    @Test
    void hidingAListingRemovesItFromTheCatalogAndIsAudited() throws Exception {
        var listing = listingOfNewMerchant("hide.shop@example.invalid", "APPROVED");
        assertThat(catalog.offer(listing, NOW).orElseThrow().eligibility()).isEqualTo(Eligibility.AVAILABLE);

        moderate(listing, "HIDDEN", "Photo shows a different product")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.subjectId").value(listing.toString()))
                .andExpect(jsonPath("$.status").value("HIDDEN"));
        assertThat(catalog.offer(listing, NOW).orElseThrow().eligibility()).isEqualTo(Eligibility.INACTIVE);
        assertThat(catalog.availableOffers(NOW)).noneMatch(offer -> offer.listingId().equals(listing));

        moderate(listing, "HIDDEN", "Again").andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("MODERATION_UNCHANGED"));

        moderate(listing, "VISIBLE", "Merchant fixed the photo").andExpect(status().isOk());
        assertThat(catalog.offer(listing, NOW).orElseThrow().eligibility()).isEqualTo(Eligibility.AVAILABLE);

        assertThat(jdbc.queryForList(
                "SELECT action || ':' || reason FROM admin_audit_event WHERE subject_id = ? ORDER BY occurred_at",
                String.class, listing))
                .containsExactly("LISTING_HIDDEN:Photo shows a different product",
                        "LISTING_SHOWN:Merchant fixed the photo");
    }

    @Test
    void catalogShowsOnlyListingsOfApprovedMerchants() throws Exception {
        var pending = listingOfNewMerchant("pending.shop@example.invalid", "PENDING");
        var rejected = listingOfNewMerchant("rejected.shop@example.invalid", "REJECTED");
        assertThat(catalog.offer(pending, NOW).orElseThrow().eligibility()).isEqualTo(Eligibility.INACTIVE);
        assertThat(catalog.offer(rejected, NOW).orElseThrow().eligibility()).isEqualTo(Eligibility.INACTIVE);

        var merchantId = jdbc.queryForObject(
                "SELECT s.merchant_id FROM listing l JOIN store s ON s.id = l.store_id WHERE l.id = ?",
                UUID.class, pending);
        mvc.perform(patch("/api/v1/admin/merchants/{id}/approval", merchantId)
                        .header(HttpHeaders.AUTHORIZATION, bearer(admin))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"status\":\"APPROVED\",\"reason\":\"Store visited\"}"))
                .andExpect(status().isOk());
        assertThat(catalog.offer(pending, NOW).orElseThrow().eligibility()).isEqualTo(Eligibility.AVAILABLE);
        assertThat(catalog.activeStores()).anyMatch(store -> store.merchantId().equals(merchantId));
    }

    @Test
    void adminListsListingsByModeration() throws Exception {
        var listing = listingOfNewMerchant("listed.shop@example.invalid", "APPROVED");
        moderate(listing, "HIDDEN", "Expired label").andExpect(status().isOk());

        var body = mvc.perform(get("/api/v1/admin/listings").param("moderation", "HIDDEN").param("size", "100")
                        .header(HttpHeaders.AUTHORIZATION, bearer(admin)))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(JsonPath.<java.util.List<String>>read(body, "$.items[*].id")).contains(listing.toString());
        assertThat(JsonPath.<java.util.List<String>>read(body, "$.items[*].moderation")).containsOnly("HIDDEN");
        assertThat(JsonPath.<java.util.List<String>>read(body, "$.items[?(@.id == '" + listing + "')].merchantEmail"))
                .containsExactly("listed.shop@example.invalid");
        assertThat(JsonPath.<java.util.List<String>>read(body, "$.items[?(@.id == '" + listing + "')].discountedPrice"))
                .containsExactly("6.00");
    }

    @Test
    void moderationRejectsUnknownListingsBlankReasonsAndNonAdmins() throws Exception {
        moderate(UUID.randomUUID(), "HIDDEN", "Not real").andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("LISTING_NOT_FOUND"));
        for (var reason : new String[] {"  ", "a\\u0000b", "a\\ud800b"}) {
            moderate(UUID.randomUUID(), "HIDDEN", reason).andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
        }

        var customer = signInToken("customer@example.invalid", DEMO_PASSWORD);
        mvc.perform(get("/api/v1/admin/listings").header(HttpHeaders.AUTHORIZATION, bearer(customer)))
                .andExpect(status().isForbidden());
        mvc.perform(get("/api/v1/admin/audit").header(HttpHeaders.AUTHORIZATION, bearer(customer)))
                .andExpect(status().isForbidden());
        mvc.perform(get("/api/v1/admin/overview")).andExpect(status().isUnauthorized());
    }

    @Test
    void merchantDecisionsAppearInTheAuditLogNewestFirst() throws Exception {
        registerMerchant("audited.shop@example.invalid", PASSWORD).andExpect(status().isCreated());
        var merchantId = jdbc.queryForObject(
                "SELECT id FROM app_user WHERE email = 'audited.shop@example.invalid'", UUID.class);
        mvc.perform(patch("/api/v1/admin/merchants/{id}/approval", merchantId)
                        .header(HttpHeaders.AUTHORIZATION, bearer(admin))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"status\":\"REJECTED\",\"reason\":\"No food licence\"}"))
                .andExpect(status().isOk());

        mvc.perform(get("/api/v1/admin/audit").param("size", "1").header(HttpHeaders.AUTHORIZATION, bearer(admin)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.items[0].action").value("MERCHANT_REJECTED"))
                .andExpect(jsonPath("$.items[0].subjectType").value("MERCHANT"))
                .andExpect(jsonPath("$.items[0].subjectId").value(merchantId.toString()))
                .andExpect(jsonPath("$.items[0].actorEmail").value("admin@example.invalid"))
                .andExpect(jsonPath("$.items[0].reason").value("No food licence"))
                .andExpect(jsonPath("$.size").value(1));
    }

    @Test
    void auditRowsCannotBeChangedOrDeleted() throws Exception {
        var listing = listingOfNewMerchant("evidence.shop@example.invalid", "APPROVED");
        moderate(listing, "HIDDEN", "Evidence").andExpect(status().isOk());

        assertThatThrownBy(() -> jdbc.update("UPDATE admin_audit_event SET reason = 'edited' WHERE subject_id = ?",
                listing)).hasMessageContaining("append-only");
        assertThatThrownBy(() -> jdbc.update("DELETE FROM admin_audit_event WHERE subject_id = ?", listing))
                .hasMessageContaining("append-only");
    }

    @Test
    void overviewCountsAccountsAndListings() throws Exception {
        var body = mvc.perform(get("/api/v1/admin/overview").header(HttpHeaders.AUTHORIZATION, bearer(admin)))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        long customers = jdbc.queryForObject("SELECT count(*) FROM app_user WHERE role = 'CUSTOMER'", Long.class);
        long hidden = jdbc.queryForObject(
                "SELECT count(*) FROM listing WHERE moderation_status = 'HIDDEN'", Long.class);
        assertThat(((Number) JsonPath.read(body, "$.customers")).longValue()).isEqualTo(customers);
        assertThat(((Number) JsonPath.read(body, "$.listingsHidden")).longValue()).isEqualTo(hidden);
        assertThat(((Number) JsonPath.read(body, "$.merchantsApproved")).longValue()).isGreaterThanOrEqualTo(2);
        assertThat(((Number) JsonPath.read(body, "$.admins")).longValue()).isGreaterThanOrEqualTo(1);
    }

    @Test
    void overviewCountsOnlyWhatCustomersCanBuy() throws Exception {
        long stores = overviewCount("storesActive");
        long available = overviewCount("listingsAvailable");

        listingOfNewMerchant("overview.pending@example.invalid", "PENDING");
        assertThat(overviewCount("storesActive")).isEqualTo(stores);
        assertThat(overviewCount("listingsAvailable")).isEqualTo(available);

        var listing = listingOfNewMerchant("overview.approved@example.invalid", "APPROVED");
        assertThat(overviewCount("storesActive")).isEqualTo(stores + 1);
        assertThat(overviewCount("listingsAvailable")).isEqualTo(available + 1);

        moderate(listing, "HIDDEN", "Not for sale").andExpect(status().isOk());
        assertThat(overviewCount("storesActive")).isEqualTo(stores + 1);
        assertThat(overviewCount("listingsAvailable")).isEqualTo(available);
    }

    private long overviewCount(String field) throws Exception {
        var body = mvc.perform(get("/api/v1/admin/overview").header(HttpHeaders.AUTHORIZATION, bearer(admin)))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        return ((Number) JsonPath.read(body, "$." + field)).longValue();
    }

    private ResultActions moderate(UUID listing, String status, String reason) throws Exception {
        return mvc.perform(patch("/api/v1/admin/listings/{id}/moderation", listing)
                .header(HttpHeaders.AUTHORIZATION, bearer(admin))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"" + status + "\",\"reason\":\"" + reason + "\"}"));
    }

    /** A merchant in the given approval state with one store, product, stocked listing and future expiry. */
    private UUID listingOfNewMerchant(String email, String approval) {
        var merchant = UUID.randomUUID();
        var store = UUID.randomUUID();
        var product = UUID.randomUUID();
        var listing = UUID.randomUUID();
        jdbc.update("INSERT INTO app_user (id, email, role, merchant_approval) VALUES (?, ?, 'MERCHANT', ?)",
                merchant, email, approval);
        jdbc.update("INSERT INTO store (id, merchant_id, name, city) VALUES (?, ?, ?, 'Johor Bahru')",
                store, merchant, "Store of " + email);
        jdbc.update("INSERT INTO product (id, name, package_quantity, package_unit) VALUES (?, 'Test rice', 1, 'EACH')",
                product);
        jdbc.update("INSERT INTO listing (id, store_id, product_id, original_price, discounted_price, expires_at, active)"
                + " VALUES (?, ?, ?, 10.00, 6.00, '2030-01-01T00:00:00Z', true)", listing, store, product);
        jdbc.update("INSERT INTO inventory (listing_id, on_hand, reserved) VALUES (?, 5, 0)", listing);
        return listing;
    }
}
