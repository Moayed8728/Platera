import '../../marketplace/data/basket_candidate.dart';
import '../recommendation.dart';

class IngredientRef {
  const IngredientRef({required this.id, required this.name});
  final String id;
  final String name;
}

class RecipeDetails {
  const RecipeDetails({
    required this.id,
    required this.name,
    required this.baseServings,
    required this.ingredients,
    this.preparationMinutes,
  });

  factory RecipeDetails.fromJson(Map<String, dynamic> json) => RecipeDetails(
    id: json['id'] as String,
    name: json['name'] as String,
    baseServings: json['baseServings'] as int,
    preparationMinutes: json['preparationMinutes'] as int?,
    ingredients: _rows(json['ingredients'], IngredientAmount.fromJson),
  );

  final String id;
  final String name;
  final int baseServings;
  final int? preparationMinutes;
  final List<IngredientAmount> ingredients;
}

/// A reviewed swap Java offers for one ingredient. Only a saved plan can use
/// one, after the customer agrees to its condition.
class Substitution {
  const Substitution({
    required this.ingredientId,
    required this.replacementId,
    required this.rationale,
    required this.condition,
  });

  factory Substitution.fromJson(Map<String, dynamic> json) => Substitution(
    ingredientId: json['ingredientId'] as String,
    replacementId: json['replacementId'] as String,
    rationale: json['rationale'] as String,
    condition: json['condition'] as String,
  );

  final String ingredientId;
  final String replacementId;
  final String rationale;
  final String condition;
}

/// Java leaves out lots that weren't confirmed for this long.
const pantryActiveFor = Duration(days: 90);

/// A confirmed pantry lot owned by Java. An unknown expiry stays unknown.
class PantryEntry {
  const PantryEntry({
    required this.id,
    required this.version,
    required this.ingredientId,
    required this.quantity,
    required this.unit,
    this.expiresAt,
    this.storageUntil,
    this.confirmedAt,
    this.fromCamera = false,
  });

  factory PantryEntry.fromJson(Map<String, dynamic> json) => PantryEntry(
    id: json['id'] as String,
    version: json['version'] as int,
    ingredientId: json['ingredientId'] as String,
    quantity: json['quantity'] as String,
    unit: json['unit'] as String,
    expiresAt: _time(json['expiresAt']),
    storageUntil: _time(json['storageUntil']),
    confirmedAt: _time(json['updatedAt']),
    fromCamera: json['source'] == 'CAMERA_CONFIRMED',
  );

  final String id;
  final int version;
  final String ingredientId;
  final String quantity;
  final String unit;
  final DateTime? expiresAt;

  /// Until when the customer said it keeps. Never worked out from the date.
  final DateTime? storageUntil;

  /// When the customer last confirmed the details.
  final DateTime? confirmedAt;
  final bool fromCamera;

  bool inactive(DateTime now) =>
      confirmedAt != null && now.difference(confirmedAt!) >= pantryActiveFor;

  /// Java only counts lots with a confirmed date and storage. Others stay in
  /// the pantry but are never sent for a meal.
  bool usable(DateTime now) =>
      !inactive(now) &&
      (expiresAt?.isAfter(now) ?? false) &&
      (storageUntil?.isAfter(now) ?? false);
}

/// Usable lots as one amount per ingredient and unit, as Java requires.
List<IngredientAmount> pantryAmounts(List<PantryEntry> entries, DateTime now) {
  final thousandths = <(String, String), int>{};
  for (final entry in entries.where((entry) => entry.usable(now))) {
    final [whole, ...rest] = entry.quantity.split('.');
    final part = (rest.firstOrNull ?? '').padRight(3, '0').substring(0, 3);
    thousandths.update(
      (entry.ingredientId, entry.unit),
      (sum) => sum + int.parse('$whole$part'),
      ifAbsent: () => int.parse('$whole$part'),
    );
  }
  return [
    for (final MapEntry(key: (id, unit), :value) in thousandths.entries)
      IngredientAmount(
        ingredientId: id,
        quantity: '${value ~/ 1000}.${'${value % 1000}'.padLeft(3, '0')}'
            .replaceFirst(RegExp(r'\.?0+$'), ''),
        unit: unit,
      ),
  ];
}

class PantryPage {
  const PantryPage({required this.items, required this.total});

  factory PantryPage.fromJson(Map<String, dynamic> json) => PantryPage(
    items: _rows(json['items'], PantryEntry.fromJson),
    total: json['total'] as int,
  );

  final List<PantryEntry> items;
  final int total;
}

/// What the customer confirmed on the pantry form.
class PantryInput {
  const PantryInput({
    required this.ingredientId,
    required this.quantity,
    required this.unit,
    this.expiresAt,
    this.storageUntil,
    this.recognitionId,
  });

  final String ingredientId;
  final String quantity;
  final String unit;
  final DateTime? expiresAt;
  final DateTime? storageUntil;
  final String? recognitionId;

