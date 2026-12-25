import 'dart:math';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';

final checkoutRepositoryProvider = Provider<CheckoutRepository>(
  (ref) => DioCheckoutRepository(ref.watch(apiClientProvider)),
);

final cartProvider = FutureProvider.autoDispose<CartSnapshot>(
  (ref) => ref.watch(checkoutRepositoryProvider).cart(),
);

final customerOrdersProvider = FutureProvider.autoDispose
    .family<OrderPage, int>(
      (ref, page) => ref.watch(checkoutRepositoryProvider).orders(page: page),
    );

abstract interface class CheckoutRepository {
  Future<CartSnapshot> cart();
  Future<CartSnapshot> replaceCart(List<CartItem> items);
  Future<CheckoutIntent> createIntent();
  Future<CustomerOrder> checkout({
    required CheckoutIntent intent,
    required String pickupSlotId,
    required String expectedTotal,
    required String idempotencyKey,
  });
  Future<OrderPage> orders({int page = 0, int size = 20});
  Future<CustomerOrder> order(String orderId);
  Future<CustomerOrder> cancel(String orderId);
}

class DioCheckoutRepository implements CheckoutRepository {
  const DioCheckoutRepository(this._client);
  final Dio _client;

  @override
  Future<CartSnapshot> cart() async => CartSnapshot.fromJson(
    (await _client.get<Map<String, dynamic>>('/api/v1/cart')).data!,
  );

  @override
  Future<CartSnapshot> replaceCart(List<CartItem> items) async =>
      CartSnapshot.fromJson(
        (await _client.put<Map<String, dynamic>>(
          '/api/v1/cart',
          data: {'items': items.map((item) => item.toJson()).toList()},
        )).data!,
      );

  @override
  Future<CheckoutIntent> createIntent() async => CheckoutIntent.fromJson(
    (await _client.post<Map<String, dynamic>>('/api/v1/checkout/intents'))
        .data!,
  );

  @override
  Future<CustomerOrder> checkout({
    required CheckoutIntent intent,
    required String pickupSlotId,
    required String expectedTotal,
    required String idempotencyKey,
  }) async => CustomerOrder.fromJson(
    (await _client.post<Map<String, dynamic>>(
      '/api/v1/checkout',
      options: Options(headers: {'Idempotency-Key': idempotencyKey}),
      data: {
        'intentId': intent.id,
        'pickupSlotId': pickupSlotId,
        'expectedTotal': expectedTotal,
      },
    )).data!,
  );

  @override
  Future<OrderPage> orders({int page = 0, int size = 20}) async =>
      OrderPage.fromJson(
        (await _client.get<Map<String, dynamic>>(
          '/api/v1/orders',
          queryParameters: {'page': page, 'size': size},
        )).data!,
      );

  @override
  Future<CustomerOrder> order(String orderId) async => CustomerOrder.fromJson(
    (await _client.get<Map<String, dynamic>>('/api/v1/orders/$orderId')).data!,
  );

  @override
  Future<CustomerOrder> cancel(String orderId) async => CustomerOrder.fromJson(
    (await _client.post<Map<String, dynamic>>('/api/v1/orders/$orderId/cancel'))
        .data!,
  );
}

class CartItem {
  const CartItem({required this.listingId, required this.packages});
  final String listingId;
  final int packages;
  Map<String, Object> toJson() => {
    'listingId': listingId,
    'packages': packages,
  };
  factory CartItem.fromJson(Map<String, dynamic> json) => CartItem(
    listingId: _string(json, 'listingId'),
    packages: _integer(json, 'packages'),
  );
}

class CartSnapshot {
  CartSnapshot({
    required this.items,
    required this.total,
    required this.currency,
    required this.revision,
  });
  final List<CartItem> items;
  final String total;
  final String currency;
  final String revision;
  factory CartSnapshot.fromJson(Map<String, dynamic> json) => CartSnapshot(
    items: _list(json, 'items', CartItem.fromJson),
    total: _string(json, 'total'),
    currency: _string(json, 'currency'),
    revision: _string(json, 'revision'),
  );
}

class CheckoutIntent {
  const CheckoutIntent({
    required this.id,
    required this.cartRevision,
    required this.expiresAt,
  });
  final String id;
  final String cartRevision;
  final DateTime expiresAt;
  factory CheckoutIntent.fromJson(Map<String, dynamic> json) => CheckoutIntent(
    id: _string(json, 'id'),
    cartRevision: _string(json, 'cartRevision'),
    expiresAt: DateTime.parse(_string(json, 'expiresAt')),
  );
}

class OrderItem {
  const OrderItem({required this.listingId, required this.packages});
  final String listingId;
  final int packages;
  factory OrderItem.fromJson(Map<String, dynamic> json) => OrderItem(
    listingId: _string(json, 'listingId'),
    packages: _integer(json, 'packages'),
  );
}

class CustomerOrder {
  CustomerOrder({
    required this.id,
    required this.storeId,
    required this.pickupSlotId,
    required this.status,
    required this.total,
    required this.items,
    required this.createdAt,
  });
  final String id;
  final String storeId;
  final String pickupSlotId;
  final String status;
  final String total;
  final List<OrderItem> items;
  final DateTime createdAt;
  factory CustomerOrder.fromJson(Map<String, dynamic> json) => CustomerOrder(
    id: _string(json, 'id'),
    storeId: _string(json, 'storeId'),
    pickupSlotId: _string(json, 'pickupSlotId'),
    status: _string(json, 'status'),
    total: _string(json, 'total'),
    items: _list(json, 'items', OrderItem.fromJson),
    createdAt: DateTime.parse(_string(json, 'createdAt')),
  );
}

class OrderPage {
  OrderPage({
    required this.items,
    required this.page,
    required this.size,
    required this.total,
  });
  final List<CustomerOrder> items;
  final int page;
  final int size;
  final int total;
  factory OrderPage.fromJson(Map<String, dynamic> json) => OrderPage(
    items: _list(json, 'items', CustomerOrder.fromJson),
    page: _integer(json, 'page'),
    size: _integer(json, 'size'),
    total: _integer(json, 'total'),
  );
}

/// Cryptographically random UUID v4, used once per user checkout attempt.
String newCheckoutIdempotencyKey() {
  final random = Random.secure();
  final bytes = List<int>.generate(16, (_) => random.nextInt(256));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  final hex = bytes
      .map((byte) => byte.toRadixString(16).padLeft(2, '0'))
      .join();
  return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
}

String _string(Map<String, dynamic> json, String key) {
  final value = json[key];
  if (value is! String || value.isEmpty) throw FormatException('Invalid $key');
  return value;
}

int _integer(Map<String, dynamic> json, String key) {
  final value = json[key];
  if (value is! int) throw FormatException('Invalid $key');
  return value;
}

List<T> _list<T>(
  Map<String, dynamic> json,
  String key,
  T Function(Map<String, dynamic>) parse,
) {
  final value = json[key];
  if (value is! List) throw FormatException('Invalid $key');
  return List.unmodifiable(
    value.map((item) {
      if (item is! Map<String, dynamic>) {
        throw FormatException('Invalid $key item');
      }
      return parse(item);
    }),
  );
}
