import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/core/widgets/customer_navigation.dart';
import 'package:platera/core/widgets/shared_widgets.dart';
import 'package:platera/features/marketplace/data/marketplace_models.dart';
import 'package:platera/features/marketplace/data/marketplace_repository.dart';

import '../../support/fakes.dart';

const _storeId = '11111111-1111-4111-8111-111111111111';

/// Java's catalog, answering only when the test lets it.
class _Catalog implements HttpClientAdapter {
  final requests = <Uri>[];
  Completer<void>? hold;

  Iterable<Uri> to(String end) =>
      requests.where((request) => request.path.endsWith(end));

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? body,
    Future<void>? cancel,
  ) async {
    requests.add(options.uri);
    await hold?.future;
    final page = int.parse(options.uri.queryParameters['page'] ?? '0');
    final search = options.uri.queryParameters['q'] ?? 'any';
    final items = options.uri.path.endsWith('/stores')
        ? [
            {
              'id': _storeId,
              'name': 'Taman Surplus Grocer',
              'city': 'Johor Bahru',
            },
          ]
        : [
            {
              'id': 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
              'storeId': _storeId,
              'productId': 'cccccccc-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
              'name': 'Rice $search $page',
              'originalPrice': '8.50',
              'discountedPrice': '5.50',
              'expiresAt': '2030-01-01T00:00:00Z',
              'packageQuantity': '500',
              'packageUnit': 'G',
              'availablePackages': 7,
            },
          ];
    return ResponseBody.fromString(
      jsonEncode({'items': items, 'page': page, 'size': 1, 'total': 2}),
      200,
      headers: {
        Headers.contentTypeHeader: ['application/json'],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

const _customer = AccountProfile(
  id: '00000000-0000-4000-8000-000000000001',
  email: 'customer@example.invalid',
  role: UserRole.customer,
);

Future<_Catalog> _open(WidgetTester tester) async {
  final catalog = _Catalog();
  final client = Dio(BaseOptions(baseUrl: 'http://localhost'))
    ..httpClientAdapter = catalog;
  await startApp(
    tester,
    tokens: MemoryTokenStore('restored-customer'),
    fetchProfile: (_) async => _customer,
    marketplace: DioMarketplaceRepository(client),
  );
  return catalog;
}

void _tall(WidgetTester tester) {
  tester.view.devicePixelRatio = 1;
  tester.view.physicalSize = const Size(800, 1600);
  addTearDown(tester.view.reset);
}

void main() {
  test('a package size is written once', () {
    MarketplaceListing named(String name, [String quantity = '250']) =>
        MarketplaceListing(
          id: 'l',
          storeId: 's',
          productId: 'p',
          name: name,
          originalPrice: '2.00',
          discountedPrice: '1.00',
          expiresAt: DateTime.utc(2030),
          packageQuantity: quantity,
          packageUnit: 'G',
          availablePackages: 1,
        );
    expect(named('Broccoli · 250 g').nameWithPackage, 'Broccoli · 250 g');
    expect(named('Broccoli').nameWithPackage, 'Broccoli (250 g)');
    expect(named('Broccoli, 250 g').nameWithPackage, 'Broccoli, 250 g');
    expect(named('Chicken', '1000').nameWithPackage, 'Chicken (1 kg)');
    expect(named('Chicken', '1500').packageLabel, '1500 g');
  });

  testWidgets('home asks for stores and offers at the same time', (
    tester,
  ) async {
    _tall(tester);
    final catalog = _Catalog()..hold = Completer<void>();
    final container = await startApp(
      tester,
      marketplace: DioMarketplaceRepository(
        Dio(BaseOptions(baseUrl: 'http://localhost'))
          ..httpClientAdapter = catalog,
      ),
    );
    await container
        .read(sessionProvider.notifier)
        .signIn('synthetic-token', _customer);
    for (var i = 0; i < 5; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
    // Neither has been answered yet.
    expect(catalog.to('/stores'), hasLength(1));
    expect(catalog.to('/listings'), hasLength(1));

    catalog.hold!.complete();
    await tester.pumpAndSettle();
    expect(find.text('Rice any 0'), findsOneWidget);
  });

  testWidgets('store search waits for a pause and keeps the last results', (
    tester,
  ) async {
    _tall(tester);
    final catalog = await _open(tester);
    await tester.scrollUntilVisible(
      find.byType(StoreCard),
      200,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.ensureVisible(find.byType(StoreCard));
    await tester.pumpAndSettle();
    await tester.tap(find.byType(StoreCard));
    await tester.pumpAndSettle();
    expect(find.text('Rice any 0'), findsOneWidget);
    expect(find.text('500 g'), findsOneWidget);

    catalog.requests.clear();
    final hold = catalog.hold = Completer<void>();
    for (final text in ['c', 'ch', 'chi', 'chic']) {
      await tester.enterText(find.byType(TextField).first, text);
      await tester.pump(const Duration(milliseconds: 90));
    }
    expect(catalog.requests, isEmpty);
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pump(const Duration(milliseconds: 50));
    expect(catalog.requests.single.queryParameters['q'], 'chic');
    expect(find.text('Rice any 0'), findsOneWidget);
    expect(find.text('Rice any 0').hitTestable(), findsNothing);

    hold.complete();
    await tester.pumpAndSettle();
    expect(find.text('Rice chic 0'), findsOneWidget);
    expect(find.text('Rice any 0'), findsNothing);
  });

  for (final (size, rail) in [
    (const Size(1280, 800), true),
    (const Size(800, 1280), false),
    (const Size(412, 915), false),
  ]) {
    testWidgets('home fits ${size.width.toInt()} wide with large text', (
      tester,
    ) async {
      tester.view.devicePixelRatio = 1;
      tester.view.physicalSize = size;
      tester.platformDispatcher.textScaleFactorTestValue = 1.6;
      addTearDown(tester.view.reset);
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
      await _open(tester);
      expect(find.byType(NavigationRail), rail ? findsOneWidget : findsNothing);
      expect(
        find.byType(CustomerNavigationBar),
        rail ? findsNothing : findsOneWidget,
      );
      await tester.scrollUntilVisible(
        find.byType(StoreCard),
        200,
        scrollable: find
            .descendant(
              of: find.byKey(const ValueKey('page')),
              matching: find.byType(Scrollable),
            )
            .first,
      );
      expect(tester.takeException(), isNull);
      await tester.tap(find.text('Orders').last);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });
  }
}