  Map<String, dynamic> toJson() => {
    'ingredientId': ingredientId,
    'quantity': quantity,
    'unit': unit,
    'expiresAt': expiresAt?.toUtc().toIso8601String(),
    'storageUntil': ?storageUntil?.toUtc().toIso8601String(),
    'source': recognitionId == null ? 'MANUAL' : 'CAMERA_CONFIRMED',
    'confirmed': true,
    'recognitionId': ?recognitionId,
  };
}

/// Proposed ingredient for a photo. Never saved without a confirmation.
class Recognition {
  const Recognition({
    required this.id,
    required this.confidence,
    this.label,
    this.ingredientId,
  });

  factory Recognition.fromJson(Map<String, dynamic> json) {
    final known = switch (json['outcome']) {
      'PREDICTED_REQUIRES_CONFIRMATION' => true,
      'UNKNOWN' => false,
      _ => throw const FormatException('Unknown recognition outcome.'),
    };
    return Recognition(
      id: json['recognitionId'] as String,
      confidence: (json['confidence'] as num).toDouble(),
      label: known ? json['label'] as String : null,
      ingredientId: known ? json['ingredientId'] as String? : null,
    );
  }

  final String id;
  final double confidence;
  final String? label;
  final String? ingredientId;
}

class PlanSnapshot {
  const PlanSnapshot({
    required this.id,
    required this.noticeVersion,
    required this.notice,
  });

  factory PlanSnapshot.fromJson(Map<String, dynamic> json) => PlanSnapshot(
    id: json['snapshotId'] as String,
    noticeVersion: json['storageNoticeVersion'] as String,
    notice: json['storageNotice'] as String,
  );

  final String id;
  final String noticeVersion;

  /// How declared allergies and diets are stored; the customer must accept it.
  final String notice;
}

/// Contract codes with the words shown to customers.
const allergyLabels = <String, String>{
  'celery': 'Celery',
  'cereals-containing-gluten': 'Gluten cereals',
  'crustaceans': 'Crustaceans',
  'eggs': 'Eggs',
  'fish': 'Fish',
  'lupin': 'Lupin',
  'milk': 'Milk',
  'molluscs': 'Molluscs',
  'mustard': 'Mustard',
  'peanuts': 'Peanuts',
  'sesame': 'Sesame',
  'soy': 'Soy',
  'sulphites': 'Sulphites',
  'tree-nuts': 'Tree nuts',
};

const dietLabels = <String, String>{
  'halal': 'Halal',
  'vegetarian': 'Vegetarian',
  'vegan': 'Vegan',
  'gluten-free': 'Gluten-free',
  'dairy-free': 'Dairy-free',
};

class PlanRequest {
  const PlanRequest({
    required this.days,
    required this.servings,
    required this.budget,
    this.allergies = const {},
    this.diets = const {},
    this.pantry = const [],
  });

  final int days;
  final int servings;
  final String budget;

  /// Empty only when the customer explicitly said they have none.
  final Set<String> allergies;
  final Set<String> diets;
  final List<PantryEntry> pantry;

  Map<String, dynamic> toJson(PlanSnapshot snapshot) => {
    'snapshotId': snapshot.id,
    'days': days,
    'servings': servings,
    'budget': budget,
    'allergyStatement': allergies.isEmpty ? 'USER_STATED_NONE' : 'REPORTED',
    'allergies': allergies.toList(),
    'dietaryRestrictions': diets.toList(),
    'acceptedStorageNoticeVersion': snapshot.noticeVersion,
    'pantry': [
      for (final entry in pantry)
        {'entryId': entry.id, 'version': entry.version},
    ],
  };
}

class Allocation {
  const Allocation({
    required this.fromPantry,
    required this.sourceId,
    required this.ingredientId,
    required this.quantity,
    required this.unit,
  });

  factory Allocation.fromJson(Map<String, dynamic> json) => Allocation(
    fromPantry: switch (json['sourceKind']) {
      'PANTRY' => true,
      'LISTING' => false,
      _ => throw const FormatException('Unknown allocation source.'),
    },
    sourceId: json['sourceId'] as String,
    ingredientId: json['ingredientId'] as String,
    quantity: json['quantity'] as String,
    unit: json['unit'] as String,
  );

  final bool fromPantry;
  final String sourceId;
  final String ingredientId;
  final String quantity;
  final String unit;
}

typedef PlannedMeal = ({
  int day,
  String recipeId,
  List<Allocation> allocations,
});

typedef PlanSwap = ({
  String recipeId,
  String ingredientId,
  String replacementId,
});

class PlanDraft {
  const PlanDraft({
    required this.id,
    required this.budget,
    required this.servings,
    required this.basket,
    required this.meals,
    required this.leftovers,
    this.swaps = const [],
  });

  factory PlanDraft.fromJson(Map<String, dynamic> json) => PlanDraft(
    id: json['draftId'] as String,
    budget: json['budget'] as String,
    servings: json['servings'] as int,
    basket: json['basket'] == null
        ? null
        : BasketCandidate.fromJson(json['basket'] as Map<String, dynamic>),
    meals: _rows(
      json['entries'],
      (row) => (
        day: row['day'] as int,
        recipeId: row['recipeId'] as String,
        allocations: _rows(row['allocations'], Allocation.fromJson),
      ),
    ),
    leftovers: _rows(json['leftovers'], Allocation.fromJson),
    swaps: _rows(
      json['substitutions'] ?? const <dynamic>[],
      (row) => (
        recipeId: row['recipeId'] as String,
        ingredientId: row['ingredientId'] as String,
        replacementId: row['replacementId'] as String,
      ),
    ),
  );

