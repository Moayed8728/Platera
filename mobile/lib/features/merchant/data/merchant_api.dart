import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../catalog_listing.dart';

/// A rejected merchant request, using the backend's stable problem codes
/// (STOCK_BELOW_RESERVED, PRODUCT_IN_USE, ...), or NETWORK / UNKNOWN.
class MerchantFailure implements Exception {
  const MerchantFailure(this.code, {this.fields = const []});
  final String code;

  /// Field names the server rejected, for VALIDATION_FAILED.
  final List<String> fields;

  @override
  String toString() => 'MerchantFailure($code)';
}

/// One page of a Java list.
class MerchantPage<T> {
  const MerchantPage(this.items, {this.total = 0, this.hasMore = false});

  factory MerchantPage.fromJson(
    Map<String, Object?> json,
    T Function(Map<String, Object?>) parse,
  ) {
    final items = json['items'];
    final page = json['page'];
    final size = json['size'];
    final total = json['total'];
    if (items is! List || page is! int || size is! int || total is! int) {
      throw const FormatException('Unexpected page');
    }
    return MerchantPage(
      [for (final item in items) parse((item as Map).cast<String, Object?>())],
      total: total,
      hasMore: (page + 1) * size < total,
    );
  }

  final List<T> items;
  final int total;
  final bool hasMore;
}

/// Reads every page of an owned list, so older windows or listings beyond the
/// first page are never silently missing.
Future<MerchantPage<T>> allPages<T>(
  Future<MerchantPage<T>> Function(int page) fetch,
) async {
  final items = <T>[];
  for (var page = 0; ; page++) {
    final next = await fetch(page);
    items.addAll(next.items);
    if (!next.hasMore || next.items.isEmpty) {
      return MerchantPage(items, total: next.total);
    }
  }
}

/// Contract Money: MYR text with exactly two decimals.
final moneyPattern = RegExp(r'^(0|[1-9][0-9]{0,9})\.[0-9]{2}$');

/// Contract Quantity: positive decimal text with at most three decimals.
final quantityPattern = RegExp(r'^(0|[1-9][0-9]{0,8})(\.[0-9]{1,3})?$');

PackageUnit _unit(Object? value) =>
    PackageUnit.values.singleWhere((unit) => unit.apiValue == value);

class MerchantStore {
  const MerchantStore({
    required this.id,
    required this.name,
    required this.city,
    required this.active,
    this.description,
    this.pickupInstructions,
  });

  factory MerchantStore.fromJson(Map<String, Object?> json) => MerchantStore(
    id: json['id']! as String,
    name: json['name']! as String,
    city: json['city']! as String,
    description: json['description'] as String?,
    pickupInstructions: json['pickupInstructions'] as String?,
    active: json['active']! as bool,
  );

  final String id;
  final String name;
  final String city;
  final String? description;
  final String? pickupInstructions;
  final bool active;
}

/// Live store counts computed by Java; nothing here is estimated.
class StoreSummary {
  const StoreSummary(this.values, this.generatedAt);

  factory StoreSummary.fromJson(Map<String, Object?> json) => StoreSummary({
    for (final MapEntry(:key, :value) in json.entries)
      if (value is int) key: value,
  }, DateTime.parse(json['generatedAt']! as String));

  final Map<String, int> values;
  final DateTime generatedAt;

  int operator [](String key) => values[key] ?? 0;
}

class MerchantStatistics {
  const MerchantStatistics({
    required this.ordersPlaced,
    required this.ordersCollected,
  });

  factory MerchantStatistics.fromJson(Map<String, Object?> json) =>
      MerchantStatistics(
        ordersPlaced: json['ordersPlaced']! as int,
        ordersCollected: json['ordersCollected']! as int,
      );

  final int ordersPlaced;
  final int ordersCollected;
}

enum Eligibility {
  available('AVAILABLE', 'On sale'),
  inactive('INACTIVE', 'Not on sale'),
  expired('EXPIRED', 'Expired'),
  noInventory('NO_INVENTORY', 'No stock record'),
  outOfStock('OUT_OF_STOCK', 'Sold out');

