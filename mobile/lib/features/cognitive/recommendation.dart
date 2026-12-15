class MealRequest {
  MealRequest(String text) : text = text.trim() {
    if (this.text.isEmpty || this.text.runes.length > 500) {
      throw const FormatException('Enter between 1 and 500 characters.');
    }
  }

  final String text;

  Map<String, dynamic> toJson() => {'text': text};
}

enum RecommendationOutcome { recommended, noFeasibleRecipe, needsClarification }

/// Model for the draft public response. The recommendation route opens in a later task.
class RecommendationResponse {
  const RecommendationResponse(this.outcome, this.results);

  factory RecommendationResponse.fromJson(Map<String, dynamic> json) {
    final outcome = switch (json['outcome']) {
      'RECOMMENDED' => RecommendationOutcome.recommended,
      'NO_FEASIBLE_RECIPE' => RecommendationOutcome.noFeasibleRecipe,
      'NEEDS_CLARIFICATION' => RecommendationOutcome.needsClarification,
      _ => throw const FormatException('Unknown recommendation outcome.'),
    };
    final results = (json['results'] as List<dynamic>)
        .map(
          (result) => Recommendation.fromJson(result as Map<String, dynamic>),
        )
        .toList(growable: false);
    if ((outcome == RecommendationOutcome.recommended) != results.isNotEmpty) {
      throw const FormatException('Results disagree with the outcome.');
    }
    return RecommendationResponse(outcome, List.unmodifiable(results));
  }

  final RecommendationOutcome outcome;
  final List<Recommendation> results;
}

class Recommendation {
  const Recommendation({
    required this.recipeId,
    required this.storeId,
    required this.items,
    required this.total,
    required this.explanation,
  });

  factory Recommendation.fromJson(Map<String, dynamic> json) {
    final items = (json['items'] as List<dynamic>)
        .map((item) {
          final row = item as Map<String, dynamic>;
          final packages = row['packages'] as int;
          if (packages < 1) {
            throw const FormatException('Package counts must be positive.');
          }
          return (listingId: row['listingId'] as String, packages: packages);
        })
        .toList(growable: false);
    final total = json['total'] as String;
    if (!RegExp(r'^(0|[1-9][0-9]{0,9})\.[0-9]{2}$').hasMatch(total)) {
      throw const FormatException('Expected a decimal total.');
    }
    return Recommendation(
      recipeId: json['recipeId'] as String,
      storeId: json['storeId'] as String,
      items: List.unmodifiable(items),
      total: total,
      explanation: json['explanation'] as String,
    );
  }

  final String recipeId;
  final String storeId;
  final List<({String listingId, int packages})> items;
  final String total;
  final String explanation;
}
