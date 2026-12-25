import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/format/kl_time.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/checkout_repository.dart';
import '../data/shopping_providers.dart';
import 'cart_screen.dart';
import 'cart_widgets.dart';
import 'marketplace_screens.dart';

(String, IconData) _status(String status) => switch (status) {
  'PLACED' => ('Placed', Icons.receipt_long_outlined),
  'READY_FOR_PICKUP' => ('Ready for pickup', Icons.storefront_outlined),
  'COLLECTED' => ('Collected', Icons.check_circle_outline),
  'CANCELLED' => ('Cancelled', Icons.cancel_outlined),
  _ => (status, Icons.help_outline),
};

/// The same short reference merchants see.
String _reference(CustomerOrder order) => 'Order ${order.id.substring(0, 8)}';

/// Order history, newest first. Body of the Orders destination.
class OrdersScreen extends ConsumerStatefulWidget {
  const OrdersScreen({super.key});

  @override
  ConsumerState<OrdersScreen> createState() => _OrdersScreenState();
}

class _OrdersScreenState extends ConsumerState<OrdersScreen> {
  int _page = 0;

  @override
  Widget build(BuildContext context) => ref
      .watch(customerOrdersProvider(_page))
      .when(
        loading: () =>
            const Center(child: LoadingState(label: 'Loading orders')),
        error: (error, _) => ErrorState(
          message: shoppingMessage(error),
          retry: () => ref.invalidate(customerOrdersProvider(_page)),
        ),
        data: (page) {
          if (page.total == 0) {
            return EmptyState(
              icon: Icons.receipt_long_outlined,
              title: 'No orders yet',
              message: 'Orders you place appear here with their pickup status.',
              actionLabel: 'Browse stores',
              onAction: () => context.go('/customer'),
            );
          }
          final stores = ref.watch(storeNamesProvider).value ?? const {};
          return ShoppingPage(
            onRefresh: () => ref
                .refresh(customerOrdersProvider(_page).future)
                .then<void>((_) {}, onError: (_) {}),
            children: [
              for (final order in page.items)
                Card(
                  child: ListTile(
                    minVerticalPadding: AppSpacing.regular,
                    leading: Icon(_status(order.status).$2),
                    title: Text(
                      '${_status(order.status).$1} · RM ${order.total}',
                    ),
                    subtitle: Text(
                      '${stores[order.storeId] ?? 'Store'} · '
                      '${_reference(order)}\n'
                      '${klDateTime(order.createdAt)}',
                    ),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => context.push('/customer/orders/${order.id}'),
                  ),
                ),
              if (page.total > page.size || _page > 0)
                PageControls(
                  label: 'Page ${_page + 1}',
                  canGoBack: _page > 0,
                  canGoForward: (_page + 1) * page.size < page.total,
                  onBack: () => setState(() => _page--),
                  onForward: () => setState(() => _page++),
                ),
            ],
          );
        },
      );
}

class OrderDetailScreen extends ConsumerStatefulWidget {
  const OrderDetailScreen({
    required this.orderId,
    this.justPlaced = false,
    super.key,
  });

  final String orderId;
  final bool justPlaced;

  @override
  ConsumerState<OrderDetailScreen> createState() => _OrderDetailScreenState();
}

class _OrderDetailScreenState extends ConsumerState<OrderDetailScreen> {
  bool _busy = false;

