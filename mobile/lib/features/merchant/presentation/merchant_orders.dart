import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/merchant_api.dart';
import 'merchant_fields.dart';
import 'merchant_format.dart';

/// Incoming orders in Marketplace's lifecycle. Merchants mark an order ready,
/// then confirm collection; cancellation is the customer's action.
class MerchantOrdersTab extends ConsumerStatefulWidget {
  const MerchantOrdersTab({required this.storeId, super.key});
  final String storeId;

  @override
  ConsumerState<MerchantOrdersTab> createState() => _MerchantOrdersTabState();
}

typedef _OrdersData = ({
  List<MerchantOrder> orders,
  bool hasMore,
  Map<String, String> names,
  Map<String, PickupWindow> windows,
});

class _MerchantOrdersTabState extends ConsumerState<MerchantOrdersTab> {
  /// How many pages of orders are shown, newest first.
  int _pages = 1;
  late Future<_OrdersData> _data = _load();
  final _busy = <String>{};

  Future<_OrdersData> _load() async {
    final api = ref.read(merchantApiProvider);
    final orderPages = Future.wait([
      for (var page = 0; page < _pages; page++)
        api.orders(widget.storeId, page: page),
    ]);
    final allListings = allPages(
      (page) => api.listings(widget.storeId, page: page),
    );
    final allWindows = allPages(
      (page) => api.pickupWindows(widget.storeId, page: page),
    );
    // Surfaces the first failure as itself, so it can be explained.
    await Future.wait<Object>([orderPages, allListings, allWindows]);
    final orders = await orderPages;
    final listings = await allListings;
    final windows = await allWindows;
    // An order placed between two page reads can appear on both.
    final byId = {
      for (final page in orders)
        for (final order in page.items) order.id: order,
    };
    return (
      orders: byId.values.toList(),
      hasMore: orders.last.hasMore,
      names: {for (final listing in listings.items) listing.id: listing.name},
      windows: {for (final window in windows.items) window.id: window},
    );
  }

  void _reload() => setState(() {
    _data = _load();
  });

  Future<void> _advance(MerchantOrder order, OrderStatus next) async {
    // Collection can't be undone, and its button replaces "Mark ready" in the
    // same place, so a double tap must not complete the order.
    if (next == OrderStatus.collected) {
      final confirmed = await showConfirmationDialog(
        context,
        title: 'Confirm collection?',
        message:
            'Order ${order.id.substring(0, 8)} will be completed. '
            'This can\'t be undone.',
        confirmLabel: 'Collected',
        cancelLabel: 'Not yet',
      );
      if (!confirmed || !mounted) return;
    }
    setState(() => _busy.add(order.id));
    await runMerchantAction(
      context,
      () =>
          ref.read(merchantApiProvider).fulfill(widget.storeId, order.id, next),
      success: next == OrderStatus.ready
          ? 'Order marked ready for pickup'
          : 'Collection confirmed',
    );
    if (!mounted) return;
    setState(() => _busy.remove(order.id));
    _reload();
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<_OrdersData>(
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
        final data = snapshot.requireData;
        if (data.orders.isEmpty) {
          return const EmptyState(
            icon: Icons.receipt_long_outlined,
            title: 'No orders yet',
            message: 'Orders appear here when customers check out.',
          );
        }
        return RefreshIndicator(
          onRefresh: () async {
            _reload();
            await _data.then<void>((_) {}, onError: (_) {});
          },
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(AppSpacing.medium),
            children: [
              for (final order in data.orders)
                _OrderCard(
                  order: order,
                  names: data.names,
                  window: data.windows[order.pickupSlotId],
                  busy: _busy.contains(order.id),
                  onAdvance: (next) => _advance(order, next),
                ),
              if (data.hasMore)
                OutlinedButton(
                  onPressed: () {
                    _pages++;
                    _reload();
                  },
                  child: const Text('Show older orders'),
                ),
            ],
          ),
        );
      },
    );
  }
}

class _OrderCard extends StatelessWidget {
  const _OrderCard({
    required this.order,
    required this.names,
    required this.window,
    required this.busy,
    required this.onAdvance,
  });

  final MerchantOrder order;
  final Map<String, String> names;
  final PickupWindow? window;
  final bool busy;
  final ValueChanged<OrderStatus> onAdvance;

  @override
  Widget build(BuildContext context) {
    final next = switch (order.status) {
      OrderStatus.placed => (OrderStatus.ready, 'Mark ready'),
      OrderStatus.ready => (OrderStatus.collected, 'Confirm collected'),
      _ => null,
    };
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.medium),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            TitleAndStatus(
              title: 'Order ${order.id.substring(0, 8)} · RM ${order.total}',
              status: Chip(label: Text(order.status.label)),
            ),
            Text('Placed ${klDateTime(order.createdAt)}'),
            if (window != null)
              Text(
                'Pickup ${klDateTime(window!.startsAt)} – '
                '${klTime(window!.endsAt)}',
              ),
            const SizedBox(height: AppSpacing.small),
            for (final line in order.lines)
              Text(
                '${line.packages} × ${names[line.listingId] ?? 'Listing ${line.listingId.substring(0, 8)}'}',
              ),
            if (next != null) ...[
              const SizedBox(height: AppSpacing.regular),
              PrimaryActionButton(
                label: next.$2,
                busy: busy,
                onPressed: () => onAdvance(next.$1),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
