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

/// One order attempt. Repeating it with the same key can never order twice.
typedef _Attempt = ({
  CheckoutIntent intent,
  String slotId,
  String total,
  String key,
});

class CheckoutScreen extends ConsumerStatefulWidget {
  const CheckoutScreen({super.key});

  @override
  ConsumerState<CheckoutScreen> createState() => _CheckoutScreenState();
}

class _CheckoutScreenState extends ConsumerState<CheckoutScreen> {
  String? _slotId;
  bool _busy = false;
  CheckoutFailure? _failure;

  /// Kept only while its outcome is unknown, so a retry repeats it exactly.
  _Attempt? _unconfirmed;

  /// No answer, or a server error: the order may already exist.
  static bool _outcomeUnknown(CheckoutFailure failure) =>
      failure.code == CheckoutFailure.network ||
      failure.code == 'CHECKOUT_UNAVAILABLE' ||
      failure.code == 'CATALOG_UNAVAILABLE' ||
      failure.code.startsWith('HTTP_5');

  Future<void> _place(String total) async {
    if (_busy) return;
    // Outlives this screen, so a finished order still refreshes the cart.
    final container = ProviderScope.containerOf(context);
    final repository = ref.read(checkoutRepositoryProvider);
    setState(() {
      _busy = true;
      _failure = null;
    });
    var attempt = _unconfirmed;
    try {
      attempt ??= (
        intent: await repository.createIntent(),
        slotId: _slotId!,
        total: total,
        key: newCheckoutIdempotencyKey(),
      );
      _unconfirmed = attempt;
      final order = await repository.checkout(
        intent: attempt.intent,
        pickupSlotId: attempt.slotId,
        expectedTotal: attempt.total,
        idempotencyKey: attempt.key,
      );
      container
        ..invalidate(cartProvider)
        ..invalidate(customerOrdersProvider);
      if (mounted) context.go('/customer/orders/${order.id}?placed=1');
    } on CheckoutFailure catch (failure) {
      if (!mounted) return;
      setState(() {
        _failure = failure;
        if (!_outcomeUnknown(failure)) _unconfirmed = null;
      });
      switch (failure.code) {
        case 'PICKUP_UNAVAILABLE' || 'RESERVATION_STATE_CONFLICT':
          setState(() => _slotId = null);
          ref
            ..invalidate(pickupSlotsProvider)
            ..invalidate(cartDetailsProvider);
        case 'LISTING_UNAVAILABLE' ||
            'CART_CHANGED' ||
            'CART_EMPTY' ||
            'INTENT_CONSUMED':
          ref
            ..invalidate(cartProvider)
            ..invalidate(cartDetailsProvider)
            ..invalidate(customerOrdersProvider);
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  /// Explicit acceptance of new prices; the customer still places the order.
  Future<void> _usePrices(CartDetails details) async {
    setState(() => _busy = true);
    try {
      await ref.read(cartProvider.notifier).acceptCurrent(details.available);
      if (mounted) setState(() => _failure = null);
    } on CheckoutFailure catch (failure) {
      if (mounted) setState(() => _failure = failure);
    } finally {
      if (mounted) {
        ref.invalidate(cartDetailsProvider);
        setState(() => _busy = false);
      }
    }
  }

  void _reload() {
    ref
      ..invalidate(cartProvider)
      ..invalidate(cartDetailsProvider);
  }

  void _reviewCart() =>
      context.canPop() ? context.pop() : context.go('/customer/cart');

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Checkout')),
    body: SafeArea(
      child: ref
          .watch(cartDetailsProvider)
          .when(
            skipLoadingOnReload: true,
            loading: () =>
                const Center(child: LoadingState(label: 'Loading checkout')),
            error: (error, _) => ErrorState(
              message: error is CheckoutFailure
                  ? shoppingMessage(error)
                  : 'Your cart could not be loaded.',
              retry: _reload,
            ),
            data: _body,
          ),
    ),
  );

  Widget _body(CartDetails details) {
    final theme = Theme.of(context);
    // While an attempt is unconfirmed the cart may already be an order.
    if (details.lines.isEmpty && _unconfirmed == null) {
      return EmptyState(
        icon: Icons.shopping_bag_outlined,
        title: 'Nothing to check out',
        message: _failure == null
            ? 'Your cart is empty.'
            : shoppingMessage(_failure!),
        actionLabel: 'See your orders',
        onAction: () => context.go('/customer/orders'),
      );
    }
    final storeId = details.storeId;
    final locked = _busy || _unconfirmed != null;
    final total = _unconfirmed?.total ?? details.cart.total;
    return ShoppingPage(
      children: [
        if (_failure case final failure?) ...[
          _failureNotice(failure, details),
          const SizedBox(height: AppSpacing.medium),
        ] else if (details.needsUpdate) ...[
          NoticeCard(
            title: 'Your cart needs an update',
            message: 'Stock or prices changed since you added these items.',
            actionLabel: 'Review cart',
            onAction: _reviewCart,
          ),
          const SizedBox(height: AppSpacing.medium),
        ],
        Text('Pickup time', style: theme.textTheme.titleLarge),
        const Text('Times are shown in Kuala Lumpur time.'),
        const SizedBox(height: AppSpacing.small),
        if (storeId != null)
          _PickupChoices(
            storeId: storeId,
            selected: _slotId,
            latestPickupEnd: details.lines
                .map((line) => line.listing?.expiresAt)
                .whereType<DateTime>()
                .fold<DateTime?>(
                  null,
                  (first, value) =>
                      first == null || value.isBefore(first) ? value : first,
                ),
            onSelected: locked
                ? null
                : (id) => setState(() {
                    _slotId = id;
                    _failure = null;
                  }),
          ),
        const SizedBox(height: AppSpacing.large),
        Text('Order summary', style: theme.textTheme.titleLarge),
        const SizedBox(height: AppSpacing.small),
        for (final line in details.lines)
          Padding(
            padding: const EdgeInsets.symmetric(
              vertical: AppSpacing.extraSmall,
            ),
            child: Text(
              '${line.item.packages} × '
              '${line.listing?.name ?? 'Unavailable item'}'
              '${line.listing == null ? '' : ' (${line.listing!.packageLabel})'}',
            ),
          ),
        const SizedBox(height: AppSpacing.small),
        TotalRow(total: total),
        const SizedBox(height: AppSpacing.medium),
        PrimaryActionButton(
          label: _unconfirmed == null ? 'Place order' : 'Check my order again',
          busy: _busy,
          onPressed:
              _unconfirmed != null || (_slotId != null && !details.needsUpdate)
              ? () => _place(details.cart.total)
              : null,
        ),
        if (_slotId == null && _unconfirmed == null)
          const Padding(
            padding: EdgeInsets.only(top: AppSpacing.small),
            child: Text(
              'Choose a pickup time to place your order.',
              textAlign: TextAlign.center,
            ),
          ),
      ],
    );
  }

  Widget _failureNotice(CheckoutFailure failure, CartDetails details) {
    if (_unconfirmed != null) {
      return const NoticeCard(
        error: true,
        icon: Icons.cloud_off_outlined,
        title: 'We couldn\'t confirm your order',
        message:
            'It may or may not have gone through. Check again below: '
            'you won\'t be given two orders.',
      );
    }
    return switch (failure.code) {
      'PRICE_CHANGED' => NoticeCard(
        error: true,
        title: 'Prices changed',
        message:
            '${shoppingMessage(failure)} Nothing was ordered. Use the current '
            'prices, then check the new total before you order.',
        actionLabel: 'Use current prices',
        onAction: _busy ? null : () => _usePrices(details),
      ),
      'LISTING_UNAVAILABLE' || 'CART_CHANGED' => NoticeCard(
        error: true,
        title: 'Your cart needs a look',
        message: '${shoppingMessage(failure)} Nothing was ordered.',
        actionLabel: 'Review cart',
        onAction: _reviewCart,
      ),
      _ => NoticeCard(
        error: true,
        title: 'Order not placed',
        message: shoppingMessage(failure),
      ),
    };
  }
}

class _PickupChoices extends ConsumerStatefulWidget {
  const _PickupChoices({
    required this.storeId,
    required this.selected,
    required this.latestPickupEnd,
    required this.onSelected,
  });

  final String storeId;
  final String? selected;
  final DateTime? latestPickupEnd;
  final ValueChanged<String?>? onSelected;

  @override
  ConsumerState<_PickupChoices> createState() => _PickupChoicesState();
}

class _PickupChoicesState extends ConsumerState<_PickupChoices> {
  String? _day;

  @override
  Widget build(BuildContext context) => ref
      .watch(pickupSlotsProvider(widget.storeId))
      .when(
        loading: () => const LoadingState(label: 'Loading pickup times'),
        error: (_, _) => ErrorState(
          title: 'Pickup times unavailable',
          message: 'Pickup times could not be loaded.',
          retry: () => ref.invalidate(pickupSlotsProvider(widget.storeId)),
        ),
        data: (allSlots) {
          final slots = allSlots
              .where(
                (slot) =>
                    slot.remaining > 0 &&
                    (widget.latestPickupEnd == null ||
                        slot.endsAt.isBefore(widget.latestPickupEnd!)),
              )
              .toList();
          if (slots.isEmpty) {
            return EmptyState(
              icon: Icons.event_busy_outlined,
              title: 'No pickup times',
              message:
                  'No open pickup windows fit the expiry dates in your cart.',
              actionLabel: 'Check again',
              onAction: () =>
                  ref.invalidate(pickupSlotsProvider(widget.storeId)),
            );
          }
          final days = slots.map((slot) => klDay(slot.startsAt)).toSet();
          final day = days.contains(_day) ? _day : days.first;
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    for (final date in days)
                      Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: ChoiceChip(
                          label: Text(date),
                          selected: date == day,
                          onSelected: (_) => setState(() => _day = date),
                        ),
                      ),
                  ],
                ),
              ),
              const SizedBox(height: 8),
              for (final slot in slots.where(
                (slot) => klDay(slot.startsAt) == day,
              ))
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Material(
                    color: Theme.of(context).colorScheme.surfaceContainerLow,
                    borderRadius: BorderRadius.circular(12),
                    clipBehavior: Clip.antiAlias,
                    child: ListTile(
                      selected: widget.selected == slot.id,
                      selectedTileColor: Theme.of(context)
                          .colorScheme
                          .primaryContainer,
                      title: Text(
                        '${klTime(slot.startsAt)} – '
                        '${klDay(slot.startsAt) == klDay(slot.endsAt) ? klTime(slot.endsAt) : '${klDay(slot.endsAt)}, ${klTime(slot.endsAt)}'}',
                      ),
                      subtitle: Text(
                        '${slot.remaining} ${slot.remaining == 1 ? 'place' : 'places'} left',
                      ),
                      trailing: Icon(
                        widget.selected == slot.id
                            ? Icons.check_circle
                            : Icons.circle_outlined,
                      ),
                      onTap: widget.onSelected == null
                          ? null
                          : () => widget.onSelected?.call(slot.id),
                    ),
                  ),
                ),
            ],
          );
        },
      );
}