  Future<void> _cancel() async {
    final confirmed = await showConfirmationDialog(
      context,
      title: 'Cancel this order?',
      message:
          'Your packages and pickup time are released for other customers. '
          'This can\'t be undone.',
      confirmLabel: 'Cancel order',
      cancelLabel: 'Keep order',
      destructive: true,
    );
    if (!confirmed || !mounted) return;
    final container = ProviderScope.containerOf(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    var message = 'Order cancelled';
    try {
      await ref.read(checkoutRepositoryProvider).cancel(widget.orderId);
    } on CheckoutFailure catch (failure) {
      message = failure.code == CheckoutFailure.network
          ? 'We couldn\'t confirm the cancellation. Check the status shown.'
          : shoppingMessage(failure);
    }
    // Whatever happened, show the server's current status.
    container
      ..invalidate(customerOrderProvider(widget.orderId))
      ..invalidate(customerOrdersProvider);
    messenger.showSnackBar(SnackBar(content: Text(message)));
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _refresh() => ref
      .refresh(customerOrderProvider(widget.orderId).future)
      .then<void>((_) {}, onError: (_) {});

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('Order details'),
      actions: [
        IconButton(
          tooltip: 'Refresh status',
          onPressed: _refresh,
          icon: const Icon(Icons.refresh),
        ),
      ],
    ),
    body: SafeArea(
      child: ref
          .watch(customerOrderProvider(widget.orderId))
          .when(
            loading: () =>
                const Center(child: LoadingState(label: 'Loading order')),
            error: (error, _) => ErrorState(
              message: shoppingMessage(error),
              retry: () =>
                  ref.invalidate(customerOrderProvider(widget.orderId)),
            ),
            data: _body,
          ),
    ),
  );

  Widget _body(CustomerOrder order) {
    final theme = Theme.of(context);
    final (label, icon) = _status(order.status);
    final slot =
        ref.watch(seenCatalogProvider).slots[order.pickupSlotId] ??
        ref
            .watch(pickupSlotsProvider(order.storeId))
            .value
            ?.where((slot) => slot.id == order.pickupSlotId)
            .firstOrNull;
    final stores = ref.watch(storeNamesProvider).value ?? const {};
    return ShoppingPage(
      onRefresh: _refresh,
      children: [
        if (widget.justPlaced && order.status == 'PLACED') ...[
          const NoticeCard(
            icon: Icons.check_circle_outline,
            title: 'Order placed',
            message:
                'Your packages are reserved. Refresh this page to see when the '
                'store has them ready.',
          ),
          const SizedBox(height: AppSpacing.medium),
        ],
        Card(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.medium),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(icon, color: theme.colorScheme.primary),
                    const SizedBox(width: AppSpacing.small),
                    Expanded(
                      child: Text(label, style: theme.textTheme.titleLarge),
                    ),
                  ],
                ),
                const SizedBox(height: AppSpacing.small),
                Text(_reference(order)),
                Text('Placed ${klDateTime(order.createdAt)}'),
              ],
            ),
          ),
        ),
        const SizedBox(height: AppSpacing.medium),
        Text('Pickup', style: theme.textTheme.titleMedium),
        Text(stores[order.storeId] ?? 'Store name unavailable'),
        Text(
          slot == null
              ? 'Pickup time can\'t be shown right now'
              : klRange(slot.startsAt, slot.endsAt),
        ),
        const SizedBox(height: AppSpacing.large),
        Text('Items', style: theme.textTheme.titleMedium),
        for (final item in order.items) _OrderItemRow(item: item),
        const SizedBox(height: AppSpacing.medium),
        TotalRow(total: order.total),
        if (order.status == 'PLACED') ...[
          const SizedBox(height: AppSpacing.large),
          OutlinedButton.icon(
            onPressed: _busy ? null : _cancel,
            icon: const Icon(Icons.cancel_outlined),
            label: Text(_busy ? 'Cancelling…' : 'Cancel order'),
          ),
          const SizedBox(height: AppSpacing.small),
          const Text(
            'You can cancel until the store marks the order ready.',
            textAlign: TextAlign.center,
          ),
        ],
      ],
    );
  }
}

class _OrderItemRow extends ConsumerWidget {
  const _OrderItemRow({required this.item});
  final OrderItem item;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final listing = ref.watch(orderedListingProvider(item.listingId)).value;
    final name = listing == null
        ? 'Item ${item.listingId.substring(0, 8)} (no longer listed)'
        : '${listing.name} (${listing.packageLabel})';
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.extraSmall),
      child: Text('${item.packages} × $name'),
    );
  }
}
