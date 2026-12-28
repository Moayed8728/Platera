import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/customer_navigation.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/checkout_repository.dart';
import '../data/marketplace_models.dart';
import '../data/shopping_providers.dart';

/// Cart action for screens above the customer shell.
class CartAction extends ConsumerWidget {
  const CartAction({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) => CartIconButton(
    itemCount: ref.watch(cartProvider).value?.packages ?? 0,
    onPressed: () => context.push('/customer/cart'),
  );
}

/// Adds packages, asking before a cart from another store is replaced.
Future<void> addToCart(
  BuildContext context,
  WidgetRef ref,
  MarketplaceListing listing, {
  int packages = 1,
}) async {
  final cart = ref.read(cartProvider.notifier);
  final messenger = ScaffoldMessenger.of(context);
  final router = GoRouter.of(context);
  void show(String message) => messenger
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        content: Text(message),
        // Actions make snack bars persistent by default.
        persist: false,
        action: SnackBarAction(
          label: 'View cart',
          onPressed: () => router.push('/customer/cart'),
        ),
      ),
    );

  try {
    await cart.add(listing.id, packages);
    HapticFeedback.selectionClick();
    show('${listing.name} added to your cart');
  } on CheckoutFailure catch (failure) {
    if (failure.code != 'STORE_MISMATCH') {
      show(shoppingMessage(failure));
      return;
    }
    if (!context.mounted) return;
    final replace = await showConfirmationDialog(
      context,
      title: 'Start a new cart?',
      message:
          'Your cart has items from another store, and each order is '
          'collected from one store. Starting a new cart removes them.',
      confirmLabel: 'Start new cart',
      cancelLabel: 'Keep my cart',
      destructive: true,
    );
    if (!replace) return;
    try {
      await cart.startNew(listing.id, packages);
      show('New cart started with ${listing.name}');
    } on CheckoutFailure catch (failure) {
      show(shoppingMessage(failure));
    }
  }
}

/// Whole-package quantity control with 48 px targets.
class PackageStepper extends StatelessWidget {
  const PackageStepper({
    required this.packages,
    required this.max,
    required this.onChanged,
    required this.name,
    super.key,
  });

  final int packages;
  final int max;
  final String name;

  /// Null disables both buttons.
  final ValueChanged<int>? onChanged;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      IconButton.outlined(
        tooltip: 'Fewer packages of $name',
        onPressed: onChanged == null || packages <= 1
            ? null
            : () => onChanged!(packages - 1),
        icon: const Icon(Icons.remove),
      ),
      Padding(
        padding: const EdgeInsets.symmetric(horizontal: AppSpacing.regular),
        child: Text(
          '$packages',
          semanticsLabel: '$packages ${packages == 1 ? 'package' : 'packages'}',
          style: Theme.of(context).textTheme.titleMedium,
        ),
      ),
      IconButton.outlined(
        tooltip: 'More packages of $name',
        onPressed: onChanged == null || packages >= max
            ? null
            : () => onChanged!(packages + 1),
        icon: const Icon(Icons.add),
      ),
    ],
  );
}

/// Highlighted explanation with an optional action.
class NoticeCard extends StatelessWidget {
  const NoticeCard({
    required this.title,
    required this.message,
    this.icon = Icons.info_outline,
    this.error = false,
    this.actionLabel,
    this.onAction,
    super.key,
  });

  final String title;
  final String message;
  final IconData icon;
  final bool error;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final foreground = error
        ? colors.onErrorContainer
        : colors.onSecondaryContainer;
    return Semantics(
      liveRegion: true,
      container: true,
      child: Card(
        color: error ? colors.errorContainer : colors.secondaryContainer,
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.medium),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, color: foreground),
              const SizedBox(width: AppSpacing.regular),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: theme.textTheme.titleMedium?.copyWith(
                        color: foreground,
                      ),
                    ),
                    const SizedBox(height: AppSpacing.extraSmall),
                    Text(message, style: TextStyle(color: foreground)),
                    if (actionLabel != null) ...[
                      const SizedBox(height: AppSpacing.regular),
                      FilledButton(
                        onPressed: onAction,
                        child: Text(actionLabel!),
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Scrolling page body at a readable width.
class ShoppingPage extends StatelessWidget {
  const ShoppingPage({
    required this.children,
    this.onRefresh,
    this.controller,
    super.key,
  });

  final List<Widget> children;
  final Future<void> Function()? onRefresh;
  final ScrollController? controller;

  @override
  Widget build(BuildContext context) {
    final list = LayoutBuilder(
      builder: (context, constraints) {
        final side = constraints.maxWidth > 760
            ? (constraints.maxWidth - 760) / 2
            : 0.0;
        return ListView(
          controller: controller,
          physics: const AlwaysScrollableScrollPhysics(),
          padding: EdgeInsets.symmetric(
            horizontal: AppSpacing.medium + side,
            vertical: AppSpacing.medium,
          ),
          children: children,
        );
      },
    );
    return onRefresh == null
        ? list
        : RefreshIndicator(onRefresh: onRefresh!, child: list);
  }
}

class PageControls extends StatelessWidget {
  const PageControls({
    required this.label,
    required this.canGoBack,
    required this.canGoForward,
    required this.onBack,
    required this.onForward,
    this.backLabel = 'Previous',
    this.forwardLabel = 'Next',
    super.key,
  });

  final String label;
  final bool canGoBack;
  final bool canGoForward;
  final VoidCallback onBack;
  final VoidCallback onForward;
  final String backLabel;
  final String forwardLabel;

  @override
  Widget build(BuildContext context) => Wrap(
    alignment: WrapAlignment.spaceBetween,
    crossAxisAlignment: WrapCrossAlignment.center,
    runSpacing: AppSpacing.small,
    children: [
      OutlinedButton.icon(
        onPressed: canGoBack ? onBack : null,
        icon: const Icon(Icons.chevron_left),
        label: Text(backLabel),
      ),
      Padding(
        padding: const EdgeInsets.symmetric(horizontal: AppSpacing.small),
        child: Text(label, textAlign: TextAlign.center),
      ),
      OutlinedButton.icon(
        onPressed: canGoForward ? onForward : null,
        icon: const Icon(Icons.chevron_right),
        label: Text(forwardLabel),
      ),
    ],
  );
}
