import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/administration/presentation/account_screen.dart';
import 'package:platera/features/merchant/catalog_listing.dart';
import 'package:platera/features/merchant/data/merchant_api.dart';
import 'package:platera/features/merchant/presentation/merchant_fields.dart';
import 'package:platera/features/merchant/presentation/merchant_format.dart';
import 'package:platera/features/merchant/presentation/merchant_listings.dart';

import '../../support/fakes.dart';

/// In-memory merchant API that applies the same rules Java enforces, with
/// clearly synthetic data.
class FakeMerchantApi implements MerchantApi {
  final storeList = <MerchantStore>[];
  final listingsByStore = <String, List<MerchantListing>>{};
  final orderList = <MerchantOrder>[];
  final productList = <MerchantProduct>[];
  final fulfilled = <(String, OrderStatus)>[];
  final listingUpdates = <Map<String, Object?>>[];
  final storageDates = <DateTime?>[];
  int pageSize = 50;
  final savedProducts = <ProductFields>[];
  MerchantFailure? failStores;
  MerchantFailure? failNextUpdate;
  Map<String, int> summaryValues = const {};

  @override
  Future<MerchantPage<MerchantStore>> stores() async {
    final failure = failStores;
    failStores = null;
    if (failure != null) throw failure;
    return MerchantPage(List.of(storeList), total: storeList.length);
  }

  @override
  Future<MerchantStore> createStore(StoreFields fields) async {
    final store = MerchantStore(
      id: 'store-${storeList.length + 1}',
      name: fields.name,
      city: fields.city,
      description: fields.description,
      pickupInstructions: fields.pickupInstructions,
      active: true,
    );
    storeList.add(store);
    return store;
  }

  @override
  Future<MerchantStore> updateStore(
    String storeId,
    StoreFields fields, {
    required bool active,
  }) async {
    final index = storeList.indexWhere((store) => store.id == storeId);
    storeList[index] = MerchantStore(
      id: storeId,
      name: fields.name,
      city: fields.city,
      active: active,
    );
    return storeList[index];
  }

  @override
  Future<StoreSummary> summary(String storeId) async =>
      StoreSummary(summaryValues, DateTime.utc(2027, 1, 10, 2));

  @override
  Future<MerchantStatistics> statistics(String storeId) async =>
      MerchantStatistics(
        ordersPlaced: orderList.length,
        ordersCollected: orderList
            .where((order) => order.status == OrderStatus.collected)
            .length,
      );

  @override
  Future<MerchantPage<MerchantListing>> listings(
    String storeId, {
    int page = 0,
  }) async {
    final all = listingsByStore[storeId] ?? const [];
    return MerchantPage(
      all.skip(page * pageSize).take(pageSize).toList(),
      hasMore: (page + 1) * pageSize < all.length,
    );
  }

  @override
  Future<void> createListing(String storeId, ListingFields fields) async {}

  @override
  Future<void> updateListing(
    String storeId,
    String listingId, {
    String? originalPrice,
    String? discountedPrice,
    DateTime? expiresAt,
    int? onHand,
    bool? active,
  }) async {
    final failure = failNextUpdate;
    failNextUpdate = null;
    if (failure != null) throw failure;
    listingUpdates.add({
      'originalPrice': originalPrice,
      'discountedPrice': discountedPrice,
      'expiresAt': expiresAt,
      'onHand': onHand,
      'active': active,
    });
  }

  @override
  Future<void> recordStorageDate(
    String storeId,
    String listingId,
    DateTime storageUntil,
  ) async => storageDates.add(storageUntil);

  @override
  Future<void> withdrawStorageDate(String storeId, String listingId) async =>
      storageDates.add(null);

  @override
  Future<MerchantPage<InventoryEntry>> inventoryHistory(
    String storeId,
    String listingId,
  ) async => MerchantPage([
    InventoryEntry(
      kind: 'INITIAL',
      onHand: 6,
      reserved: 0,
      occurredAt: DateTime.utc(2027, 1, 9),
    ),
  ]);

  @override
  Future<MerchantPage<PickupWindow>> pickupWindows(
    String storeId, {
    int page = 0,
  }) async => MerchantPage([
    PickupWindow(
      id: 'slot-1',
      startsAt: DateTime.utc(2030, 1, 20, 1),
      endsAt: DateTime.utc(2030, 1, 20, 2),
      capacity: 4,
      reserved: 1,
    ),
  ]);

  @override
  Future<void> createPickupWindow(
    String storeId, {
    required DateTime startsAt,
    required DateTime endsAt,
    required int capacity,
  }) async {}