  const Eligibility(this.apiValue, this.label);
  final String apiValue;
  final String label;

  static Eligibility fromApi(Object? value) =>
      values.singleWhere((item) => item.apiValue == value);
}

class MerchantListing {
  const MerchantListing({
    required this.id,
    required this.storeId,
    required this.productId,
    required this.name,
    required this.originalPrice,
    required this.discountedPrice,
    required this.discountPercentage,
    required this.expiresAt,
    required this.packageQuantity,
    required this.packageUnit,
    required this.active,
    required this.hidden,
    required this.eligibility,
    required this.onHand,
    required this.reserved,
    required this.availablePackages,
    this.storageUntil,
  });

  factory MerchantListing.fromJson(Map<String, Object?> json) =>
      MerchantListing(
        id: json['id']! as String,
        storeId: json['storeId']! as String,
        productId: json['productId']! as String,
        name: json['name']! as String,
        originalPrice: json['originalPrice']! as String,
        discountedPrice: json['discountedPrice']! as String,
        discountPercentage: json['discountPercentage']! as String,
        expiresAt: DateTime.parse(json['expiresAt']! as String).toUtc(),
        packageQuantity: json['packageQuantity']! as String,
        packageUnit: _unit(json['packageUnit']),
        active: json['active']! as bool,
        hidden: json['moderation'] == 'HIDDEN',
        eligibility: Eligibility.fromApi(json['eligibility']),
        onHand: json['onHand']! as int,
        reserved: json['reserved']! as int,
        availablePackages: json['availablePackages']! as int,
        storageUntil: switch (json['storageUntil']) {
          final String value => DateTime.parse(value).toUtc(),
          _ => null,
        },
      );

  final String id;
  final String storeId;
  final String productId;
  final String name;
  final String originalPrice;
  final String discountedPrice;
  final String discountPercentage;
  final DateTime expiresAt;
  final String packageQuantity;
  final PackageUnit packageUnit;
  final bool active;

  /// Hidden by an administrator; merchant edits never change this.
  final bool hidden;
  final Eligibility eligibility;
  final int onHand;
  final int reserved;

  /// What customers can buy right now (zero unless on sale).
  final int availablePackages;

  /// The label date the store confirmed, or null while it is unknown. Never
  /// the same thing as [expiresAt], which is only the sale deadline.
  final DateTime? storageUntil;

  int get unreserved => onHand - reserved;
}

class InventoryEntry {
  const InventoryEntry({
    required this.kind,
    required this.onHand,
    required this.reserved,
    required this.occurredAt,
    this.previousOnHand,
  });

  factory InventoryEntry.fromJson(Map<String, Object?> json) => InventoryEntry(
    kind: json['kind']! as String,
    previousOnHand: json['previousOnHand'] as int?,
    onHand: json['onHand']! as int,
    reserved: json['reserved']! as int,
    occurredAt: DateTime.parse(json['occurredAt']! as String),
  );

  final String kind;
  final int? previousOnHand;
  final int onHand;
  final int reserved;
  final DateTime occurredAt;
}

class PickupWindow {
  const PickupWindow({
    required this.id,
    required this.startsAt,
    required this.endsAt,
    required this.capacity,
    required this.reserved,
  });

  factory PickupWindow.fromJson(Map<String, Object?> json) => PickupWindow(
    id: json['id']! as String,
    startsAt: DateTime.parse(json['startsAt']! as String).toUtc(),
    endsAt: DateTime.parse(json['endsAt']! as String).toUtc(),
    capacity: json['capacity']! as int,
    reserved: json['reserved']! as int,
  );

  final String id;
  final DateTime startsAt;
  final DateTime endsAt;
  final int capacity;
  final int reserved;

  int get remaining => capacity - reserved;
}

class MerchantProduct {
  const MerchantProduct({
    required this.id,
    required this.name,
    required this.packageQuantity,
    required this.packageUnit,
    required this.active,
    required this.listed,
    this.description,
    this.category,
    this.ingredientId,
  });

