import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/widgets/shared_widgets.dart';
import '../data/marketplace_models.dart';
import '../data/marketplace_repository.dart';
import 'cart_widgets.dart';
import 'marketplace_imagery.dart';

typedef DiscoveryQuery = ({String search, String? category, int page});

final _offers = FutureProvider.autoDispose
    .family<CatalogPage<MarketplaceListing>, DiscoveryQuery>((ref, query) {
      final repository = ref.watch(marketplaceRepositoryProvider);
      return repository is DioMarketplaceRepository
          ? repository.discover(query.search, query.category, query.page)
          : Future.value(
              const CatalogPage(items: [], page: 0, size: 8, total: 0),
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
        });
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final stores = ref.watch(storePageProvider(_storePage));
    if (stores.isLoading && !stores.hasValue) {
      return const Center(child: LoadingState());
    }
    if (stores.hasError && !stores.hasValue) {
      return ErrorState(
        message: 'Stores could not be loaded.',
        retry: () => ref.invalidate(storePageProvider(_storePage)),
      );
    }
    final key = (search: _query, category: _category, page: _offerPage);
    final offers = ref.watch(_offers(key));
    final showingAll = _query.isEmpty && _category == null;
    final hasCategories =
        stores.value?.items.any(
          (store) => storeCategory(store.description) != null,
        ) ??
        false;
    return RefreshIndicator(
      onRefresh: () async {
        ref.invalidate(storePageProvider(_storePage));
        ref.invalidate(_offers(key));
        await Future.wait([
          ref
              .read(storePageProvider(_storePage).future)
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
          TextField(
            controller: _search,
            maxLength: 100,
            decoration: InputDecoration(
              counterText: '',
              hintText: 'Search products and stores',
              prefixIcon: const Icon(Icons.search),
              suffixIcon: _query.isEmpty
                  ? null
                  : IconButton(
                      tooltip: 'Clear search',
                      onPressed: () {
                        _debounce?.cancel();
                        _search.clear();
                        setState(() {
                          _query = '';
                          _offerPage = 0;
                        });
                      },
                      icon: const Icon(Icons.close),
                    ),
            ),
            onChanged: _searchChanged,
          ),
          const SizedBox(height: 16),
          if (showingAll && hasCategories) ...[
            const _MarketBanner(),
            const SizedBox(height: 20),
          ],
          if (hasCategories || !showingAll) ...[
            Text('Shop by category', style: theme.textTheme.titleLarge),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 4,
              children: [
                for (final category in marketplaceCategories.keys)
                  FilterChip(
                    avatar: CircleAvatar(
                      backgroundImage: marketplacePhoto(category),
                    ),
                    label: Text(category),
                    selected: _category == category,
                    onSelected: (selected) => setState(() {
                      _category = selected ? category : null;
                      _offerPage = 0;
                    }),
                  ),
              ],
            ),
            const SizedBox(height: 22),
            Text(
              showingAll ? 'Surplus offers' : 'Matching offers',
              style: theme.textTheme.titleLarge,
            ),
            const SizedBox(height: 8),
            offers.when(
              loading: () => const Padding(
                padding: EdgeInsets.all(20),
                child: LoadingState(),
              ),
              error: (_, _) => ErrorState(
                message: 'Offers could not be loaded.',
                retry: () => ref.invalidate(_offers(key)),
              ),
              data: (page) {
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
                                      mainAxisExtent: cardWidth * .75 + 158,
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
                          PageControls(
                            label: 'Offer page ${_offerPage + 1}',
                            canGoBack: _offerPage > 0,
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
          const SizedBox(height: 22),
          Text('Stores near you', style: theme.textTheme.titleLarge),
          const SizedBox(height: 8),
          stores.when(
            loading: () => const Center(child: LoadingState()),
            error: (_, _) => ErrorState(
              message: 'Stores could not be loaded.',
              retry: () => ref.invalidate(storePageProvider(_storePage)),
            ),
            data: (page) {
              final matching = page.items
                  .where(
                    (store) =>
                        store.name.toLowerCase().contains(
                          _query.toLowerCase(),
                        ) &&
                        (_category == null ||
                            storeCategory(store.description) == _category),
                  )
                  .toList();
              return Column(
                children: [
                  if (matching.isEmpty)
                    const Text('No matching stores on this page.'),
                  for (final store in matching)
                    StoreCard(
                      name: store.name,
                      locationLabel: store.city,
                      offerSummary: storeCategory(store.description),
                      image: marketplacePhoto(storeCategory(store.description)),
                      imageSemanticLabel: 'Category illustration',
                      onTap: () => context.push(
                        '/customer/stores/${store.id}/listings',
                        extra: store,
                      ),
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

class _MarketBanner extends StatelessWidget {
  const _MarketBanner();

  @override
  Widget build(BuildContext context) => Card(
    margin: EdgeInsets.zero,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const AppImage(
          image: marketHeroPhoto,
          aspectRatio: 2.4,
          semanticLabel: 'A reusable bag of fresh groceries',
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
          child: Text(
            'Good food. Better prices.',
            style: Theme.of(context).textTheme.headlineSmall
                ?.copyWith(fontWeight: FontWeight.w800),
          ),
        ),
      ],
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
