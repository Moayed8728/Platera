import '../marketplace/data/basket_candidate.dart';

/// One confirmed state of a remembered conversation.
typedef ConversationRef = ({String id, int revision});

class MealRequest {
  MealRequest(String text, {this.pantry = const []})
    : text = text.trim(),
      conversation = null {
    if (this.text.isEmpty || this.text.runes.length > 500) {
      throw const FormatException('Enter between 1 and 500 characters.');
    }
  }

  /// Asks with the facts Java remembers instead of a sentence.
  const MealRequest.conversation(ConversationRef this.conversation)
    : text = '',
      pantry = const [];

  final String text;
  final ConversationRef? conversation;

  /// Amounts the customer confirmed for this request.
  final List<IngredientAmount> pantry;

  Map<String, dynamic> toJson() => switch (conversation) {
    final conversation? => {
      'contractVersion': 3,
      'conversationId': conversation.id,
      'expectedRevision': conversation.revision,
    },
    null => {
      'contractVersion': 2,
      'text': text,
      if (pantry.isNotEmpty)
        'confirmedInputs': {
          'pantry': [for (final amount in pantry) amount.toJson()],
        },
    },
  };
}

class IngredientAmount {
  const IngredientAmount({
    required this.ingredientId,
    required this.quantity,
    required this.unit,
  });

  factory IngredientAmount.fromJson(Map<String, dynamic> json) =>
      IngredientAmount(
        ingredientId: json['ingredientId'] as String,
        quantity: json['quantity'] as String,
        unit: json['unit'] as String,
      );

  final String ingredientId;
  final String quantity;
  final String unit;

  Map<String, dynamic> toJson() => {
    'ingredientId': ingredientId,
    'quantity': quantity,
    'unit': unit,
  };
}

enum RecommendationOutcome {
  recommended('RECOMMENDED'),
  noFeasibleRecipe('NO_FEASIBLE_RECIPE'),
  needsClarification('NEEDS_CLARIFICATION'),

  /// Nothing was proven either way, for example because stock just changed.
  incomplete('INCOMPLETE');

  const RecommendationOutcome(this.apiValue);
  final String apiValue;
}

/// Java's answer to a meal request. Unknown outcomes and results that
/// disagree with the outcome are rejected instead of being shown.
class RecommendationResponse {
  const RecommendationResponse(
    this.outcome,
    this.results, {
    this.clarifications = const [],
    this.budget,
    this.servings,
    this.allergyStatement,
    this.understoodFields = const {},
    this.preferredIngredientIds = const {},
  });

  factory RecommendationResponse.fromJson(Map<String, dynamic> json) {
    final outcome = RecommendationOutcome.values
        .where((value) => value.apiValue == json['outcome'])
        .firstOrNull;
    if (outcome == null) {
      throw const FormatException('Unknown recommendation outcome.');
    }
    final results = (json['results'] as List<dynamic>)
        .map(
          (result) => Recommendation.fromJson(result as Map<String, dynamic>),
        )
        .toList(growable: false);
    if ((outcome == RecommendationOutcome.recommended) != results.isNotEmpty) {
      throw const FormatException('Results disagree with the outcome.');
    }
    final parsed = json['parsed'] as Map<String, dynamic>?;
    return RecommendationResponse(
      outcome,
      List.unmodifiable(results),
      clarifications: List.unmodifiable(
        (json['clarifications'] as List<dynamic>? ?? const []).cast<String>(),
      ),
      budget: parsed?['budget'] as String?,
      servings: parsed?['servings'] as int?,
      allergyStatement: parsed?['allergyStatement'] as String?,
      preferredIngredientIds: {
        ...?(parsed?['preferredIngredientIds'] as List<dynamic>?)
            ?.cast<String>(),
      },
      understoodFields: {
        for (final item
            in parsed?['observations'] as List<dynamic>? ?? const [])
          (item as Map<String, dynamic>)['field'] as String,
      },
    );
  }

  final RecommendationOutcome outcome;
  final List<Recommendation> results;

  /// Stable reason codes, never free text to show directly.
  final List<String> clarifications;

  /// What Java understood and checked, which may differ from what was typed.
  final String? budget;
  final int? servings;
  final String? allergyStatement;
  final Set<String> understoodFields;

  /// Foods the customer named without requiring them, so a match may lack one.
  final Set<String> preferredIngredientIds;

  /// A new budget or serving count can be tried without losing anything the
  /// customer asked for. False when the request held other requirements, so a
  /// what-if can never quietly drop an allergy or a diet.
  bool get onlyBudgetAndServings =>
      budget != null &&
      servings != null &&
      allergyStatement == 'UNPROVIDED' &&
      understoodFields.difference(const {
        'budget',
        'servings',
        'meal_types',
      }).isEmpty;

  /// Java understood the request and searched, but found no meal it could
  /// check. The code alone doesn't say so: it is also used when an allergy or
  /// diet stopped the search, and then a higher budget must not be suggested.
  bool get searchedWithoutMatch =>
      clarifications.contains('AUTHORITATIVE_EVIDENCE_REQUIRED') &&
      budget != null &&
      servings != null &&
      const {'UNPROVIDED', 'USER_STATED_NONE'}.contains(allergyStatement) &&
      !understoodFields.contains('dietary_requirements');
}

/// Doesn't claim the budget is the cause: a product without checked details
/// might have fitted.
const searchedWithoutMatchMessage =
    'PLATERA found no meal it could check for this. A higher budget may help. '
    'Products without checked details were left out.';

typedef MatchEvidence = ({
  String ingredientId,
  String listingId,
  String suppliedQuantity,
  String unit,
  String method,
});

class Recommendation {
  const Recommendation({
    required this.recipeId,
    required this.storeId,
    required this.items,
    required this.total,
    required this.explanation,
    this.evidence = const [],
    this.quote,
    this.feedback,
  });

  factory Recommendation.fromJson(Map<String, dynamic> json) {
    final basket = BasketCandidate.fromJson(json);
    final id = json['recommendationId'];
    final version = json['recommendationVersion'];
    return Recommendation(
      recipeId: json['recipeId'] as String,
      storeId: basket.storeId,
      items: basket.items,
      total: basket.total,
      explanation: json['explanation'] as String,
      evidence: List.unmodifiable(
        (json['allocationEvidence'] as List<dynamic>? ?? const []).map((item) {
          final row = item as Map<String, dynamic>;
          return (
            ingredientId: row['ingredientId'] as String,
            listingId: row['listingId'] as String,
            suppliedQuantity: row['suppliedQuantity'] as String,
            unit: row['unit'] as String,
            method: row['method'] as String,
          );
        }),
      ),
      quote: json['cartQuote'] == null
          ? null
          : CartQuote.fromJson(json['cartQuote'] as Map<String, dynamic>),
      feedback: id is String && version is int
          ? (id: id, version: version)
          : null,
    );
  }

  final String recipeId;
  final String storeId;
  final List<({String listingId, int packages})> items;
  final String total;
  final String explanation;
  final List<MatchEvidence> evidence;

  /// Lets the customer move this basket into the cart. Java may leave it out.
  final CartQuote? quote;

  /// The reference Java needs to accept feedback on this match.
  final ({String id, int version})? feedback;

  BasketCandidate get basket =>
      BasketCandidate(storeId: storeId, items: items, total: total);
}
