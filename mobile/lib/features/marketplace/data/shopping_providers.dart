import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/session/session.dart';
import 'basket_candidate.dart';
import 'checkout_repository.dart';
import 'marketplace_models.dart';
import 'marketplace_repository.dart';

/// Screens offer an explicit "Try again", so nothing retries in the background.
Duration? _noRetry(int count, Object error) => null;

/// Rebuilds customer data when a different account signs in.
void _perCustomer(Ref ref) =>
    ref.watch(sessionProvider.select((session) => session.profile?.id));

/// Public catalog details seen in this app session. Orders carry IDs only, and
/// a sold-out listing or full pickup time leaves the public catalog, so this
/// keeps names the customer has already been shown. Never used for prices.
final seenCatalogProvider = Provider<SeenCatalog>((_) => SeenCatalog());

class SeenCatalog {
  final listings = <String, MarketplaceListing>{};
  final slots = <String, PickupSlot>{};
}

final cartProvider = AsyncNotifierProvider<CartController, CartSnapshot>(
  CartController.new,
  retry: _noRetry,
);

/// The customer's server-side cart. Every change replaces the whole cart, and
/// Java decides whether it is valid.
class CartController extends AsyncNotifier<CartSnapshot> {
  Future<void> _last = Future.value();

  @override
  Future<CartSnapshot> build() {
    _perCustomer(ref);
    if (ref.watch(sessionProvider.select((s) => s.profile == null))) {
      return Future.value(
        CartSnapshot(
          items: const [],
          total: '0.00',
          currency: 'MYR',
          revision: '',
        ),
      );
    }
    return ref.watch(checkoutRepositoryProvider).cart();
  }

  Future<void> add(String listingId, int packages) => _change(
    (items) => [
      for (final item in items)
        if (item.listingId != listingId) item,
      CartItem(
        listingId: listingId,
        packages: packages + _packagesOf(items, listingId),
      ),
    ],
  );

  Future<void> setPackages(String listingId, int packages) => _change(
    (items) => [
      for (final item in items)
        item.listingId == listingId
            ? CartItem(listingId: listingId, packages: packages)
            : item,
    ],
  );

  Future<void> remove(String listingId) => _change(
    (items) => [
      for (final item in items)
        if (item.listingId != listingId) item,
    ],
  );

  /// Discards the current cart; ask the customer first.
  Future<void> startNew(String listingId, int packages) =>
      _change((_) => [CartItem(listingId: listingId, packages: packages)]);

  /// Drops items that are gone, lowers counts to what is left and takes the
  /// current prices. Only on an explicit customer action.
  Future<void> acceptCurrent(Map<String, int> available) => _change(
    (items) => [
      for (final item in items)
        if ((available[item.listingId] ?? 0) > 0)
          CartItem(
            listingId: item.listingId,
            packages: item.packages > available[item.listingId]!
                ? available[item.listingId]!
                : item.packages,
          ),
    ],
  );

  /// Replaces the cart with a reviewed recommendation. If the answer is lost,
  /// the saved cart decides whether it worked, so the customer never guesses.
  Future<void> confirmQuote(CartQuote quote, String cartRevision) {
    final customer = ref.read(sessionProvider).profile?.id;
    final change = _last.then((_) async {
      final repository = ref.read(checkoutRepositoryProvider);
      CartSnapshot next;
      try {
        next = await repository.confirmQuote(quote.id, cartRevision);
      } on CheckoutFailure catch (failure) {
        if (failure.code != CheckoutFailure.network) rethrow;
        next = await repository.cart();
        final items = quote.basket.items;
        final saved =
            next.items.length == items.length &&
            items.every(
              (item) =>
                  _packagesOf(next.items, item.listingId) == item.packages,
            );
        if (!saved) rethrow;
      }
      if (ref.mounted && ref.read(sessionProvider).profile?.id == customer) {
        state = AsyncData(next);
      }
    });
    _last = change.then((_) {}, onError: (_) {});
    return change;
  }

