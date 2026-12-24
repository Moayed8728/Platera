import 'package:flutter/material.dart';

import '../theme/app_theme.dart';
import 'customer_navigation.dart';
import 'shared_widgets.dart';

/// Development and review gallery. Every displayed merchant/product is
/// synthetic and this widget has no API or persistence dependencies.
class SharedComponentGallery extends StatefulWidget {
  const SharedComponentGallery({super.key});

  @override
  State<SharedComponentGallery> createState() => _SharedComponentGalleryState();
}

class _SharedComponentGalleryState extends State<SharedComponentGallery> {
  final _searchController = TextEditingController(text: 'rice');
  int _selectedDestination = 0;
  int _activeFilters = 2;
  bool _busy = false;

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: const Text('PLATERA components'),
        actions: [
          TextButton.icon(
            onPressed: () {},
            icon: const Icon(Icons.shopping_bag_outlined),
            label: const Text('Cart'),
          ),
        ],
      ),
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 760),
            child: ListView(
              padding: const EdgeInsets.all(AppSpacing.medium),
              children: [
                Text(
                  'Shared component gallery',
                  style: theme.textTheme.headlineMedium,
                ),
                const SizedBox(height: AppSpacing.small),
                Text(
                  'Preview only · synthetic store and product details',
                  style: theme.textTheme.bodyMedium?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
                const SizedBox(height: AppSpacing.large),
                _section(
                  context,
                  title: 'Search and filters',
                  child: SearchFilterField(
                    controller: _searchController,
                    filterCount: _activeFilters,
                    busy: _busy,
                    onChanged: (_) {},
                    onSubmitted: (_) => setState(() => _busy = true),
                    onFilterPressed: () => setState(() {
                      _activeFilters = (_activeFilters + 1) % 4;
                    }),
                  ),
                ),
                const SizedBox(height: AppSpacing.large),
                _section(
                  context,
                  title: 'Store and offer cards',
                  child: LayoutBuilder(
                    builder: (context, constraints) {
                      final columns = constraints.maxWidth >= 560 ? 2 : 1;
                      final cardWidth =
                          (constraints.maxWidth -
                              (columns - 1) * AppSpacing.medium) /
                          columns;
                      return Wrap(
                        spacing: AppSpacing.medium,
                        runSpacing: AppSpacing.medium,
                        children: [
                          SizedBox(
                            width: cardWidth,
                            child: StoreCard(
                              name: 'Taman Surplus Grocer',
                              locationLabel: 'Johor Bahru',
                              offerSummary: '3 eligible offers',
                              onTap: () {},
                            ),
                          ),
                          SizedBox(
                            width: cardWidth,
                            child: OfferCard(
                              name: 'Jasmine rice',
                              packageLabel: '1 kg package',
                              currentPrice: '5.50',
                              originalPrice: '8.50',
                              availabilityLabel: '7 packages available',
                              onTap: () {},
                              onAdd: () {},
                            ),
                          ),
                        ],
                      );
                    },
                  ),
                ),
                const SizedBox(height: AppSpacing.large),
                _section(
                  context,
                  title: 'States and actions',
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const LoadingState(label: 'Loading preview results'),
                      const SizedBox(height: AppSpacing.medium),
                      const OfferCardSkeleton(),
                      const SizedBox(height: AppSpacing.medium),
                      const EmptyState(
                        title: 'No saved items',
                        message: 'Your saved offers will appear here.',
                        icon: Icons.bookmark_border,
                      ),
                      ErrorState(
                        title: 'Preview error state',
                        message: 'The sample request could not be completed.',
                        retry: () => setState(() => _busy = false),
                      ),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: PrimaryActionButton(
                          label: _busy ? 'Searching' : 'Search offers',
                          icon: Icons.search,
                          busy: _busy,
                          onPressed: () => setState(() => _busy = !_busy),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: AppSpacing.large),
                _section(
                  context,
                  title: 'Navigation',
                  child: SizedBox(
                    height: 320,
                    child: CustomerNavigationShell(
                      title: 'Discover',
                      selectedIndex: _selectedDestination,
                      cartItemCount: 2,
                      onCartPressed: () {},
                      onDestinationSelected: (index) =>
                          setState(() => _selectedDestination = index),
                      child: const Padding(
                        padding: EdgeInsets.all(AppSpacing.medium),
                        child: Text('Destination content preview'),
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.extraLarge),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _section(
    BuildContext context, {
    required String title,
    required Widget child,
  }) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Padding(
        padding: const EdgeInsets.only(bottom: AppSpacing.small),
        child: Text(title, style: Theme.of(context).textTheme.titleLarge),
      ),
      child,
    ],
  );
}