  final String id;
  final String budget;
  final int servings;

  /// One shared basket for every day; null when the pantry covers the plan.
  final BasketCandidate? basket;
  final List<PlannedMeal> meals;
  final List<Allocation> leftovers;

  /// Swaps the customer agreed to, each for one recipe.
  final List<PlanSwap> swaps;

  List<int> get days => {for (final meal in meals) meal.day}.toList()..sort();
  String get total => basket?.total ?? '0.00';
}

enum PlanOutcome {
  draft('DRAFT'),
  current('CURRENT'),
  changed('CHANGED'),
  infeasible('INFEASIBLE'),
  needsClarification('NEEDS_CLARIFICATION');

  const PlanOutcome(this.apiValue);
  final String apiValue;
}

class PlanResult {
  const PlanResult({
    required this.snapshotId,
    required this.outcome,
    required this.drafts,
    required this.reasons,
    this.plan,
    this.evidence = const [],
    this.quote,
    this.minimumFeasibleCost,
  });

  factory PlanResult.fromJson(Map<String, dynamic> json) {
    final outcome = PlanOutcome.values
        .where((value) => value.apiValue == json['outcome'])
        .firstOrNull;
    final drafts = _rows(json['drafts'], PlanDraft.fromJson);
    final failed =
        outcome == PlanOutcome.infeasible ||
        outcome == PlanOutcome.needsClarification;
    if (outcome == null || failed != drafts.isEmpty) {
      throw const FormatException('Drafts disagree with the plan outcome.');
    }
    final plan = json['plan'] as Map<String, dynamic>?;
    return PlanResult(
      snapshotId: json['snapshotId'] as String,
      outcome: outcome,
      drafts: drafts,
      reasons: (json['reasons'] as List<dynamic>).cast<String>(),
      minimumFeasibleCost: json['minimumFeasibleCost'] as String?,
      plan: plan == null
          ? null
          : (id: plan['planId'] as String, version: plan['version'] as int),
      evidence: _rows(
        json['evidence'] ?? const <dynamic>[],
        (row) => (
          reason: row['reason'] as String,
          subjectId: row['subjectId'] as String,
        ),
      ),
      quote: json['cartQuote'] == null
          ? null
          : CartQuote.fromJson(json['cartQuote'] as Map<String, dynamic>),
    );
  }

  final String snapshotId;
  final PlanOutcome outcome;
  final List<PlanDraft> drafts;
  final List<String> reasons;
  final String? minimumFeasibleCost;
  final ({String id, int version})? plan;
  final List<({String reason, String subjectId})> evidence;

  /// Sent only after a confirmation, for moving the basket into the cart.
  final CartQuote? quote;
}

/// One supported change to a saved plan. Java accepts exactly one at a time,
/// so allergies and diets can never be part of it.
class PlanChange {
  const PlanChange.budget(String value) : json = ('budget', value);
  const PlanChange.servings(int value) : json = ('servings', value);
  const PlanChange.pantry({required bool include})
    : json = ('includePantry', include);
  PlanChange.recipe(int day, String recipeId)
    : json = ('recipe', {'day': day, 'recipeId': recipeId});

  /// Only after the customer agreed to the swap's condition.
  PlanChange.swap(String recipeId, Substitution swap)
    : json = (
        'substitution',
        {
          'recipeId': recipeId,
          'ingredientId': swap.ingredientId,
          'replacementId': swap.replacementId,
          'condition': swap.condition,
          'confirmed': true,
        },
      );

  final (String, Object) json;

  /// The day whose meal the customer asked to change, if that was the change.
  int? get day => switch (json) {
    ('recipe', {'day': final int day}) => day,
    _ => null,
  };
  Map<String, Object> toJson() => {json.$1: json.$2};
}

class Personalization {
  const Personalization({
    required this.enabled,
    required this.version,
    required this.hasLearnedState,
  });

  factory Personalization.fromJson(Map<String, dynamic> json) =>
      Personalization(
        enabled: json['enabled'] as bool,
        version: json['version'] as int,
        hasLearnedState: json['hasLearnedState'] as bool,
      );

  final bool enabled;
  final int version;
  final bool hasLearnedState;
}

enum FeedbackEvent {
  accept('ACCEPT'),
  reject('REJECT'),
  correct('CORRECT');

  const FeedbackEvent(this.apiValue);
  final String apiValue;
}

DateTime? _time(Object? value) =>
    value == null ? null : DateTime.parse(value as String);

List<T> _rows<T>(Object? value, T Function(Map<String, dynamic>) parse) =>
    List.unmodifiable(
      (value! as List<dynamic>).map(
        (row) => parse(row as Map<String, dynamic>),
      ),
    );
