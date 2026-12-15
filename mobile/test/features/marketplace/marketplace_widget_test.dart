import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/marketplace/data/marketplace_models.dart';
import 'package:platera/features/marketplace/data/marketplace_repository.dart';
import 'package:platera/features/marketplace/presentation/marketplace_screens.dart';
import 'package:platera/main.dart';

void main() {
  testWidgets('customer browses, filters and opens a listing', (tester) async {
    final repository = SyntheticMarketplaceRepository();
    final container = ProviderContainer(
      overrides: [marketplaceRepositoryProvider.overrideWithValue(repository)],
    );
    addTearDown(container.dispose);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: const PlateraApp(),
      ),
    );
    container.read(sessionProvider.notifier).acceptVerifiedRole('CUSTOMER');
    await tester.pumpAndSettle();
    expect(find.text('Taman Surplus Grocer'), findsOneWidget);

    await tester.tap(find.text('Taman Surplus Grocer'));
    await tester.pumpAndSettle();
    expect(find.text('Chicken breast'), findsOneWidget);
    expect(find.text('Jasmine rice'), findsOneWidget);

    await tester.enterText(
      find.widgetWithText(TextField, 'Search products'),
      'rice',
    );
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    expect(find.text('Jasmine rice'), findsOneWidget);
    expect(find.text('Chicken breast'), findsNothing);

    await tester.tap(find.text('Jasmine rice'));
    await tester.pumpAndSettle();
    expect(find.text('Product details'), findsOneWidget);
    expect(find.text('Was RM 8.50'), findsOneWidget);
    expect(find.text('Available packages: 7'), findsOneWidget);
  });

  testWidgets('an empty browse result is explained', (tester) async {
    final repository = SyntheticMarketplaceRepository();
    final container = ProviderContainer(
      overrides: [marketplaceRepositoryProvider.overrideWithValue(repository)],
    );
    addTearDown(container.dispose);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: const PlateraApp(),
      ),
    );
    container.read(sessionProvider.notifier).acceptVerifiedRole('CUSTOMER');
    await tester.pumpAndSettle();
    await tester.tap(find.text('Taman Surplus Grocer'));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.widgetWithText(TextField, 'Search products'),
      'mango',
    );
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    expect(find.text('No matching products are available.'), findsOneWidget);
  });

  testWidgets('store loading and failure states are visible and retryable', (
    tester,
  ) async {
    final repository = _FailingMarketplaceRepository();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          marketplaceRepositoryProvider.overrideWithValue(repository),
        ],
        child: const MaterialApp(home: MarketplaceHomeScreen()),
      ),
    );
    expect(find.byType(LinearProgressIndicator), findsOneWidget);
    repository.failInitialLoad();
    await tester.pumpAndSettle();
    expect(find.text('Stores could not be loaded.'), findsOneWidget);
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(repository.storeCalls, 2);
  });
}

class _FailingMarketplaceRepository implements MarketplaceRepository {
  final _firstStoreLoad = Completer<CatalogPage<MarketplaceStore>>();
  int storeCalls = 0;

  void failInitialLoad() {
    _firstStoreLoad.completeError(StateError('synthetic service failure'));
  }

  @override
  Future<CatalogPage<MarketplaceStore>> stores({int page = 0, int size = 20}) {
    storeCalls++;
    if (storeCalls == 1) return _firstStoreLoad.future;
    return Future.error(StateError('synthetic service failure'));
  }

  @override
  Future<CatalogPage<MarketplaceListing>> listings({
    required String storeId,
    int page = 0,
    int size = 20,
    String? query,
    String? maxPrice,
    ListingSort? sort,
  }) => Future.error(StateError('synthetic service failure'));

  @override
  Future<MarketplaceListing> listing(String listingId) =>
      Future.error(StateError('synthetic service failure'));
}
