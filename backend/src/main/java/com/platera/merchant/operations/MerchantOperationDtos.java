package com.platera.merchant.operations;

import com.platera.merchant.MerchantCatalog;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.UUID;

/** Wire shapes from the accepted business contract: ListingInput, ListingChange, Listing, PickupInput, PickupSlot. */
public final class MerchantOperationDtos {
    /** Contract schema Money: two fractional places, no sign, no exponent. */
    static final String MONEY = "^(0|[1-9][0-9]{0,9})\\.[0-9]{2}$";

    private MerchantOperationDtos() {}

    /** Contract schema ListingInput. The store comes from the path; the owner from the authenticated principal. */
    public record ListingInput(
            @NotNull UUID productId,
            @NotNull @Pattern(regexp = MONEY) String originalPrice,
            @NotNull @Pattern(regexp = MONEY) String discountedPrice,
            @NotNull Instant expiresAt,
            @NotNull @Min(0) Integer onHand) {}

    /**
     * Contract schema ListingChange: a partial update with at least one field. {@code onHand} is an absolute physical
     * count; it can never drop below packages already reserved for orders.
     */
    public record ListingChange(
            @Pattern(regexp = MONEY) String originalPrice,
            @Pattern(regexp = MONEY) String discountedPrice,
            Instant expiresAt,
            @Min(0) Integer onHand,
            Boolean active) {
        @AssertTrue(message = "At least one field is required")
        public boolean isChangePresent() {
            return originalPrice != null || discountedPrice != null || expiresAt != null || onHand != null
                    || active != null;
        }
    }

    /** Contract schema PickupInput. Times are absolute instants; clients display them in Asia/Kuala_Lumpur. */
    public record PickupInput(@NotNull Instant startsAt, @NotNull Instant endsAt, @NotNull @Min(1) Integer capacity) {}

    /**
     * Contract schema Listing. {@code availablePackages} keeps MerchantCatalog's meaning: packages a customer can buy
     * now, so it is zero while the listing is inactive, hidden, expired or out of stock.
     */
    public record ListingView(UUID id, UUID storeId, UUID productId, String name, String originalPrice,
                              String discountedPrice, Instant expiresAt, String packageQuantity,
                              MerchantCatalog.Unit packageUnit, int availablePackages) {
        static ListingView of(MerchantCatalog.Offer offer) {
            return new ListingView(offer.listingId(), offer.storeId(), offer.productId(), offer.name(),
                    money(offer.originalPrice()), money(offer.discountedPrice()), offer.expiresAt(),
                    offer.packageQuantity().stripTrailingZeros().toPlainString(), offer.packageUnit(),
                    offer.availablePackages());
        }
    }

    /** Contract schema PickupSlot. */
    public record PickupSlotView(UUID id, UUID storeId, Instant startsAt, Instant endsAt, int remaining) {}

    static String money(BigDecimal value) {
        return value.setScale(2, RoundingMode.UNNECESSARY).toPlainString();
    }
}
