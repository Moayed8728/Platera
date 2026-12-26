import 'package:dio/dio.dart';
import 'package:platera/features/marketplace/data/basket_candidate.dart';
import 'package:platera/features/marketplace/data/checkout_repository.dart';
import 'package:platera/features/marketplace/data/marketplace_models.dart';
import 'package:platera/features/marketplace/data/marketplace_repository.dart';

/// Synthetic catalog whose stock and prices tests can change.
class LiveCatalog extends SyntheticMarketplaceRepository {
  final prices = <String, String>{};
  final stock = <String, int>{};
  final expiry = <String, DateTime>{};

  @override
  Future<MarketplaceListing> listing(String listingId) async {
    final base = await super.listing(listingId);
    final available = stock[listingId] ?? base.availablePackages;
    if (available == 0) {
      final request = RequestOptions();
      throw DioException(
        requestOptions: request,
        response: Response(requestOptions: request, statusCode: 404),
      );
    }
    return MarketplaceListing(
      id: base.id,
      storeId: base.storeId,
      productId: base.productId,
      name: base.name,
      originalPrice: base.originalPrice,
      discountedPrice: prices[listingId] ?? base.discountedPrice,
      expiresAt: expiry[listingId] ?? DateTime.utc(2030, 1, 4),
      packageQuantity: base.packageQuantity,
      packageUnit: base.packageUnit,
      availablePackages: available,
    );
  }
}

/// Approved test double for the accepted commerce contract: same codes, price
/// snapshots, one-store rule and idempotent replay as the Java service.
class FakeCheckout implements CheckoutRepository {
  FakeCheckout([LiveCatalog? catalog]) : catalog = catalog ?? LiveCatalog();

  final LiveCatalog catalog;
  final _lines = <String, (int packages, String price)>{};
  final placed = <CustomerOrder>[];
  final keys = <String>[];
  final _receipts = <String, String>{};
  int _revision = 0;
  int _intents = 0;

  /// Thrown by the next checkout call before anything is saved.
  String? rejectCheckout;

  /// The order is saved but the answer is lost.
  bool loseAnswer = false;

  List<PickupSlot> slots = [
    PickupSlot(
      id: 'slot-one-0001',
      storeId: '11111111-1111-4111-8111-111111111111',
      startsAt: DateTime.utc(2030, 1, 1, 9),
      endsAt: DateTime.utc(2030, 1, 1, 10),
      remaining: 1,
    ),
    PickupSlot(
      id: 'slot-two-0002',
      storeId: '11111111-1111-4111-8111-111111111111',
      startsAt: DateTime.utc(2030, 1, 2, 9),
      endsAt: DateTime.utc(2030, 1, 2, 10),
      remaining: 3,
    ),
  ];

  String get _total => moneyText(
    _lines.values.fold(0, (sum, line) => sum + line.$1 * moneyCents(line.$2)),
  );

  @override
  Future<CartSnapshot> cart() async => CartSnapshot(
    items: [
      for (final MapEntry(:key, :value) in _lines.entries)
        CartItem(listingId: key, packages: value.$1),
    ],
    total: _total,
    currency: 'MYR',
    revision: '$_revision',
  );

  @override
  Future<CartSnapshot> replaceCart(List<CartItem> items) async {
    final next = <String, (int, String)>{};
    String? store;
    for (final item in items) {
      final listing = await _offer(item);
      store ??= listing.storeId;
      if (store != listing.storeId) {
        throw const CheckoutFailure('STORE_MISMATCH');
      }
      next[item.listingId] = (item.packages, listing.discountedPrice);
    }
    _lines
      ..clear()
      ..addAll(next);
    _revision++;
    return cart();
  }

  /// Quotes Java would know, and the ones the app confirmed.
  Map<String, CartQuote> quotes = {};
  final confirmed = <String>[];

  /// The confirmation is saved but the answer is lost.
  bool loseConfirmation = false;

  /// Same order of checks and codes as Java's confirmQuote.
  @override
  Future<CartSnapshot> confirmQuote(String quoteId, String cartRevision) async {
    confirmed.add(quoteId);
    final quote = quotes[quoteId];
    if (quote == null) throw const CheckoutFailure('CART_QUOTE_NOT_FOUND');
    if (cartRevision != '$_revision') {
      throw const CheckoutFailure('CART_CHANGED');
    }
    final next = <String, (int, String)>{};
    for (final (index, item) in quote.basket.items.indexed) {
      final listing = await _offer(
        CartItem(listingId: item.listingId, packages: item.packages),
      );
      if (listing.discountedPrice != quote.unitPrices[index]) {
        throw const CheckoutFailure('PRICE_CHANGED');
      }
      next[item.listingId] = (item.packages, listing.discountedPrice);
    }
    if (slots.every((slot) => slot.storeId != quote.basket.storeId)) {
      throw const CheckoutFailure('PICKUP_UNAVAILABLE');
    }
    _lines
      ..clear()
      ..addAll(next);
    _revision++;
    if (loseConfirmation) {
      loseConfirmation = false;
      throw const CheckoutFailure(CheckoutFailure.network);
    }
    return cart();
  }

