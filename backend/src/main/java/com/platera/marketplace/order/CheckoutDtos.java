package com.platera.marketplace.order;

import com.fasterxml.jackson.annotation.JsonAnySetter;
import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.Map;
import java.util.UUID;

public final class CheckoutDtos {
    private CheckoutDtos() {}

    /**
     * Either the customer's own {@code items}, or the confirmation of a recommendation quote. A confirmation carries
     * only references: any product, price or customer sent with it is refused instead of ignored.
     */
    public record CartChange(
            @Size(max = 100) List<@NotNull @Valid LineChange> items,
            UUID recommendationQuoteId,
            UUID expectedCartRevision,
            Boolean confirmed,
            @JsonAnySetter Map<String, Object> other) {
        @AssertTrue(message = "Send either items or one confirmed quote.")
        public boolean isOneShape() {
            if (recommendationQuoteId == null) return items != null && expectedCartRevision == null && confirmed == null;
            return items == null && expectedCartRevision != null && Boolean.TRUE.equals(confirmed)
                    && (other == null || other.isEmpty());
        }
    }

    public record LineChange(@NotNull UUID listingId, @Min(1) @Max(Integer.MAX_VALUE) int packages) {}

    public record CheckoutRequest(
            @NotNull UUID intentId,
            @NotNull UUID pickupSlotId,
            @NotBlank @Pattern(regexp = "^(0|[1-9][0-9]{0,9})\\.[0-9]{2}$") String expectedTotal) {}

    public record CartLine(UUID listingId, int packages) {}

    public record CartView(List<CartLine> items, String total, String currency, UUID revision) {
        public CartView { items = List.copyOf(items); }
    }

    public record CheckoutIntentView(UUID id, UUID cartRevision, String expiresAt) {}

    public record OrderLine(UUID listingId, int packages) {}

    public record OrderView(
            UUID id,
            UUID storeId,
            UUID pickupSlotId,
            String status,
            String total,
            List<OrderLine> items,
            String createdAt) {
        public OrderView { items = List.copyOf(items); }
    }

    public record OrderPage(List<OrderView> items, int page, int size, long total) {
        public OrderPage { items = List.copyOf(items); }
    }
}
