import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/cognitive/data/cognitive_models.dart';
import 'package:platera/features/cognitive/data/cognitive_providers.dart';
import 'package:platera/features/cognitive/data/cognitive_repository.dart';
import 'package:platera/features/cognitive/data/photo_source.dart';
import 'package:platera/features/cognitive/data/plan_changes.dart';
import 'package:platera/features/cognitive/presentation/cognitive_widgets.dart';
import 'package:platera/features/cognitive/recommendation.dart';
import 'package:platera/features/marketplace/data/basket_candidate.dart';
import 'package:platera/features/marketplace/data/checkout_repository.dart';

Map<String, dynamic> fixture(String name) =>
    jsonDecode(File('../docs/contracts/fixtures/$name.json').readAsStringSync())
        as Map<String, dynamic>;

/// Answers every request with one canned response and records it.
class _Java implements HttpClientAdapter {
  _Java(this.status, this.body);
  final int status;
  final Object? body;
  late RequestOptions request;
  List<int> sent = [];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? stream,
    Future<void>? cancel,
  ) async {
    request = options;
    sent = await stream?.expand((part) => part).toList() ?? [];
    return ResponseBody.fromString(
      body == null ? '' : jsonEncode(body),
      status,
      headers: {
        Headers.contentTypeHeader: [
          status < 400 ? 'application/json' : 'application/problem+json',
        ],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

(DioCognitiveRepository, _Java) java(int status, Object? body) {
  final adapter = _Java(status, body);
  final client = Dio(BaseOptions(baseUrl: 'http://java.invalid'))
    ..httpClientAdapter = adapter;
  return (DioCognitiveRepository(client), adapter);
}

Matcher failsWith(String code) => throwsA(
  isA<CognitiveFailure>().having((failure) => failure.code, 'code', code),
);

void main() {
  test('sends versioned text and only confirmed pantry amounts', () {
    expect(MealRequest('  RM20 for 2 ').toJson(), {
      'contractVersion': 2,
      'text': 'RM20 for 2',
    });
    expect(
      MealRequest(
        'RM20 for 2',
        pantry: const [
          IngredientAmount(ingredientId: 'i', quantity: '5', unit: 'G'),
        ],
      ).toJson()['confirmedInputs'],
      {
        'pantry': [
          {'ingredientId': 'i', 'quantity': '5', 'unit': 'G'},
        ],
      },
    );
    expect(() => MealRequest(' '), throwsFormatException);
    expect(() => MealRequest('x' * 501), throwsFormatException);
  });

  test('reads the shared recommendation fixture', () {
    final response = RecommendationResponse.fromJson(
      fixture('phase4-recommendations')['success']['response']
          as Map<String, dynamic>,
    );
    expect(response.outcome, RecommendationOutcome.recommended);
    expect(response.budget, '20.00');
    expect(response.servings, 2);
    expect(response.results.single.total, '13.50');
    expect(response.results.single.basket.items, hasLength(2));
    expect(response.results.single.evidence.first.method, 'EXACT');
    // The approved response has no feedback reference.
    expect(response.results.single.feedback, isNull);
    // It also asked for broccoli, which a what-if would drop.
    expect(response.onlyBudgetAndServings, isFalse);
  });

  test('rejects outcomes that disagree with their results', () {
    for (final outcome in ['RECOMMENDED', 'SOMETHING_NEW']) {
      expect(
        () => RecommendationResponse.fromJson({
          'outcome': outcome,
          'results': <dynamic>[],
        }),
        throwsFormatException,
      );
    }
    final empty = RecommendationResponse.fromJson({
      'outcome': 'INCOMPLETE',
      'clarifications': ['SNAPSHOT_CHANGED'],
      'results': <dynamic>[],
    });
    expect(empty.clarifications, ['SNAPSHOT_CHANGED']);
  });

  test('pantry requests match the shared fixtures', () async {
    final shared = fixture('pantry');
    final entry = PantryEntry.fromJson(shared['entry'] as Map<String, dynamic>);
    expect((entry.version, entry.expiresAt), (4, null));
    expect(
      const PantryInput(
        ingredientId: '30000000-0000-4000-8000-000000000001',
        quantity: '300.000',
        unit: 'G',
      ).toJson(),
      shared['manual'],
    );
    final camera = const PantryInput(
      ingredientId: '30000000-0000-4000-8000-000000000002',
      quantity: '200',
      unit: 'G',
      recognitionId: '90000000-0000-4000-8000-000000000001',
    ).toJson()..remove('expiresAt');
    expect(camera, shared['camera']);

    final (repository, adapter) = java(200, shared['receipt']);
    await repository.consumePantry(entry, '50.000', 'key-1');
    expect(adapter.request.data, shared['consumption']);
    expect(adapter.request.headers['Idempotency-Key'], 'key-1');
  });

  test('plans match the shared fixtures and compare without reasoning', () {
    final shared = fixture('planning-adaptation');
    final draft = PlanDraft.fromJson(shared['draft'] as Map<String, dynamic>);
    expect(draft.basket, isNull);
    expect(draft.total, '0.00');
    expect(draft.days, [1, 2]);
    expect(draft.leftovers.single.fromPantry, isTrue);
    expect(PlanChanges(draft, draft).meals, isEmpty);

    final request =
        const PlanRequest(
          days: 2,
          servings: 2,
          budget: '12.00',
          pantry: [
            PantryEntry(
              id: '00000000-0000-4000-8000-000000000002',
              version: 4,
              ingredientId: 'i',
              quantity: '250',
              unit: 'G',
            ),
          ],
        ).toJson(
          const PlanSnapshot(
            id: '00000000-0000-4000-8000-000000000001',
            noticeVersion: 'allergy-storage-v1',
            notice: '',
          ),
        );
    expect(request, shared['request']);
    expect(
      () => PlanResult.fromJson({
        'snapshotId': 's',
        'outcome': 'INFEASIBLE',
        'plan': null,
        'drafts': [shared['draft']],
        'reasons': ['BUDGET'],
      }),
      throwsFormatException,
    );
  });

  test('an infeasible plan can carry a verified minimum purchase cost', () {
    final result = PlanResult.fromJson({
      'snapshotId': 's',
      'outcome': 'INFEASIBLE',
      'drafts': [],
      'reasons': ['BUDGET'],
      'minimumFeasibleCost': '27.00',
    });
    expect(result.minimumFeasibleCost, '27.00');
    expect(result.drafts, isEmpty);
    expect(planReasons(result), endsWith('works today is RM\u00A027.00.'));
  });

  test('an unproven minimum explains the budget without blaming the food', () {
    final result = PlanResult.fromJson({
      'snapshotId': 's',
      'outcome': 'INFEASIBLE',
      'drafts': [],
      'reasons': ['NO_VALIDATED_SCHEDULE', 'MINIMUM_UNPROVEN'],
    });
    expect(planReasons(result), contains('No plan fits this budget'));
    expect(
      planReasons(result),
      contains('lowest budget has not been established'),
    );
    expect(planReasons(result), isNot(contains("works with today's food")));
  });

  test('only a confirmed answer calls a product unavailable', () {
    expect(
      missingProduct(const AsyncData<Object?>(null), 'chicken breast'),
      'Chicken breast (no longer offered)',
    );
    expect(missingProduct(const AsyncLoading<Object?>()), 'Loading product');
    expect(
      missingProduct(AsyncError<Object?>('offline', StackTrace.empty)),
      'A product',
    );
  });

  test('a working repair is not described as missing safety facts', () {
    PlanResult changed(List<PlanDraft> drafts) => PlanResult(
      snapshotId: 's',
      outcome: PlanOutcome.changed,
      drafts: drafts,
      reasons: const ['UNVERIFIED_FACT'],
    );
    const draft = PlanDraft(
      id: 'd',
      budget: '20.00',
      servings: 2,
      basket: null,
      meals: [],
      leftovers: [],
    );
    expect(planReasons(changed([draft])), contains('no longer offered'));
    expect(planReasons(changed([])), contains('enough checked storage'));
    // A failed repair names the shortage, not missing facts.
    final soldOut = planReasons(
      const PlanResult(
        snapshotId: 's',
        outcome: PlanOutcome.infeasible,
        drafts: [],
        plan: (id: 'p', version: 1),
        reasons: ['INGREDIENT_UNAVAILABLE', 'UNVERIFIED_FACT'],
      ),
    );
    expect(soldOut, contains('No store has everything'));
    expect(soldOut, isNot(contains('enough checked storage')));
  });

  test('every reason Java can send has its own words', () {
    expect(
      planReason('INGREDIENT_UNAVAILABLE'),
      contains('a pickup within 6 hours'),
    );
    final unknown = planReason('SOMETHING_NEW');
    for (final code in [
      ...['BUDGET', 'STOCK', 'EXPIRY', 'UNVERIFIED_FACT', 'INPUT_REQUIRED'],
      ...['INGREDIENT_UNAVAILABLE', 'ALLERGEN_UNVERIFIED', 'DIET_UNVERIFIED'],
      ...['STORAGE_UNVERIFIED', 'ALLERGY_RESTRICTION', 'DIET_INCOMPATIBLE'],
      ...['SUBSTITUTION_UNSUPPORTED', 'SEARCH_LIMIT', 'NO_VALIDATED_SCHEDULE'],
    ]) {
      expect(planReason(code), isNot(unknown), reason: code);
    }
  });

  test('quotes and their confirmation match the shared fixture', () async {
    final shared = fixture('cart-quote-proposal');
    final quote = CartQuote.fromJson(shared['quote'] as Map<String, dynamic>);
    expect(quote.unitPrices, ['9.00', '4.50']);
    expect(quote.basket.total, '13.50');
    final confirmation = shared['confirmation'] as Map<String, dynamic>;
    final adapter = _Java(200, shared['cart']);
    final cart = await DioCheckoutRepository(
      Dio(BaseOptions(baseUrl: 'http://java.invalid'))
        ..httpClientAdapter = adapter,
    ).confirmQuote(quote.id, confirmation['expectedCartRevision'] as String);
    // No product, price or customer is sent, only references.
    expect(adapter.request.data, confirmation);
    expect(cart.total, '13.50');
  });

  test('tells missing providers, outages and bad answers apart', () async {
    final request = MealRequest('RM20 for 2');
    // Spring's plain 404 has no PLATERA code: no controller answered.
    await expectLater(
      java(404, {'status': 404}).$1.pantry(),
      failsWith(CognitiveFailure.notProvided),
    );
    await expectLater(
      java(404, {'code': 'PANTRY_ENTRY_NOT_FOUND'}).$1.pantry(),
      failsWith('PANTRY_ENTRY_NOT_FOUND'),
    );
    await expectLater(
      java(503, {'code': 'COGNITIVE_UNAVAILABLE'}).$1.recommend(request),
      failsWith('COGNITIVE_UNAVAILABLE'),
    );
    await expectLater(
      java(200, {'outcome': 'RECOMMENDED'}).$1.recommend(request),
      failsWith(CognitiveFailure.invalidResponse),
    );
    // A recipe Java doesn't know must not break a result.
    expect(
      await java(404, {'code': 'RECIPE_NOT_FOUND'}).$1.recipe('r'),
      isNull,
    );
    await expectLater(
      java(200, {'items': <Object>[]}).$1.ingredients(),
      failsWith(CognitiveFailure.invalidResponse),
    );
  });

  test('ingredients, swaps and new pantry items use the live routes', () async {
    final (names, listed) = java(200, [
      {'id': 'i', 'name': 'broccoli'},
    ]);
    expect((await names.ingredients()).single.name, 'broccoli');
    expect(listed.request.path, '/api/v1/pantry/ingredients');

    final (swaps, asked) = java(200, {
      'items': [
        {
          'ingredientId': 'i',
          'replacementId': 'j',
          'rationale': 'why',
          'condition': 'when',
          'unit': 'G',
          'ratio': '1',
        },
      ],
    });
    expect((await swaps.substitutions('i')).single.condition, 'when');
    expect(asked.request.path, '/api/v1/ingredients/i/substitutions');

    final until = DateTime.utc(2030, 1, 2);
    final (pantry, created) = java(201, {'id': 'c'});
    expect(await pantry.pantryCapability(), 'c');
    await pantry.addPantry(
      PantryInput(
        ingredientId: 'i',
        quantity: '5',
        unit: 'G',
        expiresAt: until,
        storageUntil: until,
      ),
      'c',
      'key',
    );
    expect(created.request.headers['Idempotency-Key'], 'key');
    expect(created.request.data, {
      'createCapabilityId': 'c',
      'ingredientId': 'i',
      'quantity': '5',
      'unit': 'G',
      'expiresAt': '2030-01-02T00:00:00.000Z',
      'storageUntil': '2030-01-02T00:00:00.000Z',
      'source': 'MANUAL',
      'confirmed': true,
    });
  });

  test('only confirmed, dated and stored lots count for meals', () {
    final now = DateTime.utc(2030, 1, 1);
    PantryEntry lot({
      String quantity = '1.25',
      String unit = 'G',
      int? dated = 5,
      int? stored = 5,
      int confirmed = 0,
    }) => PantryEntry(
      id: 'e',
      version: 1,
      ingredientId: 'i',
      quantity: quantity,
      unit: unit,
      expiresAt: dated == null ? null : now.add(Duration(days: dated)),
      storageUntil: stored == null ? null : now.add(Duration(days: stored)),
      confirmedAt: now.subtract(Duration(days: confirmed)),
    );
    final amounts = pantryAmounts([
      lot(),
      lot(quantity: '0.005'),
      lot(quantity: '200', unit: 'ML'),
      lot(dated: null, stored: null),
      lot(stored: null),
      lot(dated: -1, stored: -1),
      lot(confirmed: 90),
    ], now);
    expect(
      [for (final item in amounts) '${item.quantity} ${item.unit}'],
      ['1.255 G', '200 ML'],
    );
  });

  test('a saved plan is listed and one change is sent at a time', () async {
    final shared = fixture('planning-adaptation');
    final saved = {
      'snapshotId': 's',
      'outcome': 'CURRENT',
      'plan': {'planId': 'p', 'version': 1},
      'drafts': [shared['draft']],
      'reasons': <String>[],
    };
    final (plans, listed) = java(200, [saved]);
    expect((await plans.plans()).single.plan, (id: 'p', version: 1));
    expect(listed.request.queryParameters, {'page': 0, 'size': 20});

    final (repository, adapter) = java(200, saved);
    for (final (change, body) in [
      (const PlanChange.budget('30.00'), {'budget': '30.00'}),
      (const PlanChange.servings(3), {'servings': 3}),
      (const PlanChange.pantry(include: true), {'includePantry': true}),
      (
        PlanChange.recipe(2, 'r'),
        {
          'recipe': {'day': 2, 'recipeId': 'r'},
        },
      ),
    ]) {
      await repository.planAlternatives((id: 'p', version: 1), 's', change);
      expect(adapter.request.data, {
        'expectedVersion': 1,
        'snapshotId': 's',
        'change': body,
      });
    }
  });

  test('photos are checked by content and sent as raw bytes', () async {
    final jpeg = Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xE0, 1]);
    expect(photoType(jpeg), 'image/jpeg');
    expect(photoType(Uint8List.fromList(utf8.encode('GIF89a...'))), isNull);
    final (repository, adapter) = java(503, {
      'code': 'RECOGNITION_UNAVAILABLE',
    });
    await expectLater(
      repository.recognize(jpeg, 'image/jpeg'),
      failsWith('RECOGNITION_UNAVAILABLE'),
    );
    expect(adapter.request.contentType, 'image/jpeg');
    expect(adapter.sent, jpeg);
  });
}
