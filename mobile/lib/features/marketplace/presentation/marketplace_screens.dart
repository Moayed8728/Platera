import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/session/session.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/marketplace_models.dart';
import '../data/marketplace_repository.dart';

class MarketplaceHomeScreen extends ConsumerStatefulWidget {
  const MarketplaceHomeScreen({super.key});

  @override
  ConsumerState<MarketplaceHomeScreen> createState() =>
      _MarketplaceHomeScreenState();
}

class _MarketplaceHomeScreenState extends ConsumerState<MarketplaceHomeScreen> {
  int _page = 0;

  @override
  Widget build(BuildContext context) {
    final stores = ref.watch(storePageProvider(_page));
    final profile = ref.watch(sessionProvider).profile;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Marketplace'),
        actions: [
          IconButton(
            onPressed: () => ref.read(sessionProvider.notifier).signOut(),
            icon: const Icon(Icons.logout),
            tooltip: 'Sign out',
          ),
        ],
      ),
      body: stores.when(
        loading: () => const Center(child: LoadingState()),
        error: (_, _) => ErrorState(
          message: 'Stores could not be loaded.',
          retry: () => ref.invalidate(storePageProvider(_page)),
        ),
        data: (page) => page.items.isEmpty
            ? const EmptyState(message: 'No stores are available yet.')
            : ListView(
                padding: const EdgeInsets.all(AppSpacing.medium),
                children: [
                  if (profile != null) Text(profile.email),
                  Text(
                    'Surplus food near you',
                    style: Theme.of(context).textTheme.headlineSmall,
                  ),
                  const SizedBox(height: AppSpacing.small),
                  const Text(
                    'Choose a store to browse its available listings.',
                  ),
                  const SizedBox(height: AppSpacing.medium),
                  for (final store in page.items)
                    Card(
                      child: ListTile(
                        title: Text(store.name),
                        subtitle: Text(store.city),
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () => context.push(
                          '/customer/stores/${store.id}/listings',
                        ),
                      ),
                    ),
                  if (page.total > page.size || page.page > 0)
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        TextButton(
                          onPressed: page.page == 0
                              ? null
                              : () => setState(() => _page--),
                          child: const Text('Previous stores'),
                        ),
                        Text('Store page ${page.page + 1}'),
                        TextButton(
                          onPressed: (page.page + 1) * page.size >= page.total
                              ? null
                              : () => setState(() => _page++),
                          child: const Text('Next stores'),
                        ),
                      ],
                    ),
                ],
              ),
      ),
    );
  }
}

class MarketplaceListingsScreen extends ConsumerStatefulWidget {
  const MarketplaceListingsScreen({required this.storeId, super.key});

  final String storeId;

  @override
  ConsumerState<MarketplaceListingsScreen> createState() =>
      _MarketplaceListingsScreenState();
}

