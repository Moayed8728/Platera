package com.platera.merchant.operations;

import com.platera.merchant.MerchantCatalog;
import com.platera.merchant.domain.ProductDetails.SafetyEvidence;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

/**
 * Owner-facing wire shapes added to the business contract for MER-002/MER-003: owned stores, products, listings,
 * pickup windows and the store summary. Text length and whitespace rules are enforced by the domain records.
 */
public final class MerchantCatalogDtos {
    /** Contract schema Quantity: positive decimal text with at most three fractional digits. */
    static final String QUANTITY = "^(0|[1-9][0-9]{0,8})(\\.[0-9]{1,3})?$";

    private MerchantCatalogDtos() {}

    public record Page<T>(List<T> items, int page, int size, long total) {}

    public record StoreInput(@NotNull String name, @NotNull String city, String description,
                             String pickupInstructions) {}

    /** Replaces every editable field; null optional text clears it. */
    public record StoreChange(@NotNull String name, @NotNull String city, String description,
                              String pickupInstructions, @NotNull Boolean active) {}

    public record MerchantStore(UUID id, String name, String city, String description, String pickupInstructions,
                                boolean active) {}

    public record MerchantStoreSummary(UUID storeId, Instant generatedAt, int activeListings,
                                       int purchasableListings, long onHandPackages, long reservedPackages,
                                       long availablePackages, int lowStockListings, int outOfStockListings,
                                       int expiringSoonListings, int expiredActiveListings, int hiddenListings,
                                       int upcomingPickupSlots, long upcomingPickupCapacity,
                                       long upcomingPickupBooked) {}

    public record MerchantListing(UUID id, UUID storeId, UUID productId, String name, String originalPrice,
                                  String discountedPrice, String discountAmount, String discountPercentage,
                                  Instant expiresAt, String packageQuantity, MerchantCatalog.Unit packageUnit,
                                  boolean active, String moderation, MerchantCatalog.Eligibility eligibility,
                                  int onHand, int reserved, int unreservedPackages, int availablePackages,
                                  Instant storageUntil) {}

    /** The merchant confirms reading the date on the label and having stored the packages as the label says. */
    public record StorageEvidenceInput(@NotNull Instant storageUntil, @NotNull Boolean confirmed) {
        @AssertTrue(message = "The label check must be confirmed")
        public boolean isLabelCheckConfirmed() {
            return Boolean.TRUE.equals(confirmed);
        }
    }

    public record StorageEvidence(UUID listingId, Instant storageUntil, Instant reviewedAt) {}

    /** Partial update of a pickup window. */
    public record PickupChange(Instant startsAt, Instant endsAt, @Min(1) Integer capacity) {
        @AssertTrue(message = "At least one field is required")
        public boolean isChangePresent() {
            return startsAt != null || endsAt != null || capacity != null;
        }
    }

    public record MerchantPickupSlot(UUID id, UUID storeId, Instant startsAt, Instant endsAt, int capacity,
                                     int reserved, int remaining) {}

    public record ProductInput(@NotNull String name, String description, String category, UUID ingredientId,
                               @NotNull @Pattern(regexp = QUANTITY) String packageQuantity,
                               @NotNull MerchantCatalog.Unit packageUnit) {}

    /** Replaces every editable field. Identity fields are locked while any listing uses the product. */
    public record ProductChange(@NotNull String name, String description, String category, UUID ingredientId,
                                @NotNull @Pattern(regexp = QUANTITY) String packageQuantity,
                                @NotNull MerchantCatalog.Unit packageUnit, @NotNull Boolean active) {}

    public record MerchantProduct(UUID id, String name, String description, String category, UUID ingredientId,
                                  String packageQuantity, MerchantCatalog.Unit packageUnit, boolean active,
                                  boolean listed, SafetyEvidence dietaryEvidence, SafetyEvidence allergenEvidence) {}
}
