import 'dart:typed_data';

import '../../marketplace/data/basket_candidate.dart';
import '../../marketplace/data/marketplace_repository.dart';
import '../recommendation.dart';
import 'cognitive_models.dart';
import 'cognitive_repository.dart';
import 'conversation_fixtures.dart';

/// Synthetic, in-memory double of the cognitive contracts for debug previews
/// and tests. It follows the contract rules (versions, replay, consent), but
/// its answers are fixed samples over the synthetic Marketplace catalogue.
/// It performs no reasoning and never recognises a photo.
class SyntheticCognitiveRepository
    with SyntheticConversations
    implements CognitiveRepository {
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
  static const greenBeans = '30000000-0000-4000-8000-000000000014';
  static const skillet = '60000000-0000-4000-8000-000000000011';
  static const friedRice = '60000000-0000-4000-8000-000000000012';

  static const _ingredients = [
    IngredientRef(id: carrots, name: 'carrots'),
    IngredientRef(id: chicken, name: 'chicken breast'),
    IngredientRef(id: eggs, name: 'eggs'),
    IngredientRef(id: greenBeans, name: 'green beans'),
    IngredientRef(id: rice, name: 'jasmine rice'),
  ];

  static const _recipes = [
    RecipeDetails(
      id: skillet,
      name: 'Chicken and carrot skillet',
      baseServings: 2,
      preparationMinutes: 25,
      ingredients: [
        IngredientAmount(ingredientId: chicken, quantity: '300', unit: 'G'),
        IngredientAmount(ingredientId: carrots, quantity: '200', unit: 'G'),
      ],
    ),
    RecipeDetails(
      id: friedRice,
      name: 'Chicken fried rice',
      baseServings: 2,
      preparationMinutes: 25,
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
    'Makan malam untuk dua orang, bajet RM20': 'RM20 for 2',
  };

  final entries = <PantryEntry>[];
  final feedback = <FeedbackEvent>[];

  /// Quotes this double issued, for tests that also fake the cart.
  final quotes = <String, CartQuote>{};
  final _receipts = <String>{};
  final _capabilities = <String, String?>{};

  /// Consent version each match was issued under.
  final _issued = <String, int>{};
  var _personalization = const Personalization(
    enabled: false,
    version: 0,
    hasLearnedState: false,
  );
  final _plans = <String, _Plan>{};
  int _sequence = 0;

  String _id(String prefix) =>
      '$prefix-0000-4000-8000-${(++_sequence).toString().padLeft(12, '0')}';

  static const _prices = {
    chickenListing: 1200,
    riceListing: 550,
    carrotListing: 250,
  };

  static BasketCandidate? _basket(Map<String, int> packages) => packages.isEmpty
      ? null
      : BasketCandidate(
          storeId: store,
          items: [
            for (final MapEntry(:key, :value) in packages.entries)
              (listingId: key, packages: value),
          ],
          total: moneyText(
            packages.entries.fold(
              0,
              (sum, line) => sum + _prices[line.key]! * line.value,
            ),
          ),
        );

  CartQuote _quote(BasketCandidate basket) {
    final quote = CartQuote(
      id: _id('91000000'),
      basket: basket,
      unitPrices: [
        for (final item in basket.items) moneyText(_prices[item.listingId]!),
      ],
    );
    return quotes[quote.id] = quote;
  }

  static RecommendationResponse _unanswered(
    String code, {
    RecommendationOutcome outcome = RecommendationOutcome.needsClarification,
  }) => RecommendationResponse(
    outcome,
    const [],
    allergyStatement: 'UNRESOLVED',
    clarifications: [code],
  );

  /// The same sentence forms as Java, over the sample ingredients.
  @override
  Future<RecommendationResponse> recommend(MealRequest request) async {
    if (request.conversation case final conversation?) {
      return recommend(MealRequest(sentenceFor(conversation)));
    }
    final text = _prompts[request.text] ?? request.text;
    final form = RegExp(
      r'^RM ?(\d+(?:\.\d{1,2})?) for (\d+)(?: (using|without|with) (.+))?$',
    ).firstMatch(text);
    final clause = [
      for (final name in form?.group(4)?.split(' and ') ?? const <String>[])
        _ingredients
            .where((item) => item.name == name.toLowerCase())
            .firstOrNull
            ?.id,
    ];
    final owned = {
      for (final item in pantryAmounts(entries, DateTime.now()))
        item.ingredientId: double.parse(item.quantity),
    };
    if (request.pantry.any(
      (item) => double.parse(item.quantity) > (owned[item.ingredientId] ?? 0),
    )) {
      return _unanswered('CONFIRMED_INPUTS_NOT_SUPPORTED');
    }
    if (form == null || clause.contains(null)) {
      return _unanswered(
        RegExp(r'\b(two|three|2|3) days\b').hasMatch(text)
            ? 'USE_MEAL_PLAN_WORKFLOW'
            : RegExp(r'\b(seafood|allerg)').hasMatch(text)
            ? 'AUTHORITATIVE_EVIDENCE_REQUIRED'
            : text.contains('pantry')
            ? 'CONFIRM_PANTRY_QUANTITIES'
            : RegExp(r'\b(using|cook|without)\b').hasMatch(text)
            ? 'CONFIRM_BUDGET_SERVINGS_AND_INGREDIENTS'
            : 'REQUEST_REQUIRES_CLARIFICATION',
      );
    }
    final budget = normalizeMaximumPrice(form.group(1)!);
    final servings = int.parse(form.group(2)!);
    final packages = (servings / 2).ceil();
    // As with live Java: "with" is a wish and doesn't limit the matches.
    final wish = form.group(3) == 'with';
    final options = <(RecipeDetails, BasketCandidate)>[];
    for (final recipe in _recipes) {
      final needed = {
        for (final item in recipe.ingredients)
          item.ingredientId: double.parse(item.quantity) * servings / 2,
      };
      if (!wish &&
          clause.any(
            (id) => needed.containsKey(id) != (form.group(3) == 'using'),
          )) {
        continue;
      }
      final basket = _basket({
        for (final MapEntry(:key, :value) in needed.entries)
          if (!request.pantry.any(
            (item) =>
                item.ingredientId == key &&
                double.parse(item.quantity) >= value,
          ))
            _listingOf[key]!: packages,
      });
      if (basket == null) {
        return _unanswered(
          'PANTRY_ONLY_OUTSIDE_BASKET_CONTRACT',
          outcome: RecommendationOutcome.incomplete,
        );
      }
      if (moneyCents(basket.total) <= moneyCents(budget)) {
        options.add((recipe, basket));
      }
    }
    return RecommendationResponse(
      options.isEmpty
          ? RecommendationOutcome.noFeasibleRecipe
          : RecommendationOutcome.recommended,
      [
        for (final (recipe, basket) in options)
          Recommendation(
            recipeId: recipe.id,
            storeId: store,
            items: basket.items,
            total: basket.total,
            explanation:
                'Synthetic sample: this basket covers $servings servings '
                'within your RM$budget budget.',
            evidence: [
              for (final item in basket.items)
                (
                  ingredientId: _ingredientOf(item.listingId),
                  listingId: item.listingId,
                  suppliedQuantity:
                      '${(item.listingId == riceListing ? 1000 : 500) * item.packages}',
                  unit: 'G',
                  method: 'EXACT',
                ),
            ],
            quote: _quote(basket),
            feedback: _reference(),
          ),
      ],
      budget: budget,
      servings: servings,
      allergyStatement: 'UNPROVIDED',
      preferredIngredientIds: {if (wish) ...clause.nonNulls},
      understoodFields: {
        'budget',
        'servings',
        if (clause.isNotEmpty)
          wish
              ? 'preferred_ingredients'
              : form.group(3) == 'using'
              ? 'required_ingredients'
              : 'excluded_ingredients',
      },
    );
  }

  static const _listingOf = {
    chicken: chickenListing,
    rice: riceListing,
    carrots: carrotListing,
  };

  static String _ingredientOf(String listing) =>
      _listingOf.entries.firstWhere((entry) => entry.value == listing).key;

  ({String id, int version}) _reference() {
    final id = _id('70000000');
    _issued[id] = _personalization.version;
    return (id: id, version: 0);
  }

  @override
  Future<RecipeDetails?> recipe(String recipeId) async =>
      _recipes.where((recipe) => recipe.id == recipeId).firstOrNull;

  @override
  Future<List<Substitution>> substitutions(String ingredientId) async => [
    if (ingredientId == carrots)
      const Substitution(
        ingredientId: carrots,
        replacementId: greenBeans,
        rationale: 'Synthetic sample: green beans keep a similar bite.',
        condition: 'Only for the sample skillet, with your approval.',
      ),
  ];

  @override
  Future<List<IngredientRef>> ingredients() async => _ingredients;

  @override
  Future<PantryPage> pantry({int page = 0, int size = 100}) async => PantryPage(
    items: entries.skip(page * size).take(size).toList(),
    total: entries.length,
  );

  @override
  Future<String> pantryCapability() async {
    final id = _id('81000000');
    _capabilities[id] = null;
    return id;
  }

  @override
  Future<void> addPantry(
    PantryInput input,
    String capability,
    String idempotencyKey,
  ) async {
    if (!_capabilities.containsKey(capability)) {
      throw const CognitiveFailure('PANTRY_CAPABILITY_NOT_FOUND');
    }
    final command = '$idempotencyKey ${input.toJson()}';
    if (_capabilities[capability] case final used?) {
      if (used == command) return;
      throw const CognitiveFailure('IDEMPOTENCY_CONFLICT');
    }
    _capabilities[capability] = command;
    entries.add(_entry(capability, 1, input));
  }

  static PantryEntry _entry(String id, int version, PantryInput input) =>
      PantryEntry(
        id: id,
        version: version,
        ingredientId: input.ingredientId,
        quantity: input.quantity,
        unit: input.unit,
        expiresAt: input.expiresAt,
        storageUntil: input.storageUntil,
        confirmedAt: DateTime.now(),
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
        storageUntil: entry.storageUntil,
        confirmedAt: entry.confirmedAt,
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

  /// One sample dinner per day. Every day shares the same packages.
  PlanDraft _draft(
    List<String> recipes, {
    required String budget,
    required int servings,
    bool pantryCarrots = false,
    List<PlanSwap> swaps = const [],
  }) {
    // The sample's green beans come from the pantry, so nothing is bought.
    final swapped = swaps.isNotEmpty && recipes.contains(skillet);
    final packages = (servings / 2).ceil();
    Allocation use(String ingredient, int grams) {
      final home = pantryCarrots && ingredient == carrots;
      return Allocation(
        fromPantry: home,
        sourceId: home
            ? entries.firstWhere((entry) => entry.ingredientId == carrots).id
            : _listingOf[ingredient]!,
        ingredientId: ingredient,
        quantity: '$grams',
        unit: 'G',
      );
    }

    return PlanDraft(
      id: _id('92000000'),
      budget: budget,
      servings: servings,
      basket: _basket({
        chickenListing: packages,
        if (recipes.contains(friedRice)) riceListing: packages,
        if (recipes.contains(skillet) && !pantryCarrots && !swapped)
          carrotListing: packages,
      }),
      meals: [
        for (final (index, recipe) in recipes.indexed)
          (
            day: index + 1,
            recipeId: recipe,
            allocations: [
              use(chicken, 75 * servings),
              recipe == skillet
                  ? swapped
                        ? Allocation(
                            fromPantry: true,
                            sourceId: '82000000-0000-4000-8000-0000000000aa',
                            ingredientId: greenBeans,
                            quantity: '${100 * servings}',
                            unit: 'G',
                          )
                        : use(carrots, 100 * servings)
                  : use(rice, 125 * servings),
            ],
          ),
      ],
      leftovers: [
        use(chicken, 500 * packages - 75 * servings * recipes.length),
      ],
      swaps: swapped ? swaps : const [],
    );
  }

  _Plan _owned(PlanRef ref) {
    final plan = _plans[ref.id];
    if (plan == null) throw const CognitiveFailure('MEAL_PLAN_NOT_FOUND');
    if (plan.version != ref.version) {
      throw const CognitiveFailure('PLAN_VERSION_CHANGED');
    }
    return plan;
  }

  /// Stores a draft the customer may confirm with this snapshot.
  PlanResult _proposed(
    String id,
    String snapshotId,
    PlanDraft draft,
    PlanOutcome outcome, [
    String? reason,
  ]) {
    final plan = _plans[id]!;
    final fits = moneyCents(draft.total) <= moneyCents(draft.budget);
    if (fits) plan.proposals[draft.id] = (snapshotId, plan.version, draft);
    return PlanResult(
      snapshotId: snapshotId,
      outcome: fits ? outcome : PlanOutcome.infeasible,
      plan: (id: id, version: plan.version),
      drafts: [if (fits) draft],
      reasons: [if (!fits) 'BUDGET' else ?reason],
    );
  }

  static List<String> _recipesOf(PlanDraft draft) => [
    for (final meal in draft.meals) meal.recipeId,
  ];

  static bool _carrotsAtHome(PlanDraft draft) => draft.meals
      .expand((meal) => meal.allocations)
      .any((use) => use.fromPantry && use.ingredientId == carrots);

  @override
  Future<List<PlanResult>> plans({int page = 0, int size = 20}) async => [
    for (final MapEntry(:key, :value)
        in _plans.entries.toList().reversed.skip(page * size).take(size))
      PlanResult(
        snapshotId: value.proposals[value.selected.id]!.$1,
        outcome: PlanOutcome.current,
        plan: (id: key, version: value.version),
        drafts: [value.selected],
        reasons: const [],
      ),
  ];

  @override
  Future<PlanResult> createPlan(
    PlanRequest request,
    PlanSnapshot snapshot,
  ) async {
    PlanResult refused(PlanOutcome outcome, String reason, {String? minimum}) =>
        PlanResult(
          snapshotId: snapshot.id,
          outcome: outcome,
          drafts: const [],
          reasons: [reason],
          minimumFeasibleCost: minimum,
        );
    // As with live Java: no reviewed allergy or diet facts, so no plan.
    if (request.allergies.isNotEmpty || request.diets.isNotEmpty) {
      return refused(PlanOutcome.needsClarification, 'UNVERIFIED_FACT');
    }
    final draft = _draft(
      [skillet, for (var day = 2; day <= request.days; day++) friedRice],
      budget: request.budget,
      servings: request.servings,
      pantryCarrots: request.pantry.any((e) => e.ingredientId == carrots),
    );
    if (moneyCents(draft.total) > moneyCents(request.budget)) {
      return refused(PlanOutcome.infeasible, 'BUDGET', minimum: draft.total);
    }
    final id = _id('93000000');
    _plans[id] = _Plan(draft);
    return _proposed(id, snapshot.id, draft, PlanOutcome.draft);
  }

  @override
  Future<PlanResult> revalidatePlan(PlanRef plan, String snapshotId) async {
    final old = _owned(plan).selected;
    final soldOut =
        changeOnFirstCheck &&
        (old.basket?.items.any((item) => item.listingId == carrotListing) ??
            false);
    if (soldOut) changeOnFirstCheck = false;
    return _proposed(
      plan.id,
      snapshotId,
      _draft(
        soldOut ? [for (final _ in old.meals) friedRice] : _recipesOf(old),
        budget: old.budget,
        servings: old.servings,
        pantryCarrots: _carrotsAtHome(old),
        swaps: old.swaps,
      ),
      soldOut ? PlanOutcome.changed : PlanOutcome.current,
      soldOut ? 'STOCK' : null,
    );
  }

  @override
  Future<PlanResult> planAlternatives(
    PlanRef plan,
    String snapshotId,
    PlanChange change,
  ) async {
    final old = _owned(plan).selected;
    final (name, value) = change.json;
    final recipes = _recipesOf(old);
    if (value case {'day': final int day, 'recipeId': final String recipe}) {
      recipes[day - 1] = recipe;
    }
    final now = DateTime.now();
    return _proposed(
      plan.id,
      snapshotId,
      _draft(
        recipes,
        budget: name == 'budget' ? value as String : old.budget,
        servings: name == 'servings' ? value as int : old.servings,
        pantryCarrots: name == 'includePantry'
            ? value == true &&
                  entries.any((e) => e.ingredientId == carrots && e.usable(now))
            : _carrotsAtHome(old),
        swaps: switch (value) {
          {
            'recipeId': final String recipeId,
            'ingredientId': final String ingredientId,
            'replacementId': final String replacementId,
          } =>
            [
              (
                recipeId: recipeId,
                ingredientId: ingredientId,
                replacementId: replacementId,
              ),
            ],
          _ => old.swaps,
        },
      ),
      PlanOutcome.changed,
      'PREFERENCE_CHANGED',
    );
  }

  @override
  Future<PlanResult> confirmPlan(
    PlanRef plan,
    String snapshotId,
    String draftId,
    String idempotencyKey,
  ) async {
    final saved = _plans[plan.id];
    if (saved == null) throw const CognitiveFailure('MEAL_PLAN_NOT_FOUND');
    if (!_receipts.contains(idempotencyKey)) {
      _owned(plan);
      final proposal = saved.proposals[draftId];
      if (proposal == null) {
        throw const CognitiveFailure('MEAL_PLAN_DRAFT_NOT_FOUND');
      }
      final (snapshot, base, draft) = proposal;
      if (snapshot != snapshotId || base != plan.version) {
        throw const CognitiveFailure('STALE_SNAPSHOT');
      }
      _receipts.add(idempotencyKey);
      saved
        ..version += 1
        ..selected = draft;
    }
    final basket = saved.selected.basket;
    return PlanResult(
      snapshotId: snapshotId,
      outcome: PlanOutcome.current,
      plan: (id: plan.id, version: saved.version),
      drafts: [saved.selected],
      reasons: const [],
      quote: basket == null ? null : _quote(basket),
    );
  }

  @override
  Future<void> deletePlan(PlanRef plan) async {
    _owned(plan);
    _plans.remove(plan.id);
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
    final issued = _issued[recommendation.id];
    if (issued == null) {
      throw const CognitiveFailure('RECOMMENDATION_NOT_FOUND');
    }
    if (issued != _personalization.version) {
      throw const CognitiveFailure('PREFERENCES_VERSION_CHANGED');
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

class _Plan {
  _Plan(this.selected);
  int version = 0;
  PlanDraft selected;

  /// Snapshot, base version and draft for everything still confirmable.
  final proposals = <String, (String, int, PlanDraft)>{};
}
