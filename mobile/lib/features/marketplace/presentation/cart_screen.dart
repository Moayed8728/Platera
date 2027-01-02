import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/checkout_repository.dart';
import '../data/marketplace_repository.dart';
import '../data/shopping_providers.dart';
import 'cart_widgets.dart';
import 'marketplace_imagery.dart';

class CartScreen extends ConsumerStatefulWidget {
  const CartScreen({super.key});

  @override
  ConsumerState<CartScreen> createState() => _CartScreenState();
}

class _CartScreenState extends ConsumerState<CartScreen> {
  bool _busy = false;

  Future<void> _run(Future<void> Function(CartController cart) change) async {
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      await change(ref.read(cartProvider.notifier));
    } on CheckoutFailure catch (failure) {
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(shoppingMessage(failure))));
      // The rejection means the offers shown here are out of date.
      if (mounted) ref.invalidate(cartDetailsProvider);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _refresh() async {
    ref.invalidate(cartProvider);
    ref.invalidate(cartDetailsProvider);
    await ref
        .read(cartDetailsProvider.future)
        .then<void>((_) {}, onError: (_) {});
  }

  @override
  Widget build(BuildContext context) {
    final details = ref.watch(cartDetailsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Your cart')),
      body: SafeArea(
        child: details.when(
          skipLoadingOnReload: true,
          loading: () =>
              const Center(child: LoadingState(label: 'Loading cart')),
          error: (error, _) => ErrorState(
            message: error is CheckoutFailure
                ? shoppingMessage(error)
                : 'Your cart could not be loaded.',
            retry: _refresh,
          ),
          data: _body,
        ),
      ),
    );
  }

  Widget _body(CartDetails details) {
    if (details.lines.isEmpty) {
      return EmptyState(
        icon: Icons.shopping_bag_outlined,
        title: 'Your cart is empty',
        message: 'Add packages from one store, then choose a pickup time.',
        actionLabel: 'Browse stores',
        onAction: () => context.go('/customer'),
      );
    }
    final theme = Theme.of(context);
    final store = ref.watch(storeNamesProvider).value?[details.storeId];
    return ShoppingPage(
      onRefresh: _refresh,
      children: [
        if (details.needsUpdate) ...[
          NoticeCard(
            icon: Icons.update,
            title: details.stockChanged ? 'Stock changed' : 'Prices changed',
            message: details.stockChanged
                ? 'Updating removes sold-out items, lowers counts to what is '
                      'left and uses today\'s prices.'
                : 'Your cart total was RM ${details.cart.total}. Update it to '
                      'the current prices shown below before checkout.',
            actionLabel: 'Update cart',
            onAction: _busy
                ? null
                : () => _run((cart) => cart.acceptCurrent(details.available)),
          ),
          const SizedBox(height: AppSpacing.medium),
        ],
        if (store != null) ...[
          Text('From $store', style: theme.textTheme.titleMedium),
          const SizedBox(height: AppSpacing.small),
        ],
        for (final line in details.lines)
          _CartLineCard(
            line: line,
            busy: _busy,
            onChanged: (packages) =>
                _run((cart) => cart.setPackages(line.item.listingId, packages)),
            onRemove: () => _run((cart) => cart.remove(line.item.listingId)),
          ),
        const SizedBox(height: AppSpacing.medium),
        TotalRow(
          label: details.needsUpdate ? 'Total after updating' : 'Total',
          total: details.needsUpdate
              ? moneyText(details.currentCents)
              : details.cart.total,
        ),
        const SizedBox(height: AppSpacing.medium),
        PrimaryActionButton(
          label: 'Choose pickup time',
          icon: Icons.schedule,
          busy: _busy,
          onPressed: details.needsUpdate
              ? null
              : () => context.push('/customer/checkout'),
        ),
        if (details.needsUpdate)
          const Padding(
            padding: EdgeInsets.only(top: AppSpacing.small),
            child: Text(
              'Update your cart to continue.',
              textAlign: TextAlign.center,
            ),
          ),
      ],
    );
  }
}

class TotalRow extends StatelessWidget {
  const TotalRow({required this.total, this.label = 'Total', super.key});
  final String total;
  final String label;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Row(
      children: [
        Expanded(
          child: Text(label, style: Theme.of(context).textTheme.titleLarge),
        ),
        const SizedBox(width: AppSpacing.medium),
        Expanded(
          child: Text(
            'RM $total',
            textAlign: TextAlign.end,
            style: Theme.of(context).textTheme.titleLarge
                ?.copyWith(color: Theme.of(context).colorScheme.primary),
          ),
        ),
      ],
    ),
  );
}

class _CartLineCard extends ConsumerWidget {
  const _CartLineCard({
    required this.line,
    required this.busy,
    required this.onChanged,
    required this.onRemove,
  });

  final CartLine line;
  final bool busy;
  final ValueChanged<int> onChanged;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final id = line.item.listingId;
    final listing = line.listing ?? ref.watch(seenCatalogProvider).listings[id];
    final name = listing?.name ?? 'Item ${id.substring(0, 8)}';
    final problem = line.unavailable
        ? 'No longer available'
        : line.tooMany
        ? 'Only ${line.available} left'
        : null;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.medium),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                if (marketplacePhoto(listing?.category) case final image?) ...[
                  SizedBox.square(
                    dimension: 46,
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
                ],
                Expanded(child: Text(name, style: theme.textTheme.titleMedium)),
              ],
            ),
            if (listing != null &&
                packageAddsToName(listing.name, listing.packageLabel))
              Text('Package · ${listing.packageLabel}'),
            if (problem != null)
              Text(problem, style: TextStyle(color: theme.colorScheme.error)),
            if (line.listing case final offer?) ...[
              const SizedBox(height: AppSpacing.extraSmall),
              Text(
                'RM ${offer.discountedPrice} each · '
                'RM ${moneyText(moneyCents(offer.discountedPrice) * line.item.packages)}',
              ),
            ],
            const SizedBox(height: AppSpacing.small),
            Wrap(
              spacing: AppSpacing.medium,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                PackageStepper(
                  name: name,
                  packages: line.item.packages,
                  max: line.available,
                  onChanged: busy || line.unavailable ? null : onChanged,
                ),
                TextButton.icon(
                  onPressed: busy ? null : onRemove,
                  icon: const Icon(Icons.delete_outline),
                  label: Text('Remove', semanticsLabel: 'Remove $name'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
