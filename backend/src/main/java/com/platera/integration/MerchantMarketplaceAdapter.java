package com.platera.integration;

import com.platera.marketplace.catalog.CatalogReadPort;
import com.platera.marketplace.catalog.PickupReadPort;
import com.platera.merchant.MerchantCatalog;
import java.math.BigDecimal;
import java.time.Clock;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

/** Maps authoritative Merchant projections; no catalog or inventory is copied into persistence. */
@Component
@Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
public class MerchantMarketplaceAdapter implements CatalogReadPort, PickupReadPort {
    private final MerchantCatalog merchant;
    private final Clock clock;

    public MerchantMarketplaceAdapter(MerchantCatalog merchant, Clock clock) {
        this.merchant = merchant;
        this.clock = clock;
    }

    @Override
    public Page<Store> findStores(int page, int size) {
        var stores = merchant.activeStores().stream()
                .map(store -> new Store(store.id(), store.name(), store.city(), store.description(), store.pickupInstructions()))
                .sorted(Comparator.comparing(Store::name).thenComparing(store -> store.id().toString())).toList();
        return page(stores, page, size);
    }

    @Override
    public Optional<Page<Listing>> findListings(UUID storeId, int page, int size,
            String query, BigDecimal maxPrice, Sort sort) {
        if (!visibleStore(storeId)) return Optional.empty();
        String search = query == null ? "" : query.strip().toLowerCase(Locale.ROOT);
        Comparator<Listing> order = sort == Sort.PRICE_ASC ? Comparator.comparing(Listing::discountedPrice)
                : sort == Sort.EXPIRY_ASC ? Comparator.comparing(Listing::expiresAt)
                : Comparator.comparing(item -> item.name().toLowerCase(Locale.ROOT));
        var listings = merchant.storeOffers(storeId, clock.instant()).stream()
                .filter(offer -> offer.eligibility() == MerchantCatalog.Eligibility.AVAILABLE)
                .map(MerchantMarketplaceAdapter::listing)
                .filter(item -> item.name().toLowerCase(Locale.ROOT).contains(search))
                .filter(item -> maxPrice == null || item.discountedPrice().compareTo(maxPrice) <= 0)
                .sorted(order.thenComparing(item -> item.id().toString())).toList();
        return Optional.of(page(listings, page, size));
    }

    @Override
    public Optional<Listing> findListing(UUID listingId) {
        return merchant.offer(listingId, clock.instant())
                .filter(offer -> offer.eligibility() == MerchantCatalog.Eligibility.AVAILABLE)
                .map(MerchantMarketplaceAdapter::listing);
    }

    @Override
    public Optional<List<Slot>> findPickupSlots(UUID storeId) {
        if (!visibleStore(storeId)) return Optional.empty();
        return Optional.of(merchant.pickupSlots(storeId, clock.instant()).stream()
                .filter(slot -> slot.remaining() > 0)
                .map(slot -> new Slot(slot.id(), slot.storeId(), slot.startsAt(), slot.endsAt(), slot.remaining()))
                .toList());
    }

    @Override
    public Page<Listing> discover(int page, int size, String query, String category) {
        String search = query == null ? "" : query.strip().toLowerCase(Locale.ROOT);
        var offers = merchant.availableOffers(clock.instant()).stream()
                .map(MerchantMarketplaceAdapter::listing)
                .filter(item -> item.name().toLowerCase(Locale.ROOT).contains(search))
                .filter(item -> category == null || category.equalsIgnoreCase(item.category()))
                .sorted(Comparator.comparing(Listing::expiresAt).thenComparing(Listing::id))
                .toList();
        return page(offers, page, size);
    }

    private boolean visibleStore(UUID id) {
        return merchant.activeStores().stream().anyMatch(store -> store.id().equals(id));
    }

    private static Listing listing(MerchantCatalog.Offer offer) {
        return new Listing(offer.listingId(), offer.storeId(), offer.productId(), offer.ingredientId(), offer.name(),
                offer.originalPrice(), offer.discountedPrice(), offer.expiresAt(), offer.packageQuantity(),
                offer.packageUnit().name(), offer.availablePackages(), offer.category(), offer.description());
    }

    private static <T> Page<T> page(List<T> values, int page, int size) {
        if (page < 0 || size < 1 || size > 100) throw new IllegalArgumentException("Invalid page bounds");
        long start = (long) page * size;
        return new Page<>(start >= values.size() ? List.of()
                : values.subList((int) start, (int) Math.min(start + size, values.size())), page, size, values.size());
    }
}
