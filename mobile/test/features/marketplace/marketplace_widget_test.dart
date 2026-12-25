import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/administration/presentation/account_screen.dart';
import 'package:platera/features/marketplace/data/checkout_repository.dart';
import 'package:platera/features/marketplace/data/marketplace_models.dart';
import 'package:platera/features/marketplace/data/marketplace_repository.dart';
import 'package:platera/features/marketplace/presentation/marketplace_screens.dart';
import 'package:platera/main.dart';
import 'package:platera/core/routing/app_router.dart';

import '../../support/fake_checkout.dart';
import '../../support/fakes.dart';

Future<void> signInCustomer(
  WidgetTester tester,
  ProviderContainer container,
) async {
  await tester.pumpAndSettle();
  await container
      .read(sessionProvider.notifier)
      .signIn(
        'synthetic-token',
        const AccountProfile(
          id: '00000000-0000-4000-8000-000000000001',
          email: 'customer@example.invalid',
          role: UserRole.customer,
        ),
      );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('customer browses, filters and opens a listing', (tester) async {
    final repository = SyntheticMarketplaceRepository();
    final container = ProviderContainer(
      overrides: [
        marketplaceRepositoryProvider.overrideWithValue(repository),
        tokenStoreProvider.overrideWithValue(MemoryTokenStore()),
        checkoutRepositoryProvider.overrideWithValue(FakeCheckout()),
      ],
    );
    addTearDown(container.dispose);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: const PlateraApp(),
      ),
    );
    await signInCustomer(tester, container);
    await tester.pumpAndSettle();
    expect(find.text('Taman Surplus Grocer'), findsOneWidget);

    await tester.tap(find.text('Taman Surplus Grocer'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.text('Jasmine rice'),
      240,
      scrollable: find.byType(Scrollable).last,
    );
    expect(find.text('Chicken breast'), findsOneWidget);
    expect(find.text('Jasmine rice'), findsOneWidget);

    await tester.enterText(find.byType(TextField).first, 'rice');
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    expect(find.text('Jasmine rice'), findsOneWidget);
    expect(find.text('Chicken breast'), findsNothing);

    await tester.tap(find.text('Jasmine rice'));
    await tester.pumpAndSettle();
    expect(find.text('Product details'), findsOneWidget);
    expect(find.text('Was RM 8.50'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('Available packages'),
      160,
      scrollable: find.byType(Scrollable).last,
    );
    expect(find.text('Available packages'), findsOneWidget);
    expect(find.text('7'), findsOneWidget);
  });

  testWidgets('customers can open their account from the marketplace', (
    tester,
  ) async {
    final container = ProviderContainer(
      overrides: [
        marketplaceRepositoryProvider.overrideWithValue(
          SyntheticMarketplaceRepository(),
        ),
        tokenStoreProvider.overrideWithValue(MemoryTokenStore()),
        checkoutRepositoryProvider.overrideWithValue(FakeCheckout()),
      ],
    );
    addTearDown(container.dispose);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: const PlateraApp(),
      ),
    );
    await signInCustomer(tester, container);
    await tester.tap(find.text('Profile'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Name and password'));
    await tester.pumpAndSettle();
    expect(find.byType(AccountScreen), findsOneWidget);
  });

  testWidgets('an empty browse result is explained', (tester) async {
    final repository = SyntheticMarketplaceRepository();
    final container = ProviderContainer(
      overrides: [
        marketplaceRepositoryProvider.overrideWithValue(repository),
        tokenStoreProvider.overrideWithValue(MemoryTokenStore()),
        checkoutRepositoryProvider.overrideWithValue(FakeCheckout()),
      ],
    );
    addTearDown(container.dispose);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: const PlateraApp(),
      ),
    );
    await signInCustomer(tester, container);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Taman Surplus Grocer'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.byType(TextField).first,
      160,
      scrollable: find.byType(Scrollable).last,
    );
    await tester.enterText(find.byType(TextField).first, 'mango');
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    expect(find.text('No matching products are available.'), findsOneWidget);
  });

  testWidgets('customer can move between listing pages', (tester) async {
    final container = ProviderContainer(
      overrides: [
        tokenStoreProvider.overrideWithValue(MemoryTokenStore()),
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
    await signInCustomer(tester, container);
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
          tokenStoreProvider.overrideWithValue(MemoryTokenStore()),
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

  testWidgets(
    'restored customer filters prices, sees details failure, and stays out of admin',
    (tester) async {
      final container = await startApp(
        tester,
        tokens: MemoryTokenStore('restored-customer'),
        fetchProfile: (_) async => const AccountProfile(
          id: '00000000-0000-4000-8000-000000000001',
          email: 'customer@example.invalid',
          role: UserRole.customer,
        ),
      );
      expect(find.text('Taman Surplus Grocer'), findsOneWidget);
      container.read(routerProvider).go('/admin');
      await tester.pumpAndSettle();
      expect(find.text('Taman Surplus Grocer'), findsOneWidget);
      await tester.tap(find.text('Taman Surplus Grocer'));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Filters'));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.widgetWithText(TextField, 'Maximum price (MYR)'),
        '5.5',
      );
      await tester.tap(find.text('Show results'));
      await tester.pumpAndSettle();
      expect(find.text('Chicken breast'), findsNothing);
      expect(find.text('Jasmine rice'), findsOneWidget);
      await tester.tap(find.byTooltip('Filters, 1 active'));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.widgetWithText(TextField, 'Maximum price (MYR)'),
        'NaN',
      );
      await tester.tap(find.text('Show results'));
      await tester.pumpAndSettle();
      expect(find.textContaining('non-negative price'), findsOneWidget);
      expect(find.text('Jasmine rice'), findsOneWidget);
      await tester.tapAt(const Offset(12, 12));
      await tester.pumpAndSettle();
      container.read(routerProvider).go('/customer/listings/missing');
      await tester.pumpAndSettle();
      expect(find.text('Product details could not be loaded.'), findsOneWidget);
      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();
      expect(find.text('Product details could not be loaded.'), findsOneWidget);
    },
  );

  testWidgets('store discovery can reach subsequent pages', (tester) async {
    await startApp(
      tester,
      tokens: MemoryTokenStore('restored-customer'),
      fetchProfile: (_) async => const AccountProfile(
        id: '00000000-0000-4000-8000-000000000001',
        email: 'customer@example.invalid',
        role: UserRole.customer,
      ),
      marketplace: _PagedStoreRepository(),
    );
    expect(find.text('Store 1'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('Next stores'),
      180,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.ensureVisible(find.text('Next stores'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Next stores'));
    await tester.pumpAndSettle();
    expect(find.text('Store 2'), findsOneWidget);
    await tester.drag(find.byType(ListView).first, const Offset(0, -220));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Previous stores'));
    await tester.pumpAndSettle();
    expect(find.text('Store 1'), findsOneWidget);
  });
}

class _PagedStoreRepository extends SyntheticMarketplaceRepository {
  @override
  Future<CatalogPage<MarketplaceStore>> stores({
    int page = 0,
    int size = 20,
  }) async => CatalogPage(
    items: [
      MarketplaceStore(
        id: '11111111-1111-4111-8111-111111111111',
        name: 'Store ${page + 1}',
        city: 'Johor Bahru',
      ),
    ],
    page: page,
    size: 1,
    total: 2,
  );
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
