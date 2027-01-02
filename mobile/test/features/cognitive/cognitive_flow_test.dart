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
  RecommendationResponse? answer;
  Completer<void>? hold;

  @override
  Future<RecommendationResponse> recommend(MealRequest request) async {
    requests.add(request);
    await hold?.future;
    if (fail case final code?) throw CognitiveFailure(code);
    return answer ?? await super.recommend(request);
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

  /// Capability and key of every create request.
  final creates = <(String, String)>[];
  bool loseAdd = false;

  @override
  Future<void> addPantry(
    PantryInput input,
    String capability,
    String idempotencyKey,
  ) async {
    creates.add((capability, idempotencyKey));
    await super.addPantry(input, capability, idempotencyKey);
    if (loseAdd) {
      loseAdd = false;
      throw const CognitiveFailure(CognitiveFailure.network);
    }
  }

  final changes = <PlanChange>[];

  @override
  Future<PlanResult> planAlternatives(
    PlanRef plan,
    String snapshotId,
    PlanChange change,
  ) {
    changes.add(change);
    return super.planAlternatives(
      plan,
      snapshotId,
      otherDayMoves
          ? PlanChange.recipe(2, SyntheticCognitiveRepository.skillet)
          : change,
    );
  }

  /// Like the service today: another meal on one day can move another day.
  bool otherDayMoves = false;

  /// An item at home, with a date and storage the customer confirmed.
  Future<void> own(
    String ingredient,
    String quantity, {
    bool stored = true,
  }) async {
    final until = DateTime.now().add(const Duration(days: 9));
    await super.addPantry(
      PantryInput(
        ingredientId: ingredient,
        quantity: quantity,
        unit: 'G',
        expiresAt: stored ? until : null,
        storageUntil: stored ? until : null,
      ),
      await pantryCapability(),
      'seed',
    );
  }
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
      expect(find.text('No meal can be checked yet'), findsOneWidget);
      expect(find.text('Try a what-if'), findsNothing);
      expect(find.text('Review basket'), findsNothing);
      await tapOn(tester, find.text('Browse offers'));
      expect(find.text('Pickup stores'), findsOneWidget);
    });

    testWidgets('only confirmed pantry amounts are sent, added up', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      await cognitive.own(SyntheticCognitiveRepository.rice, '200.5');
      await cognitive.own(SyntheticCognitiveRepository.rice, '100');
      await cognitive.own(
        SyntheticCognitiveRepository.chicken,
        '900',
        stored: false,
      );
      await openAt(tester, '/customer/meals', cognitive: cognitive);
      await tapOn(tester, find.text('Budget and needs'));
      await tapOn(tester, find.text('Use my pantry'));
      expect(find.textContaining('2 of 3 items'), findsOneWidget);
      await ask(tester, 'RM20 for 2');
      expect(cognitive.requests.single.pantry.single.quantity, '300.5');
      // The rice at home makes the rice meal cheaper: only chicken is bought.
      expect(find.text('RM 12.00'), findsOneWidget);
      await tapOn(tester, find.text('Why this meal?').last);
      await tapOn(tester, find.text('Ingredients'));
      expect(find.textContaining('from your pantry'), findsOneWidget);
    });

    testWidgets('a pantry that changed is dropped only by choice', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      await cognitive.own(SyntheticCognitiveRepository.rice, '500');
      final container = await openAt(
        tester,
        '/customer/meals',
        cognitive: cognitive,
      );
      final request = MealRequest(
        'RM20 for 2',
        pantry: pantryAmounts(cognitive.entries, DateTime.now()),
      );
      cognitive.entries.clear();
      await container.read(assistantProvider.notifier).ask(request);
      await tester.pumpAndSettle();
      expect(find.text('Your pantry couldn\'t be used'), findsOneWidget);
      await tapOn(tester, find.text('Search without my pantry'));
      expect(cognitive.requests.last.pantry, isEmpty);
      expect(find.textContaining('2 matches'), findsOneWidget);
    });

    testWidgets('nothing is sent when no pantry item can be counted', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      await cognitive.own(
        SyntheticCognitiveRepository.rice,
        '500',
        stored: false,
      );
      await openAt(tester, '/customer/meals', cognitive: cognitive);
      await tapOn(tester, find.text('Budget and needs'));
      await tapOn(tester, find.text('Use my pantry'));
      await ask(tester, 'RM20 for 2');
      expect(cognitive.requests, isEmpty);
      expect(find.textContaining('so nothing was sent'), findsOneWidget);
    });

    testWidgets('a pantry that covers the meal leaves nothing to buy', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      await cognitive.own(SyntheticCognitiveRepository.chicken, '900');
      await cognitive.own(SyntheticCognitiveRepository.carrots, '900');
      await openAt(tester, '/customer/meals', cognitive: cognitive);
      await tapOn(tester, find.text('Budget and needs'));
      await tapOn(tester, find.text('Use my pantry'));
      await ask(tester, 'RM20 for 2');
      expect(find.text('Nothing to buy'), findsOneWidget);
      expect(find.text('Review basket'), findsNothing);
    });

    testWidgets('chosen ingredients are written with their exact names', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      await openAt(tester, '/customer/meals', cognitive: cognitive);
      await tapOn(tester, find.text('Budget and needs'));
      expect(find.textContaining('Set a budget first'), findsOneWidget);
      await tapOn(tester, find.text('RM20'));
      await tapOn(tester, find.text('Add'));
      await tester.tap(find.text('Carrots'));
      await tester.pumpAndSettle();
      await tapOn(tester, find.text('Leave out'));
      await tapOn(tester, find.text('Find meals'));
      expect(cognitive.requests.single.text, 'RM20 for 2 without carrots');
      expect(find.text('Chicken fried rice'), findsOneWidget);
      expect(find.text('Chicken and carrot skillet'), findsNothing);
    });

    for (final (text, title, button) in [
      (
        'Plan meals for three days.',
        'That\'s one for the meal planner',
        'Plan meals',
      ),
      (
        'Recommend affordable meals without seafood.',
        'No meal can be checked yet',
        null,
      ),
      (
        'Use ingredients already in my pantry.',
        'Your pantry needs a budget too',
        null,
      ),
      (
        'What can I cook using rice and eggs?',
        'PLATERA needs a clearer request',
        null,
      ),
    ]) {
      testWidgets('answers "$text" without a guess', (tester) async {
        await openAt(tester, '/customer/meals');
        await ask(tester, text);
        expect(find.text(title), findsOneWidget);
        expect(find.text('Review basket'), findsNothing);
        if (button != null) {
          await tapOn(tester, find.text(button));
          expect(find.text('One basket, several dinners'), findsOneWidget);
        }
      });
    }

    testWidgets('a match says when it lacks a food the customer named', (
      tester,
    ) async {
      await openAt(tester, '/customer/meals');
      await ask(tester, 'RM20 for 2 with carrots');
      expect(find.textContaining('2 matches'), findsOneWidget);
      // Only the fried rice has no carrots.
      expect(
        find.textContaining('Without carrots', skipOffstage: false),
        findsOneWidget,
      );
      await ask(tester, 'RM20 for 2 using carrots');
      expect(find.textContaining('Without carrots'), findsNothing);
    });

    testWidgets('matches and baskets say allergens were not checked', (
      tester,
    ) async {
      await openAt(tester, '/customer/meals');
      await ask(tester, 'RM20 for 2');
      await tapOn(tester, find.text('Why this meal?').first);
      expect(find.textContaining('Allergens weren\'t checked'), findsOneWidget);
      await tapOn(tester, find.text('Review basket'));
      expect(find.textContaining('Allergens weren\'t checked'), findsOneWidget);
    });

    testWidgets('a request limit says to wait and can be retried', (
      tester,
    ) async {
      final cognitive = TestCognitive()..fail = 'RECOMMENDATION_RATE_LIMIT';
      await openAt(tester, '/customer/meals', cognitive: cognitive);
      await ask(tester, 'RM20 for 2');
      expect(find.textContaining('Wait a minute'), findsOneWidget);
      cognitive.fail = null;
      await tapOn(tester, find.text('Try again'));
      expect(find.textContaining('2 matches'), findsOneWidget);
    });

    testWidgets('a low budget beside unchecked products can be raised', (
      tester,
    ) async {
      // What live Java answers for RM5 when some listings aren't identified.
      final cognitive = TestCognitive()
        ..answer = RecommendationResponse.fromJson(const {
          'outcome': 'NEEDS_CLARIFICATION',
          'clarifications': ['AUTHORITATIVE_EVIDENCE_REQUIRED'],
          'results': <dynamic>[],
          'parsed': {
            'allergyStatement': 'UNPROVIDED',
            'budget': '5.00',
            'servings': 2,
            'observations': [
              {'field': 'budget'},
              {'field': 'servings'},
            ],
          },
        });
      await openAt(tester, '/customer/meals', cognitive: cognitive);
      await ask(tester, 'RM5 for 2');
      expect(find.text('No match for RM 5.00 for 2'), findsOneWidget);
      expect(find.textContaining('A higher budget may help'), findsOneWidget);
      expect(find.text('No meal can be checked yet'), findsNothing);
      await tapOn(tester, find.text('Try a what-if'));
      await tapOn(tester, find.text('RM10'));
      await tapOn(tester, find.text('Check this change'));
      expect(find.text('Still no match'), findsOneWidget);
      cognitive.answer = null;
      await tapOn(tester, find.text('RM25'));
      await tapOn(tester, find.text('Check this change'));
      expect(find.text('This works'), findsOneWidget);
    });

    test('an allergy or diet never gets the higher-budget advice', () {
      RecommendationResponse answer(
        String allergy, {
        Set<String> fields = const {'budget', 'servings'},
        String? budget = '5.00',
      }) => RecommendationResponse(
        RecommendationOutcome.needsClarification,
        const [],
        clarifications: const ['AUTHORITATIVE_EVIDENCE_REQUIRED'],
        budget: budget,
        servings: 2,
        allergyStatement: allergy,
        understoodFields: fields,
      );
      expect(answer('UNPROVIDED').searchedWithoutMatch, isTrue);
      for (final stopped in [
        answer('REPORTED'),
        answer('UNRESOLVED'),
        answer('CONFLICT'),
        answer('UNPROVIDED', budget: null),
        answer('UNPROVIDED', fields: const {'dietary_requirements'}),
      ]) {
        expect(stopped.searchedWithoutMatch, isFalse);
      }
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
    await tapOn(tester, find.text('Makan malam dua orang, RM20'));
    expect(find.text('2 matches for RM 20.00 for 2'), findsOneWidget);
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
    testWidgets('the review reads prices again, not the match\'s copy', (
      tester,
    ) async {
      final server = FakeCheckout();
      await openAt(tester, '/customer/meals', server: server);
      await ask(tester, 'I have RM20 and want dinner for two.');
      server.catalog.prices[chicken] = '8.88';
      await tapOn(tester, find.text('Review basket').first);
      expect(find.textContaining('RM 8.88 each today'), findsWidgets);
    });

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
      expect(find.text('1 × Carrots (500 g)'), findsOneWidget);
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
      expect(find.text('This price check has expired'), findsOneWidget);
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

    testWidgets('storage is confirmed by the customer, never assumed', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      await openAt(tester, '/customer/meals/pantry', cognitive: cognitive);
      await tapOn(tester, find.text('Add ingredient'));
      await tester.tap(find.text('Choose an ingredient'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Jasmine rice'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).last, '500');
      await tester.pumpAndSettle();
      expect(find.textContaining('I stored it'), findsNothing);
      await tester.tap(find.text('No use-by date'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      expect(
        tester.widget<CheckboxListTile>(find.byType(CheckboxListTile)).value,
        isFalse,
      );
      await tester.tap(find.byType(CheckboxListTile));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Confirm and save'));
      await tester.pumpAndSettle();
      final saved = cognitive.entries.single;
      expect(saved.storageUntil, saved.expiresAt);
      expect(find.text('Ready for meals'), findsOneWidget);
    });

    testWidgets('a lost answer can never add an item twice', (tester) async {
      final cognitive = TestCognitive()..loseAdd = true;
      await openAt(tester, '/customer/meals/pantry', cognitive: cognitive);
      await tapOn(tester, find.text('Add ingredient'));
      await tester.tap(find.text('Choose an ingredient'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Jasmine rice'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).last, '500');
      await tester.pumpAndSettle();
      Future<void> save() async {
        await tester.ensureVisible(find.text('Confirm and save'));
        await tester.tap(find.text('Confirm and save'));
        await tester.pumpAndSettle();
      }

      await save();
      expect(find.textContaining('Can\'t reach PLATERA'), findsOneWidget);
      // Changing the amount doesn't turn the retry into a second item.
      await tester.enterText(find.byType(TextField).last, '600');
      await tester.pumpAndSettle();
      await save();
      expect(find.textContaining('was saved after all'), findsOneWidget);
      expect(cognitive.creates.map((sent) => sent.$1).toSet(), hasLength(1));
      expect(cognitive.creates.map((sent) => sent.$2).toSet(), hasLength(2));
      expect(cognitive.entries.single.quantity, '500');
    });

    testWidgets('old items warn before meals leave them out', (tester) async {
      final cognitive = TestCognitive();
      final now = DateTime.now();
      final until = now.add(const Duration(days: 30));
      for (final (id, days) in [('a', 80), ('b', 95)]) {
        cognitive.entries.add(
          PantryEntry(
            id: id,
            version: 1,
            ingredientId: SyntheticCognitiveRepository.rice,
            quantity: '5',
            unit: 'G',
            expiresAt: until,
            storageUntil: until,
            confirmedAt: now.subtract(Duration(days: days)),
          ),
        );
      }
      await openAt(tester, '/customer/meals/pantry', cognitive: cognitive);
      expect(find.textContaining('1 ready for meals'), findsOneWidget);
      expect(find.textContaining('to keep using it'), findsOneWidget);
      expect(find.textContaining('for 90 days, so meals'), findsOneWidget);
      await tapOn(tester, find.text('Still have it').last);
      expect(cognitive.entries.last.inactive(DateTime.now()), isFalse);
      expect(cognitive.entries.last.storageUntil, until);
      await tester.drag(_page, const Offset(0, 5000));
      await tester.pumpAndSettle();
      expect(find.textContaining('2 ready for meals'), findsOneWidget);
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
      await cognitive.addPantry(
        rice,
        await cognitive.pantryCapability(),
        'seed',
      );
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
      final savedTotal = container.read(planProvider)!.saved!.total;
      cognitive.changeOnFirstCheck = true;

      await tapOn(tester, find.text('Check for changes'));
      expect(find.text('Your plan needs a change'), findsOneWidget);
      expect(find.textContaining('sold out'), findsOneWidget);
      expect(find.textContaining('may not be the cheapest'), findsOneWidget);
      expect(find.text('−RM 2.50'), findsOneWidget);
      expect(find.text('1 × Carrots'), findsOneWidget);
      expect(
        find.text(
          'Day 1: Chicken and carrot skillet becomes Chicken fried rice',
        ),
        findsOneWidget,
      );
      await tapOn(tester, find.text('Keep my current plan'));
      expect(container.read(planProvider)!.saved!.total, savedTotal);

      cognitive.changeOnFirstCheck = true;
      await tapOn(tester, find.text('Check for changes'));
      await tapOn(tester, find.text('Accept new plan'));
      expect(container.read(planProvider)!.saved!.total, '17.50');
      expect((await server.cart()).items.single.listingId, eggs);
      expect(server.confirmed, isEmpty);
    });

    testWidgets('a plan is confirmed, price-checked and moved to the cart', (
      tester,
    ) async {
      final server = await cartWith(eggs);
      final container = await savedPlan(tester, TestCognitive(), server);
      await tapOn(tester, find.text('Confirm and review basket'));
      expect(find.text('Review basket'), findsOneWidget);
      expect((await server.cart()).items.single.listingId, eggs);
      await tapOn(tester, find.text('Replace cart with basket'));
      await tester.tap(find.text('Replace cart'));
      await tester.pumpAndSettle();
      expect((await server.cart()).total, '20.00');
      expect(server.confirmed, hasLength(1));
      expect(container.read(planProvider)!.saved, isNotNull);
    });

    testWidgets(
      'a plan shows today\'s prices after a check and in the basket',
      (tester) async {
        final server = await cartWith(eggs);
        await savedPlan(tester, TestCognitive(), server);
        await tapOn(tester, find.textContaining('Shared basket'));
        server.catalog.prices[chicken] = '8.88';
        await tapOn(tester, find.text('Check for changes'));
        expect(find.textContaining('RM 8.88 each today'), findsWidgets);

        server.catalog.prices[chicken] = '8.44';
        await tapOn(tester, find.text('Confirm and review basket'));
        expect(find.textContaining('RM 8.44 each today'), findsWidgets);
        expect(find.textContaining('RM 8.88 each today'), findsNothing);
      },
    );

    testWidgets('an expired plan price check leads back to the plan', (
      tester,
    ) async {
      final server = await cartWith(eggs);
      await savedPlan(tester, TestCognitive(), server);
      await tapOn(tester, find.text('Confirm and review basket'));
      server.quotes.clear();
      await tapOn(tester, find.text('Replace cart with basket'));
      await tester.tap(find.text('Replace cart'));
      await tester.pumpAndSettle();
      expect(find.text('This price check has expired'), findsOneWidget);
      expect((await server.cart()).items.single.listingId, eggs);
      await tapOn(tester, find.text('Back to my plan'));
      await tapOn(tester, find.text('Confirm and review basket'));
      expect(server.quotes, hasLength(1));
    });

    testWidgets('saved plans and drafts are listed, reopened and deleted', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      const request = PlanRequest(days: 3, servings: 2, budget: '40.00');
      final draft = await cognitive.createPlan(
        request,
        await cognitive.planSnapshot(),
      );
      final other = await cognitive.createPlan(
        const PlanRequest(days: 2, servings: 2, budget: '50.00'),
        await cognitive.planSnapshot(),
      );
      await cognitive.confirmPlan(
        other.plan!,
        other.snapshotId,
        other.drafts.single.id,
        'k',
      );
      await openAt(tester, '/customer/meals/plans', cognitive: cognitive);
      expect(find.textContaining('· Draft'), findsOneWidget);
      expect(find.textContaining('· Saved'), findsOneWidget);

      await tapOn(tester, find.text('3 days for 2'));
      expect(find.textContaining('Still good'), findsOneWidget);
      // The old draft expired with its snapshot; the check made a new one.
      await tapOn(tester, find.text('Save this plan'));
      expect(find.textContaining('Plan saved'), findsOneWidget);
      await tapOn(tester, find.text('Delete plan'));
      await tester.tap(find.widgetWithText(FilledButton, 'Delete plan'));
      await tester.pumpAndSettle();
      await tapOn(tester, find.text('See my plans'));
      expect(find.text('3 days for 2'), findsNothing);
      expect(find.text('2 days for 2'), findsOneWidget);
      expect(draft.plan!.version, 0);
    });

    testWidgets('a what-if sends one change and nothing is saved by it', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      final container = await savedPlan(tester, cognitive, FakeCheckout());
      await tapOn(tester, find.text('What if?'));
      await tester.tap(find.widgetWithText(ChoiceChip, 'Meal'));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(ListTile, 'Chicken fried rice'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Check this change'));
      await tester.pumpAndSettle();
      expect(cognitive.changes.single.toJson(), {
        'recipe': {
          'day': 1,
          'recipeId': SyntheticCognitiveRepository.friedRice,
        },
      });
      expect(find.text('This change works'), findsOneWidget);
      expect(find.text('Other days change too'), findsNothing);
      expect(find.textContaining('may not be the cheapest'), findsNothing);
      expect(container.read(planProvider)!.saved!.total, '20.00');
      await tapOn(tester, find.text('Accept new plan'));
      expect(container.read(planProvider)!.saved!.total, '17.50');
    });

    testWidgets('fewer people that also bring other meals say so', (
      tester,
    ) async {
      final cognitive = TestCognitive()..otherDayMoves = true;
      await savedPlan(tester, cognitive, FakeCheckout());
      await tapOn(tester, find.text('What if?'));
      await tester.tap(find.widgetWithText(ChoiceChip, 'People'));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('fewer people'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Check this change'));
      await tester.pumpAndSettle();
      expect(find.text('Your meals change too'), findsOneWidget);
    });

    testWidgets('a meal change that spreads to other days says so', (
      tester,
    ) async {
      final cognitive = TestCognitive()..otherDayMoves = true;
      await savedPlan(tester, cognitive, FakeCheckout());
      await tapOn(tester, find.text('What if?'));
      await tester.tap(find.widgetWithText(ChoiceChip, 'Meal'));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(ListTile, 'Chicken fried rice'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Check this change'));
      await tester.pumpAndSettle();
      expect(
        find.text('You asked about day 1, but this also changes day 2.'),
        findsOneWidget,
      );
    });

    testWidgets('a swap needs its condition agreed and is saved on accept', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      final container = await savedPlan(tester, cognitive, FakeCheckout());
      await tapOn(tester, find.text('What if?'));
      await tester.tap(find.widgetWithText(ChoiceChip, 'Ingredient'));
      await tester.pumpAndSettle();
      await tester.tap(find.textContaining('Green beans instead of').last);
      await tester.pumpAndSettle();
      final send = find.widgetWithText(FilledButton, 'Check this change');
      expect(tester.widget<FilledButton>(send).onPressed, isNull);
      expect(
        find.textContaining('Only for the sample skillet'),
        findsOneWidget,
      );
      await tapOn(tester, find.text('I agree to this swap and its condition'));
      await tapOn(tester, send);
      expect(cognitive.changes.single.toJson(), {
        'substitution': {
          'recipeId': SyntheticCognitiveRepository.skillet,
          'ingredientId': SyntheticCognitiveRepository.carrots,
          'replacementId': SyntheticCognitiveRepository.greenBeans,
          'condition': 'Only for the sample skillet, with your approval.',
          'confirmed': true,
        },
      });
      expect(find.text('Swapped ingredients'), findsOneWidget);
      expect(container.read(planProvider)!.saved!.swaps, isEmpty);
      await tapOn(tester, find.text('Accept new plan'));
      expect(container.read(planProvider)!.saved!.swaps, hasLength(1));
      expect(find.textContaining('as you agreed'), findsWidgets);
    });

    testWidgets('an allergy without checked facts gives no plan', (
      tester,
    ) async {
      await openAt(tester, '/customer/meals/planner');
      await tapOn(tester, find.text('RM40'));
      await tapOn(tester, find.text('Yes'));
      await tapOn(tester, find.text('Peanuts'));
      await tapOn(tester, find.byType(Checkbox));
      await tapOn(tester, find.text('Create my plan'));
      expect(find.text('More information is needed'), findsOneWidget);
      expect(find.text('Save this plan'), findsNothing);
    });

    testWidgets('a refused budget offers the lowest one that works', (
      tester,
    ) async {
      final cognitive = TestCognitive();
      await openAt(tester, '/customer/meals/planner', cognitive: cognitive);
      await tapOn(tester, find.text('3 days'));
      await tester.enterText(find.byType(TextField).first, '5');
      await tester.pumpAndSettle();
      await tapOn(tester, find.text('No'));
      await tapOn(tester, find.byType(Checkbox));
      await tapOn(tester, find.text('Create my plan'));
      expect(find.text('No plan fits'), findsOneWidget);
      final message = tester
          .widget<Text>(find.textContaining('The lowest budget that works'))
          .data!;
      final lowest = RegExp(r'RM\s([0-9.]+)\.$').firstMatch(message)![1]!;

      // The form keeps the days and takes that budget, but nothing is sent.
      await tapOn(tester, find.text('Change my plan'));
      expect(
        tester
            .widget<SegmentedButton<int>>(find.byType(SegmentedButton<int>))
            .selected,
        {3},
      );
      expect(
        tester.widget<TextField>(find.byType(TextField).first).controller!.text,
        lowest,
      );
      await tapOn(tester, find.text('No'));
      await tapOn(tester, find.byType(Checkbox));
      await tapOn(tester, find.text('Create my plan'));
      await tapOn(tester, find.text('Save this plan'));
      expect(find.textContaining('Plan saved'), findsOneWidget);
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
      expect(
        find.textContaining('costs more than your budget'),
        findsOneWidget,
      );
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
      // Java accepts feedback only on matches made after the choice.
      expect(
        find.text('Personalization is on. Ask again to rate a fresh match.'),
        findsOneWidget,
      );
      await tapOn(tester, find.text('Yes'));
      expect(cognitive.feedback, isEmpty);
      await tapOn(tester, find.text('Get a fresh match'));
      await tapOn(tester, find.text('Why this meal?').first);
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
      await cognitive.own(SyntheticCognitiveRepository.rice, '500');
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
        '/plans',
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