  @override
  Future<void> updatePickupWindow(
    String storeId,
    String slotId, {
    DateTime? startsAt,
    DateTime? endsAt,
    int? capacity,
  }) async {}

  @override
  Future<MerchantPage<MerchantProduct>> products({int page = 0}) async =>
      MerchantPage(List.of(productList));

  @override
  Future<void> createProduct(ProductFields fields) async {}

  @override
  Future<void> updateProduct(
    String productId,
    ProductFields fields, {
    required bool active,
  }) async => savedProducts.add(fields);

  @override
  Future<MerchantPage<MerchantOrder>> orders(
    String storeId, {
    int page = 0,
  }) async => MerchantPage(
    orderList.skip(page * pageSize).take(pageSize).toList(),
    hasMore: (page + 1) * pageSize < orderList.length,
  );

  @override
  Future<void> fulfill(
    String storeId,
    String orderId,
    OrderStatus status,
  ) async {
    fulfilled.add((orderId, status));
    final index = orderList.indexWhere((order) => order.id == orderId);
    final order = orderList[index];
    orderList[index] = MerchantOrder(
      id: order.id,
      pickupSlotId: order.pickupSlotId,
      status: status,
      total: order.total,
      lines: order.lines,
      createdAt: order.createdAt,
    );
  }
}

MerchantListing syntheticListing({
  String id = 'listing-1',
  int onHand = 6,
  int reserved = 2,
  DateTime? storageUntil,
}) => MerchantListing(
  id: id,
  storeId: 'store-1',
  productId: 'product-1',
  name: 'Synthetic chicken breast, 500 g',
  originalPrice: '16.00',
  discountedPrice: '9.60',
  discountPercentage: '40.00',
  expiresAt: DateTime.utc(2030, 1, 20, 4),
  packageQuantity: '500',
  packageUnit: PackageUnit.grams,
  active: true,
  hidden: false,
  eligibility: Eligibility.available,
  onHand: onHand,
  reserved: reserved,
  availablePackages: onHand - reserved,
  storageUntil: storageUntil,
);

Future<void> scrollSheet(WidgetTester tester, Finder target) =>
    tester.scrollUntilVisible(
      target,
      200,
      scrollable: find
          .descendant(
            of: find.byType(EditListingSheet),
            matching: find.byType(Scrollable),
          )
          .first,
    );

Future<FakeMerchantApi> startMerchant(
  WidgetTester tester, {
  MerchantApproval approval = MerchantApproval.approved,
  FakeMerchantApi? api,
}) async {
  final merchant = api ?? FakeMerchantApi();
  await tester.binding.setSurfaceSize(const Size(500, 1000));
  addTearDown(() => tester.binding.setSurfaceSize(null));
  await startApp(
    tester,
    tokens: MemoryTokenStore('merchant-token'),
    fetchProfile: (_) async => AccountProfile(
      id: '00000000-0000-4000-8000-000000000002',
      email: 'shop@example.com',
      role: UserRole.merchant,
      merchantApproval: approval,
    ),
    extra: [merchantApiProvider.overrideWithValue(merchant)],
  );
  return merchant;
}