  Future<MarketplaceListing> _offer(CartItem item) async {
    try {
      final listing = await catalog.listing(item.listingId);
      if (item.packages <= listing.availablePackages) return listing;
    } on DioException {
      // Sold out: same answer as too many packages.
    }
    throw const CheckoutFailure('LISTING_UNAVAILABLE');
  }

  Future<void> _checkCurrent() async {
    for (final MapEntry(:key, :value) in _lines.entries) {
      final listing = await _offer(
        CartItem(listingId: key, packages: value.$1),
      );
      if (listing.discountedPrice != value.$2) {
        throw const CheckoutFailure('PRICE_CHANGED');
      }
    }
  }

  @override
  Future<CheckoutIntent> createIntent() async {
    if (_lines.isEmpty) throw const CheckoutFailure('CART_EMPTY');
    await _checkCurrent();
    return CheckoutIntent(
      id: 'intent-${++_intents}',
      cartRevision: '$_revision',
      expiresAt: DateTime.utc(2030),
    );
  }

  @override
  Future<CustomerOrder> checkout({
    required CheckoutIntent intent,
    required String pickupSlotId,
    required String expectedTotal,
    required String idempotencyKey,
  }) async {
    keys.add(idempotencyKey);
    if (_receipts[idempotencyKey] case final id?) return order(id);
    if (rejectCheckout case final code?) {
      rejectCheckout = null;
      throw CheckoutFailure(code);
    }
    if (intent.cartRevision != '$_revision') {
      throw const CheckoutFailure('CART_CHANGED');
    }
    await _checkCurrent();
    if (expectedTotal != _total) throw const CheckoutFailure('PRICE_CHANGED');
    final saved = addOrder(
      slotId: pickupSlotId,
      total: _total,
      items: [
        for (final MapEntry(:key, :value) in _lines.entries)
          OrderItem(listingId: key, packages: value.$1),
      ],
    );
    _receipts[idempotencyKey] = saved.id;
    _lines.clear();
    _revision++;
    if (loseAnswer) {
      loseAnswer = false;
      throw const CheckoutFailure(CheckoutFailure.network);
    }
    return saved;
  }

  CustomerOrder addOrder({
    String status = 'PLACED',
    String slotId = 'slot-one-0001',
    String total = '12.00',
    List<OrderItem>? items,
  }) {
    final number = (placed.length + 1).toString().padLeft(8, '0');
    final order = CustomerOrder(
      id: '$number-0000-4000-8000-000000000000',
      storeId: '11111111-1111-4111-8111-111111111111',
      pickupSlotId: slotId,
      status: status,
      total: total,
      items:
          items ??
          const [
            OrderItem(
              listingId: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
              packages: 1,
            ),
          ],
      createdAt: DateTime.utc(2029, 12, 31, 4),
    );
    placed.insert(0, order);
    return order;
  }

  void setStatus(String id, String status) {
    final index = placed.indexWhere((order) => order.id == id);
    final old = placed[index];
    placed[index] = CustomerOrder(
      id: old.id,
      storeId: old.storeId,
      pickupSlotId: old.pickupSlotId,
      status: status,
      total: old.total,
      items: old.items,
      createdAt: old.createdAt,
    );
  }

  @override
  Future<OrderPage> orders({int page = 0, int size = 20}) async => OrderPage(
    items: placed.skip(page * size).take(size).toList(),
    page: page,
    size: size,
    total: placed.length,
  );

  @override
  Future<CustomerOrder> order(String orderId) async => placed.firstWhere(
    (order) => order.id == orderId,
    orElse: () => throw const CheckoutFailure('ORDER_NOT_FOUND'),
  );

  @override
  Future<CustomerOrder> cancel(String orderId) async {
    if ((await order(orderId)).status != 'PLACED') {
      throw const CheckoutFailure('ORDER_STATE_CONFLICT');
    }
    setStatus(orderId, 'CANCELLED');
    return order(orderId);
  }

  @override
  Future<List<PickupSlot>> pickupSlots(String storeId) async =>
      slots.where((slot) => slot.storeId == storeId).toList();
}
