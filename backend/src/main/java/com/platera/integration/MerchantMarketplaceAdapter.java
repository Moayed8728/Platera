package com.platera.integration;

import com.platera.marketplace.catalog.CatalogReadPort;
import com.platera.marketplace.catalog.PickupReadPort;
import com.platera.merchant.MerchantCatalog;
import java.math.BigDecimal;
import java.time.Clock;
import java.util.Comparator;
import java.util.List;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;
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
        return findStores(page, size, null, null);
    }

    @Override
    public Page<Store> findStores(int page, int size, String query, String category) {
        String search = normalizeSearch(query);
        Set<UUID> matchingStores = category == null ? Set.of() : merchant.availableOffers(clock.instant()).stream()
                .filter(offer -> category.equalsIgnoreCase(offer.category()))
                .map(MerchantCatalog.Offer::storeId)
                .collect(Collectors.toSet());
        var stores = merchant.activeStores().stream()
                .filter(store -> store.name().toLowerCase(Locale.ROOT).contains(search))
                .filter(store -> category == null || matchingStores.contains(store.id()))
                .map(store -> new Store(store.id(), store.name(), store.city(), store.description(), store.pickupInstructions()))
                .sorted(Comparator.comparing(Store::name).thenComparing(store -> store.id().toString())).toList();
        return page(stores, page, size);
    }

    @Override
    public Optional<Page<Listing>> findListings(UUID storeId, int page, int size,
            String query, BigDecimal maxPrice, Sort sort) {
        if (!visibleStore(storeId)) return Optional.empty();
        String search = normalizeSearch(query);
        Comparator<Listing> order = sort == Sort.PRICE_ASC ? Comparator.comparing(Listing::discountedPrice)
                : sort == Sort.EXPIRY_ASC ? Comparator.comparing(Listing::expiresAt)
                : Comparator.comparing(item -> item.name().toLowerCase(Locale.ROOT));
        var listings = merchant.storeOffers(storeId, clock.instant()).stream()
                .filter(offer -> offer.eligibility() == MerchantCatalog.Eligibility.AVAILABLE)
                .map(MerchantMarketplaceAdapter::listing)
                .filter(item -> item.name().toLowerCase(Locale.ROOT).contains(search))
                .filter(item -> maxPrice == null || item.discountedPrice().compareTo(maxPrice) <= 0)
                .toList();
        return Optional.of(page(grouped(listings, order), page, size));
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
    public Page<Listing> discover(
            int page, int size, String query, String category, BigDecimal maxPrice, Sort sort) {
        String search = normalizeSearch(query);
        Comparator<Listing> order = switch (sort == null ? Sort.EXPIRY_ASC : sort) {
            case EXPIRY_ASC -> Comparator.comparing(Listing::expiresAt);
            case PRICE_ASC -> Comparator.comparing(Listing::discountedPrice);
            case SAVINGS_DESC -> Comparator.comparing(
                    (Listing item) -> item.originalPrice().subtract(item.discountedPrice())).reversed();
        };
        var offers = merchant.availableOffers(clock.instant()).stream()
                .map(MerchantMarketplaceAdapter::listing)
                .filter(item -> item.name().toLowerCase(Locale.ROOT).contains(search))
                .filter(item -> category == null || category.equalsIgnoreCase(item.category()))
                .filter(item -> maxPrice == null || item.discountedPrice().compareTo(maxPrice) <= 0)
                .toList();
        return page(grouped(offers, order), page, size);
    }

    @Override
    public List<Listing> alternateBatches(Listing listing) {
        return merchant.storeOffers(listing.storeId(), clock.instant()).stream()
                .filter(offer -> offer.eligibility() == MerchantCatalog.Eligibility.AVAILABLE)
                .filter(offer -> offer.productId().equals(listing.productId()) && !offer.listingId().equals(listing.id()))
                .map(MerchantMarketplaceAdapter::listing)
                .sorted(Comparator.comparing(Listing::expiresAt).thenComparing(Listing::id))
                .toList();
    }

    private record ProductAtStore(UUID storeId, UUID productId) {}

    private static List<Listing> grouped(List<Listing> listings, Comparator<Listing> order) {
        var representatives = new LinkedHashMap<ProductAtStore, Listing>();
        listings.stream().sorted(order.thenComparing(Listing::expiresAt).thenComparing(Listing::id))
                .forEach(item -> representatives.putIfAbsent(new ProductAtStore(item.storeId(), item.productId()), item));
        return List.copyOf(representatives.values());
    }

    private static String normalizeSearch(String query) {
        return query == null ? "" : query.strip().toLowerCase(Locale.ROOT);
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
