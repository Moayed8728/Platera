import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/cognitive/recommendation.dart';

void main() {
  test('serializes valid meal text', () {
    expect(MealRequest('  RM20 dinner for two ').toJson(), {
      'text': 'RM20 dinner for two',
    });
    expect(() => MealRequest(' '), throwsFormatException);
  });

  test('decodes an empty feasible result set', () {
    final response = RecommendationResponse.fromJson({
      'outcome': 'NO_FEASIBLE_RECIPE',
      'results': <dynamic>[],
    });
    expect(response.outcome, RecommendationOutcome.noFeasibleRecipe);
    expect(response.results, isEmpty);
  });

  test('rejects a recommended outcome without candidates', () {
    expect(
      () => RecommendationResponse.fromJson({
        'outcome': 'RECOMMENDED',
        'results': <dynamic>[],
      }),
      throwsFormatException,
    );
  });
}
