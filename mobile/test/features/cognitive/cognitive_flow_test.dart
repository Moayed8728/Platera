import 'dart:async';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/network/api_client.dart';
import 'package:platera/core/routing/app_router.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/cognitive/data/cognitive_fixtures.dart';
import 'package:platera/features/cognitive/data/cognitive_models.dart';
import 'package:platera/features/cognitive/data/cognitive_providers.dart';
import 'package:platera/features/cognitive/data/cognitive_repository.dart';
import 'package:platera/features/cognitive/data/photo_source.dart';
import 'package:platera/features/cognitive/recommendation.dart';
import 'package:platera/features/marketplace/data/checkout_repository.dart';

import '../../support/fake_checkout.dart';
import '../../support/fakes.dart';

const chicken = SyntheticCognitiveRepository.chickenListing;
const carrots = SyntheticCognitiveRepository.carrotListing;
const eggs = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1';

AccountProfile customer(String id) => AccountProfile(
  id: '00000000-0000-4000-8000-00000000000$id',
  email: 'customer$id@example.invalid',
  role: UserRole.customer,
);

/// Records requests and can fail or predict on demand.
class TestCognitive extends SyntheticCognitiveRepository {
  final requests = <MealRequest>[];
  final confirmed = <String>[];
  String? fail;
  Recognition? prediction;
  Completer<void>? hold;

  @override
  Future<RecommendationResponse> recommend(MealRequest request) async {
    requests.add(request);
    await hold?.future;
    if (fail case final code?) throw CognitiveFailure(code);
    return super.recommend(request);
  }

  @override
  Future<PantryPage> pantry({int page = 0, int size = 100}) async {
    if (fail case final code?) throw CognitiveFailure(code);
    return super.pantry(page: page, size: size);
  }

  @override
  Future<Recognition> recognize(Uint8List image, String mimeType) async =>
      prediction ?? await super.recognize(image, mimeType);

  @override
  Future<void> confirmRecognition(
    String recognitionId,
    PantryInput input,
  ) async => confirmed.add('$recognitionId ${input.ingredientId}');
}

/// Asks through the app's own Java client.
class ClientCognitive extends TestCognitive {
  late Dio client;

  @override
  Future<RecommendationResponse> recommend(MealRequest request) =>
      DioCognitiveRepository(client).recommend(request);
}

/// Java's answer once a session is revoked.
class RevokedSession implements HttpClientAdapter {
  final sent = <RequestOptions>[];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? body,
    Future<void>? cancel,
  ) async {
    sent.add(options);
    return ResponseBody.fromString(
      '{"code":"UNAUTHENTICATED"}',
      401,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

class FakePhotos implements PhotoSource {
  bool denied = false;

  @override
  Future<Uint8List?> take({required bool camera}) async {
    if (denied) throw const PhotoDenied();
    return Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xE0, 0, 0, 0, 0]);
  }
}

Future<ProviderContainer> openAt(
  WidgetTester tester,
  String path, {
  TestCognitive? cognitive,
  FakeCheckout? server,
  List<Override> extra = const [],
}) async {
  final checkout = server ?? FakeCheckout();
  final assistant = cognitive ?? TestCognitive();
  checkout.quotes = assistant.quotes;
  final container = await startApp(
    tester,
    tokens: MemoryTokenStore('restored-customer'),
    marketplace: checkout.catalog,
    checkout: checkout,
    cognitive: assistant,
    extra: extra,
    fetchProfile: (_) async => customer('1'),
  );
  container.read(routerProvider).go(path);
  await tester.pumpAndSettle();
  return container;
}

Finder get _page => find
    .byWidgetPredicate(
      (widget) =>
          widget is Scrollable &&
          widget.axisDirection == AxisDirection.down &&
          // Text fields scroll too, but aren't the page.
          widget.restorationId != 'editable',
    )
    .last;

