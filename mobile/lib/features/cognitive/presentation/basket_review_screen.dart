import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../../marketplace/data/basket_candidate.dart';
import '../../marketplace/data/checkout_repository.dart';
import '../../marketplace/data/marketplace_models.dart';
import '../../marketplace/data/marketplace_repository.dart';
import '../../marketplace/data/shopping_providers.dart';
import '../../marketplace/presentation/cart_widgets.dart';
import '../data/cognitive_providers.dart';
import '../recommendation.dart';
import 'cognitive_widgets.dart';
import 'result_screen.dart';

/// The step between a recommendation and the cart. Nothing is added until the
/// customer has seen today's prices and confirmed replacing an existing cart.
/// Only the quote's ID is sent, and Java checks everything again.
class BasketReviewScreen extends ConsumerStatefulWidget {
  const BasketReviewScreen({super.key});

  @override
  ConsumerState<BasketReviewScreen> createState() => _BasketReviewScreenState();
}

class _BasketReviewScreenState extends ConsumerState<BasketReviewScreen> {
  bool _busy = false;
  String? _problem;

  /// Java no longer knows the quote; quotes last ten minutes at most.
  bool _expired = false;
  final _scroll = ScrollController();

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  void _reload() {
    for (final item
        in ref.read(basketRequestProvider)?.basket.items ?? const []) {
      ref.invalidate(currentOfferProvider(item.listingId));
    }
    ref.invalidate(basketReviewProvider);
  }

  /// Asks the same question again: only Java can issue a fresh quote.
  void _askAgain(MealRequest source) {
    ref.read(assistantProvider.notifier).ask(source);
    context.go(requestPath(source));
  }

