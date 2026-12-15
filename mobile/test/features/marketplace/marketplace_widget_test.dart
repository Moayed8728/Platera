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

  testWidgets('customer can move between listing pages', (tester) async {
    final container = ProviderContainer(
      overrides: [
        marketplaceRepositoryProvider.overrideWithValue(_PagedRepository()),
      ],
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
    await tester.tap(find.text('Paged Store'));
    await tester.pumpAndSettle();

    expect(find.text('Page 1 of 2'), findsOneWidget);
    expect(find.text('Page one product'), findsOneWidget);
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    expect(find.text('Page 2 of 2'), findsOneWidget);
    expect(find.text('Page two product'), findsOneWidget);

    await tester.tap(find.text('Previous'));
    await tester.pumpAndSettle();
    expect(find.text('Page one product'), findsOneWidget);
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

class _PagedRepository implements MarketplaceRepository {
  static const _storeId = '11111111-1111-4111-8111-111111111111';
  static const _firstId = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1';
  static const _secondId = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2';

  MarketplaceListing _listing(int page) => MarketplaceListing(
    id: page == 0 ? _firstId : _secondId,
    storeId: _storeId,
    productId: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
    name: page == 0 ? 'Page one product' : 'Page two product',
    originalPrice: '10.00',
    discountedPrice: '5.00',
    expiresAt: DateTime.utc(2030),
    packageQuantity: '1',
    packageUnit: 'EACH',
    availablePackages: 1,
  );

  @override
  Future<CatalogPage<MarketplaceStore>> stores({
    int page = 0,
    int size = 20,
  }) async => const CatalogPage(
    items: [
      MarketplaceStore(id: _storeId, name: 'Paged Store', city: 'Johor Bahru'),
    ],
    page: 0,
    size: 1,
    total: 1,
  );

  @override
  Future<CatalogPage<MarketplaceListing>> listings({
    required String storeId,
    int page = 0,
    int size = 20,
    String? query,
    String? maxPrice,
    ListingSort? sort,
  }) async =>
      CatalogPage(items: [_listing(page)], page: page, size: 1, total: 2);

  @override
  Future<MarketplaceListing> listing(String listingId) async =>
      _listing(listingId == _firstId ? 0 : 1);
}
