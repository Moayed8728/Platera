import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/merchant/merchant_catalog_view.dart';

void main() {
  testWidgets('renders loading and empty states without a catalog API', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: MerchantCatalogView(
          listings: const AsyncLoading(),
          onRetry: () {},
          onListingSelected: (_) {},
        ),
      ),
    );
    expect(find.byType(LinearProgressIndicator), findsOneWidget);

    await tester.pumpWidget(
      MaterialApp(
        home: MerchantCatalogView(
          listings: const AsyncData([]),
          onRetry: () {},
          onListingSelected: (_) {},
        ),
      ),
    );
    expect(find.text('No listings available.'), findsOneWidget);
  });
}
