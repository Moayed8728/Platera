import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import 'marketplace_models.dart';

enum ListingSort {
  priceAscending('PRICE_ASC'),
  expiryAscending('EXPIRY_ASC');

  const ListingSort(this.apiValue);

  final String apiValue;
}

abstract interface class MarketplaceRepository {
  Future<CatalogPage<MarketplaceStore>> stores({int page = 0, int size = 20});

  Future<CatalogPage<MarketplaceListing>> listings({
    required String storeId,
    int page = 0,
    int size = 20,
    String? query,
    String? maxPrice,
    ListingSort? sort,
  });

  Future<MarketplaceListing> listing(String listingId);
}

final marketplaceRepositoryProvider = Provider<MarketplaceRepository>((ref) {
  if (kDebugMode) return SyntheticMarketplaceRepository();
  return DioMarketplaceRepository(ref.watch(apiClientProvider));
});

final storesProvider =
    FutureProvider.autoDispose<CatalogPage<MarketplaceStore>>(
      (ref) => ref.watch(marketplaceRepositoryProvider).stores(),
    );

typedef ListingQuery = ({
  String storeId,
  int page,
  String query,
  String maxPrice,
  ListingSort? sort,
});

final listingsProvider = FutureProvider.autoDispose
    .family<CatalogPage<MarketplaceListing>, ListingQuery>(
      (ref, query) => ref
          .watch(marketplaceRepositoryProvider)
          .listings(
            storeId: query.storeId,
            page: query.page,
            query: query.query.isEmpty ? null : query.query,
            maxPrice: query.maxPrice.isEmpty ? null : query.maxPrice,
            sort: query.sort,
          ),
    );

final listingProvider = FutureProvider.autoDispose
    .family<MarketplaceListing, String>(
      (ref, id) => ref.watch(marketplaceRepositoryProvider).listing(id),
    );

class DioMarketplaceRepository implements MarketplaceRepository {
  const DioMarketplaceRepository(this._client);

  final Dio _client;

  @override
  Future<CatalogPage<MarketplaceStore>> stores({
    int page = 0,
    int size = 20,
  }) async {
    final response = await _client.get<Map<String, dynamic>>(
      '/api/v1/stores',
      queryParameters: {'page': page, 'size': size},
    );
    return CatalogPage.fromJson(response.data!, MarketplaceStore.fromJson);
  }

  @override
  Future<CatalogPage<MarketplaceListing>> listings({
    required String storeId,
    int page = 0,
    int size = 20,
    String? query,
    String? maxPrice,
    ListingSort? sort,
  }) async {
    final response = await _client.get<Map<String, dynamic>>(
      '/api/v1/stores/$storeId/listings',
      queryParameters: {
        'page': page,
        'size': size,
        'q': ?query,
        'maxPrice': ?maxPrice,
        'sort': ?sort?.apiValue,
      },
    );
    return CatalogPage.fromJson(response.data!, MarketplaceListing.fromJson);
  }

  @override
  Future<MarketplaceListing> listing(String listingId) async {
    final response = await _client.get<Map<String, dynamic>>(
      '/api/v1/listings/$listingId',
    );
    return MarketplaceListing.fromJson(response.data!);
  }
}

/// Synthetic Johor Bahru data for debug previews and deterministic widget tests.
class SyntheticMarketplaceRepository implements MarketplaceRepository {
  static const _stores = [
    MarketplaceStore(
      id: '11111111-1111-4111-8111-111111111111',
      name: 'Taman Surplus Grocer',
      city: 'Johor Bahru',
    ),
    MarketplaceStore(
      id: '22222222-2222-4222-8222-222222222222',
      name: 'Pasar Kita',
      city: 'Johor Bahru',
    ),
  ];

  static final _listings = [
    _sample(
      'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
      _stores[0].id,
      'Chicken breast',
      '18.00',
      '12.00',
      '500',
      'G',
      4,
    ),
    _sample(
      'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2',
      _stores[0].id,
      'Jasmine rice',
      '8.50',
      '5.50',
      '1',
      'G',
      7,
    ),
    _sample(
      'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3',
      _stores[0].id,
      'Carrots',
      '4.00',
      '2.50',
      '500',
      'G',
      2,
    ),
    _sample(
      'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1',
      _stores[1].id,
      'Free-range eggs',
      '12.00',
      '8.00',
      '6',
      'EACH',
      3,
    ),
  ];

  static MarketplaceListing _sample(
    String id,
    String storeId,
    String name,
    String original,
    String price,
    String quantity,
    String unit,
    int available,
  ) => MarketplaceListing(
    id: id,
    storeId: storeId,
    productId: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
    name: name,
    originalPrice: original,
    discountedPrice: price,
    expiresAt: DateTime.utc(2030, 1, 1),
    packageQuantity: quantity,
    packageUnit: unit,
    availablePackages: available,
  );

  @override
  Future<CatalogPage<MarketplaceStore>> stores({
    int page = 0,
    int size = 20,
  }) async {
    return _page(_stores, page, size);
  }

  @override
  Future<CatalogPage<MarketplaceListing>> listings({
    required String storeId,
    int page = 0,
    int size = 20,
    String? query,
    String? maxPrice,
    ListingSort? sort,
  }) async {
    var results = _listings.where((item) => item.storeId == storeId).toList();
    if (query != null && query.trim().isNotEmpty) {
      results = results
          .where(
            (item) =>
                item.name.toLowerCase().contains(query.trim().toLowerCase()),
          )
          .toList();
    }
    if (maxPrice != null) {
      final limit = double.tryParse(maxPrice);
      if (limit != null) {
        results = results
            .where((item) => double.parse(item.discountedPrice) <= limit)
            .toList();
      }
    }
    if (sort == ListingSort.priceAscending) {
      results.sort(
        (a, b) =>
            double.parse(a.discountedPrice)
                .compareTo(double.parse(b.discountedPrice)),
      );
    } else if (sort == ListingSort.expiryAscending) {
      results.sort((a, b) => a.expiresAt.compareTo(b.expiresAt));
    }
    return _page(results, page, size);
  }

  @override
  Future<MarketplaceListing> listing(String listingId) async =>
      _listings.firstWhere((item) => item.id == listingId);

  static CatalogPage<T> _page<T>(List<T> values, int page, int size) {
    final start = page * size;
    final end = (start + size).clamp(0, values.length);
    return CatalogPage(
      items: start >= values.length ? <T>[] : values.sublist(start, end),
      page: page,
      size: size,
      total: values.length,
    );
  }
}