class _MarketplaceListingsScreenState
    extends ConsumerState<MarketplaceListingsScreen> {
  final _searchController = TextEditingController();
  final _priceController = TextEditingController();
  String _query = '';
  String _maxPrice = '';
  String? _priceError;
  ListingSort? _sort;
  int _page = 0;

  @override
  void dispose() {
    _searchController.dispose();
    _priceController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final query = (
      storeId: widget.storeId,
      page: _page,
      query: _query,
      maxPrice: _maxPrice,
      sort: _sort,
    );
    final listings = ref.watch(listingsProvider(query));
    return Scaffold(
      appBar: AppBar(title: const Text('Available food')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.medium,
              AppSpacing.small,
              AppSpacing.medium,
              0,
            ),
            child: Column(
              children: [
                TextField(
                  controller: _searchController,
                  textInputAction: TextInputAction.search,
                  decoration: const InputDecoration(
                    labelText: 'Search products',
                    prefixIcon: Icon(Icons.search),
                  ),
                  onSubmitted: (value) => setState(() {
                    _query = value.trim();
                    _page = 0;
                  }),
                ),
                const SizedBox(height: AppSpacing.small),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _priceController,
                        keyboardType: const TextInputType.numberWithOptions(
                          decimal: true,
                        ),
                        textInputAction: TextInputAction.done,
                        decoration: InputDecoration(
                          labelText: 'Maximum price (MYR)',
                          prefixText: 'RM ',
                          errorText: _priceError,
                        ),
                        onSubmitted: (value) => setState(() {
                          try {
                            _maxPrice = normalizeMaximumPrice(value);
                            _priceError = null;
                            _page = 0;
                          } on FormatException catch (error) {
                            _priceError = error.message;
                          }
                        }),
                      ),
                    ),
                    const SizedBox(width: AppSpacing.small),
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        initialValue: switch (_sort) {
                          ListingSort.priceAscending => 'price',
                          ListingSort.expiryAscending => 'expiry',
                          null => '',
                        },
                        decoration: const InputDecoration(labelText: 'Sort by'),
                        items: const [
                          DropdownMenuItem(value: '', child: Text('Name')),
                          DropdownMenuItem(
                            value: 'price',
                            child: Text('Lowest price'),
                          ),
                          DropdownMenuItem(
                            value: 'expiry',
                            child: Text('Soonest expiry'),
                          ),
                        ],
                        onChanged: (value) => setState(() {
                          _sort = switch (value) {
                            'price' => ListingSort.priceAscending,
                            'expiry' => ListingSort.expiryAscending,
                            _ => null,
                          };
                          _page = 0;
                        }),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: AppSpacing.small),
              ],
            ),
          ),
          Expanded(
            child: listings.when(
              loading: () => const Center(child: LoadingState()),
              error: (_, _) => ErrorState(
                message: 'Products could not be loaded.',
                retry: () => ref.invalidate(listingsProvider(query)),
              ),
              data: (page) => page.items.isEmpty
                  ? const EmptyState(
                      message: 'No matching products are available.',
                    )
                  : Column(
                      children: [
                        Expanded(
                          child: ListView.builder(
                            padding: const EdgeInsets.all(AppSpacing.medium),
                            itemCount: page.items.length,
                            itemBuilder: (context, index) {
                              final listing = page.items[index];
                              return ProductCard(
                                name: listing.name,
                                packageLabel:
                                    '${listing.packageLabel} · ${listing.availablePackages} available',
                                priceLabel: 'RM ${listing.discountedPrice}',
                                onTap: () => context.push(
                                  '/customer/listings/${listing.id}',
                                ),
                              );
                            },
                          ),
                        ),
                        Padding(
                          padding: const EdgeInsets.symmetric(
                            horizontal: AppSpacing.medium,
                            vertical: AppSpacing.small,
                          ),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              TextButton(
                                onPressed: page.page == 0
                                    ? null
                                    : () =>
                                          setState(() => _page = page.page - 1),
                                child: const Text('Previous'),
                              ),
                              Text(
                                'Page ${page.page + 1} of '
                                '${(page.total + page.size - 1) ~/ page.size}',
                              ),
                              TextButton(
                                onPressed:
                                    (page.page + 1) * page.size >= page.total
                                    ? null
                                    : () =>
                                          setState(() => _page = page.page + 1),
                                child: const Text('Next'),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
            ),
          ),
        ],
      ),
    );
  }
}

class MarketplaceListingDetailScreen extends ConsumerWidget {
  const MarketplaceListingDetailScreen({required this.listingId, super.key});

  final String listingId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final listing = ref.watch(listingProvider(listingId));
    return Scaffold(
      appBar: AppBar(title: const Text('Product details')),
      body: listing.when(
        loading: () => const Center(child: LoadingState()),
        error: (_, _) => ErrorState(
          message: 'Product details could not be loaded.',
          retry: () => ref.invalidate(listingProvider(listingId)),
        ),
        data: (item) => _ListingDetails(item: item),
      ),
    );
  }
}

class _ListingDetails extends StatelessWidget {
  const _ListingDetails({required this.item});

  final MarketplaceListing item;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListView(
      padding: const EdgeInsets.all(AppSpacing.large),
      children: [
        Text(item.name, style: theme.textTheme.headlineMedium),
        const SizedBox(height: AppSpacing.medium),
        Text(
          'RM ${item.discountedPrice}',
          style: theme.textTheme.headlineSmall,
        ),
        Text('Was RM ${item.originalPrice}'),
        const SizedBox(height: AppSpacing.medium),
        Text('Package: ${item.packageLabel}'),
        Text('Available packages: ${item.availablePackages}'),
        Text(
          'Best before: ${item.expiresAt.toLocal().toString().split(' ').first}',
        ),
      ],
    );
  }
}
