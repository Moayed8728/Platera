import '../../../core/format/package_name.dart';

class CatalogPage<T> {
  const CatalogPage({
    required this.items,
    required this.page,
    required this.size,
    required this.total,
  });

  final List<T> items;
  final int page;
  final int size;
  final int total;

  factory CatalogPage.fromJson(
    Map<String, dynamic> json,
    T Function(Map<String, dynamic>) parseItem,
  ) => CatalogPage(
    items: (json['items'] as List<dynamic>)
        .map((item) => parseItem(item as Map<String, dynamic>))
        .toList(growable: false),
    page: json['page'] as int,
    size: json['size'] as int,
    total: json['total'] as int,
  );
}

class MarketplaceStore {
  const MarketplaceStore({
    required this.id,
    required this.name,
    required this.city,
    this.description,
    this.pickupInstructions,
  });

  final String id;
  final String name;
  final String city;
  final String? description;
  final String? pickupInstructions;

  factory MarketplaceStore.fromJson(Map<String, dynamic> json) =>
      MarketplaceStore(
        id: json['id'] as String,
        name: json['name'] as String,
        city: json['city'] as String,
        description: json['description'] as String?,
        pickupInstructions: json['pickupInstructions'] as String?,
      );
}

class MarketplaceListing {
  const MarketplaceListing({
    required this.id,
    required this.storeId,
    required this.productId,
    required this.name,
    required this.originalPrice,
    required this.discountedPrice,
    required this.expiresAt,
    required this.packageQuantity,
    required this.packageUnit,
    required this.availablePackages,
    this.alternateBatches = const [],
    this.category,
    this.description,
  });

  final String id;
  final String storeId;
  final String productId;
  final String name;
  final String originalPrice;
  final String discountedPrice;
  final DateTime expiresAt;
  final String packageQuantity;
  final String packageUnit;
  final int availablePackages;
  final List<MarketplaceListing> alternateBatches;
  final String? category;
  final String? description;

  String _metric(String small, String large) {
    final amount = int.tryParse(packageQuantity) ?? 0;
    return amount >= 1000 && amount % 1000 == 0
        ? '${amount ~/ 1000} $large'
        : '$packageQuantity $small';
  }

  /// The name with its package size, unless the name already ends with it.
  String get nameWithPackage =>
      packageAddsToName(name, packageLabel) ? '$name ($packageLabel)' : name;

  /// The unit in the way people write it: `500 g`, `1 kg`, `250 ml`, `6 pcs`.
  String get packageLabel => switch (packageUnit) {
    'G' => _metric('g', 'kg'),
    'ML' => _metric('ml', 'L'),
    'EACH' => '$packageQuantity pcs',
    _ => '$packageQuantity $packageUnit',
  };
  String get availabilityLabel => availablePackages == 1
      ? '1 package available'
      : '$availablePackages packages available';

  factory MarketplaceListing.fromJson(
    Map<String, dynamic> json,
  ) => MarketplaceListing(
    id: json['id'] as String,
    storeId: json['storeId'] as String,
    productId: json['productId'] as String,
    name: json['name'] as String,
    originalPrice: json['originalPrice'] as String,
    discountedPrice: json['discountedPrice'] as String,
    expiresAt: DateTime.parse(json['expiresAt'] as String),
    packageQuantity: json['packageQuantity'] as String,
    packageUnit: json['packageUnit'] as String,
    availablePackages: json['availablePackages'] as int,
    alternateBatches: (json['alternateBatches'] as List<dynamic>? ?? const [])
        .map(
          (batch) => MarketplaceListing.fromJson(batch as Map<String, dynamic>),
        )
        .toList(),
    category: json['category'] as String?,
    description: json['description'] as String?,
  );
}