Future<void> tapOn(WidgetTester tester, Finder finder) async {
  if (finder.evaluate().isEmpty) {
    await tester.drag(_page, const Offset(0, 5000));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(finder, 120, scrollable: _page);
  }
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Future<void> ask(WidgetTester tester, String text) async {
  await tester.drag(_page, const Offset(0, 5000));
  await tester.pumpAndSettle();
  await tester.enterText(find.byType(TextField).first, text);
  await tapOn(tester, find.text('Find meals'));
}

/// From a request to the review of its first basket.
Future<void> reviewBasket(WidgetTester tester) async {
  await ask(tester, 'RM20 for 2');
  await tapOn(tester, find.text('Review basket').first);
}

Future<FakeCheckout> cartWith(String listing) async {
  final server = FakeCheckout();
  await server.replaceCart([CartItem(listingId: listing, packages: 1)]);
  return server;
}

void main() {
  group('assistant', () {
    testWidgets('shows Java\'s matches, details and remaining budget', (
      tester,
    ) async {
      await openAt(tester, '/customer/meals');
      await ask(tester, 'RM20 for 2');
      expect(find.text('2 matches for RM 20.00 for 2'), findsOneWidget);
      expect(find.text('Chicken and carrot skillet'), findsOneWidget);
      expect(find.text('RM 5.50 left of RM 20.00'), findsOneWidget);
      await tapOn(tester, find.text('Why this meal?').first);
      expect(find.textContaining('Synthetic sample:'), findsOneWidget);
      expect(find.text('1 × Chicken breast'), findsOneWidget);
      await tapOn(tester, find.text('Ingredients'));
      expect(find.text('300 g'), findsOneWidget);
    });

    testWidgets('selected allergies always reach Java', (tester) async {
      final cognitive = TestCognitive();
      await openAt(tester, '/customer/meals', cognitive: cognitive);
      await tester.enterText(find.byType(TextField).first, 'dinner for two');
      await tapOn(tester, find.text('Budget and needs'));
      await tapOn(tester, find.text('Peanuts'));
      // Deleting the words but leaving the chip selected must not drop it.
      await ask(tester, 'RM20 for 2');
      expect(cognitive.requests.single.text, 'RM20 for 2; allergic to peanuts');
      expect(find.text('PLATERA needs a clearer request'), findsOneWidget);
      expect(find.text('Try a what-if'), findsNothing);
      expect(find.text('Review basket'), findsNothing);
    });

    testWidgets('pantry amounts are dropped only when the customer says so', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      await cognitive.addPantry(
        const PantryInput(
          ingredientId: SyntheticCognitiveRepository.rice,
          quantity: '500',
          unit: 'G',
        ),
        'seed',
      );
      await openAt(tester, '/customer/meals', cognitive: cognitive);
      await tapOn(tester, find.text('Budget and needs'));
      await tapOn(tester, find.text('Use my pantry'));
      await ask(tester, 'RM20 for 2');
      expect(cognitive.requests.single.pantry.single.quantity, '500');
      await tapOn(tester, find.text('Search without my pantry'));
      expect(cognitive.requests.last.pantry, isEmpty);
      expect(find.textContaining('2 matches'), findsOneWidget);
    });

    testWidgets('an infeasible request can try a what-if, then apply it', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      await openAt(tester, '/customer/meals', cognitive: cognitive);
      await ask(tester, 'RM5 for 2');
      expect(find.text('Nothing fits RM 5.00 for 2'), findsOneWidget);
      await tapOn(tester, find.text('Try a what-if'));
      await tapOn(tester, find.text('RM15'));
      await tapOn(tester, find.text('Check this change'));
      expect(cognitive.requests.last.text, 'RM15.00 for 2');
      expect(find.text('No match'), findsOneWidget);
      await tapOn(tester, find.text('Use RM 15.00 for 2'));
      expect(find.text('1 match for RM 15.00 for 2'), findsOneWidget);
    });

    testWidgets('matches disappear once the request behind them changes', (
      tester,
    ) async {
      await openAt(tester, '/customer/meals');
      await ask(tester, 'RM20 for 2');
      expect(find.text('Review basket'), findsWidgets);
      // An allergy added now was never checked against these matches.
      await tapOn(tester, find.text('Budget and needs'));
      await tapOn(tester, find.text('Peanuts'));
      expect(find.text('Review basket'), findsNothing);
      await tester.drag(_page, const Offset(0, -5000));
      await tester.pumpAndSettle();
      expect(find.text('Your request changed'), findsOneWidget);
      await tapOn(tester, find.text('Peanuts'));
      expect(find.text('Your request changed'), findsNothing);
      await tester.drag(_page, const Offset(0, 5000));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).first, 'RM5 for 2');
      await tester.pumpAndSettle();
      expect(find.text('Review basket'), findsNothing);
    });

    testWidgets('an outage is explained and can be retried', (tester) async {
      final cognitive = TestCognitive()..fail = 'COGNITIVE_UNAVAILABLE';
      await openAt(tester, '/customer/meals', cognitive: cognitive);
      await ask(tester, 'RM20 for 2');
      expect(find.textContaining('Shopping still works'), findsOneWidget);
      cognitive.fail = null;
      await tapOn(tester, find.text('Try again'));
      expect(find.textContaining('2 matches'), findsOneWidget);
    });

    testWidgets('a late answer never reaches the next customer', (
      tester,
    ) async {
      final cognitive = TestCognitive()..hold = Completer<void>();
      final container = await openAt(
        tester,
        '/customer/meals',
        cognitive: cognitive,
      );
      await tester.enterText(find.byType(TextField).first, 'RM20 for 2');
      await tester.tap(find.text('Find meals'));
      await tester.pump();
      await container.read(sessionProvider.notifier).signOut();
      await container
          .read(sessionProvider.notifier)
          .signIn('other', customer('2'));
      cognitive.hold!.complete();
      await tester.pumpAndSettle();
      expect(container.read(assistantProvider).answer, isNull);
      expect(find.textContaining('2 matches'), findsNothing);
    });
  });

  testWidgets('a revoked session returns to sign-in and forgets the request', (
    tester,
  ) async {
    final cognitive = ClientCognitive();
    final container = await openAt(
      tester,
      '/customer/meals',
      cognitive: cognitive,
    );
    final java = RevokedSession();
    cognitive.client = container.read(apiClientProvider)
      ..httpClientAdapter = java;
    await ask(tester, 'RM20 for 2');
    expect(
      java.sent.single.headers['Authorization'],
      'Bearer restored-customer',
    );
    expect(container.read(sessionProvider).status, SessionStatus.signedOut);
    expect(await container.read(tokenStoreProvider).read(), isNull);
    expect(find.text('Welcome back'), findsOneWidget);
    expect(find.text('RM20 for 2'), findsNothing);
    expect(container.read(assistantProvider).answer, isNull);
  });

  testWidgets('the suggested prompts can be previewed', (tester) async {
    await openAt(tester, '/customer/meals');
    await tapOn(tester, find.text('Dinner for two, RM20'));
    expect(find.text('2 matches for RM 20.00 for 2'), findsOneWidget);
    await tapOn(tester, find.text('Lunch for one under RM10'));
    expect(find.text('Nothing fits RM 10.00 for 1'), findsOneWidget);
  });

  testWidgets('shortcuts stay reachable by screen readers after going back', (
    tester,
  ) async {
    final semantics = tester.ensureSemantics();
    await openAt(tester, '/customer/meals');
    for (final (label, title) in [
      ('Pantry', 'My pantry'),
      ('Scan', 'Scan an ingredient'),
      ('Meal plan', 'Plan meals'),
    ]) {
      final shortcut = find.bySemanticsLabel(RegExp('^$label'));
      expect(shortcut, findsOneWidget, reason: label);
      await tapOn(tester, shortcut);
      expect(find.text(title), findsOneWidget);
      await tester.tap(find.byTooltip('Back'));
      await tester.pumpAndSettle();
    }
    semantics.dispose();
  });

  group('basket', () {
    testWidgets('is confirmed by its quote, then checkout continues', (
      tester,
    ) async {
      final server = FakeCheckout();
      await openAt(tester, '/customer/meals', server: server);
      await reviewBasket(tester);
      expect(server.confirmed, isEmpty);
      expect(find.text('RM 14.50'), findsOneWidget);
      await tapOn(tester, find.text('Add basket to cart'));
      expect(server.confirmed, hasLength(1));
      expect(find.text('Your cart'), findsOneWidget);
      await tapOn(tester, find.text('Choose pickup time'));
      expect(find.text('17:00 – 18:00'), findsOneWidget);
    });

    testWidgets('an order from a match keeps its terms and can be cancelled', (
      tester,
    ) async {
      final server = FakeCheckout();
      final container = await openAt(tester, '/customer/meals', server: server);
      await reviewBasket(tester);
      await tapOn(tester, find.text('Add basket to cart'));
      await tapOn(tester, find.text('Choose pickup time'));
      await tapOn(tester, find.text('17:00 – 18:00'));
      await tapOn(tester, find.text('Place order'));
      expect(find.text('Order placed'), findsOneWidget);
      final placed = server.placed.single;
      expect(placed.items.map((item) => item.listingId), [chicken, carrots]);

      // Later prices, matches and carts never reach a confirmed order.
      server.catalog.prices[carrots] = '3.00';
      container.read(routerProvider).go('/customer/meals');
      await tester.pumpAndSettle();
      await reviewBasket(tester);
      expect(server.placed.single, same(placed));

      container.read(routerProvider).go('/customer/orders');
      await tester.pumpAndSettle();
      await tapOn(tester, find.textContaining('RM 14.50'));
      expect(find.text('1 × Carrots (500 G)'), findsOneWidget);
      await tapOn(tester, find.text('Cancel order'));
      await tester.tap(find.widgetWithText(FilledButton, 'Cancel order'));
      await tester.pumpAndSettle();
      expect(server.placed.single.status, 'CANCELLED');
      expect(server.placed.single.total, '14.50');
    });

    for (final (name, listing) in [('same', chicken), ('another', eggs)]) {
      testWidgets('replaces a cart from $name store only once confirmed', (
        tester,
      ) async {
        final server = await cartWith(listing);
        await openAt(tester, '/customer/meals', server: server);
        await reviewBasket(tester);
        expect(find.text('This replaces your cart'), findsOneWidget);
        await tapOn(tester, find.text('Replace cart with basket'));
        await tester.tap(find.text('Keep my cart'));
        await tester.pumpAndSettle();
        expect(server.confirmed, isEmpty);
        expect((await server.cart()).items.single.listingId, listing);
        await tapOn(tester, find.text('Replace cart with basket'));
        await tester.tap(find.widgetWithText(FilledButton, 'Replace cart'));
        await tester.pumpAndSettle();
        final cart = await server.cart();
        expect(cart.items.map((item) => item.listingId), [chicken, carrots]);
      });
    }

    testWidgets('offsetting price changes and sold-out items need a fresh '
        'match', (tester) async {
      final server = FakeCheckout();
      server.catalog.prices[chicken] = '12.50';
      server.catalog.prices[carrots] = '2.00';
      final container = await openAt(tester, '/customer/meals', server: server);
      await reviewBasket(tester);
      expect(find.text('Prices changed'), findsOneWidget);
      expect(find.text('Add basket to cart'), findsNothing);
      await tapOn(tester, find.text('Get a fresh match'));
      expect(find.textContaining('2 matches'), findsOneWidget);

      server.catalog.stock[carrots] = 0;
      container.read(routerProvider).go('/customer/meals');
      await tester.pumpAndSettle();
      await reviewBasket(tester);
      expect(find.text('This basket can\'t be bought now'), findsOneWidget);
      expect(find.text('Add basket to cart'), findsNothing);
    });

    testWidgets('a change after the review leaves the cart alone', (
      tester,
    ) async {
      final server = FakeCheckout();
      await openAt(tester, '/customer/meals', server: server);
      await reviewBasket(tester);
      server.catalog.prices[chicken] = '13.00';
      await tapOn(tester, find.text('Add basket to cart'));
      expect((await server.cart()).items, isEmpty);
      await tester.drag(_page, const Offset(0, 5000));
      await tester.pumpAndSettle();
      expect(find.text('Nothing was added'), findsOneWidget);
      expect(find.text('RM 15.50'), findsOneWidget);
      expect(find.text('Add basket to cart'), findsNothing);
    });

    testWidgets('an expired quote offers a fresh match', (tester) async {
      final server = FakeCheckout();
      final cognitive = TestCognitive();
      await openAt(
        tester,
        '/customer/meals',
        server: server,
        cognitive: cognitive,
      );
      await reviewBasket(tester);
      cognitive.quotes.clear();
      await tapOn(tester, find.text('Add basket to cart'));
      expect(find.text('This match has expired'), findsOneWidget);
      await tapOn(tester, find.text('Get a fresh match'));
      expect(cognitive.requests, hasLength(2));
      expect((await server.cart()).items, isEmpty);
    });

    testWidgets('a lost answer is settled from the saved cart', (tester) async {
      final server = FakeCheckout()..loseConfirmation = true;
      await openAt(tester, '/customer/meals', server: server);
      await reviewBasket(tester);
      await tapOn(tester, find.text('Add basket to cart'));
      expect(server.confirmed, hasLength(1));
      expect(find.text('Your cart'), findsOneWidget);
    });
  });

  group('pantry', () {
    testWidgets('adds, edits, uses and removes through Java', (tester) async {
      final cognitive = TestCognitive();
      await openAt(tester, '/customer/meals/pantry', cognitive: cognitive);
      expect(find.text('Nothing here yet'), findsOneWidget);
      await tapOn(tester, find.text('Add ingredient'));
      await tester.tap(find.text('Choose an ingredient'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).last, 'rice');
      await tester.pumpAndSettle();
      await tester.tap(find.text('Jasmine rice'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).last, '500');
      await tester.pumpAndSettle();
      await tester.tap(find.text('Confirm and save'));
      await tester.pumpAndSettle();
      expect(cognitive.entries.single.quantity, '500');
      expect(find.text('No date. Check it before you use it.'), findsOneWidget);

      await tapOn(tester, find.text('I used some'));
      await tester.enterText(find.byType(TextField).last, '600');
      await tester.pumpAndSettle();
      expect(find.text('That is more than you have'), findsOneWidget);
      await tester.enterText(find.byType(TextField).last, '120.5');
      await tester.pumpAndSettle();
      await tester.tap(find.text('Confirm used'));
      await tester.pumpAndSettle();
      expect(cognitive.entries.single.quantity, '379.5');

      await tapOn(tester, find.text('Remove'));
      await tester.tap(find.widgetWithText(FilledButton, 'Remove'));
      await tester.pumpAndSettle();
      expect(cognitive.entries, isEmpty);
    });

    testWidgets('a change on another device is never overwritten', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      const rice = PantryInput(
        ingredientId: SyntheticCognitiveRepository.rice,
        quantity: '500',
        unit: 'G',
      );
      await cognitive.addPantry(rice, 'seed');
      await openAt(tester, '/customer/meals/pantry', cognitive: cognitive);
      await tapOn(tester, find.text('Edit'));
      await cognitive.correctPantry(
        cognitive.entries.single,
        const PantryInput(
          ingredientId: SyntheticCognitiveRepository.rice,
          quantity: '100',
          unit: 'G',
        ),
      );
      await tester.enterText(find.byType(TextField).last, '400');
      await tester.pumpAndSettle();
      await tester.tap(find.text('Confirm and save'));
      await tester.pumpAndSettle();
      expect(find.textContaining('nothing was saved'), findsOneWidget);
      expect(cognitive.entries.single.quantity, '100');
    });

    testWidgets('says plainly when Java has no pantry yet', (tester) async {
      final cognitive = TestCognitive()..fail = CognitiveFailure.notProvided;
      await openAt(tester, '/customer/meals/pantry', cognitive: cognitive);
      expect(find.text('Your pantry isn\'t switched on yet'), findsOneWidget);
      expect(find.text('Add ingredient'), findsNothing);
    });
  });

  group('camera', () {
    testWidgets('denied access and withheld recognition lead to manual entry', (
      tester,
    ) async {
      final photos = FakePhotos()..denied = true;
      final cognitive = TestCognitive();
      await openAt(
        tester,
        '/customer/meals/camera',
        cognitive: cognitive,
        extra: [photoSourceProvider.overrideWithValue(photos)],
      );
      await tapOn(tester, find.text('Take photo'));
      expect(find.textContaining('can\'t use the camera'), findsOneWidget);
      photos.denied = false;
      await tester.drag(_page, const Offset(0, 5000));
      await tapOn(tester, find.text('Take photo'));
      await tapOn(tester, find.text('Identify'));
      expect(find.text('Photo recognition is off'), findsOneWidget);
      expect(cognitive.entries, isEmpty);
      await tapOn(tester, find.text('Enter it myself'));
      expect(find.text('Add to pantry'), findsOneWidget);
    });

    testWidgets('a prediction is saved only with a confirmed amount', (
      tester,
    ) async {
      final cognitive = TestCognitive()
        ..prediction = const Recognition(
          id: 'photo-1',
          confidence: .91,
          label: 'Carrots',
          ingredientId: SyntheticCognitiveRepository.carrots,
        );
      await openAt(
        tester,
        '/customer/meals/camera',
        cognitive: cognitive,
        extra: [photoSourceProvider.overrideWithValue(FakePhotos())],
      );
      await tapOn(tester, find.text('Take photo'));
      await tapOn(tester, find.text('Identify'));
      expect(find.text('Is this carrots?'), findsOneWidget);
      expect(find.textContaining('91% confident'), findsOneWidget);
      await tapOn(tester, find.text('Yes, add amount'));
      final save = find.widgetWithText(FilledButton, 'Confirm and save');
      expect(tester.widget<FilledButton>(save).onPressed, isNull);
      expect(cognitive.entries, isEmpty);
      await tester.enterText(find.byType(TextField).last, '200');
      await tester.pumpAndSettle();
      await tester.tap(save);
      await tester.pumpAndSettle();
      expect(cognitive.confirmed.single, startsWith('photo-1'));
      expect(cognitive.entries.single.fromCamera, isTrue);
    });

    testWidgets('an unknown photo is not given a name', (tester) async {
      final cognitive = TestCognitive()
        ..prediction = const Recognition(id: 'photo-2', confidence: .2);
      await openAt(
        tester,
        '/customer/meals/camera',
        cognitive: cognitive,
        extra: [photoSourceProvider.overrideWithValue(FakePhotos())],
      );
      await tapOn(tester, find.text('Choose photo'));
      await tapOn(tester, find.text('Identify'));
      expect(find.text('PLATERA doesn\'t recognise this'), findsOneWidget);
      expect(find.text('Yes, add amount'), findsNothing);
    });
  });

  group('plan', () {
    Future<ProviderContainer> savedPlan(
      WidgetTester tester,
      TestCognitive cognitive,
      FakeCheckout server,
    ) async {
      final container = await openAt(
        tester,
        '/customer/meals/planner',
        cognitive: cognitive,
        server: server,
      );
      await tapOn(tester, find.text('RM40'));
      expect(
        find.text('Say whether anyone has an allergy.', skipOffstage: false),
        findsAny,
      );
      await tapOn(tester, find.text('No'));
      await tapOn(tester, find.byType(Checkbox));
      await tapOn(tester, find.text('Create my plan'));
      expect(find.text('2 days for 2'), findsOneWidget);
      expect(find.text('RM 20.00 in total · RM 20.00 left'), findsOneWidget);
      await tapOn(tester, find.text('Save this plan'));
      return container;
    }

    testWidgets('repairs are compared and never applied silently', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      final server = await cartWith(eggs);
      final container = await savedPlan(tester, cognitive, server);
      final savedId = container.read(planProvider)!.saved!.id;
      cognitive.changeOnFirstCheck = true;

      await tapOn(tester, find.text('Check for changes'));
      expect(find.text('Your plan needs a change'), findsOneWidget);
      expect(find.textContaining('sold out'), findsOneWidget);
      expect(find.text('−RM 2.50'), findsOneWidget);
      expect(find.text('1 × Carrots'), findsOneWidget);
      expect(
        find.text(
          'Day 1: Chicken and carrot skillet becomes Chicken fried rice',
        ),
        findsOneWidget,
      );
      await tapOn(tester, find.text('Keep my current plan'));
      expect(container.read(planProvider)!.saved!.id, savedId);

      cognitive.changeOnFirstCheck = true;
      await tapOn(tester, find.text('Check for changes'));
      await tapOn(tester, find.text('Accept new plan'));
      expect(container.read(planProvider)!.saved!.total, '17.50');
      expect((await server.cart()).items.single.listingId, eggs);
      expect(server.confirmed, isEmpty);
    });

    testWidgets('an impossible what-if explains the blocker', (tester) async {
      final container = await savedPlan(
        tester,
        TestCognitive(),
        FakeCheckout(),
      );
      await tapOn(tester, find.text('What if?'));
      await tester.enterText(find.byType(TextField).last, '10');
      await tester.pumpAndSettle();
      await tester.tap(find.text('Check this change'));
      await tester.pumpAndSettle();
      expect(find.text('That change doesn\'t work'), findsOneWidget);
      expect(find.textContaining('no longer fits the budget'), findsOneWidget);
      expect(container.read(planProvider)!.saved!.budget, '40.00');
    });
  });

  group('personalization', () {
    testWidgets('feedback needs consent and is sent once', (tester) async {
      final cognitive = TestCognitive();
      final container = await openAt(
        tester,
        '/customer/meals',
        cognitive: cognitive,
      );
      await ask(tester, 'RM20 for 2');
      await tapOn(tester, find.text('Why this meal?').first);
      await tapOn(tester, find.text('Yes'));
      expect(cognitive.feedback, isEmpty);
      await tapOn(tester, find.text('Personalization settings'));
      await tapOn(tester, find.text('Learn from my feedback'));
      expect(find.text('On. Nothing learned yet.'), findsOneWidget);
      container.read(routerProvider).pop();
      await tester.pumpAndSettle();
      await tapOn(tester, find.text('Yes'));
      final no = find.widgetWithText(ChoiceChip, 'No');
      expect(tester.widget<ChoiceChip>(no).onSelected, isNull);
      expect(cognitive.feedback, [FeedbackEvent.accept]);
    });

    testWidgets('turning it off deletes what was learned after confirming', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      await cognitive.setPersonalization(
        await cognitive.personalization(),
        enabled: true,
      );
      await openAt(
        tester,
        '/customer/meals/personalization',
        cognitive: cognitive,
      );
      await tapOn(tester, find.text('Learn from my feedback'));
      await tester.tap(find.text('Keep it on'));
      await tester.pumpAndSettle();
      expect((await cognitive.personalization()).enabled, isTrue);
      await tapOn(tester, find.text('Learn from my feedback'));
      await tester.tap(find.text('Turn off and delete'));
      await tester.pumpAndSettle();
      expect((await cognitive.personalization()).enabled, isFalse);
    });
  });

  for (final (width, scale) in [(320.0, 2.0), (360.0, 1.0), (800.0, 1.3)]) {
    testWidgets('screens fit $width px at ${scale}x text', (tester) async {
      tester.view.devicePixelRatio = 1;
      tester.view.physicalSize = Size(width, 720);
      tester.platformDispatcher.textScaleFactorTestValue = scale;
      addTearDown(tester.view.reset);
      addTearDown(tester.platformDispatcher.clearAllTestValues);
      final cognitive = TestCognitive();
      await cognitive.addPantry(
        const PantryInput(
          ingredientId: SyntheticCognitiveRepository.rice,
          quantity: '500',
          unit: 'G',
        ),
        'seed',
      );
      final server = await cartWith(chicken);
      final container = await openAt(
        tester,
        '/customer/meals',
        cognitive: cognitive,
        server: server,
      );
      final request = MealRequest('RM20 for 2');
      final answer = await cognitive.recommend(request);
      container.read(assistantProvider.notifier).apply(request, answer);
      container.read(basketRequestProvider.notifier).open((
        basket: answer.results.first.basket,
        quote: answer.results.first.quote,
        budget: '20.00',
        source: request,
      ));
      final plans = container.read(planProvider.notifier);
      await plans.create(
        const PlanRequest(days: 3, servings: 2, budget: '40.00'),
        await cognitive.planSnapshot(),
      );
      final proposal = container.read(planProvider)!.result;
      await plans.confirm(proposal.drafts.single, proposal, 'layout');
      // Opening the saved plan then shows the before-and-after view.
      cognitive.changeOnFirstCheck = true;

      for (final path in [
        '',
        '/result/0',
        '/what-if',
        '/basket',
        '/pantry',
        '/camera',
        '/planner',
        '/plan',
        '/personalization',
      ]) {
        container.read(routerProvider).go('/customer/meals$path');
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull, reason: path);
        for (var i = 0; i < 6; i++) {
          await tester.drag(_page, const Offset(0, -500));
          await tester.pumpAndSettle();
          expect(tester.takeException(), isNull, reason: '$path scrolled');
        }
      }
    });
  }
}