  Future<void> _confirm(BasketReview review, CartQuote quote) async {
    if (_busy) return;
    if (review.cart.items.isNotEmpty) {
      final sure = await showConfirmationDialog(
        context,
        title: 'Replace your cart?',
        message:
            'This removes the ${review.cart.packages} '
            '${review.cart.packages == 1 ? 'package' : 'packages'} in your '
            'cart (RM ${review.cart.total}) and adds this basket.',
        confirmLabel: 'Replace cart',
        cancelLabel: 'Keep my cart',
        destructive: true,
      );
      if (!sure || !mounted) return;
    }
    setState(() {
      _busy = true;
      _problem = null;
    });
    try {
      await ref
          .read(cartProvider.notifier)
          .confirmQuote(quote, review.cart.revision);
      HapticFeedback.mediumImpact();
      if (mounted) context.pushReplacement('/customer/cart');
    } on CheckoutFailure catch (failure) {
      if (!mounted) return;
      setState(() {
        _problem = switch (failure.code) {
          'PICKUP_UNAVAILABLE' =>
            'No open pickup time suits everything in this basket.',
          'PRICE_CHANGED' => 'A price changed just now.',
          'CART_QUOTE_NOT_FOUND' => 'The price check for this has expired.',
          'CART_CHANGED' =>
            'Your cart changed, perhaps on another device. Check it below.',
          _ => shoppingMessage(failure),
        };
        _expired = failure.code == 'CART_QUOTE_NOT_FOUND';
      });
      showTop(context, _scroll);
      _reload();
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => CognitivePage(
    title: 'Review basket',
    controller: _scroll,
    onRefresh: () async {
      _reload();
      await ref
          .read(basketReviewProvider.future)
          .then<void>((_) {}, onError: (_) {});
    },
    children: [
      if (_problem != null) ...[
        NoticeCard(
          icon: Icons.update,
          title: 'Nothing was added',
          message: _problem!,
          error: true,
        ),
        const SizedBox(height: AppSpacing.small),
      ],
      ...ref
          .watch(basketReviewProvider)
          .when(
            skipLoadingOnReload: true,
            loading: () => const [
              ResultSkeleton(label: 'Checking today\'s stock and prices'),
            ],
            error: (error, _) => [
              ErrorState(message: cognitiveMessage(error), retry: _reload),
            ],
            data: (review) => review == null
                ? [
                    EmptyState(
                      icon: Icons.shopping_basket_outlined,
                      message: 'Choose a meal first, then review its basket.',
                      actionLabel: 'Ask for a meal',
                      onAction: () => context.go('/customer/meals'),
                    ),
                  ]
                : _review(review),
          ),
    ],
  );

  List<Widget> _review(BasketReview review) {
    final theme = Theme.of(context);
    final store = ref.watch(storeNamesProvider).value?[review.basket.storeId];
    final hasCart = review.cart.items.isNotEmpty;
    final quote = review.request.quote;
    final source = review.request.source;
    // Only Java can price it again: through the same request, or the plan.
    final again = source == null ? 'Back to my plan' : 'Get a fresh match';
    void refresh() => source != null
        ? _askAgain(source)
        : context.canPop()
        ? context.pop()
        : context.go('/customer/meals/plan');
    return [
      Text(
        store == null ? 'From one store' : 'From $store',
        style: theme.textTheme.titleLarge,
      ),
      const SizedBox(height: AppSpacing.small),
      Card(
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.medium),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (final (index, item) in review.basket.items.indexed)
                _BasketLine(
                  offer: review.offers[index],
                  listingId: item.listingId,
                  packages: item.packages,
                ),
              const Divider(),
              if (review.buyable)
                FactRow(
                  'Total today',
                  'RM ${moneyText(review.currentCents)}',
                  strong: true,
                )
              else
                FactRow('When it was matched', 'RM ${review.basket.total}'),
              if (review.priceChanged) ...[
                FactRow('When it was matched', 'RM ${review.basket.total}'),
                FactRow(
                  'Difference',
                  signedMoney(review.currentCents - review.recommendedCents),
                ),
              ],
              if (review.buyable && review.budgetLeft != null)
                FactRow(
                  review.budgetLeft! < 0 ? 'Over your budget' : 'Budget left',
                  'RM ${moneyText(review.budgetLeft!.abs())}',
                ),
            ],
          ),
        ),
      ),
      if (!review.buyable || review.priceChanged || _expired)
        NoticeCard(
          icon: Icons.update,
          title: !review.buyable
              ? 'This basket can\'t be bought now'
              : review.priceChanged
              ? 'Prices changed'
              : 'This price check has expired',
          message: !review.buyable
              ? 'Something sold out or has too few packages left. PLATERA '
                    'won\'t swap or drop items for you.'
              : source == null
              ? 'Check your plan again to use today\'s stock and prices.'
              : 'A fresh match uses today\'s stock and prices.',
          actionLabel: again,
          onAction: refresh,
        )
      else if (quote == null)
        NoticeCard(
          title: 'Not ready for your cart',
          message:
              'PLATERA couldn\'t price-check this basket. Try again, or add '
              'the products yourself from Discover.',
          actionLabel: again,
          onAction: refresh,
        )
      else ...[
        const AllergenNote(),
        if (hasCart)
          NoticeCard(
            icon: Icons.swap_horiz,
            title: 'This replaces your cart',
            message:
                'You have ${review.cart.packages} '
                '${review.cart.packages == 1 ? 'package' : 'packages'}, '
                'RM ${review.cart.total}. To keep your cart, order it first '
                'or go back.',
          ),
        const SizedBox(height: AppSpacing.regular),
        PrimaryActionButton(
          label: hasCart ? 'Replace cart with basket' : 'Add basket to cart',
          icon: Icons.add_shopping_cart,
          busy: _busy,
          onPressed: () => _confirm(review, quote),
        ),
        const Padding(
          padding: EdgeInsets.only(top: AppSpacing.small),
          child: Text(
            'Nothing is reserved until you place an order. You choose a '
            'pickup time next.',
            textAlign: TextAlign.center,
          ),
        ),
      ],
    ];
  }
}

class _BasketLine extends StatelessWidget {
  const _BasketLine({
    required this.offer,
    required this.listingId,
    required this.packages,
  });

  final MarketplaceListing? offer;
  final String listingId;
  final int packages;

  @override
  Widget build(BuildContext context) {
    final offer = this.offer;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ProductLine(listingId: listingId, packages: packages),
        if (offer != null && offer.availablePackages < packages)
          Text(
            'Only ${offer.availablePackages} left, $packages needed',
            style: TextStyle(color: Theme.of(context).colorScheme.error),
          ),
        if (offer != null && packages > 1)
          FactRow(
            'Subtotal',
            'RM ${moneyText(moneyCents(offer.discountedPrice) * packages)}',
          ),
      ],
    );
  }
}
