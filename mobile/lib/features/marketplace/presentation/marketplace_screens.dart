import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/format/kl_time.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/marketplace_models.dart';
import '../data/marketplace_repository.dart';
import 'cart_widgets.dart';
import 'marketplace_discovery.dart';
import 'marketplace_imagery.dart';

class MarketplaceHomeScreen extends StatelessWidget {
  const MarketplaceHomeScreen({super.key});

  @override
  Widget build(BuildContext context) => const MarketplaceDiscovery();
}

class MarketplaceListingsScreen extends ConsumerStatefulWidget {
  const MarketplaceListingsScreen({
    required this.storeId,
    this.store,
    super.key,
  });

  final String storeId;
  final MarketplaceStore? store;

  @override
  ConsumerState<MarketplaceListingsScreen> createState() =>
      _MarketplaceListingsScreenState();
}

class _MarketplaceListingsScreenState
    extends ConsumerState<MarketplaceListingsScreen> {
  final _searchController = TextEditingController();
  String _query = '';
  String _maxPrice = '';
  ListingSort? _sort;
  int _page = 0;

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  int get _activeFilters =>
      (_maxPrice.isEmpty ? 0 : 1) + (_sort == null ? 0 : 1);

  Future<void> _showFilters() async {
    final next = await showModalBottomSheet<_ListingFilters>(
      context: context,
      isScrollControlled: true,
      builder: (context) => _ListingFiltersSheet(
        initialMaximumPrice: _maxPrice,
        initialSort: _sort,
      ),
    );
    if (!mounted || next == null) return;
    setState(() {
      _maxPrice = next.maximumPrice;
      _sort = next.sort;
      _page = 0;
    });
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
      appBar: AppBar(
        title: Text(widget.store?.name ?? 'Available food'),
        actions: const [CartAction()],
      ),
      body: Column(
        children: [
          if (widget.store case final store?)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
              child: Row(
                children: [
                  if (marketplacePhoto(storeCategory(store.description))
                      case final image?)
                    SizedBox.square(
                      dimension: 54,
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(8),
                        child: AppImage(
                          image: image,
                          aspectRatio: 1,
                          semanticLabel: 'Category illustration',
                        ),
                      ),
                    ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      [
                        store.city,
                        if (store.pickupInstructions != null)
                          store.pickupInstructions!,
                      ].join(' · '),
                      maxLines: 3,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                ],
              ),
            ),

          Padding(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.medium,
              AppSpacing.small,
              AppSpacing.medium,
              AppSpacing.small,
            ),
            child: SearchFilterField(
              controller: _searchController,
              hintText: 'Search this store',
              filterCount: _activeFilters,
              onFilterPressed: _showFilters,
              onChanged: (value) => setState(() {
                _query = value.trim();
                _page = 0;
              }),
              onSubmitted: (value) => setState(() {
                _query = value.trim();
                _page = 0;
              }),
            ),
          ),
          if (_activeFilters > 0)
            Padding(
              padding: const EdgeInsets.fromLTRB(
                AppSpacing.medium,
                0,
                AppSpacing.medium,
                AppSpacing.small,
              ),
              child: Align(
                alignment: Alignment.centerLeft,
                child: Wrap(
                  spacing: AppSpacing.small,
                  children: [
                    if (_maxPrice.isNotEmpty)
                      InputChip(
                        label: Text('Up to RM $_maxPrice'),
                        onDeleted: () => setState(() {
                          _maxPrice = '';
                          _page = 0;
                        }),
                      ),
                    if (_sort != null)
                      InputChip(
                        label: Text(
                          _sort == ListingSort.priceAscending
                              ? 'Lowest price'
                              : 'Soonest expiry',
                        ),
                        onDeleted: () => setState(() {
                          _sort = null;
                          _page = 0;
                        }),
                      ),
                  ],
                ),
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
                          child: LayoutBuilder(
                            builder: (context, constraints) {
                              // Large text reads better in full-width rows.
                              final largeText =
                                  MediaQuery.textScalerOf(context).scale(1) >
                                  1.3;
                              final columns = largeText
                                  ? 1
                                  : constraints.maxWidth >= 900
                                  ? 3
                                  : constraints.maxWidth >= 560
                                  ? 2
                                  : 1;
                              if (columns == 1) {
                                return ListView.separated(
                                  padding: const EdgeInsets.all(
                                    AppSpacing.medium,
                                  ),
                                  itemCount: page.items.length,
                                  separatorBuilder: (_, _) =>
                                      const SizedBox(height: AppSpacing.small),
                                  itemBuilder: (context, index) => _OfferListTile(
                                    item: page.items[index],
                                    onTap: () => context.push(
                                      '/customer/listings/${page.items[index].id}',
                                    ),
                                    onAdd: () => addToCart(
                                      context,
                                      ref,
                                      page.items[index],
                                    ),
                                  ),
                                );
                              }
                              return GridView.builder(
                                padding: const EdgeInsets.all(
                                  AppSpacing.medium,
                                ),
                                itemCount: page.items.length,
                                gridDelegate:
                                    SliverGridDelegateWithFixedCrossAxisCount(
                                      crossAxisCount: columns,
                                      crossAxisSpacing: AppSpacing.medium,
                                      mainAxisSpacing: AppSpacing.medium,
                                      mainAxisExtent: _offerCardHeight(
                                        context,
                                        constraints.maxWidth,
                                        columns,
                                      ),
                                    ),
                                itemBuilder: (context, index) {
                                  final item = page.items[index];
                                  return OfferCard(
                                    name: item.name,
                                    packageLabel:
                                        'Package · ${item.packageLabel}',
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
                        ),
                        Padding(
                          padding: const EdgeInsets.symmetric(
                            horizontal: AppSpacing.medium,
                            vertical: AppSpacing.small,
                          ),
                          child: PageControls(
                            label:
                                'Page ${page.page + 1} of '
                                '${(page.total + page.size - 1) ~/ page.size}',
                            canGoBack: page.page > 0,
                            canGoForward:
                                (page.page + 1) * page.size < page.total,
                            onBack: () => setState(() => _page = page.page - 1),
                            onForward: () =>
                                setState(() => _page = page.page + 1),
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

/// 4:3 image plus the card's text, which grows with the reader's text size.
double _offerCardHeight(BuildContext context, double width, int columns) {
  final cell = (width - AppSpacing.medium * (columns + 1)) / columns;
  return cell * 3 / 4 + 80 + MediaQuery.textScalerOf(context).scale(130);
}

class _OfferListTile extends StatelessWidget {
  const _OfferListTile({
    required this.item,
    required this.onTap,
    required this.onAdd,
  });

  final MarketplaceListing item;
  final VoidCallback onAdd;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Card(
    child: InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.medium),
        child: Row(
          children: [
            SizedBox.square(
              dimension: 88,
              child: AppImage(
                image: marketplacePhoto(item.category),
                semanticLabel: 'Category illustration',
                aspectRatio: 1,
              ),
            ),
            const SizedBox(width: AppSpacing.medium),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    item.name,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: AppSpacing.extraSmall),
                  Text('Package · ${item.packageLabel}'),
                  const SizedBox(height: AppSpacing.small),
                  Wrap(
                    spacing: AppSpacing.small,
                    runSpacing: AppSpacing.extraSmall,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      DiscountPrice(
                        currentPrice: item.discountedPrice,
                        originalPrice: item.originalPrice,
                      ),
                      DiscountBadge(
                        currentPrice: item.discountedPrice,
                        originalPrice: item.originalPrice,
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.extraSmall),
                  Text(item.availabilityLabel),
                ],
              ),
            ),
            const SizedBox(width: AppSpacing.small),
            IconButton.filledTonal(
              tooltip: 'Add ${item.name} to cart',
              onPressed: onAdd,
              icon: const Icon(Icons.add_shopping_cart),
            ),
          ],
        ),
      ),
    ),
  );
}

class MarketplaceListingDetailScreen extends ConsumerWidget {
  const MarketplaceListingDetailScreen({required this.listingId, super.key});

  final String listingId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final listing = ref.watch(listingProvider(listingId));
    return Scaffold(
      appBar: AppBar(
        title: const Text('Product details'),
        actions: const [CartAction()],
      ),
      body: listing.when(
        loading: () => const Center(child: LoadingState()),
        error: (_, _) => ErrorState(
          message: 'Product details could not be loaded.',
          retry: () => ref.invalidate(listingProvider(listingId)),
        ),
        data: (item) => Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 760),
            child: ListView(
              padding: const EdgeInsets.all(AppSpacing.medium),
              children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(AppRadius.card),
                  child: AppImage(
                    image: marketplacePhoto(item.category),
                    semanticLabel: 'Category illustration',
                    aspectRatio: 16 / 10,
                  ),
                ),
                const SizedBox(height: AppSpacing.large),
                Text(
                  item.name,
                  style: Theme.of(context).textTheme.headlineMedium,
                ),
                if (item.description case final description?)
                  Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: Text(description),
                  ),
                const SizedBox(height: AppSpacing.small),
                Wrap(
                  spacing: AppSpacing.medium,
                  runSpacing: AppSpacing.small,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    DiscountPrice(
                      currentPrice: item.discountedPrice,
                      originalPrice: item.originalPrice,
                    ),
                    DiscountBadge(
                      currentPrice: item.discountedPrice,
                      originalPrice: item.originalPrice,
                    ),
                  ],
                ),
                const SizedBox(height: AppSpacing.large),
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.medium),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Package details',
                          style: Theme.of(context).textTheme.titleMedium,
                        ),
                        const SizedBox(height: AppSpacing.small),
                        _DetailRow(
                          label: 'Package amount',
                          value: item.packageLabel,
                        ),
                        _DetailRow(
                          label: 'Available packages',
                          value: '${item.availablePackages}',
                        ),
                        _DetailRow(
                          label: 'Best before',
                          value: klDay(item.expiresAt),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.large),
                _AddToCart(item: item),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _AddToCart extends ConsumerStatefulWidget {
  const _AddToCart({required this.item});
  final MarketplaceListing item;

  @override
  ConsumerState<_AddToCart> createState() => _AddToCartState();
}

class _AddToCartState extends ConsumerState<_AddToCart> {
  int _packages = 1;
  bool _busy = false;

  Future<void> _add() async {
    setState(() => _busy = true);
    await addToCart(context, ref, widget.item, packages: _packages);
    if (mounted) {
      setState(() {
        _busy = false;
        _packages = 1;
      });
    }
  }

  @override
  Widget build(BuildContext context) => Wrap(
    spacing: AppSpacing.medium,
    runSpacing: AppSpacing.regular,
    crossAxisAlignment: WrapCrossAlignment.center,
    children: [
      PackageStepper(
        name: widget.item.name,
        packages: _packages,
        max: widget.item.availablePackages,
        onChanged: _busy ? null : (value) => setState(() => _packages = value),
      ),
      PrimaryActionButton(
        label: 'Add to cart',
        icon: Icons.add_shopping_cart,
        busy: _busy,
        onPressed: _add,
      ),
    ],
  );
}

class _DetailRow extends StatelessWidget {
  const _DetailRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: AppSpacing.extraSmall),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(child: Text(label)),
        const SizedBox(width: AppSpacing.medium),
        Flexible(child: Text(value, textAlign: TextAlign.end)),
      ],
    ),
  );
}

