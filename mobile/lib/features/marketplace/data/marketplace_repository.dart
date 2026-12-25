import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import 'marketplace_models.dart';

enum ListingSort {
  priceAscending('PRICE_ASC'),
  expiryAscending('EXPIRY_ASC'),
  savingsDescending('SAVINGS_DESC');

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
  const fixtures = bool.fromEnvironment('PLATERA_MARKETPLACE_FIXTURES');
  if (fixtures) {
    if (!kDebugMode) {
      throw StateError(
        'Marketplace fixtures are only supported in debug builds.',
      );
    }
    return SyntheticMarketplaceRepository();
  }
  return DioMarketplaceRepository(ref.watch(apiClientProvider));
});

final storePageProvider = FutureProvider.autoDispose
    .family<CatalogPage<MarketplaceStore>, int>(
      (ref, page) =>
          ref.watch(marketplaceRepositoryProvider).stores(page: page),
    );

/// Decimal text on the wire; normalize human input without floating-point money.
String normalizeMaximumPrice(String value) {
  final text = value.trim();
  if (text.isEmpty) return '';
  if (!RegExp(r'^(0|[1-9][0-9]{0,9})(\.[0-9]{1,2})?$').hasMatch(text)) {
    throw const FormatException(
      'Enter a non-negative price with up to two decimal places.',
    );
  }
  final parts = text.split('.');
  return '${parts[0]}.${(parts.length == 1 ? '' : parts[1]).padRight(2, '0')}';
}

/// Contract money text ("9.50") as whole sen, and back.
int moneyCents(String price) => int.parse(price.replaceAll('.', ''));

String moneyText(int cents) =>
    '${cents ~/ 100}.${(cents % 100).toString().padLeft(2, '0')}';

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

  Future<CatalogPage<MarketplaceListing>> discover(
    String query,
    String? category,
    int page, {
    String? maxPrice,
    ListingSort? sort,
  }) async {
    final response = await _client.get<Map<String, dynamic>>(
      '/api/v1/listings',
      queryParameters: {
        'page': page,
        'size': 8,
        if (query.isNotEmpty) 'q': query,
        'category': ?category,
        'maxPrice': ?maxPrice,
        'sort': ?sort?.apiValue,
      },
    );
    return CatalogPage.fromJson(response.data!, MarketplaceListing.fromJson);
  }

  @override
  Future<CatalogPage<MarketplaceStore>> stores({int page = 0, int size = 20}) =>
      searchStores(page: page, size: size);

  Future<CatalogPage<MarketplaceStore>> searchStores({
    int page = 0,
    int size = 20,
    String? query,
    String? category,
  }) async {
    final response = await _client.get<Map<String, dynamic>>(
      '/api/v1/stores',
      queryParameters: {
        'page': page,
        'size': size,
        'q': ?query,
        'category': ?category,
      },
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
      '1000',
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
    productId: id.replaceFirst(id.substring(0, 8), 'cccccccc'),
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
    final stores = [..._stores]
      ..sort((a, b) {
        final name = a.name.compareTo(b.name);
        return name != 0 ? name : a.id.compareTo(b.id);
      });
    return _page(stores, page, size);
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
    if (!_stores.any((store) => store.id == storeId)) {
      throw StateError('Store not found');
    }
    if (query != null && query.length > 100) {
      throw const FormatException('Search is limited to 100 characters.');
    }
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
      if (!RegExp(r'^(0|[1-9][0-9]{0,9})\.[0-9]{2}$').hasMatch(maxPrice)) {
        throw const FormatException(
          'Maximum price must use two decimal places.',
        );
      }
      final limit = moneyCents(maxPrice);
      results = results
          .where((item) => moneyCents(item.discountedPrice) <= limit)
          .toList();
    }
    int savings(MarketplaceListing item) =>
        moneyCents(item.originalPrice) - moneyCents(item.discountedPrice);
    results.sort((a, b) {
      final comparison = switch (sort) {
        ListingSort.priceAscending => moneyCents(
          a.discountedPrice,
        ).compareTo(moneyCents(b.discountedPrice)),
        ListingSort.expiryAscending => a.expiresAt.compareTo(b.expiresAt),
        ListingSort.savingsDescending => savings(b).compareTo(savings(a)),
        null => a.name.toLowerCase().compareTo(b.name.toLowerCase()),
      };
      return comparison != 0 ? comparison : a.id.compareTo(b.id);
    });
    return _page(results, page, size);
  }

  @override
  Future<MarketplaceListing> listing(String listingId) async =>
      _listings.firstWhere((item) => item.id == listingId);

  static CatalogPage<T> _page<T>(List<T> values, int page, int size) {
    if (page < 0 || size < 1 || size > 100) {
      throw const FormatException('Invalid page bounds.');
    }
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
