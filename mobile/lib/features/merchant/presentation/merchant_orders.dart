import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/merchant_api.dart';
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
  Map<String, String> names,
  Map<String, PickupWindow> windows,
});

class _MerchantOrdersTabState extends ConsumerState<MerchantOrdersTab> {
  late Future<_OrdersData> _data = _load();
  final _busy = <String>{};

  Future<_OrdersData> _load() async {
    final api = ref.read(merchantApiProvider);
    final orders = api.orders(widget.storeId);
    final listings = api.listings(widget.storeId);
    final windows = api.pickupWindows(widget.storeId);
    return (
      orders: (await orders).items,
      names: {
        for (final listing in (await listings).items) listing.id: listing.name,
      },
      windows: {for (final window in (await windows).items) window.id: window},
    );
  }

  void _reload() => setState(() {
    _data = _load();
  });

  Future<void> _advance(MerchantOrder order, OrderStatus next) async {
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
    final theme = Theme.of(context);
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
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Order ${order.id.substring(0, 8)} · RM ${order.total}',
                    style: theme.textTheme.titleMedium,
                  ),
                ),
                Chip(label: Text(order.status.label)),
              ],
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
