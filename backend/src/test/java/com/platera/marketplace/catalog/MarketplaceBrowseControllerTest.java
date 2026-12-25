package com.platera.marketplace.catalog;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import org.springframework.dao.DataAccessResourceFailureException;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import com.platera.core.config.WebSecurityTestConfiguration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(MarketplaceBrowseController.class)
@WebSecurityTestConfiguration
class MarketplaceBrowseControllerTest {
    private static final UUID STORE_ID = UUID.fromString("11111111-1111-4111-8111-111111111111");
    private static final UUID LISTING_ID = UUID.fromString("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1");

    @Autowired
    MockMvc mvc;

    @MockitoBean
    CatalogReadPort catalog;

    @MockitoBean
    PickupReadPort pickup;

    @Test
    void listsStoresAsAReadOnlyPage() throws Exception {
        when(catalog.findStores(0, 20)).thenReturn(new CatalogReadPort.Page<>(
                List.of(new CatalogReadPort.Store(STORE_ID, "Taman Surplus Grocer", "Johor Bahru")),
                0, 20, 1));

        mvc.perform(get("/api/v1/stores"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.items[0].id").value(STORE_ID.toString()))
                .andExpect(jsonPath("$.items[0].name").value("Taman Surplus Grocer"))
                .andExpect(jsonPath("$.total").value(1));
    }

    @Test
    void passesBrowseFiltersAndReturnsListingDetails() throws Exception {
        var listing = new CatalogReadPort.Listing(LISTING_ID, STORE_ID, UUID.randomUUID(), UUID.randomUUID(),
                "Chicken breast", new BigDecimal("18.00"), new BigDecimal("12.00"),
                Instant.parse("2030-01-01T00:00:00Z"), new BigDecimal("500.000"), "G", 4);
        when(catalog.findListings(eq(STORE_ID), eq(0), eq(20), eq("chicken"),
                eq(new BigDecimal("15.00")), eq(CatalogReadPort.Sort.PRICE_ASC)))
                .thenReturn(Optional.of(new CatalogReadPort.Page<>(List.of(listing), 0, 20, 1)));

        mvc.perform(get("/api/v1/stores/{storeId}/listings", STORE_ID)
                        .queryParam("q", "chicken")
                        .queryParam("maxPrice", "15.00")
                        .queryParam("sort", "PRICE_ASC"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.items[0].discountedPrice").value("12.00"))
                .andExpect(jsonPath("$.items[0].packageQuantity").value("500"))
                .andExpect(jsonPath("$.items[0].availablePackages").value(4));

        when(catalog.findListing(LISTING_ID)).thenReturn(Optional.of(listing));
        mvc.perform(get("/api/v1/listings/{listingId}", LISTING_ID))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.name").value("Chicken breast"));
    }

    @Test
    void discoversAvailableOffersWithAValidatedCategoryAndSearch() throws Exception {
        var offer = new CatalogReadPort.Listing(LISTING_ID, STORE_ID, UUID.randomUUID(), null,
                "Pandan buns", new BigDecimal("11.00"), new BigDecimal("7.00"),
                Instant.parse("2030-01-01T00:00:00Z"), new BigDecimal("250"), "G", 7, "Bakery", "Pickup counter");
        when(catalog.discover(0, 8, "pandan", "Bakery", new BigDecimal("7.00"),
                CatalogReadPort.Sort.SAVINGS_DESC))
                .thenReturn(new CatalogReadPort.Page<>(List.of(offer), 0, 8, 1));

        mvc.perform(get("/api/v1/listings").queryParam("size", "8").queryParam("q", "pandan")
                        .queryParam("category", "Bakery").queryParam("maxPrice", "7.00")
                        .queryParam("sort", "SAVINGS_DESC"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.items[0].category").value("Bakery"))
                .andExpect(jsonPath("$.items[0].description").value("Pickup counter"))
                .andExpect(jsonPath("$.items[0].availablePackages").value(7));
        mvc.perform(get("/api/v1/listings").queryParam("size", "101"))
                .andExpect(status().isBadRequest());
        mvc.perform(get("/api/v1/listings").queryParam("maxPrice", "7.0"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void searchesAcrossStorePages() throws Exception {
        var store = new CatalogReadPort.Store(STORE_ID, "Seroja Grocer", "Johor Bahru");
        when(catalog.findStores(0, 20, "sero", "Supermarket"))
                .thenReturn(new CatalogReadPort.Page<>(List.of(store), 0, 20, 1));

        mvc.perform(get("/api/v1/stores").queryParam("q", "sero").queryParam("category", "Supermarket"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.items[0].name").value("Seroja Grocer"))
                .andExpect(jsonPath("$.total").value(1));
    }

    @Test
    void rejectsInvalidBrowseFilters() throws Exception {
        mvc.perform(get("/api/v1/stores/{storeId}/listings", STORE_ID)
                        .queryParam("size", "101")
                        .queryParam("sort", "NOT_A_SORT"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void returnsNotFoundForMissingListing() throws Exception {
        when(catalog.findListing(any())).thenReturn(Optional.empty());
        mvc.perform(get("/api/v1/listings/{listingId}", LISTING_ID))
                .andExpect(status().isNotFound())
                .andExpect(content().contentTypeCompatibleWith("application/problem+json"))
                .andExpect(jsonPath("$.code").value("LISTING_NOT_FOUND"));
    }

    @Test
    void databaseFailureIsSafeUnavailableProblem() throws Exception {
        when(catalog.findStores(0, 20)).thenThrow(new DataAccessResourceFailureException("synthetic database detail"));
        mvc.perform(get("/api/v1/stores"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(content().contentTypeCompatibleWith("application/problem+json"))
                .andExpect(jsonPath("$.code").value("CATALOG_UNAVAILABLE"))
                .andExpect(jsonPath("$.detail").value("The catalog is temporarily unavailable."));
    }

    @Test
    void returnsNotFoundWhenStoreDoesNotExist() throws Exception {
        when(catalog.findListings(eq(STORE_ID), eq(0), eq(20), any(), any(), any()))
                .thenReturn(Optional.empty());
        mvc.perform(get("/api/v1/stores/{storeId}/listings", STORE_ID))
                .andExpect(status().isNotFound());
    }

    @Test
    void passesPaginationParametersThroughToTheCatalogPort() throws Exception {
        var listing = new CatalogReadPort.Listing(LISTING_ID, STORE_ID, UUID.randomUUID(), UUID.randomUUID(),
                "Jasmine rice", new BigDecimal("8.50"), new BigDecimal("5.50"),
                Instant.parse("2030-01-01T00:00:00Z"), new BigDecimal("1"), "G", 7);
        when(catalog.findListings(eq(STORE_ID), eq(1), eq(2), isNull(), isNull(), isNull()))
                .thenReturn(Optional.of(new CatalogReadPort.Page<>(List.of(listing), 1, 2, 3)));

        mvc.perform(get("/api/v1/stores/{storeId}/listings", STORE_ID)
                        .queryParam("page", "1")
                        .queryParam("size", "2"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.page").value(1))
                .andExpect(jsonPath("$.size").value(2))
                .andExpect(jsonPath("$.total").value(3));
    }
}
