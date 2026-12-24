import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/marketplace/data/checkout_repository.dart';

void main() {
  test(
    'checkout repository follows the approved Java routes and wire fields',
    () async {
      final dio = Dio();
      addTearDown(dio.close);
      final requests = <RequestOptions>[];
      dio.interceptors.add(
        InterceptorsWrapper(
          onRequest: (options, handler) {
            requests.add(options);
            final data = switch (options.path) {
              '/api/v1/cart' => {
                'items': [
                  {'listingId': 'listing-id', 'packages': 2},
                ],
                'total': '21.00',
                'currency': 'MYR',
                'revision': 'revision-id',
              },
              '/api/v1/checkout/intents' => {
                'id': 'intent-id',
                'cartRevision': 'revision-id',
                'expiresAt': '2030-01-01T00:00:00Z',
              },
              '/api/v1/checkout' || '/api/v1/orders/order-id/cancel' => {
                'id': 'order-id',
                'storeId': 'store-id',
                'pickupSlotId': 'slot-id',
                'status': 'PLACED',
                'total': '21.00',
                'items': [
                  {'listingId': 'listing-id', 'packages': 2},
                ],
                'createdAt': '2030-01-01T00:00:00Z',
              },
              '/api/v1/orders' => {
                'items': <Object>[],
                'page': 0,
                'size': 20,
                'total': 0,
              },
              _ => throw StateError('Unexpected route ${options.path}'),
            };
            handler.resolve(Response(requestOptions: options, data: data));
          },
        ),
      );
      final repository = DioCheckoutRepository(dio);
      final cart = await repository.replaceCart([
        const CartItem(listingId: 'listing-id', packages: 2),
      ]);
      expect(cart.total, '21.00');
      final intent = await repository.createIntent();
      final order = await repository.checkout(
        intent: intent,
        pickupSlotId: 'slot-id',
        expectedTotal: cart.total,
        idempotencyKey: 'key-id',
      );
      expect(order.items.single.packages, 2);
      expect(requests.map((request) => request.path), [
        '/api/v1/cart',
        '/api/v1/checkout/intents',
        '/api/v1/checkout',
      ]);
      expect(requests.last.headers['Idempotency-Key'], 'key-id');
      expect(requests.last.data['expectedTotal'], '21.00');
    },
  );

  test('UUID idempotency keys have v4 and RFC variant bits', () {
    final key = newCheckoutIdempotencyKey();
    expect(
      key,
      matches(
        RegExp(
          r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
        ),
      ),
    );
    expect(newCheckoutIdempotencyKey(), isNot(key));
  });
}
