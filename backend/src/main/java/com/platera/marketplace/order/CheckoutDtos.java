package com.platera.marketplace.order;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.UUID;

public final class CheckoutDtos {
    private CheckoutDtos() {}

    public record CartChange(@NotNull @Size(max = 100) List<@Valid LineChange> items) {}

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