  int _packagesOf(List<CartItem> items, String listingId) => items
      .where((item) => item.listingId == listingId)
      .fold(0, (sum, item) => sum + item.packages);

  /// Changes run one at a time on the latest server cart, so quick taps or a
  /// second device cannot overwrite each other with a stale copy.
  Future<void> _change(List<CartItem> Function(List<CartItem>) edit) {
    final customer = ref.read(sessionProvider).profile?.id;
    final change = _last.then((_) async {
      final repository = ref.read(checkoutRepositoryProvider);
      try {
        final latest = await repository.cart();
        final next = await repository.replaceCart(edit(latest.items));
        if (ref.mounted && ref.read(sessionProvider).profile?.id == customer) {
          state = AsyncData(next);
        }
      } on CheckoutFailure catch (failure) {
        // Without an answer the change may still have been saved.
        if (failure.code == CheckoutFailure.network && ref.mounted) {
          ref.invalidateSelf();
        }
        rethrow;
      }
    });
    _last = change.then((_) {}, onError: (_) {});
    return change;
  }
}

/// A cart line with its current public offer; null when it cannot be bought.
class CartLine {
  const CartLine(this.item, this.listing);
  final CartItem item;
  final MarketplaceListing? listing;

  int get available => listing?.availablePackages ?? 0;
  bool get unavailable => available == 0;
  bool get tooMany => !unavailable && item.packages > available;
}

class CartDetails {
  const CartDetails(this.cart, this.lines);
  final CartSnapshot cart;
  final List<CartLine> lines;

  Map<String, int> get available => {
    for (final line in lines) line.item.listingId: line.available,
  };
  bool get stockChanged =>
      lines.any((line) => line.unavailable || line.tooMany);

  /// What "Update cart" would make the total, from the offers shown.
  int get currentCents => lines.fold(
    0,
    (sum, line) => line.unavailable
        ? sum
        : sum +
              moneyCents(line.listing!.discountedPrice) *
                  (line.tooMany ? line.available : line.item.packages),
  );

  /// The saved total no longer equals current prices.
  bool get priceChanged =>
      !stockChanged && moneyCents(cart.total) != currentCents;
  bool get needsUpdate => stockChanged || priceChanged;
  String? get storeId {
    for (final line in lines) {
      if (line.listing case final listing?) return listing.storeId;
    }
    return null;
  }
}

/// The cart joined with fresh offers. Advisory: Java rechecks at checkout.
final cartDetailsProvider = FutureProvider.autoDispose<CartDetails>((
  ref,
) async {
  final catalog = ref.watch(marketplaceRepositoryProvider);
  final seen = ref.watch(seenCatalogProvider);
  final cart = await ref.watch(cartProvider.future);
  final listings = await Future.wait(
    cart.items.map((item) => _currentOffer(catalog, item.listingId)),
  );
  for (final listing in listings.nonNulls) {
    seen.listings[listing.id] = listing;
  }
  return CartDetails(cart, [
    for (final (index, item) in cart.items.indexed)
      CartLine(item, listings[index]),
  ]);
}, retry: _noRetry);

/// Null when Java no longer offers the listing; other failures propagate.
Future<MarketplaceListing?> _currentOffer(
  MarketplaceRepository catalog,
  String listingId,
) async {
  try {
    return await catalog.listing(listingId);
  } on DioException catch (failure) {
    if (failure.response?.statusCode == 404) return null;
    rethrow;
  }
}

/// One current public offer, or null when it can no longer be bought.
final currentOfferProvider = FutureProvider.autoDispose
    .family<MarketplaceListing?, String>((ref, id) async {
      final seen = ref.watch(seenCatalogProvider);
      final offer = await _currentOffer(
        ref.watch(marketplaceRepositoryProvider),
        id,
      );
      if (offer != null) seen.listings[id] = offer;
      return offer;
    }, retry: _noRetry);