  factory MerchantProduct.fromJson(Map<String, Object?> json) =>
      MerchantProduct(
        id: json['id']! as String,
        name: json['name']! as String,
        description: json['description'] as String?,
        category: json['category'] as String?,
        ingredientId: json['ingredientId'] as String?,
        packageQuantity: json['packageQuantity']! as String,
        packageUnit: _unit(json['packageUnit']),
        active: json['active']! as bool,
        listed: json['listed']! as bool,
      );

  final String id;
  final String name;
  final String? description;
  final String? category;

  /// Canonical ingredient, or null when unknown. Never guessed from the name.
  final String? ingredientId;
  final String packageQuantity;
  final PackageUnit packageUnit;
  final bool active;

  /// Listed products keep their name, package and ingredient.
  final bool listed;
}

enum OrderStatus {
  placed('PLACED', 'New'),
  ready('READY_FOR_PICKUP', 'Ready for pickup'),
  collected('COLLECTED', 'Collected'),
  cancelled('CANCELLED', 'Cancelled');

  const OrderStatus(this.apiValue, this.label);
  final String apiValue;
  final String label;

  static OrderStatus fromApi(Object? value) =>
      values.singleWhere((item) => item.apiValue == value);
}

class MerchantOrder {
  const MerchantOrder({
    required this.id,
    required this.pickupSlotId,
    required this.status,
    required this.total,
    required this.lines,
    required this.createdAt,
  });

  factory MerchantOrder.fromJson(Map<String, Object?> json) => MerchantOrder(
    id: json['id']! as String,
    pickupSlotId: json['pickupSlotId']! as String,
    status: OrderStatus.fromApi(json['status']),
    total: json['total']! as String,
    lines: [
      for (final line in json['items']! as List)
        (
          listingId: (line as Map)['listingId']! as String,
          packages: line['packages']! as int,
        ),
    ],
    createdAt: DateTime.parse(json['createdAt']! as String),
  );

  final String id;
  final String pickupSlotId;
  final OrderStatus status;
  final String total;
  final List<({String listingId, int packages})> lines;
  final DateTime createdAt;
}

final merchantApiProvider = Provider<MerchantApi>(
  (ref) => DioMerchantApi(ref.watch(apiClientProvider)),
);

/// Merchant operations. Java checks approval and ownership on every call.
abstract interface class MerchantApi {
  Future<MerchantPage<MerchantStore>> stores();
  Future<MerchantStore> createStore(StoreFields fields);
  Future<MerchantStore> updateStore(
    String storeId,
    StoreFields fields, {
    required bool active,
  });
  Future<StoreSummary> summary(String storeId);
  Future<MerchantStatistics> statistics(String storeId);

  Future<MerchantPage<MerchantListing>> listings(String storeId, {int page});
  Future<void> createListing(String storeId, ListingFields fields);

  /// Only non-null values are sent. [onHand] is an absolute physical count.
  Future<void> updateListing(
    String storeId,
    String listingId, {
    String? originalPrice,
    String? discountedPrice,
    DateTime? expiresAt,
    int? onHand,
    bool? active,
  });

  /// Call only after the merchant confirmed checking the label.
  Future<void> recordStorageDate(
    String storeId,
    String listingId,
    DateTime storageUntil,
  );
  Future<void> withdrawStorageDate(String storeId, String listingId);
  Future<MerchantPage<InventoryEntry>> inventoryHistory(
    String storeId,
    String listingId,
  );

  Future<MerchantPage<PickupWindow>> pickupWindows(String storeId, {int page});
  Future<void> createPickupWindow(
    String storeId, {
    required DateTime startsAt,
    required DateTime endsAt,
    required int capacity,
  });
  Future<void> updatePickupWindow(
    String storeId,
    String slotId, {
    DateTime? startsAt,
    DateTime? endsAt,
    int? capacity,
  });

  Future<MerchantPage<MerchantProduct>> products({int page});
  Future<void> createProduct(ProductFields fields);
  Future<void> updateProduct(
    String productId,
    ProductFields fields, {
    required bool active,
  });

