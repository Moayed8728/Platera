import 'dart:typed_data';

import '../../marketplace/data/basket_candidate.dart';
import '../../marketplace/data/marketplace_repository.dart';
import '../recommendation.dart';
import 'cognitive_models.dart';
import 'cognitive_repository.dart';

/// Synthetic, in-memory double of the cognitive contracts for debug previews
/// and tests. It follows the contract rules (versions, replay, consent), but
/// its answers are fixed samples over the synthetic Marketplace catalogue.
/// It performs no reasoning and never recognises a photo.
class SyntheticCognitiveRepository implements CognitiveRepository {
  SyntheticCognitiveRepository({this.changeOnFirstCheck = false});

  /// The next plan check reports sold-out carrots once.
  bool changeOnFirstCheck;

  static const store = '11111111-1111-4111-8111-111111111111';
  static const chickenListing = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1';
  static const riceListing = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2';
  static const carrotListing = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3';
  static const chicken = '30000000-0000-4000-8000-000000000001';
  static const rice = '30000000-0000-4000-8000-000000000011';
  static const carrots = '30000000-0000-4000-8000-000000000012';
  static const eggs = '30000000-0000-4000-8000-000000000013';
  static const skillet = '60000000-0000-4000-8000-000000000011';
  static const friedRice = '60000000-0000-4000-8000-000000000012';

  static const _ingredients = [
    IngredientRef(id: carrots, name: 'carrots'),
    IngredientRef(id: chicken, name: 'chicken breast'),
    IngredientRef(id: eggs, name: 'eggs'),
    IngredientRef(id: rice, name: 'jasmine rice'),
  ];

  static const _recipes = [
    RecipeDetails(
      id: skillet,
      name: 'Chicken and carrot skillet',
      baseServings: 2,
      ingredients: [
        IngredientAmount(ingredientId: chicken, quantity: '300', unit: 'G'),
        IngredientAmount(ingredientId: carrots, quantity: '200', unit: 'G'),
      ],
    ),
    RecipeDetails(
      id: friedRice,
      name: 'Chicken fried rice',
      baseServings: 2,
      ingredients: [
        IngredientAmount(ingredientId: rice, quantity: '250', unit: 'G'),
        IngredientAmount(ingredientId: chicken, quantity: '200', unit: 'G'),
      ],
    ),
  ];

  /// The assistant's own suggested prompts, so a preview can answer them.
  static const _prompts = {
    'I have RM20 and want dinner for two.': 'RM20 for 2',
    'Lunch for one under RM10': 'RM10 for 1',
  };

  final entries = <PantryEntry>[];
  final feedback = <FeedbackEvent>[];

  /// Quotes this double issued, for tests that also fake the cart.
  final quotes = <String, CartQuote>{};
  final _receipts = <String>{};
  var _personalization = const Personalization(
    enabled: false,
    version: 0,
    hasLearnedState: false,
  );
  PlanRequest? _planned;
  int _planVersion = 0;
  int _sequence = 0;

  String _id(String prefix) =>
      '$prefix-0000-4000-8000-${(++_sequence).toString().padLeft(12, '0')}';

  CartQuote _quote(String listing, int packages, int cents) {
    final quote = CartQuote(
      id: _id('91000000'),
      basket: BasketCandidate(
        storeId: store,
        items: [
          (listingId: chickenListing, packages: packages),
          (listingId: listing, packages: packages),
        ],
        total: moneyText(cents * packages),
      ),
      unitPrices: ['12.00', moneyText(cents - 1200)],
    );
    return quotes[quote.id] = quote;
  }

  @override
  Future<RecommendationResponse> recommend(MealRequest request) async {
    final form = RegExp(r'^RM ?(\d+(?:\.\d{1,2})?) for (\d+)$')
        .firstMatch(_prompts[request.text] ?? request.text);
    if (request.pantry.isNotEmpty || form == null) {
      return RecommendationResponse(
        RecommendationOutcome.needsClarification,
        const [],
        allergyStatement: 'UNRESOLVED',
        clarifications: [
          request.pantry.isNotEmpty
              ? 'CONFIRMED_INPUTS_NOT_SUPPORTED'
              : 'REQUEST_REQUIRES_CLARIFICATION',
        ],
      );
    }
    final budget = normalizeMaximumPrice(form.group(1)!);
    final servings = int.parse(form.group(2)!);
    final packages = (servings / 2).ceil();
    final options = [
      (skillet, carrotListing, carrots, 1450, 'carrots'),
      (friedRice, riceListing, rice, 1750, 'jasmine rice'),
    ].where((option) => option.$4 * packages <= moneyCents(budget));
    return RecommendationResponse(
      options.isEmpty
          ? RecommendationOutcome.noFeasibleRecipe
          : RecommendationOutcome.recommended,
      [
        for (final (recipe, listing, ingredient, cents, name) in options)
          Recommendation(
            recipeId: recipe,
            storeId: store,
            items: [
              (listingId: chickenListing, packages: packages),
              (listingId: listing, packages: packages),
            ],
            total: moneyText(cents * packages),
            explanation:
                'Synthetic sample: chicken breast and $name cover '
                '$servings servings within your RM$budget budget.',
            evidence: [
              (
                ingredientId: chicken,
                listingId: chickenListing,
                suppliedQuantity: '${500 * packages}',
                unit: 'G',
                method: 'EXACT',
              ),
              (
                ingredientId: ingredient,
                listingId: listing,
                suppliedQuantity:
                    '${(ingredient == rice ? 1000 : 500) * packages}',
                unit: 'G',
                method: 'EXACT',
              ),
            ],
            quote: _quote(listing, packages, cents),
            feedback: (id: recipe.replaceFirst('6', '7'), version: 1),
          ),
      ],
      budget: budget,
      servings: servings,
      allergyStatement: 'UNPROVIDED',
      understoodFields: const {'budget', 'servings'},
    );
  }

