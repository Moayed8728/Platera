import 'dart:convert';
import 'dart:io';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/network/api_client.dart';
import 'package:platera/features/marketplace/data/marketplace_repository.dart';
import 'package:platera/features/marketplace/data/basket_candidate.dart';
import 'package:platera/features/cognitive/recommendation.dart';

void main() {
  const store = '11111111-1111-4111-8111-111111111111';
  final fixtures = SyntheticMarketplaceRepository();

  test('fixtures filter using exact cents and sort deterministically before paging', () async {
    final page = await fixtures.listings(
      storeId: store,
      maxPrice: '5.50',
      sort: ListingSort.priceAscending,
    );
    expect(page.items.map((item) => item.name), ['Carrots', 'Jasmine rice']);
    expect(page.total, 2);
    final second = await fixtures.listings(
      storeId: store,
      sort: ListingSort.priceAscending,
      page: 1,
      size: 1,
    );
    expect(second.items.single.name, 'Jasmine rice');
    final expiry = await fixtures.listings(
      storeId: store,
      sort: ListingSort.expiryAscending,
    );
    final ids = expiry.items.map((item) => item.id).toList();
    expect(ids, [...ids]..sort());
    expect(
      (await fixtures.listings(
        storeId: store,
        query: ' RICE ',
      )).items.single.packageQuantity,
      '1000',
    );
    expect(
      (await fixtures.listings(storeId: store, page: 1000)).items,
      isEmpty,
    );
    expect((await fixtures.stores(size: 1)).items.single.name, 'Pasar Kita');
  });

  test(
    'fixture and live boundary reject malformed price and page inputs',
    () async {
      expect(
        () => fixtures.listings(storeId: store, maxPrice: 'invalid'),
        throwsFormatException,
      );
      expect(
        () => fixtures.listings(storeId: store, maxPrice: '10'),
        throwsFormatException,
      );
      expect(
        () => fixtures.listings(storeId: store, size: 0),
        throwsFormatException,
      );
      expect(() => fixtures.stores(page: -1), throwsFormatException);
      expect(normalizeMaximumPrice('10'), '10.00');
      expect(normalizeMaximumPrice(' 10.5 '), '10.50');
      expect(normalizeMaximumPrice(''), '');
      for (final value in ['-1', '1e2', '1.001', 'NaN', '01.00']) {
        expect(() => normalizeMaximumPrice(value), throwsFormatException);
      }
    },
  );

  test('default repository uses shared Java client and preserves query/DTO contracts', () async {
    final dio = Dio();
    addTearDown(dio.close);
    dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) {
          expect(options.path, '/api/v1/stores/$store/listings');
          expect(options.queryParameters, {
            'page': 2,
            'size': 3,
            'q': 'rice',
            'maxPrice': '10.00',
            'sort': 'PRICE_ASC',
          });
          handler.resolve(
            Response(
              requestOptions: options,
              data: {
                'items': [
                  {
                    'id': 'listing',
                    'storeId': store,
                    'productId': 'product',
                    'name': 'Rice',
                    'originalPrice': '8.50',
                    'discountedPrice': '5.50',
                    'expiresAt': '2030-01-01T00:00:00Z',
                    'packageQuantity': '1000',
                    'packageUnit': 'G',
                    'availablePackages': 7,
                  },
                ],
                'page': 2,
                'size': 3,
                'total': 7,
              },
            ),
          );
        },
      ),
    );
    final container = ProviderContainer(
      overrides: [apiClientProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    final repository = container.read(marketplaceRepositoryProvider);
    expect(repository, isA<DioMarketplaceRepository>());
    final page = await repository.listings(
      storeId: store,
      page: 2,
      size: 3,
      query: 'rice',
      maxPrice: '10.00',
      sort: ListingSort.priceAscending,
    );
    expect(page.items.single.discountedPrice, '5.50');
    expect(page.items.single.expiresAt.isUtc, isTrue);
    expect(page.total, 7);
  });

  test('Cognitive recommendation projects to the same Java basket fixture', () {
    final fixture = jsonDecode(
      File('../docs/contracts/fixtures/basket-candidate.json')
          .readAsStringSync(),
    ) as Map<String, dynamic>;
    final recommendation = Recommendation.fromJson({
      ...fixture,
      'recipeId': 'synthetic-recipe',
      'explanation': 'Synthetic evidence only.',
    });
    final candidate = BasketCandidate(
      storeId: recommendation.storeId,
      items: recommendation.items,
      total: recommendation.total,
    );
    expect(candidate.toJson(), fixture);
    expect(BasketCandidate.fromJson(fixture).toJson(), fixture);
    expect(() => candidate.items.clear(), throwsUnsupportedError);
    expect(
      () => BasketCandidate.fromJson({...fixture, 'items': []}),
      throwsFormatException,
    );
    final row = (fixture['items'] as List).single;
    expect(
      () => BasketCandidate.fromJson({
        ...fixture,
        'items': [row, row],
      }),
      throwsFormatException,
    );
    expect(
      () => BasketCandidate.fromJson({...fixture, 'total': 'NaN'}),
      throwsFormatException,
    );
  });
}