  Future<MerchantPage<MerchantOrder>> orders(String storeId, {int page});
  Future<void> fulfill(String storeId, String orderId, OrderStatus status);
}

typedef StoreFields = ({
  String name,
  String city,
  String? description,
  String? pickupInstructions,
});

typedef ListingFields = ({
  String productId,
  String originalPrice,
  String discountedPrice,
  DateTime expiresAt,
  int onHand,
});

typedef ProductFields = ({
  String name,
  String? description,
  String? category,
  String? ingredientId,
  String packageQuantity,
  PackageUnit packageUnit,
});

class DioMerchantApi implements MerchantApi {
  const DioMerchantApi(this._client);
  final Dio _client;
  static const _base = '/api/v1/merchant';
  static const _pageSize = 50;

  Map<String, Object?> _page(int page) => {'page': page, 'size': _pageSize};

  String _time(DateTime value) => value.toUtc().toIso8601String();

  @override
  Future<MerchantPage<MerchantStore>> stores() async => MerchantPage.fromJson(
    await _map(
      () =>
          _client.get<Object?>('$_base/stores', queryParameters: {'size': 100}),
    ),
    MerchantStore.fromJson,
  );

  Map<String, Object?> _store(StoreFields fields) => {
    'name': fields.name,
    'city': fields.city,
    'description': fields.description,
    'pickupInstructions': fields.pickupInstructions,
  };

  @override
  Future<MerchantStore> createStore(StoreFields fields) async =>
      MerchantStore.fromJson(
        await _map(
          () => _client.post<Object?>('$_base/stores', data: _store(fields)),
        ),
      );

  @override
  Future<MerchantStore> updateStore(
    String storeId,
    StoreFields fields, {
    required bool active,
  }) async => MerchantStore.fromJson(
    await _map(
      () => _client.patch<Object?>(
        '$_base/stores/$storeId',
        data: {..._store(fields), 'active': active},
      ),
    ),
  );

  @override
  Future<StoreSummary> summary(String storeId) async => StoreSummary.fromJson(
    await _map(() => _client.get<Object?>('$_base/stores/$storeId/summary')),
  );

  @override
  Future<MerchantStatistics> statistics(String storeId) async =>
      MerchantStatistics.fromJson(
        await _map(
          () => _client.get<Object?>('$_base/stores/$storeId/statistics'),
        ),
      );

  @override
  Future<MerchantPage<MerchantListing>> listings(
    String storeId, {
    int page = 0,
  }) async => MerchantPage.fromJson(
    await _map(
      () => _client.get<Object?>(
        '$_base/stores/$storeId/listings',
        queryParameters: _page(page),
      ),
    ),
    MerchantListing.fromJson,
  );

  @override
  Future<void> createListing(String storeId, ListingFields fields) => _map(
    () => _client.post<Object?>(
      '$_base/stores/$storeId/listings',
      data: {
        'productId': fields.productId,
        'originalPrice': fields.originalPrice,
        'discountedPrice': fields.discountedPrice,
        'expiresAt': _time(fields.expiresAt),
        'onHand': fields.onHand,
      },
    ),
  );

  @override
  Future<void> updateListing(
    String storeId,
    String listingId, {
    String? originalPrice,
    String? discountedPrice,
    DateTime? expiresAt,
    int? onHand,
    bool? active,
  }) => _map(
    () => _client.patch<Object?>(
      '$_base/stores/$storeId/listings/$listingId',
      data: {
        'originalPrice': ?originalPrice,
        'discountedPrice': ?discountedPrice,
        if (expiresAt != null) 'expiresAt': _time(expiresAt),
        'onHand': ?onHand,
        'active': ?active,
      },
    ),
  );

  @override
  Future<void> recordStorageDate(
    String storeId,
    String listingId,
    DateTime storageUntil,
  ) => _map(
    () => _client.put<Object?>(
      '$_base/stores/$storeId/listings/$listingId/storage-evidence',
      data: {'storageUntil': _time(storageUntil), 'confirmed': true},
    ),
  );