  @override
  Future<RecipeDetails?> recipe(String recipeId) async =>
      _recipes.where((recipe) => recipe.id == recipeId).firstOrNull;

  @override
  Future<List<IngredientRef>> ingredients() async => _ingredients;

  @override
  Future<PantryPage> pantry({int page = 0, int size = 100}) async => PantryPage(
    items: entries.skip(page * size).take(size).toList(),
    total: entries.length,
  );

  @override
  Future<void> addPantry(PantryInput input, String idempotencyKey) async {
    if (!_receipts.add(idempotencyKey)) return;
    entries.add(_entry(_id('80000000'), 1, input));
  }

  static PantryEntry _entry(String id, int version, PantryInput input) =>
      PantryEntry(
        id: id,
        version: version,
        ingredientId: input.ingredientId,
        quantity: input.quantity,
        unit: input.unit,
        expiresAt: input.expiresAt,
        fromCamera: input.recognitionId != null,
      );

  int _current(PantryEntry entry) {
    final index = entries.indexWhere((saved) => saved.id == entry.id);
    if (index < 0) throw const CognitiveFailure('PANTRY_ENTRY_NOT_FOUND');
    if (entries[index].version != entry.version) {
      throw const CognitiveFailure('PANTRY_VERSION_CHANGED');
    }
    return index;
  }

  @override
  Future<void> correctPantry(PantryEntry entry, PantryInput input) async =>
      entries[_current(entry)] = _entry(entry.id, entry.version + 1, input);

  @override
  Future<void> removePantry(PantryEntry entry) async =>
      entries.removeAt(_current(entry));

  @override
  Future<void> consumePantry(
    PantryEntry entry,
    String quantity,
    String idempotencyKey,
  ) async {
    if (_receipts.contains(idempotencyKey)) return;
    final index = _current(entry);
    final left = double.parse(entry.quantity) - double.parse(quantity);
    if (left < 0) {
      throw const CognitiveFailure('PANTRY_INSUFFICIENT_QUANTITY');
    }
    _receipts.add(idempotencyKey);
    if (left == 0) {
      entries.removeAt(index);
    } else {
      entries[index] = PantryEntry(
        id: entry.id,
        version: entry.version + 1,
        ingredientId: entry.ingredientId,
        quantity: left.toStringAsFixed(3).replaceFirst(RegExp(r'\.?0+$'), ''),
        unit: entry.unit,
        expiresAt: entry.expiresAt,
        fromCamera: entry.fromCamera,
      );
    }
  }

  /// Recognition is withheld, exactly like the live provider.
  @override
  Future<Recognition> recognize(Uint8List image, String mimeType) async =>
      throw const CognitiveFailure('RECOGNITION_UNAVAILABLE');

  @override
  Future<void> confirmRecognition(
    String recognitionId,
    PantryInput input,
  ) async => throw const CognitiveFailure('RECOGNITION_UNAVAILABLE');

  @override
  Future<PlanSnapshot> planSnapshot() async => PlanSnapshot(
    id: _id('90000000'),
    noticeVersion: 'allergy-storage-v1',
    notice:
        'Your declared allergy and dietary codes are saved with the plan for '
        'up to 30 days. You can delete the plan earlier.',
  );

  static const _planId = '91000000-0000-4000-8000-000000000001';

  PlanDraft _draft(PlanRequest request, {required bool withCarrots}) =>
      PlanDraft(
        id: withCarrots
            ? '92000000-0000-4000-8000-000000000001'
            : '92000000-0000-4000-8000-000000000002',
        budget: request.budget,
        servings: request.servings,
        basket: BasketCandidate(
          storeId: store,
          items: [
            (listingId: chickenListing, packages: 1),
            (listingId: riceListing, packages: 1),
            if (withCarrots) (listingId: carrotListing, packages: 1),
          ],
          total: withCarrots ? '20.00' : '17.50',
        ),
        meals: [
          for (var day = 1; day <= request.days; day++)
            (
              day: day,
              recipeId: withCarrots && day == 1 ? skillet : friedRice,
              allocations: [
                const Allocation(
                  fromPantry: false,
                  sourceId: chickenListing,
                  ingredientId: chicken,
                  quantity: '150',
                  unit: 'G',
                ),
                withCarrots && day == 1
                    ? const Allocation(
                        fromPantry: false,
                        sourceId: carrotListing,
                        ingredientId: carrots,
                        quantity: '200',
                        unit: 'G',
                      )
                    : const Allocation(
                        fromPantry: false,
                        sourceId: riceListing,
                        ingredientId: rice,
                        quantity: '250',
                        unit: 'G',
                      ),
              ],
            ),
        ],
        leftovers: [
          Allocation(
            fromPantry: false,
            sourceId: chickenListing,
            ingredientId: chicken,
            quantity: '${500 - 150 * request.days}',
            unit: 'G',
          ),
        ],
      );

