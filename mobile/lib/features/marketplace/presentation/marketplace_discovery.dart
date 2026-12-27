import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/widgets/shared_widgets.dart';
import '../data/marketplace_models.dart';
import '../data/marketplace_repository.dart';
import 'cart_widgets.dart';
import 'listing_filters.dart';
import 'marketplace_imagery.dart';

typedef _StoreQuery = ({String search, String? category, int page});

final _offers = FutureProvider.autoDispose
    .family<
      CatalogPage<MarketplaceListing>,
      ({_StoreQuery catalog, String maxPrice, ListingSort? sort})
    >((ref, query) {
      final repository = ref.watch(marketplaceRepositoryProvider);
      return repository is DioMarketplaceRepository
          ? repository.discover(
              query.catalog.search,
              query.catalog.category,
              query.catalog.page,
              maxPrice: query.maxPrice.isEmpty ? null : query.maxPrice,
              sort: query.sort,
            )
          : Future.value(
              const CatalogPage(items: [], page: 0, size: 8, total: 0),
            );
    });

final _stores = FutureProvider.autoDispose
    .family<CatalogPage<MarketplaceStore>, _StoreQuery>((ref, query) async {
      if (query.search.isEmpty && query.category == null) {
        return ref.watch(storePageProvider(query.page).future);
      }
      final repository = ref.watch(marketplaceRepositoryProvider);
      if (repository is DioMarketplaceRepository) {
        return repository.searchStores(
          page: query.page,
          query: query.search.isEmpty ? null : query.search,
          category: query.category,
        );
      }
      final page = await ref.watch(storePageProvider(query.page).future);
      final matches = page.items.where(
        (store) =>
            store.name.toLowerCase().contains(query.search.toLowerCase()) &&
            (query.category == null ||
                storeCategory(store.description) == query.category),
      );
      return CatalogPage(
        items: matches.toList(),
        page: page.page,
        total: page.total,
        size: page.size,
      );
    });

class MarketplaceDiscovery extends ConsumerStatefulWidget {
  const MarketplaceDiscovery({super.key, this.initialCategory});

  final String? initialCategory;

  @override
  ConsumerState<MarketplaceDiscovery> createState() =>
      _MarketplaceDiscoveryState();
}

class _MarketplaceDiscoveryState extends ConsumerState<MarketplaceDiscovery> {
  final _search = TextEditingController();
  Timer? _debounce;
  String _query = '';
  String _maxPrice = '';
  ListingSort? _sort;
  late String? _category = widget.initialCategory;
  int _storePage = 0;
  int _offerPage = 0;

  @override
  void dispose() {
    _debounce?.cancel();
    _search.dispose();
    super.dispose();
  }