  @override
  Future<void> withdrawStorageDate(String storeId, String listingId) => _map(
    () => _client.delete<Object?>(
      '$_base/stores/$storeId/listings/$listingId/storage-evidence',
    ),
  );

  @override
  Future<MerchantPage<InventoryEntry>> inventoryHistory(
    String storeId,
    String listingId,
  ) async => MerchantPage.fromJson(
    await _map(
      () => _client.get<Object?>(
        '$_base/stores/$storeId/listings/$listingId/inventory-history',
        queryParameters: _page(0),
      ),
    ),
    InventoryEntry.fromJson,
  );

  @override
  Future<MerchantPage<PickupWindow>> pickupWindows(
    String storeId, {
    int page = 0,
  }) async => MerchantPage.fromJson(
    await _map(
      () => _client.get<Object?>(
        '$_base/stores/$storeId/pickup-slots',
        queryParameters: _page(page),
      ),
    ),
    PickupWindow.fromJson,
  );

  @override
  Future<void> createPickupWindow(
    String storeId, {
    required DateTime startsAt,
    required DateTime endsAt,
    required int capacity,
  }) => _map(
    () => _client.post<Object?>(
      '$_base/stores/$storeId/pickup-slots',
      data: {
        'startsAt': _time(startsAt),
        'endsAt': _time(endsAt),
        'capacity': capacity,
      },
    ),
  );

  @override
  Future<void> updatePickupWindow(
    String storeId,
    String slotId, {
    DateTime? startsAt,
    DateTime? endsAt,
    int? capacity,
  }) => _map(
    () => _client.patch<Object?>(
      '$_base/stores/$storeId/pickup-slots/$slotId',
      data: {
        if (startsAt != null) 'startsAt': _time(startsAt),
        if (endsAt != null) 'endsAt': _time(endsAt),
        'capacity': ?capacity,
      },
    ),
  );

  Map<String, Object?> _product(ProductFields fields) => {
    'name': fields.name,
    'description': fields.description,
    'category': fields.category,
    'ingredientId': fields.ingredientId,
    'packageQuantity': fields.packageQuantity,
    'packageUnit': fields.packageUnit.apiValue,
  };

  @override
  Future<MerchantPage<MerchantProduct>> products({int page = 0}) async =>
      MerchantPage.fromJson(
        await _map(
          () => _client.get<Object?>(
            '$_base/products',
            queryParameters: _page(page),
          ),
        ),
        MerchantProduct.fromJson,
      );

  @override
  Future<void> createProduct(ProductFields fields) => _map(
    () => _client.post<Object?>('$_base/products', data: _product(fields)),
  );

  @override
  Future<void> updateProduct(
    String productId,
    ProductFields fields, {
    required bool active,
  }) => _map(
    () => _client.patch<Object?>(
      '$_base/products/$productId',
      data: {..._product(fields), 'active': active},
    ),
  );

  @override
  Future<MerchantPage<MerchantOrder>> orders(
    String storeId, {
    int page = 0,
  }) async => MerchantPage.fromJson(
    await _map(
      () => _client.get<Object?>(
        '$_base/stores/$storeId/orders',
        queryParameters: _page(page),
      ),
    ),
    MerchantOrder.fromJson,
  );

  @override
  Future<void> fulfill(String storeId, String orderId, OrderStatus status) =>
      _map(
        () => _client.patch<Object?>(
          '$_base/stores/$storeId/orders/$orderId',
          data: {'status': status.apiValue},
        ),
      );

  static Future<Map<String, Object?>> _map(
    Future<Response<Object?>> Function() request,
  ) async {
    try {
      final body = (await request()).data;
      return body is Map ? body.cast<String, Object?>() : const {};
    } on DioException catch (failure) {
      final body = failure.response?.data;
      if (body is Map && body['code'] is String) {
        final fields = body['fields'];
        throw MerchantFailure(
          body['code'] as String,
          fields: fields is List ? fields.cast<String>() : const [],
        );
      }
      throw MerchantFailure(failure.response == null ? 'NETWORK' : 'UNKNOWN');
    }
  }
}