  PlanResult _result(
    String snapshotId,
    PlanRequest request, {
    PlanOutcome outcome = PlanOutcome.draft,
    bool withCarrots = true,
    bool repaired = false,
  }) {
    final draft = _draft(request, withCarrots: withCarrots);
    final fits = moneyCents(draft.total) <= moneyCents(request.budget);
    return PlanResult(
      snapshotId: snapshotId,
      outcome: fits ? outcome : PlanOutcome.infeasible,
      plan: (id: _planId, version: _planVersion),
      drafts: [if (fits) draft],
      reasons: [if (!fits) 'BUDGET' else if (repaired) 'STOCK'],
      evidence: [if (repaired) (reason: 'STOCK', subjectId: carrotListing)],
      previousDraftId: repaired ? _draft(request, withCarrots: true).id : null,
    );
  }

  PlanRequest _saved(PlanRef plan) {
    final saved = _planned;
    if (saved == null || plan.id != _planId) {
      throw const CognitiveFailure('MEAL_PLAN_NOT_FOUND');
    }
    if (plan.version != _planVersion) {
      throw const CognitiveFailure('STALE_SNAPSHOT');
    }
    return saved;
  }

  bool _withCarrots = true;

  @override
  Future<PlanResult> createPlan(
    PlanRequest request,
    PlanSnapshot snapshot,
  ) async {
    _planned = request;
    _planVersion = 1;
    _withCarrots = true;
    return _result(snapshot.id, request);
  }

  @override
  Future<PlanResult> revalidatePlan(PlanRef plan, String snapshotId) async {
    final request = _saved(plan);
    return changeOnFirstCheck
        ? _repair(snapshotId, request)
        : _result(
            snapshotId,
            request,
            outcome: PlanOutcome.current,
            withCarrots: _withCarrots,
          );
  }

  PlanResult _repair(String snapshotId, PlanRequest request) => _result(
    snapshotId,
    request,
    outcome: PlanOutcome.changed,
    withCarrots: false,
    repaired: true,
  );

  @override
  Future<PlanResult> repairPlan(PlanRef plan, String snapshotId) async {
    final request = _saved(plan);
    changeOnFirstCheck = false;
    return _repair(snapshotId, request);
  }

  @override
  Future<PlanResult> planAlternatives(
    PlanRef plan,
    String snapshotId, {
    String? budget,
    int? servings,
  }) async {
    final saved = _saved(plan);
    return _result(
      snapshotId,
      PlanRequest(
        days: saved.days,
        servings: servings ?? saved.servings,
        budget: budget ?? saved.budget,
        allergies: saved.allergies,
        diets: saved.diets,
      ),
    );
  }

  @override
  Future<PlanResult> confirmPlan(
    PlanRef plan,
    String snapshotId,
    String draftId,
    String idempotencyKey,
  ) async {
    if (_receipts.add(idempotencyKey)) {
      _saved(plan);
      _planVersion++;
      _withCarrots = draftId.endsWith('1');
    }
    return _result(
      snapshotId,
      _planned!,
      outcome: PlanOutcome.current,
      withCarrots: _withCarrots,
    );
  }

  @override
  Future<void> deletePlan(PlanRef plan) async {
    _saved(plan);
    _planned = null;
  }

  @override
  Future<void> sendFeedback(
    ({String id, int version}) recommendation,
    FeedbackEvent event,
    String idempotencyKey, {
    String? correctedIngredientId,
  }) async {
    if (!_personalization.enabled) {
      throw const CognitiveFailure('CONSENT_REQUIRED');
    }
    if (!_receipts.add(idempotencyKey)) return;
    feedback.add(event);
    _personalization = Personalization(
      enabled: true,
      version: _personalization.version,
      hasLearnedState: true,
    );
  }

  @override
  Future<Personalization> personalization() async => _personalization;

  Personalization _changed(Personalization current, {required bool enabled}) {
    if (current.version != _personalization.version) {
      throw const CognitiveFailure('PREFERENCES_VERSION_CHANGED');
    }
    feedback.clear();
    return _personalization = Personalization(
      enabled: enabled,
      version: current.version + 1,
      hasLearnedState: false,
    );
  }

  @override
  Future<Personalization> setPersonalization(
    Personalization current, {
    required bool enabled,
  }) async => _changed(current, enabled: enabled);

  @override
  Future<Personalization> resetPersonalization(Personalization current) async =>
      _changed(current, enabled: current.enabled);
}
