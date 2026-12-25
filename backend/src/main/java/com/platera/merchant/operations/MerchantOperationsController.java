package com.platera.merchant.operations;

import com.platera.administration.auth.AuthenticatedUser;
import com.platera.merchant.operations.MerchantOperationDtos.ListingChange;
import com.platera.merchant.operations.MerchantOperationDtos.ListingInput;
import com.platera.merchant.operations.MerchantOperationDtos.ListingView;
import com.platera.merchant.operations.MerchantOperationDtos.PickupInput;
import com.platera.merchant.operations.MerchantOperationDtos.PickupSlotView;
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * {@code createListing}, {@code updateListing} and {@code createPickupSlot} from the accepted business contract.
 * The security chain admits only approved merchants to {@code /api/v1/merchant/**}; the services recheck capability
 * and store ownership in their transaction.
 */
@RestController
@RequestMapping("/api/v1/merchant/stores/{storeId}")
public class MerchantOperationsController {
    private final MerchantListingService listings;
    private final MerchantPickupService pickups;

    public MerchantOperationsController(MerchantListingService listings, MerchantPickupService pickups) {
        this.listings = listings;
        this.pickups = pickups;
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

    @PostMapping("/pickup-slots")
    @ResponseStatus(HttpStatus.CREATED)
    PickupSlotView createPickupSlot(@PathVariable UUID storeId, @Valid @RequestBody PickupInput input,
                                    @AuthenticationPrincipal AuthenticatedUser merchant) {
        return pickups.create(merchant, storeId, input);
    }
}
