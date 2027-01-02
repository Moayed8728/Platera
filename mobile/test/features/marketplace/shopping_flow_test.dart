import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/routing/app_router.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/marketplace/data/checkout_repository.dart';

import '../../support/fake_checkout.dart';
import '../../support/fakes.dart';

const chicken = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1';
const rice = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2';
const eggs = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1';

Future<ProviderContainer> openAt(
  WidgetTester tester,
  FakeCheckout server,
  String path,
) async {
  final container = await startApp(
    tester,
    tokens: MemoryTokenStore('restored-customer'),
    marketplace: server.catalog,
    checkout: server,
    fetchProfile: (_) async => const AccountProfile(
      id: '00000000-0000-4000-8000-000000000001',
      email: 'customer@example.invalid',
      role: UserRole.customer,
    ),
  );
  container.read(routerProvider).go(path);
  await tester.pumpAndSettle();
  return container;
}

Future<void> tapOn(WidgetTester tester, Finder finder) async {
  await tester.scrollUntilVisible(
    finder,
    120,
    scrollable: find
        .byWidgetPredicate(
          (widget) =>
              widget is Scrollable &&
              widget.axisDirection == AxisDirection.down,
        )
        .last,
  );
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Future<FakeCheckout> cartWith(List<CartItem> items) async {
  final server = FakeCheckout();
  await server.replaceCart(items);
  return server;
}

void main() {
  testWidgets('customer adds, picks a time, orders, then cancels', (
    tester,
  ) async {
    final server = FakeCheckout();
    await openAt(tester, server, '/customer/listings/$chicken');

    await tapOn(tester, find.byTooltip('More packages of Chicken breast'));
    await tapOn(tester, find.text('Add to cart'));
    expect(find.text('Chicken breast added to your cart'), findsOneWidget);
    await tester.tap(find.byTooltip('Shopping cart, 2 items'));
    await tester.pumpAndSettle();
    expect(find.text('From Taman Surplus Grocer'), findsOneWidget);
    expect(find.text('RM 24.00'), findsOneWidget);

    await tapOn(tester, find.text('Choose pickup time'));
    // 09:00 UTC is 17:00 in Kuala Lumpur.
    expect(find.text('17:00 – 18:00'), findsOneWidget);
    final place = find.widgetWithText(FilledButton, 'Place order');
    await tester.scrollUntilVisible(
      place,
      120,
      scrollable: find
          .byWidgetPredicate(
            (widget) =>
                widget is Scrollable &&
                widget.axisDirection == AxisDirection.down,
          )
          .last,
    );
    expect(tester.widget<FilledButton>(place).onPressed, isNull);
    await tester.drag(
      find
          .byWidgetPredicate(
            (widget) =>
                widget is Scrollable &&
                widget.axisDirection == AxisDirection.down,
          )
          .last,
      const Offset(0, 600),
    );
    await tester.pumpAndSettle();
    await tapOn(tester, find.text('17:00 – 18:00'));
    await tapOn(tester, find.text('Place order'));

    expect(find.text('Order placed'), findsOneWidget);
    expect(find.text('Order 00000001'), findsOneWidget);
    expect(
      find.textContaining('Tue 1 Jan 2030, 17:00 – 18:00'),
      findsOneWidget,
    );
    expect(find.text('2 × Chicken breast (500 g)'), findsOneWidget);
    expect(server.placed.single.total, '24.00');

    await tapOn(tester, find.text('Cancel order'));
    await tester.tap(find.text('Keep order'));
    await tester.pumpAndSettle();
    expect(server.placed.single.status, 'PLACED');
    await tapOn(tester, find.text('Cancel order'));
    await tester.tap(find.widgetWithText(FilledButton, 'Cancel order'));
    await tester.pumpAndSettle();
    expect(server.placed.single.status, 'CANCELLED');
    expect(find.text('Cancelled'), findsOneWidget);
    expect(find.text('Cancel order'), findsNothing);

    // Back leads to the order history inside the shell, with an empty cart.
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Cancelled · RM 24.00'), findsOneWidget);
    expect(find.byTooltip('Shopping cart, empty'), findsOneWidget);
  });

  testWidgets('a lost answer is retried with the same key: one order', (
    tester,
  ) async {
    final server = await cartWith([
      const CartItem(listingId: chicken, packages: 1),
    ]);
    server.loseAnswer = true;
    await openAt(tester, server, '/customer/checkout');
    await tapOn(tester, find.text('17:00 – 18:00'));
    await tapOn(tester, find.text('Place order'));

    await tester.scrollUntilVisible(
      find.text('We couldn\'t confirm your order'),
      -120,
      scrollable: find
          .byWidgetPredicate(
            (widget) =>
                widget is Scrollable &&
                widget.axisDirection == AxisDirection.down,
          )
          .last,
    );
    await tapOn(tester, find.text('Check my order again'));

    expect(find.text('Order placed'), findsOneWidget);
    expect(server.placed, hasLength(1));
    expect(server.keys, hasLength(2));
    expect(server.keys.toSet(), hasLength(1));
  });

  testWidgets('a price change at checkout needs the customer to accept it', (
    tester,
  ) async {
    final server = await cartWith([
      const CartItem(listingId: chicken, packages: 1),
    ]);
    await openAt(tester, server, '/customer/checkout');
    server.catalog.prices[chicken] = '13.00';
    await tapOn(tester, find.text('17:00 – 18:00'));
    await tapOn(tester, find.text('Place order'));
    expect(server.placed, isEmpty);

    await tester.scrollUntilVisible(
      find.text('Use current prices'),
      -120,
      scrollable: find
          .byWidgetPredicate(
            (widget) =>
                widget is Scrollable &&
                widget.axisDirection == AxisDirection.down,
          )
          .last,
    );
    await tester.tap(find.text('Use current prices'));
    await tester.pumpAndSettle();
    expect(server.placed, isEmpty);
    expect(find.text('RM 13.00'), findsOneWidget);
    await tapOn(tester, find.text('Place order'));
    expect(server.placed.single.total, '13.00');
  });

  testWidgets('pickup windows ending at or after expiry cannot be selected', (
    tester,
  ) async {
    final server = await cartWith([
      const CartItem(listingId: chicken, packages: 1),
    ]);
    server.catalog.expiry[chicken] = DateTime.utc(2030, 1, 2, 10);
    await openAt(tester, server, '/customer/checkout');
    expect(find.text('Wed 2 Jan 2030'), findsNothing);
    expect(find.text('17:00 – 18:00'), findsOneWidget);
  });

  testWidgets('a taken pickup time is cleared and nothing is ordered', (
    tester,
  ) async {
    final server = await cartWith([
      const CartItem(listingId: chicken, packages: 1),
    ]);
    server.rejectCheckout = 'PICKUP_UNAVAILABLE';
    await openAt(tester, server, '/customer/checkout');
    await tapOn(tester, find.text('17:00 – 18:00'));
    server.slots = [server.slots.last];
    await tapOn(tester, find.text('Place order'));
    expect(server.placed, isEmpty);
    expect(
      find.text('Choose a pickup time to place your order.'),
      findsOneWidget,
    );

    await tester.scrollUntilVisible(
      find.text('Order not placed'),
      -120,
      scrollable: find
          .byWidgetPredicate(
            (widget) =>
                widget is Scrollable &&
                widget.axisDirection == AxisDirection.down,
          )
          .last,
    );
    expect(find.text('Tue 1 Jan 2030'), findsNothing);
    await tapOn(tester, find.text('17:00 – 18:00'));
    await tapOn(tester, find.text('Place order'));
    expect(server.placed.single.pickupSlotId, 'slot-two-0002');
    expect(server.keys.toSet(), hasLength(2));
  });

  testWidgets('sold-out and reduced items are explained, then updated', (
    tester,
  ) async {
    final server = await cartWith([
      const CartItem(listingId: chicken, packages: 1),
      const CartItem(listingId: rice, packages: 5),
    ]);
    server.catalog.stock
      ..[chicken] = 0
      ..[rice] = 2;
    await openAt(tester, server, '/customer/cart');
    expect(find.text('Stock changed'), findsOneWidget);
    expect(find.text('No longer available'), findsOneWidget);
    expect(find.text('Only 2 left'), findsOneWidget);
    // The total shown before updating is the one updating gives.
    await tapOn(tester, find.text('Total after updating'));
    expect(find.text('RM 11.00'), findsOneWidget);
    await tester.drag(find.text('Total after updating'), const Offset(0, 1500));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Update cart'));
    await tester.pumpAndSettle();
    expect((await server.cart()).items.single.packages, 2);
    expect(find.text('Stock changed'), findsNothing);
    expect(find.text('RM 11.00'), findsOneWidget);
    await tapOn(tester, find.text('Remove'));
    expect(find.text('Your cart is empty'), findsOneWidget);
  });

  testWidgets('a changed price shows the new total before updating', (
    tester,
  ) async {
    final server = await cartWith([
      const CartItem(listingId: chicken, packages: 2),
    ]);
    final old = (await server.cart()).total;
    server.catalog.prices[chicken] = '9.80';
    await openAt(tester, server, '/customer/cart');
    expect(find.text('Prices changed'), findsOneWidget);
    expect(find.textContaining('Your cart total was RM $old'), findsOneWidget);
    expect(find.text('RM $old'), findsNothing);
    expect(find.text('Total after updating'), findsOneWidget);
    expect(find.text('RM 19.60'), findsOneWidget);
    await tester.tap(find.text('Update cart'));
    await tester.pumpAndSettle();
    expect(find.text('Total after updating'), findsNothing);
    expect(find.text('RM 19.60'), findsOneWidget);
    expect((await server.cart()).total, '19.60');
  });

  testWidgets('another store asks before the cart is replaced', (tester) async {
    final server = await cartWith([
      const CartItem(listingId: chicken, packages: 1),
    ]);
    await openAt(tester, server, '/customer/listings/$eggs');
    // The button stays busy behind the question, so nothing settles.
    Future<void> add() async {
      await tester.scrollUntilVisible(
        find.text('Add to cart'),
        120,
        scrollable: find
            .byWidgetPredicate(
              (widget) =>
                  widget is Scrollable &&
                  widget.axisDirection == AxisDirection.down,
            )
            .last,
      );
      await tester.ensureVisible(find.text('Add to cart'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Add to cart'));
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
    }

    await add();
    expect(find.text('Start a new cart?'), findsOneWidget);
    await tester.tap(find.text('Keep my cart'));
    await tester.pumpAndSettle();
    expect((await server.cart()).items.single.listingId, chicken);
    await add();
    await tester.tap(find.text('Start new cart'));
    await tester.pumpAndSettle();
    expect((await server.cart()).items.single.listingId, eggs);
  });

  testWidgets('destinations keep the cart; orders show current status', (
    tester,
  ) async {
    final server = FakeCheckout();
    final order = server.addOrder();
    await openAt(tester, server, '/customer');
    await tester.tap(find.text('Orders'));
    await tester.pumpAndSettle();
    expect(find.text('Placed · RM 12.00'), findsOneWidget);
    await tester.tap(find.text('Meals'));
    await tester.pumpAndSettle();
    expect(find.text('What are we cooking?'), findsOneWidget);
    server.setStatus(order.id, 'READY_FOR_PICKUP');
    await tester.tap(find.text('Orders').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Ready for pickup · RM 12.00'));
    await tester.pumpAndSettle();
    expect(find.text('Cancel order'), findsNothing);
    await tester.pageBack();
    await tester.pumpAndSettle();
    // The cart also opens from, and returns to, another destination.
    await tester.tap(find.byTooltip('Shopping cart, empty'));
    await tester.pumpAndSettle();
    expect(find.text('Your cart is empty'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Ready for pickup · RM 12.00'), findsOneWidget);
  });

  testWidgets('cancelling after the store moved on shows the real status', (
    tester,
  ) async {
    final server = FakeCheckout();
    final order = server.addOrder();
    await openAt(tester, server, '/customer/orders/${order.id}');
    server.setStatus(order.id, 'READY_FOR_PICKUP');
    await tapOn(tester, find.text('Cancel order'));
    await tester.tap(find.widgetWithText(FilledButton, 'Cancel order'));
    await tester.pumpAndSettle();
    expect(find.text('Ready for pickup'), findsOneWidget);
    expect(find.textContaining('already moved on'), findsOneWidget);
  });

  testWidgets('an unknown order is explained', (tester) async {
    await openAt(tester, FakeCheckout(), '/customer/orders/missing');
    expect(find.text('This order was not found.'), findsOneWidget);
  });

  for (final (width, scale) in [
    (320.0, 2.0),
    (360.0, 1.0),
    (600.0, 1.0),
    (600.0, 1.6),
  ]) {
    testWidgets('screens fit $width px at ${scale}x text', (tester) async {
      tester.view.devicePixelRatio = 1;
      tester.view.physicalSize = Size(width, 720);
      tester.platformDispatcher.textScaleFactorTestValue = scale;
      addTearDown(tester.view.reset);
      addTearDown(tester.platformDispatcher.clearAllTestValues);
      final server = await cartWith([
        const CartItem(listingId: chicken, packages: 2),
        const CartItem(listingId: rice, packages: 5),
      ]);
      final order = server.addOrder();
      final container = await openAt(tester, server, '/customer');
      for (final path in [
        '/customer/stores/11111111-1111-4111-8111-111111111111/listings',
        '/customer/listings/$chicken',
        '/customer/cart',
        '/customer/checkout',
        '/customer/meals',
        '/customer/meals/ready',
        '/customer/orders',
        '/customer/orders/${order.id}?placed=1',
        '/customer/profile',
      ]) {
        container.read(routerProvider).go(path);
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull, reason: path);
        final scrollable = find
            .byWidgetPredicate(
              (widget) =>
                  widget is Scrollable &&
                  widget.axisDirection == AxisDirection.down &&
                  // Text fields scroll too, but aren't the page.
                  widget.restorationId != 'editable',
            )
            .last;
        await tester.drag(scrollable, const Offset(0, -500));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull, reason: '$path scrolled');
      }
    });
  }
}
