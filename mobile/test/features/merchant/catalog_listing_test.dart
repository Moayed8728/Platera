import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/merchant/catalog_listing.dart';

void main() {
  final payload = <String, dynamic>{
    'id': '50000000-0000-4000-8000-000000000004',
    'storeId': '20000000-0000-4000-8000-000000000002',
    'name': 'Chicken breast, 500 g',
    'discountedPrice': '10.50',
    'packageQuantity': '500.000',
    'packageUnit': 'G',
    'availablePackages': 1,
    'expiresAt': '2030-01-20T20:00:00+08:00',
  };

  test('preserves the catalog price, package and UTC timestamp', () {
    final listing = CatalogListing.fromJson(payload);
    expect(listing.discountedPrice, '10.50');
    expect(listing.packageQuantity, '500.000');
    expect(listing.packageUnit, PackageUnit.grams);
    expect(listing.availablePackages, 1);
    expect(listing.expiresAt, DateTime.utc(2030, 1, 20, 12));
  });

  test('rejects a negative stock count', () {
    expect(
      () => CatalogListing.fromJson({...payload, 'availablePackages': -1}),
      throwsFormatException,
    );
  });
}
