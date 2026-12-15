enum PackageUnit {
  grams('G'),
  milliliters('ML'),
  each('EACH');

  const PackageUnit(this.apiValue);
  final String apiValue;
}

/// Read model for the candidate catalog API. Prices remain decimal text.
class CatalogListing {
  const CatalogListing({
    required this.id,
    required this.storeId,
    required this.name,
    required this.discountedPrice,
    required this.packageQuantity,
    required this.packageUnit,
    required this.availablePackages,
    required this.expiresAt,
  });

  factory CatalogListing.fromJson(Map<String, dynamic> json) {
    final discountedPrice = json['discountedPrice'] as String;
    final packageQuantity = json['packageQuantity'] as String;
    final availablePackages = json['availablePackages'] as int;
    if (!RegExp(r'^(0|[1-9][0-9]{0,9})\.[0-9]{2}$').hasMatch(discountedPrice) ||
        !RegExp(r'^(0|[1-9][0-9]{0,8})(\.[0-9]{1,3})?$')
            .hasMatch(packageQuantity) ||
        availablePackages < 0) {
      throw const FormatException('Invalid catalog amount.');
    }
    return CatalogListing(
      id: json['id'] as String,
      storeId: json['storeId'] as String,
      name: json['name'] as String,
      discountedPrice: discountedPrice,
      packageQuantity: packageQuantity,
      packageUnit: PackageUnit.values.singleWhere(
        (unit) => unit.apiValue == json['packageUnit'],
      ),
      availablePackages: availablePackages,
      expiresAt: DateTime.parse(json['expiresAt'] as String).toUtc(),
    );
  }

  final String id;
  final String storeId;
  final String name;
  final String discountedPrice;
  final String packageQuantity;
  final PackageUnit packageUnit;
  final int availablePackages;
  final DateTime expiresAt;
}
