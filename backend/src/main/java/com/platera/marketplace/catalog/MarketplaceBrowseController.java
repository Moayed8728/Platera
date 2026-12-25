package com.platera.marketplace.catalog;

import com.platera.marketplace.MarketplaceProblem;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Public read-only browsing backed by Merchant's authoritative projections. */
@RestController
@RequestMapping("/api/v1")
@Validated
public class MarketplaceBrowseController {
    private final CatalogReadPort catalog;
    private final PickupReadPort pickup;

    public MarketplaceBrowseController(CatalogReadPort catalog, PickupReadPort pickup) {
        this.catalog = catalog;
        this.pickup = pickup;
    }

    @GetMapping("/stores")
    public PageResponse<StoreResponse> stores(
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
            @RequestParam(required = false) @Size(max = 100) String q,
            @RequestParam(required = false) @Size(max = 80) String category) {
        var result = q == null && category == null ? catalog.findStores(page, size)
                : catalog.findStores(page, size, q, category);
        return new PageResponse<>(result.items().stream().map(StoreResponse::from).toList(),
                result.page(), result.size(), result.total());
    }

    @GetMapping("/stores/{storeId}/listings")
    public ResponseEntity<PageResponse<ListingResponse>> listings(
            @PathVariable UUID storeId,
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
            @RequestParam(required = false) @Size(max = 100) String q,
            @RequestParam(required = false)
                    @Pattern(regexp = "^(0|[1-9][0-9]{0,9})\\.[0-9]{2}$")
                    String maxPrice,
            @RequestParam(required = false)
                    @Pattern(regexp = "^(PRICE_ASC|EXPIRY_ASC)$")
                    String sort) {
        var result = catalog.findListings(storeId, page, size, q,
                maxPrice == null ? null : new BigDecimal(maxPrice),
                sort == null ? null : CatalogReadPort.Sort.valueOf(sort));
        return result.map(found -> ResponseEntity.ok(new PageResponse<>(
                        found.items().stream().map(ListingResponse::from).toList(),
                        found.page(), found.size(), found.total())))
                .orElseThrow(() -> new MarketplaceProblem(HttpStatus.NOT_FOUND, "STORE_NOT_FOUND", "Store not found."));
    }

    @GetMapping("/listings")
    public PageResponse<ListingResponse> discover(
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
            @RequestParam(required = false) @Size(max = 100) String q,
            @RequestParam(required = false) @Size(max = 80) String category,
            @RequestParam(required = false)
                    @Pattern(regexp = "^(0|[1-9][0-9]{0,9})\\.[0-9]{2}$")
                    String maxPrice,
            @RequestParam(required = false)
                    @Pattern(regexp = "^(PRICE_ASC|EXPIRY_ASC|SAVINGS_DESC)$")
                    String sort) {
        var result = catalog.discover(page, size, q, category,
                maxPrice == null ? null : new BigDecimal(maxPrice),
                sort == null ? null : CatalogReadPort.Sort.valueOf(sort));
        return new PageResponse<>(result.items().stream().map(ListingResponse::from).toList(),
                result.page(), result.size(), result.total());
    }

    @GetMapping("/listings/{listingId}")
    public ResponseEntity<ListingResponse> listing(@PathVariable UUID listingId) {
        return catalog.findListing(listingId)
                .map(item -> ListingResponse.from(item, catalog.alternateBatches(item)))
                .map(ResponseEntity::ok)
                .orElseThrow(() -> new MarketplaceProblem(HttpStatus.NOT_FOUND, "LISTING_NOT_FOUND", "Listing not found."));
    }

    @GetMapping("/stores/{storeId}/pickup-slots")
    public PageResponse<PickupReadPort.Slot> pickupSlots(@PathVariable UUID storeId,
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {
        var slots = pickup.findPickupSlots(storeId).orElseThrow(() ->
                new MarketplaceProblem(HttpStatus.NOT_FOUND, "STORE_NOT_FOUND", "Store not found."));
        long start = (long) page * size;
        return new PageResponse<>(start >= slots.size() ? List.of()
                : slots.subList((int) start, (int) Math.min(start + size, slots.size())), page, size, slots.size());
    }

    public record PageResponse<T>(List<T> items, int page, int size, long total) {
        public PageResponse {
            items = List.copyOf(items);
        }
    }

    public record StoreResponse(UUID id, String name, String city, String description, String pickupInstructions) {
        static StoreResponse from(CatalogReadPort.Store store) {
            return new StoreResponse(store.id(), store.name(), store.city(), store.description(), store.pickupInstructions());
        }
    }

    public record ListingResponse(
            UUID id,
            UUID storeId,
            UUID productId,
            String name,
            String originalPrice,
            String discountedPrice,
            Instant expiresAt,
            String packageQuantity,
            String packageUnit,
            int availablePackages, String category, String description,
            @com.fasterxml.jackson.annotation.JsonInclude(com.fasterxml.jackson.annotation.JsonInclude.Include.NON_EMPTY)
            List<ListingResponse> alternateBatches) {
        static ListingResponse from(CatalogReadPort.Listing listing) {
            return from(listing, List.of());
        }

        static ListingResponse from(CatalogReadPort.Listing listing, List<CatalogReadPort.Listing> alternateBatches) {
            return new ListingResponse(listing.id(), listing.storeId(), listing.productId(),
                    listing.name(), money(listing.originalPrice()), money(listing.discountedPrice()),
                    listing.expiresAt(), listing.packageQuantity().stripTrailingZeros().toPlainString(),
                    listing.packageUnit(), listing.availablePackages(), listing.category(), listing.description(),
                    alternateBatches.stream().map(ListingResponse::from).toList());
        }

        private static String money(BigDecimal value) {
            return value.setScale(2, RoundingMode.UNNECESSARY).toPlainString();
        }
    }
}
