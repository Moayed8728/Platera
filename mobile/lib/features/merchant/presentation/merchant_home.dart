import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_router.dart' show RoleHome;
import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../../administration/presentation/account_screen.dart';
import '../data/merchant_api.dart';
import 'merchant_format.dart';
import 'merchant_listings.dart';
import 'merchant_orders.dart';
import 'merchant_pickup.dart';
import 'merchant_products.dart';
import 'merchant_store_form.dart';

/// Merchant workspace: dashboard, listings and stock, pickup windows, orders
/// and products for one of the merchant's stores. Pending and rejected
/// merchants keep the existing approval notice. Java enforces approval and
/// ownership on every call; these screens only call it.
class MerchantHome extends ConsumerWidget {
  const MerchantHome({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final approval = ref.watch(sessionProvider).profile?.merchantApproval;
    if (approval != MerchantApproval.approved) {
      return const RoleHome(role: UserRole.merchant);
    }
    return const MerchantWorkspace();
  }
}

class MerchantWorkspace extends ConsumerStatefulWidget {
  const MerchantWorkspace({super.key});

  @override
  ConsumerState<MerchantWorkspace> createState() => _MerchantWorkspaceState();
}

class _MerchantWorkspaceState extends ConsumerState<MerchantWorkspace> {
  late Future<List<MerchantStore>> _stores = _load();
  String? _storeId;
  int _tab = 0;

  static const _destinations = [
    (Icons.dashboard_outlined, Icons.dashboard, 'Dashboard'),
    (Icons.inventory_2_outlined, Icons.inventory_2, 'Listings'),
    (Icons.schedule_outlined, Icons.schedule, 'Pickup'),
    (Icons.receipt_long_outlined, Icons.receipt_long, 'Orders'),
    (Icons.category_outlined, Icons.category, 'Products'),
  ];

  Future<List<MerchantStore>> _load() async =>
      (await ref.read(merchantApiProvider).stores()).items;

  void _reload({String? select}) => setState(() {
    if (select != null) _storeId = select;
    _stores = _load();
  });

  Future<void> _createStore() async {
    final created = await showStoreForm(context);
    if (created != null) _reload(select: created.id);
  }

  Future<void> _editStore(MerchantStore store) async {
    final updated = await showStoreForm(context, store: store);
    if (updated != null) _reload(select: updated.id);
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<List<MerchantStore>>(
      future: _stores,
      builder: (context, snapshot) {
        final stores = snapshot.data ?? const <MerchantStore>[];
        final store = stores.isEmpty
            ? null
            : stores.firstWhere(
                (candidate) => candidate.id == _storeId,
                orElse: () => stores.first,
              );
        final wide = MediaQuery.sizeOf(context).width >= 840;
        final Widget body;
        if (snapshot.connectionState != ConnectionState.done) {
          body = const LoadingState(label: 'Loading your stores');
        } else if (snapshot.hasError) {
          body = ErrorState(
            message: merchantMessage(snapshot.error),
            retry: _reload,
          );
        } else if (store == null) {
          body = EmptyState(
            icon: Icons.storefront_outlined,
            title: 'Create your store',
            message: 'Add your store\'s name and city to start listing surplus food.',
            actionLabel: 'Create store',
            onAction: _createStore,
          );
        } else {
          body = KeyedSubtree(
            key: ValueKey('${store.id}-$_tab'),
            child: switch (_tab) {
              0 => MerchantDashboard(store: store),
              1 => MerchantListingsTab(storeId: store.id),
              2 => MerchantPickupTab(storeId: store.id),
              3 => MerchantOrdersTab(storeId: store.id),
              _ => const MerchantProductsTab(),
            },
          );
        }
        return Scaffold(
          appBar: AppBar(
            title: store == null
                ? const Text('Merchant')
                : _StoreTitle(
                    stores: stores,
                    selected: store,
                    onSelected: (id) => setState(() => _storeId = id),
                  ),
            actions: [
              if (store != null)
                PopupMenuButton<String>(
                  tooltip: 'Store options',
                  icon: const Icon(Icons.storefront_outlined),
                  onSelected: (choice) =>
                      choice == 'edit' ? _editStore(store) : _createStore(),
                  itemBuilder: (_) => const [
                    PopupMenuItem(value: 'edit', child: Text('Edit store')),
                    PopupMenuItem(
                      value: 'new',
                      child: Text('Add another store'),
                    ),
                  ],
                ),
              IconButton(
                onPressed: () => AccountScreen.open(context),
                icon: const Icon(Icons.account_circle_outlined),
                tooltip: 'Your account',
              ),
              IconButton(
                onPressed: () => ref.read(sessionProvider.notifier).signOut(),
                icon: const Icon(Icons.logout),
                tooltip: 'Sign out',
              ),
            ],
          ),
          body: SafeArea(
            child: Row(
              children: [
                if (wide && store != null)
                  NavigationRail(
                    labelType: NavigationRailLabelType.all,
                    selectedIndex: _tab,
                    onDestinationSelected: (index) =>
                        setState(() => _tab = index),
                    destinations: [
                      for (final (icon, selected, label) in _destinations)
                        NavigationRailDestination(
                          icon: Icon(icon),
                          selectedIcon: Icon(selected),
                          label: Text(label),
                        ),
                    ],
                  ),
                Expanded(
                  child: Align(
                    alignment: Alignment.topCenter,
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 960),
                      child: body,
                    ),
                  ),
                ),
              ],
            ),
          ),
          bottomNavigationBar: wide || store == null
              ? null
              : NavigationBar(
                  selectedIndex: _tab,
                  onDestinationSelected: (index) =>
                      setState(() => _tab = index),
                  destinations: [
                    for (final (icon, selected, label) in _destinations)
                      NavigationDestination(
                        icon: Icon(icon),
                        selectedIcon: Icon(selected),
                        label: label,
                      ),
                  ],
                ),
        );
      },
    );
  }
}

