import 'dart:io';

import 'package:dio/dio.dart';
import 'package:dio/io.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/cognitive/data/cognitive_repository.dart';
import 'package:platera/features/cognitive/recommendation.dart';
import 'package:platera/features/marketplace/data/checkout_repository.dart';
import 'package:platera/features/marketplace/data/marketplace_repository.dart';

class _LiveHttp extends HttpOverrides {}

void main() {
  test('customer repository uses live Java PostgreSQL and Python memory', () async {
    final client = Dio(BaseOptions(baseUrl: 'http://127.0.0.1:18099'));
    client.httpClientAdapter = IOHttpClientAdapter(
      createHttpClient: () => _LiveHttp().createHttpClient(null),
    );
    final credentials = {
      'email': 'flutter-memory-${newCheckoutIdempotencyKey()}@example.invalid',
      'password': 'Synthetic-memory-${newCheckoutIdempotencyKey()}',
    };
    try {
      await client.post('/api/v1/auth/register', data: credentials);
      final login = await client.post<Map<String, dynamic>>(
        '/api/v1/auth/login',
        data: credentials,
      );
      client.options.headers['Authorization'] =
          'Bearer ${login.data!['accessToken']}';
      final repository = DioCognitiveRepository(client);
      final initial = await repository.conversationMemory();
      expect(initial.enabled, isFalse);
      final enabled = await repository.setConversationMemory(
        initial,
        enabled: true,
      );
      var turn = await repository.startConversation(
        'RM30 for 2 people',
        enabled,
        newCheckoutIdempotencyKey(),
      );
      expect(turn.conversation.revision, 0);
      var conversation = await repository.confirmConversation(
        turn.conversation,
        turn.proposal!.id,
        newCheckoutIdempotencyKey(),
        acceptSafetyChange: false,
      );
      turn = await repository.continueConversation(
        conversation,
        'make it RM40',
      );
      conversation = await repository.confirmConversation(
        turn.conversation,
        turn.proposal!.id,
        newCheckoutIdempotencyKey(),
        acceptSafetyChange: false,
      );
      expect(conversation.facts.budget, '40.00');
      expect(conversation.facts.servings, 2);
      expect((await repository.conversations()).single.id, conversation.id);
      final recommendation = await repository.recommend(
        MealRequest.conversation((
          id: conversation.id,
          revision: conversation.revision,
        )),
      );
      expect(recommendation.outcome, RecommendationOutcome.recommended);
      expect(recommendation.results, isNotEmpty);
      final chosen = recommendation.results.first;
      final marketplace = DioMarketplaceRepository(client);
      expect((await marketplace.stores()).items, isNotEmpty);
      final offers = await marketplace.listings(
        storeId: chosen.storeId,
        maxPrice: '40.00',
        sort: ListingSort.priceAscending,
      );
      expect(offers.items, isNotEmpty);
      await marketplace.listing(chosen.items.first.listingId);
      final checkout = DioCheckoutRepository(client);
      final cart = await checkout.cart();
      final imported = await checkout.confirmQuote(
        chosen.quote!.id,
        cart.revision,
      );
      expect(imported.total, chosen.total);
      final slots = await checkout.pickupSlots(chosen.storeId);
      expect(slots, isNotEmpty);
      final intent = await checkout.createIntent();
      final key = newCheckoutIdempotencyKey();
      final order = await checkout.checkout(
        intent: intent,
        pickupSlotId: slots.first.id,
        expectedTotal: imported.total,
        idempotencyKey: key,
      );
      final replay = await checkout.checkout(
        intent: intent,
        pickupSlotId: slots.first.id,
        expectedTotal: imported.total,
        idempotencyKey: key,
      );
      expect(replay.id, order.id);
      expect((await checkout.orders()).items.single.id, order.id);
      expect((await checkout.order(order.id)).status, 'PLACED');
      expect((await checkout.cancel(order.id)).status, 'CANCELLED');
      turn = await repository.continueConversation(
        conversation,
        'allergic to milk',
      );
      conversation = await repository.confirmConversation(
        turn.conversation,
        turn.proposal!.id,
        newCheckoutIdempotencyKey(),
        acceptSafetyChange: false,
      );
      // Qaid's actual JSON decoder accepts the fixed allergy codes from Java.
      expect(conversation.openRestrictions, isEmpty);
      await repository.deleteConversation(conversation);
      expect(await repository.conversations(), isEmpty);
      await repository.setConversationMemory(enabled, enabled: false);
      // Logout removes the local bearer token; the Java API requires it again.
      client.options.headers.remove('Authorization');
      await expectLater(
        client.get('/api/v1/users/me'),
        throwsA(
          isA<DioException>().having(
            (e) => e.response?.statusCode,
            'status',
            401,
          ),
        ),
      );
    } finally {
      client.close(force: true);
    }
  }, skip: Platform.environment['PLATERA_MEMORY_LIVE'] != 'true');
}