final pickupSlotsProvider = FutureProvider.autoDispose
    .family<List<PickupSlot>, String>((ref, storeId) async {
      final seen = ref.watch(seenCatalogProvider);
      final slots = await ref
          .watch(checkoutRepositoryProvider)
          .pickupSlots(storeId);
      for (final slot in slots) {
        seen.slots[slot.id] = slot;
      }
      return slots;
    }, retry: _noRetry);

final customerOrdersProvider = FutureProvider.autoDispose
    .family<OrderPage, int>((ref, page) {
      _perCustomer(ref);
      return ref.watch(checkoutRepositoryProvider).orders(page: page);
    }, retry: _noRetry);

final customerOrderProvider = FutureProvider.autoDispose
    .family<CustomerOrder, String>((ref, id) {
      _perCustomer(ref);
      return ref.watch(checkoutRepositoryProvider).order(id);
    }, retry: _noRetry);

/// Store names by ID. The public API has no single-store read, so this covers
/// the first 100 active stores; callers show a neutral label otherwise.
final storeNamesProvider = FutureProvider.autoDispose<Map<String, String>>((
  ref,
) async {
  final page = await ref.watch(marketplaceRepositoryProvider).stores(size: 100);
  return {for (final store in page.items) store.id: store.name};
}, retry: _noRetry);

/// Name and package of an ordered listing, if it is public or was seen before.
final orderedListingProvider = FutureProvider.autoDispose
    .family<MarketplaceListing?, String>((ref, id) async {
      final seen = ref.watch(seenCatalogProvider).listings[id];
      if (seen != null) return seen;
      return _currentOffer(ref.watch(marketplaceRepositoryProvider), id);
    }, retry: _noRetry);

String shoppingMessage(Object error) => switch (error) {
  CheckoutFailure(code: CheckoutFailure.network) =>
    'Can\'t reach PLATERA. Check your connection and try again.',
  CheckoutFailure(code: 'LISTING_UNAVAILABLE') =>
    'That many packages aren\'t available, or an item in your cart has sold '
        'out. Review your cart.',
  CheckoutFailure(code: 'STORE_MISMATCH') =>
    'A cart can hold items from one store only.',
  CheckoutFailure(code: 'PRICE_CHANGED') =>
    'A price or package changed since you added it.',
  CheckoutFailure(code: 'CART_CHANGED') =>
    'Your cart changed, perhaps on another device. Review it and try again.',
  CheckoutFailure(code: 'CART_EMPTY') =>
    'Your cart is empty. If you just ordered, check your orders.',
  CheckoutFailure(code: 'INTENT_CONSUMED' || 'IDEMPOTENCY_CONFLICT') =>
    'This checkout was already used. Check your orders before trying again.',
  CheckoutFailure(
    code: 'CHECKOUT_INTENT_EXPIRED' || 'CHECKOUT_INTENT_NOT_FOUND',
  ) =>
    'This checkout expired. Place the order again.',
  CheckoutFailure(code: 'PICKUP_UNAVAILABLE' || 'RESERVATION_STATE_CONFLICT') =>
    'That pickup time or stock was just taken. Choose again.',
  CheckoutFailure(code: 'ORDER_STATE_CONFLICT') =>
    'This order has already moved on, so it can\'t be cancelled.',
  CheckoutFailure(code: 'ORDER_NOT_FOUND') => 'This order was not found.',
  CheckoutFailure(code: 'UNAUTHENTICATED') => 'Sign in again to continue.',
  CheckoutFailure(code: 'CUSTOMER_REQUIRED' || 'FORBIDDEN') =>
    'Only customer accounts can shop.',
  CheckoutFailure(code: 'CHECKOUT_UNAVAILABLE' || 'CATALOG_UNAVAILABLE') =>
    'Ordering is temporarily unavailable. Try again shortly.',
  _ => 'Something went wrong. Please try again.',
};
