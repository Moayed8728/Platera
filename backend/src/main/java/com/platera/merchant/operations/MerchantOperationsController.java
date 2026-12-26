package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantListing;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantPickupSlot;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantStore;
import com.platera.merchant.operations.MerchantCatalogDtos.MerchantStoreSummary;
import com.platera.merchant.operations.MerchantCatalogDtos.Page;
import com.platera.merchant.operations.MerchantCatalogDtos.PickupChange;
import com.platera.merchant.operations.MerchantCatalogDtos.StorageEvidence;
import com.platera.merchant.operations.MerchantCatalogDtos.StorageEvidenceInput;
import com.platera.merchant.operations.MerchantCatalogDtos.StoreChange;
import com.platera.merchant.operations.MerchantOperationDtos.ListingChange;
import com.platera.merchant.operations.MerchantOperationDtos.ListingInput;
import com.platera.merchant.operations.MerchantOperationDtos.ListingView;
import com.platera.merchant.operations.MerchantOperationDtos.PickupInput;
import com.platera.merchant.operations.MerchantOperationDtos.PickupSlotView;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Store-scoped merchant operations: the owned store and its summary, listings and pickup windows.
 * The security chain admits only approved merchants to {@code /api/v1/merchant/**}; the services recheck capability
 * and store ownership in their transaction.
 */
@RestController
@RequestMapping("/api/v1/merchant/stores/{storeId}")
public class MerchantOperationsController {
    private final MerchantStoreService stores;
    private final MerchantListingService listings;
    private final MerchantStorageEvidenceService storage;
    private final MerchantPickupService pickups;
    private final MerchantFulfillmentService fulfillment;

    public MerchantOperationsController(MerchantStoreService stores, MerchantListingService listings,
                                        MerchantStorageEvidenceService storage,
                                        MerchantPickupService pickups, MerchantFulfillmentService fulfillment) {
        this.stores = stores;
        this.listings = listings;
        this.storage = storage;
        this.pickups = pickups;
        this.fulfillment = fulfillment;
    }

    @GetMapping
    MerchantStore getOwnedStore(@PathVariable UUID storeId, @AuthenticationPrincipal AuthenticatedUser merchant) {
        return stores.get(merchant, storeId);
    }

    @PatchMapping
    MerchantStore updateStore(@PathVariable UUID storeId, @Valid @RequestBody StoreChange change,
                              @AuthenticationPrincipal AuthenticatedUser merchant) {
        return stores.update(merchant, storeId, change);
    }

    @GetMapping("/summary")
    MerchantStoreSummary getStoreSummary(@PathVariable UUID storeId,
                                         @AuthenticationPrincipal AuthenticatedUser merchant) {
        return stores.summary(merchant, storeId);
    }

    @GetMapping("/listings")
    Page<MerchantListing> listOwnedListings(@PathVariable UUID storeId,
                                            @RequestParam(defaultValue = "0") @Min(0) int page,
                                            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
                                            @AuthenticationPrincipal AuthenticatedUser merchant) {
        return listings.listOwned(merchant, storeId, page, size);
    }

    @GetMapping("/pickup-slots")
    Page<MerchantPickupSlot> listOwnedPickupSlots(@PathVariable UUID storeId,
                                                  @RequestParam(defaultValue = "0") @Min(0) int page,
                                                  @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
                                                  @AuthenticationPrincipal AuthenticatedUser merchant) {
        return pickups.listOwned(merchant, storeId, page, size);
    }

    @PatchMapping("/pickup-slots/{slotId}")
    MerchantPickupSlot updatePickupSlot(@PathVariable UUID storeId, @PathVariable UUID slotId,
                                        @Valid @RequestBody PickupChange change,
                                        @AuthenticationPrincipal AuthenticatedUser merchant) {
        return pickups.update(merchant, storeId, slotId, change);
    }

    @GetMapping("/listings/{listingId}/inventory-history")
    Page<MerchantListingService.InventoryAdjustment> listInventoryHistory(
            @PathVariable UUID storeId, @PathVariable UUID listingId,
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
            @AuthenticationPrincipal AuthenticatedUser merchant) {
        return listings.history(merchant, storeId, listingId, page, size);
    }

    @GetMapping("/orders")
    Page<MerchantFulfillmentService.MerchantOrder> listMerchantOrders(
            @PathVariable UUID storeId, @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
            @AuthenticationPrincipal AuthenticatedUser merchant) {
        return fulfillment.list(merchant, storeId, page, size);
    }

    @PatchMapping("/orders/{orderId}")
    MerchantFulfillmentService.MerchantOrder fulfillOrder(
            @PathVariable UUID storeId, @PathVariable UUID orderId,
            @Valid @RequestBody MerchantFulfillmentService.Fulfillment change,
            @AuthenticationPrincipal AuthenticatedUser merchant) {
        if (!MerchantFulfillmentService.isMerchantTarget(change.status())) {
            throw MerchantProblem.invalid("VALIDATION_FAILED", "Merchants can set READY_FOR_PICKUP or COLLECTED.");
        }
        return fulfillment.fulfill(merchant, storeId, orderId, change);
    }

    @GetMapping("/statistics")
    MerchantFulfillmentService.Statistics getMerchantStatistics(
            @PathVariable UUID storeId, @AuthenticationPrincipal AuthenticatedUser merchant) {
        return fulfillment.statistics(merchant, storeId);
    }

    @PostMapping("/listings")
    @ResponseStatus(HttpStatus.CREATED)
    ListingView createListing(@PathVariable UUID storeId, @Valid @RequestBody ListingInput input,
                              @AuthenticationPrincipal AuthenticatedUser merchant) {
        return listings.create(merchant, storeId, input);
    }

    @PatchMapping("/listings/{listingId}")
    ListingView updateListing(@PathVariable UUID storeId, @PathVariable UUID listingId,
                              @Valid @RequestBody ListingChange change,
                              @AuthenticationPrincipal AuthenticatedUser merchant) {
        return listings.update(merchant, storeId, listingId, change);
    }

    @PutMapping("/listings/{listingId}/storage-evidence")
    StorageEvidence recordStorageEvidence(@PathVariable UUID storeId, @PathVariable UUID listingId,
                                          @Valid @RequestBody StorageEvidenceInput input,
                                          @AuthenticationPrincipal AuthenticatedUser merchant) {
        return storage.record(merchant, storeId, listingId, input.storageUntil());
    }

    @DeleteMapping("/listings/{listingId}/storage-evidence")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void withdrawStorageEvidence(@PathVariable UUID storeId, @PathVariable UUID listingId,
                                 @AuthenticationPrincipal AuthenticatedUser merchant) {
        storage.withdraw(merchant, storeId, listingId);
    }

    @PostMapping("/pickup-slots")
    @ResponseStatus(HttpStatus.CREATED)
    PickupSlotView createPickupSlot(@PathVariable UUID storeId, @Valid @RequestBody PickupInput input,
                                    @AuthenticationPrincipal AuthenticatedUser merchant) {
        return pickups.create(merchant, storeId, input);
    }
}