class _StoreTitle extends StatelessWidget {
  const _StoreTitle({
    required this.stores,
    required this.selected,
    required this.onSelected,
  });

  final List<MerchantStore> stores;
  final MerchantStore selected;
  final ValueChanged<String> onSelected;

  @override
  Widget build(BuildContext context) {
    final label = selected.active ? selected.name : '${selected.name} (closed)';
    if (stores.length == 1) return Text(label, overflow: TextOverflow.ellipsis);
    return DropdownButtonHideUnderline(
      child: DropdownButton<String>(
        value: selected.id,
        isExpanded: true,
        onChanged: (id) {
          if (id != null) onSelected(id);
        },
        items: [
          for (final store in stores)
            DropdownMenuItem(
              value: store.id,
              child: Text(store.name, overflow: TextOverflow.ellipsis),
            ),
        ],
      ),
    );
  }
}

/// Live store figures from Java's summary and order statistics.
class MerchantDashboard extends ConsumerStatefulWidget {
  const MerchantDashboard({required this.store, super.key});
  final MerchantStore store;

  @override
  ConsumerState<MerchantDashboard> createState() => _MerchantDashboardState();
}

class _MerchantDashboardState extends ConsumerState<MerchantDashboard> {
  late Future<(StoreSummary, MerchantStatistics)> _data = _load();

  Future<(StoreSummary, MerchantStatistics)> _load() async {
    final api = ref.read(merchantApiProvider);
    final summary = api.summary(widget.store.id);
    final statistics = api.statistics(widget.store.id);
    return (await summary, await statistics);
  }

  void _reload() => setState(() {
    _data = _load();
  });

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<(StoreSummary, MerchantStatistics)>(
      future: _data,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const LoadingState();
        }
        if (snapshot.hasError) {
          return ErrorState(
            message: merchantMessage(snapshot.error),
            retry: _reload,
          );
        }
        final (summary, statistics) = snapshot.requireData;
        final tiles = [
          ('On sale now', summary['purchasableListings'], Icons.sell_outlined),
          (
            'Active listings',
            summary['activeListings'],
            Icons.inventory_2_outlined,
          ),
          (
            'Packages available',
            summary['availablePackages'],
            Icons.shopping_basket_outlined,
          ),
          (
            'Packages reserved',
            summary['reservedPackages'],
            Icons.lock_clock_outlined,
          ),
          ('Low stock', summary['lowStockListings'], Icons.trending_down),
          (
            'Sold out',
            summary['outOfStockListings'],
            Icons.remove_shopping_cart_outlined,
          ),
          ('Expiring in 24 h', summary['expiringSoonListings'], Icons.timer),
          (
            'Expired but on',
            summary['expiredActiveListings'],
            Icons.event_busy_outlined,
          ),
          (
            'Hidden by PLATERA',
            summary['hiddenListings'],
            Icons.visibility_off_outlined,
          ),
          (
            'Upcoming pickups',
            summary['upcomingPickupSlots'],
            Icons.schedule_outlined,
          ),
          (
            'Pickup places booked',
            summary['upcomingPickupBooked'],
            Icons.event_seat_outlined,
          ),
          ('Orders placed', statistics.ordersPlaced, Icons.receipt_long),
          (
            'Orders collected',
            statistics.ordersCollected,
            Icons.task_alt_outlined,
          ),
        ];
        final scaler = MediaQuery.textScalerOf(context);
        return RefreshIndicator(
          onRefresh: () async {
            _reload();
            await _data.then<void>((_) {}, onError: (_) {});
          },
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(AppSpacing.medium),
            children: [
              if (!widget.store.active)
                const Card(
                  child: ListTile(
                    leading: Icon(Icons.info_outline),
                    title: Text('This store is closed'),
                    subtitle: Text(
                      'Customers can\'t see it. Open it from Store options.',
                    ),
                  ),
                ),
              GridView(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                // A fixed height that grows with the text scale fits the
                // icon, figure and a two-line label at any tile width.
                gridDelegate: SliverGridDelegateWithMaxCrossAxisExtent(
                  maxCrossAxisExtent: 220,
                  mainAxisExtent: 148 * scaler.scale(1).clamp(1, 2),
                  mainAxisSpacing: AppSpacing.small,
                  crossAxisSpacing: AppSpacing.small,
                ),
                children: [
                  for (final (label, value, icon) in tiles)
                    _MetricTile(label: label, value: value, icon: icon),
                ],
              ),
              const SizedBox(height: AppSpacing.small),
              Text(
                'Updated ${klDateTime(summary.generatedAt)} (Kuala Lumpur). '
                'Pull down to refresh.',
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
          ),
        );
      },
    );
  }
}

class _MetricTile extends StatelessWidget {
  const _MetricTile({
    required this.label,
    required this.value,
    required this.icon,
  });

  final String label;
  final int value;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Semantics(
      label: '$label: $value',
      excludeSemantics: true,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.regular),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Icon(icon, color: theme.colorScheme.primary),
              Text('$value', style: theme.textTheme.headlineSmall),
              Text(label, maxLines: 2, overflow: TextOverflow.ellipsis),
            ],
          ),
        ),
      ),
    );
  }
}