class _ListingFilters {
  const _ListingFilters({required this.maximumPrice, required this.sort});

  final String maximumPrice;
  final ListingSort? sort;
}

class _ListingFiltersSheet extends StatefulWidget {
  const _ListingFiltersSheet({
    required this.initialMaximumPrice,
    required this.initialSort,
  });

  final String initialMaximumPrice;
  final ListingSort? initialSort;

  @override
  State<_ListingFiltersSheet> createState() => _ListingFiltersSheetState();
}

class _ListingFiltersSheetState extends State<_ListingFiltersSheet> {
  late final TextEditingController _priceController;
  late ListingSort? _sort;
  String? _error;

  @override
  void initState() {
    super.initState();
    _priceController = TextEditingController(text: widget.initialMaximumPrice);
    _sort = widget.initialSort;
  }

  @override
  void dispose() {
    _priceController.dispose();
    super.dispose();
  }

  void _apply() {
    try {
      final price = normalizeMaximumPrice(_priceController.text);
      Navigator.of(context)
          .pop(_ListingFilters(maximumPrice: price, sort: _sort));
    } on FormatException catch (error) {
      setState(() => _error = error.message);
    }
  }

  @override
  Widget build(BuildContext context) => SafeArea(
    child: Padding(
      padding: EdgeInsets.fromLTRB(
        AppSpacing.large,
        AppSpacing.large,
        AppSpacing.large,
        AppSpacing.large + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Filter and sort',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: AppSpacing.medium),
          TextField(
            controller: _priceController,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText: 'Maximum price (MYR)',
              prefixText: 'RM ',
              errorText: _error,
            ),
          ),
          const SizedBox(height: AppSpacing.medium),
          DropdownButtonFormField<ListingSort?>(
            initialValue: _sort,
            decoration: const InputDecoration(labelText: 'Sort by'),
            items: const [
              DropdownMenuItem<ListingSort?>(value: null, child: Text('Name')),
              DropdownMenuItem(
                value: ListingSort.priceAscending,
                child: Text('Lowest price'),
              ),
              DropdownMenuItem(
                value: ListingSort.expiryAscending,
                child: Text('Soonest expiry'),
              ),
            ],
            onChanged: (value) => setState(() => _sort = value),
          ),
          const SizedBox(height: AppSpacing.large),
          Row(
            children: [
              TextButton(
                onPressed: () => Navigator.of(context)
                    .pop(const _ListingFilters(maximumPrice: '', sort: null)),
                child: const Text('Clear filters'),
              ),
              const Spacer(),
              FilledButton(
                onPressed: _apply,
                child: const Text('Show results'),
              ),
            ],
          ),
        ],
      ),
    ),
  );
}