void main() {
  testWidgets('pending merchants keep the approval notice, not the workspace', (
    tester,
  ) async {
    await startMerchant(tester, approval: MerchantApproval.pending);
    expect(find.text('Your store is waiting for approval'), findsOneWidget);
    expect(find.text('Dashboard'), findsNothing);
  });

  for (final approval in [
    MerchantApproval.pending,
    MerchantApproval.approved,
  ]) {
    testWidgets('${approval.name} merchants can open their account', (
      tester,
    ) async {
      await startMerchant(tester, approval: approval);
      await tester.tap(find.byTooltip('Your account'));
      await tester.pumpAndSettle();
      expect(find.byType(AccountScreen), findsOneWidget);
    });
  }

  testWidgets('a new merchant creates a store and sees live figures', (
    tester,
  ) async {
    final api = FakeMerchantApi()..summaryValues = {'lowStockListings': 2};
    await startMerchant(tester, api: api);
    expect(find.text('Create your store'), findsOneWidget);

    await tester.tap(find.text('Create store'));
    await tester.pumpAndSettle();
    final submit = find.widgetWithText(FilledButton, 'Create store').last;
    await tester.tap(submit);
    await tester.pumpAndSettle();
    expect(find.text('Required'), findsNWidgets(2));

    await tester.enterText(
      find.widgetWithText(TextFormField, 'Store name'),
      'Synthetic Surplus',
    );
    await tester.enterText(
      find.widgetWithText(TextFormField, 'City'),
      'Johor Bahru',
    );
    await tester.tap(submit);
    await tester.pumpAndSettle();

    expect(api.storeList.single.name, 'Synthetic Surplus');
    expect(find.text('Synthetic Surplus'), findsOneWidget);
    expect(find.bySemanticsLabel('Low stock: 2'), findsOneWidget);
  });

  testWidgets('store loading failures offer a retry', (tester) async {
    final api = FakeMerchantApi()
      ..failStores = const MerchantFailure('NETWORK')
      ..storeList.add(
        const MerchantStore(
          id: 'store-1',
          name: 'Synthetic Shop',
          city: 'JB',
          active: true,
        ),
      );
    await startMerchant(tester, api: api);
    expect(
      find.text('Can\'t reach PLATERA. Check your connection.'),
      findsOneWidget,
    );
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('Synthetic Shop'), findsOneWidget);
  });

  group('with a store', () {
    FakeMerchantApi seeded() => FakeMerchantApi()
      ..storeList.add(
        const MerchantStore(
          id: 'store-1',
          name: 'Synthetic Shop',
          city: 'JB',
          active: true,
        ),
      )
      ..listingsByStore['store-1'] = [syntheticListing()];

    testWidgets('listings show real stock and block counts below reserved', (
      tester,
    ) async {
      final api = seeded();
      await startMerchant(tester, api: api);
      await tester.tap(find.text('Listings'));
      await tester.pumpAndSettle();
      expect(
        find.text('Stock 6 · reserved 2 · customers can buy 4'),
        findsOneWidget,
      );
      expect(find.text('RM 9.60'), findsOneWidget);
      expect(find.text('Was RM 16.00'), findsOneWidget);

      await tester.tap(find.text('Synthetic chicken breast, 500 g'));
      await tester.pumpAndSettle();
      expect(find.text('Started with 6'), findsOneWidget);
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Packages in stock'),
        '1',
      );
      await tester.tap(find.text('Save listing'));
      await tester.pumpAndSettle();
      expect(find.text('Enter 2 or more'), findsOneWidget);
      expect(api.listingUpdates, isEmpty);

      await tester.enterText(
        find.widgetWithText(TextFormField, 'Packages in stock'),
        '8',
      );
      await tester.tap(find.text('Save listing'));
      await tester.pumpAndSettle();
      // Only the changed field is sent.
      expect(api.listingUpdates.single, {
        'originalPrice': null,
        'discountedPrice': null,
        'expiresAt': null,
        'onHand': 8,
        'active': null,
      });
    });

    testWidgets('a label date needs its own date and a confirmed check', (
      tester,
    ) async {
      final api = seeded();
      await startMerchant(tester, api: api);
      await tester.tap(find.text('Listings'));
      await tester.pumpAndSettle();
      expect(
        find.text('No label date, so not used in meal plans'),
        findsOneWidget,
      );
      await tester.tap(find.text('Synthetic chicken breast, 500 g'));
      await tester.pumpAndSettle();
      final save = find.widgetWithText(OutlinedButton, 'Save label date');
      final check = find.byType(CheckboxListTile);
      await scrollSheet(tester, save);
      // The sale deadline is not offered as the label date.
      expect(
        find.descendant(
          of: find.byType(KlDateTimeField).last,
          matching: find.text('Choose'),
        ),
        findsOneWidget,
      );
      expect(tester.widget<OutlinedButton>(save).onPressed, isNull);
      await tester.tap(check);
      await tester.pumpAndSettle();
      await tester.tap(save);
      await tester.pumpAndSettle();
      expect(find.text('Choose the date on the label'), findsOneWidget);
      expect(api.storageDates, isEmpty);

      await tester.tap(find.byType(KlDateTimeField).last);
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Next month'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('15'));
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      // Choosing another date clears the earlier confirmation.
      expect(tester.widget<OutlinedButton>(save).onPressed, isNull);
      await tester.tap(check);
      await tester.pumpAndSettle();
      await tester.tap(save);
      await tester.pumpAndSettle();
      expect(api.storageDates.single!.isAfter(DateTime.now()), isTrue);
      expect(api.listingUpdates, isEmpty);
    });

    testWidgets('a saved label date is shown and can be removed', (
      tester,
    ) async {
      final api = seeded();
      api.listingsByStore['store-1'] = [
        syntheticListing(storageUntil: DateTime.utc(2030, 1, 19, 4)),
      ];
      await startMerchant(tester, api: api);
      await tester.tap(find.text('Listings'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Keeps until'), findsOneWidget);
      await tester.tap(find.text('Synthetic chicken breast, 500 g'));
      await tester.pumpAndSettle();
      final remove = find.text('Remove label date');
      await scrollSheet(tester, remove);
      await tester.tap(remove);
      await tester.pumpAndSettle();
      expect(api.storageDates, [null]);
    });

    testWidgets('server conflicts are explained', (tester) async {
      final api = seeded()
        ..failNextUpdate = const MerchantFailure('STOCK_BELOW_RESERVED');
      await startMerchant(tester, api: api);
      await tester.tap(find.text('Listings'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Synthetic chicken breast, 500 g'));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Packages in stock'),
        '3',
      );
      await tester.tap(find.text('Save listing'));
      await tester.pumpAndSettle();
      expect(
        find.text(
          'Stock can\'t go below the packages customers have already reserved.',
        ),
        findsOneWidget,
      );
    });

    testWidgets('orders advance through ready to collected', (tester) async {
      final api = seeded()
        ..orderList.add(
          MerchantOrder(
            id: 'order-0001-synthetic',
            pickupSlotId: 'slot-1',
            status: OrderStatus.placed,
            total: '19.20',
            lines: const [(listingId: 'listing-1', packages: 2)],
            createdAt: DateTime.utc(2030, 1, 19),
          ),
        );
      await startMerchant(tester, api: api);
      await tester.tap(find.text('Orders'));
      await tester.pumpAndSettle();
      expect(find.text('2 × Synthetic chicken breast, 500 g'), findsOneWidget);
      expect(find.text('Pickup 2030-01-20 09:00 – 10:00'), findsOneWidget);

      await tester.tap(find.text('Mark ready'));
      await tester.pumpAndSettle();
      expect(api.fulfilled.single.$2, OrderStatus.ready);
      await tester.tap(find.text('Confirm collected'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Not yet'));
      await tester.pumpAndSettle();
      expect(api.fulfilled, hasLength(1));
      await tester.tap(find.text('Confirm collected'));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(FilledButton, 'Collected'));
      await tester.pumpAndSettle();
      expect(api.fulfilled.last.$2, OrderStatus.collected);
      expect(find.text('Collected'), findsOneWidget);
      expect(find.text('Confirm collected'), findsNothing);
    });

    testWidgets('orders beyond the first page stay reachable and named', (
      tester,
    ) async {
      final api = seeded()
        ..pageSize = 1
        ..orderList.addAll([
          for (final id in ['newest01', 'older002'])
            MerchantOrder(
              id: '$id-synthetic',
              pickupSlotId: 'slot-1',
              status: OrderStatus.placed,
              total: '9.60',
              lines: const [(listingId: 'listing-2', packages: 1)],
              createdAt: DateTime.utc(2030, 1, 19),
            ),
        ]);
      api.listingsByStore['store-1']!.add(syntheticListing(id: 'listing-2'));
      await startMerchant(tester, api: api);
      await tester.tap(find.text('Orders'));
      await tester.pumpAndSettle();
      expect(find.text('1 × Synthetic chicken breast, 500 g'), findsOneWidget);
      expect(find.text('Order older002 · RM 9.60'), findsNothing);
      await tester.tap(find.text('Show older orders'));
      await tester.pumpAndSettle();
      expect(find.text('Order older002 · RM 9.60'), findsOneWidget);
      expect(find.text('Show older orders'), findsNothing);
    });

    testWidgets('an unmatched ingredient is shown and saved as unknown', (
      tester,
    ) async {
      final api = seeded()
        ..productList.addAll(const [
          MerchantProduct(
            id: 'product-1',
            name: 'Synthetic rice',
            packageQuantity: '1000',
            packageUnit: PackageUnit.grams,
            active: true,
            listed: false,
          ),
          MerchantProduct(
            id: 'product-2',
            name: 'Synthetic milk',
            ingredientId: 'ingredient-7',
            packageQuantity: '1000',
            packageUnit: PackageUnit.milliliters,
            active: true,
            listed: false,
          ),
        ]);
      await startMerchant(tester, api: api);
      await tester.tap(find.text('Products'));
      await tester.pumpAndSettle();
      expect(find.textContaining('ingredient unknown'), findsOneWidget);
      for (final (name, shown, saved) in [
        ('Synthetic rice', 'Unknown. Meal suggestions', null),
        ('Synthetic milk', 'Matched to a PLATERA ingredient', 'ingredient-7'),
      ]) {
        await tester.tap(find.text(name));
        await tester.pumpAndSettle();
        expect(find.textContaining(shown), findsOneWidget);
        await tester.ensureVisible(find.text('Save product'));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Save product'));
        await tester.pumpAndSettle();
        expect(api.savedProducts.last.ingredientId, saved);
      }
    });

    testWidgets('every tab fits 320 px at 2x text', (tester) async {
      final api = seeded()
        ..productList.add(
          const MerchantProduct(
            id: 'product-1',
            name: 'Synthetic rice',
            packageQuantity: '1000',
            packageUnit: PackageUnit.grams,
            active: true,
            listed: false,
          ),
        )
        ..orderList.add(
          MerchantOrder(
            id: 'order-0001-synthetic',
            pickupSlotId: 'slot-1',
            status: OrderStatus.ready,
            total: '1234.50',
            lines: const [(listingId: 'listing-1', packages: 2)],
            createdAt: DateTime.utc(2030, 1, 19),
          ),
        );
      await startMerchant(tester, api: api);
      await tester.binding.setSurfaceSize(const Size(320, 720));
      tester.platformDispatcher.textScaleFactorTestValue = 2;
      addTearDown(tester.platformDispatcher.clearAllTestValues);
      await tester.pumpAndSettle();
      for (final icon in [
        Icons.inventory_2_outlined,
        Icons.schedule_outlined,
        Icons.receipt_long_outlined,
        Icons.category_outlined,
      ]) {
        final tab = find.descendant(
          of: find.byType(NavigationBar),
          matching: find.byIcon(icon),
        );
        await tester.tap(tab);
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull, reason: '$icon');
      }
      await tester.tap(find.text('Synthetic rice'));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull, reason: 'product form');
      Navigator.of(tester.element(find.byType(Form))).pop();
      await tester.pumpAndSettle();
      await tester.tap(find.byIcon(Icons.inventory_2_outlined).last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Synthetic chicken breast, 500 g'));
      await tester.pumpAndSettle();
      await scrollSheet(tester, find.text('Save label date'));
      expect(tester.takeException(), isNull, reason: 'label date');
    });

    testWidgets('listed products keep their identity fields', (tester) async {
      final api = seeded()
        ..productList.add(
          const MerchantProduct(
            id: 'product-1',
            name: 'Synthetic rice',
            packageQuantity: '1000',
            packageUnit: PackageUnit.grams,
            active: true,
            listed: true,
          ),
        );
      await startMerchant(tester, api: api);
      await tester.tap(find.text('Products'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Synthetic rice'));
      await tester.pumpAndSettle();
      final name = tester.widget<TextFormField>(
        find.widgetWithText(TextFormField, 'Product name'),
      );
      expect(name.enabled, isFalse);
      expect(
        find.textContaining('Dietary and allergen information: unknown'),
        findsOneWidget,
      );
    });
  });

  group('formatting', () {
    test('money is normalised and discounts must be below the original', () {
      expect(normalizeMoney('9'), '9.00');
      expect(normalizeMoney('9.5'), '9.50');
      expect(normalizeMoney('0'), isNull);
      expect(normalizeMoney('-1'), isNull);
      expect(normalizeMoney('1.234'), isNull);
      expect(discountedError('10', '10.00'), isNotNull);
      expect(discountedError('9.99', '10'), isNull);
    });

    test('times are Kuala Lumpur wall clock (UTC+8)', () {
      final instant = DateTime.utc(2030, 1, 20, 16, 30);
      expect(klDateTime(instant), '2030-01-21 00:30');
      final (date, time) = toKl(instant);
      expect(fromKl(date, time), instant);
    });

    test('owner listings parse the contract shape', () {
      final listing = MerchantListing.fromJson({
        'id': 'l',
        'storeId': 's',
        'productId': 'p',
        'name': 'Synthetic milk, 1 L',
        'originalPrice': '8.00',
        'discountedPrice': '5.00',
        'discountAmount': '3.00',
        'discountPercentage': '37.50',
        'expiresAt': '2030-01-20T12:00:00Z',
        'packageQuantity': '1000',
        'packageUnit': 'ML',
        'active': true,
        'moderation': 'HIDDEN',
        'eligibility': 'INACTIVE',
        'onHand': 4,
        'reserved': 1,
        'unreservedPackages': 3,
        'availablePackages': 0,
      });
      expect(listing.hidden, isTrue);
      expect(listing.unreserved, 3);
      expect(listing.packageUnit, PackageUnit.milliliters);
    });
  });
}