  void _searchChanged(String value) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 250), () {
      if (mounted) {
        setState(() {
          _query = value.trim();
          _offerPage = 0;
          _storePage = 0;
        });
      }
    });
  }

  Future<void> _showFilters() async {
    final filters = await showModalBottomSheet<ListingFilters>(
      context: context,
      isScrollControlled: true,
      builder: (context) => ListingFiltersSheet(
        initialMaximumPrice: _maxPrice,
        initialSort: _sort,
        discover: true,
      ),
    );
    if (!mounted || filters == null) return;
    setState(() {
      _maxPrice = filters.maximumPrice;
      _sort = filters.sort;
      _offerPage = 0;
    });
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final initialStores = ref.watch(storePageProvider(0));
    final key = (
      catalog: (search: _query, category: _category, page: _offerPage),
      maxPrice: _maxPrice,
      sort: _sort,
    );
    // Requested together with the stores, not after them.
    final offers = ref.watch(_offers(key));
    if (initialStores.isLoading && !initialStores.hasValue) {
      return const Center(child: LoadingState());
    }
    if (initialStores.hasError && !initialStores.hasValue) {
      return ErrorState(
        message: 'Stores could not be loaded.',
        retry: () => ref.invalidate(storePageProvider(0)),
      );
    }
    final storeKey = (search: _query, category: _category, page: _storePage);
    final stores = ref.watch(_stores(storeKey));
    final filterCount = (_maxPrice.isEmpty ? 0 : 1) + (_sort == null ? 0 : 1);
    final showingAll = _query.isEmpty && _category == null && filterCount == 0;
    final hasCategories =
        initialStores.value?.items.any(
          (store) => storeCategory(store.description) != null,
        ) ??
        false;
    return RefreshIndicator(
      onRefresh: () async {
        ref.invalidate(storePageProvider(0));
        ref.invalidate(storePageProvider(_storePage));
        ref.invalidate(_stores(storeKey));
        ref.invalidate(_offers(key));
        await Future.wait([
          ref
              .read(_stores(storeKey).future)
              .then<void>((_) {}, onError: (_, _) {}),
          ref.read(_offers(key).future).then<void>((_) {}, onError: (_, _) {}),
        ]);
      },
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 28),
        children: [
          Text(
            'PLATERA · Johor Bahru pickup',
            style: theme.textTheme.labelLarge,
          ),
          const SizedBox(height: 12),
          SearchFilterField(
            controller: _search,
            maxLength: 100,
            hintText: 'Products and stores',
            filterCount: filterCount,
            onFilterPressed: _showFilters,
            onChanged: _searchChanged,
          ),
          const SizedBox(height: 16),
          if (showingAll && hasCategories) ...[
            const _MarketBanner(),
            const SizedBox(height: 12),
          ],
          if (hasCategories || !showingAll) ...[
            Text('Shop by category', style: theme.textTheme.titleLarge),
            const SizedBox(height: 8),
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  for (final category in marketplaceCategories.keys)
                    Padding(
                      padding: const EdgeInsets.only(right: 6),
                      child: FilterChip(
                        avatar: CircleAvatar(
                          backgroundImage: marketplacePhoto(category),
                        ),
                        label: Text(category),
                        selected: _category == category,
                        onSelected: (selected) => setState(() {
                          _category = selected ? category : null;
                          _offerPage = 0;
                          _storePage = 0;
                        }),
                      ),
                    ),
                ],
              ),
            ),
            const SizedBox(height: 12),
          ],
          // Offers don't depend on the stores having a known category.
          if (hasCategories ||
              !showingAll ||
              (offers.value?.items.isNotEmpty ?? false)) ...[
            Text(switch (_sort) {
              ListingSort.priceAscending => 'Lowest prices',
              ListingSort.savingsDescending => 'Biggest savings',
              _ => showingAll ? 'Offers ending soon' : 'Matching offers',
            }, style: theme.textTheme.titleLarge),
            const SizedBox(height: 8),
            RefreshingResults(
              value: offers,
              error: () => ErrorState(
                message: 'Offers could not be loaded.',
                retry: () => ref.invalidate(_offers(key)),
              ),
              builder: (page) {
                final items = page.items;
                return items.isEmpty
                    ? const Padding(
                        padding: EdgeInsets.symmetric(vertical: 16),
                        child: Text('No matching offers available.'),
                      )
                    : Column(
                        children: [
                          LayoutBuilder(
                            builder: (context, constraints) {
                              if (constraints.maxWidth < 340 ||
                                  MediaQuery.textScalerOf(context).scale(16) >
                                      20) {
                                return Column(
                                  children: items
                                      .map(
                                        (item) =>
                                            _DiscoveryOffer(listing: item),
                                      )
                                      .toList(),
                                );
                              }
                              final columns = constraints.maxWidth >= 900
                                  ? 4
                                  : constraints.maxWidth >= 650
                                  ? 3
                                  : 2;
                              final cardWidth =
                                  (constraints.maxWidth - (columns - 1) * 10) /
                                  columns;
                              return GridView.builder(
                                shrinkWrap: true,
                                physics: const NeverScrollableScrollPhysics(),
                                itemCount: items.length,
                                gridDelegate:
                                    SliverGridDelegateWithFixedCrossAxisCount(
                                      crossAxisCount: columns,
                                      crossAxisSpacing: 10,
                                      mainAxisSpacing: 10,
                                      mainAxisExtent: offerCardExtent(
                                        context,
                                        cardWidth,
                                        showsPackage: items.any(
                                          (item) => packageAddsToName(
                                            item.name,
                                            item.packageLabel,
                                          ),
                                        ),
                                      ),
                                    ),
                                itemBuilder: (context, index) {
                                  final item = items[index];
                                  return OfferCard(
                                    name: item.name,
                                    packageLabel: item.packageLabel,
                                    currentPrice: item.discountedPrice,
                                    originalPrice: item.originalPrice,
                                    availabilityLabel: item.availabilityLabel,
                                    image: marketplacePhoto(item.category),
                                    imageSemanticLabel: 'Category illustration',
                                    onTap: () => context.push(
                                      '/customer/listings/${item.id}',
                                    ),
                                    onAdd: () => addToCart(context, ref, item),
                                  );
                                },
                              );
                            },
                          ),
                          if (page.page > 0 || page.total > page.size)
                            PageControls(
                              label: 'Offer page ${page.page + 1}',
                              canGoBack: page.page > 0,
                              canGoForward:
                                  (page.page + 1) * page.size < page.total,
                              onBack: () => setState(() => _offerPage--),
                              onForward: () => setState(() => _offerPage++),
                            ),
                        ],
                      );
              },
            ),
          ],
          const SizedBox(height: 12),
          Text('Pickup stores', style: theme.textTheme.titleLarge),
          const SizedBox(height: 8),
          RefreshingResults(
            value: stores,
            error: () => ErrorState(
              message: 'Stores could not be loaded.',
              retry: () => ref.invalidate(_stores(storeKey)),
            ),
            builder: (page) {
              return Column(
                children: [
                  if (page.items.isEmpty) const Text('No matching stores.'),
                  LayoutBuilder(
                    builder: (context, constraints) {
                      final columns = constraints.maxWidth >= 650 ? 2 : 1;
                      return Wrap(
                        spacing: 10,
                        children: [
                          for (final store in page.items)
                            SizedBox(
                              width:
                                  (constraints.maxWidth - (columns - 1) * 10) /
                                  columns,
                              child: _StoreTile(store),
                            ),
                        ],
                      );
                    },
                  ),
                  if (page.total > page.size || page.page > 0)
                    PageControls(
                      label: 'Store page ${page.page + 1}',
                      backLabel: 'Previous stores',
                      forwardLabel: 'Next stores',
                      canGoBack: page.page > 0,
                      canGoForward: (page.page + 1) * page.size < page.total,
                      onBack: () => setState(() => _storePage--),
                      onForward: () => setState(() => _storePage++),
                    ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }
}

class _StoreTile extends StatelessWidget {
  const _StoreTile(this.store);
  final MarketplaceStore store;

  @override
  Widget build(BuildContext context) => StoreCard(
    name: store.name,
    locationLabel: store.city,
    offerSummary: storeCategory(store.description),
    image: marketplacePhoto(storeCategory(store.description)),
    imageSemanticLabel: 'Category illustration',
    onTap: () =>
        context.push('/customer/stores/${store.id}/listings', extra: store),
  );
}

class _MarketBanner extends StatelessWidget {
  const _MarketBanner();

  @override
  Widget build(BuildContext context) => ClipRRect(
    borderRadius: BorderRadius.circular(16),
    child: Container(
      constraints: BoxConstraints(
        minHeight: math.min(MediaQuery.sizeOf(context).width / 3.1, 170),
      ),
      decoration: const BoxDecoration(
        image: DecorationImage(image: marketHeroPhoto, fit: BoxFit.cover),
      ),
      child: DecoratedBox(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            colors: [Color(0xFF15392E), Color(0xDB15392E), Color(0x0015392E)],
            stops: [0, .34, .80],
          ),
        ),
        child: Align(
          alignment: Alignment.centerLeft,
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Text(
              'Good food.\nBetter prices.',
              style: Theme.of(context).textTheme.titleLarge?.copyWith(
                color: Colors.white,
                fontWeight: FontWeight.w800,
                height: 1.05,
              ),
            ),
          ),
        ),
      ),
    ),
  );
}

class _DiscoveryOffer extends ConsumerWidget {
  const _DiscoveryOffer({required this.listing});
  final MarketplaceListing listing;

  @override
  Widget build(BuildContext context, WidgetRef ref) => Card(
    child: ListTile(
      contentPadding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
      leading: SizedBox.square(
        dimension: 48,
        child: ClipRRect(
          borderRadius: BorderRadius.circular(8),
          child: AppImage(
            image: marketplacePhoto(listing.category),
            aspectRatio: 1,
            semanticLabel: 'Category illustration',
          ),
        ),
      ),
      title: Text(listing.name),
      subtitle: Wrap(
        spacing: 8,
        runSpacing: 4,
        children: [
          DiscountPrice(
            currentPrice: listing.discountedPrice,
            originalPrice: listing.originalPrice,
          ),
          DiscountBadge(
            currentPrice: listing.discountedPrice,
            originalPrice: listing.originalPrice,
          ),
        ],
      ),
      trailing: IconButton(
        tooltip: 'Add ${listing.name} to cart',
        icon: const Icon(Icons.add_shopping_cart),
        onPressed: () => addToCart(context, ref, listing),
      ),
      onTap: () => context.push('/customer/listings/${listing.id}'),
    ),
  );
}
