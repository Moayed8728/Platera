import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../recommendation.dart';
import 'cognitive_fixtures.dart';
import 'cognitive_models.dart';

final cognitiveRepositoryProvider = Provider<CognitiveRepository>((ref) {
  const fixtures = bool.fromEnvironment('PLATERA_COGNITIVE_FIXTURES');
  if (fixtures) {
    if (!kDebugMode) {
      throw StateError(
        'Cognitive fixtures are only supported in debug builds.',
      );
    }
    return SyntheticCognitiveRepository(changeOnFirstCheck: true);
  }
  return DioCognitiveRepository(ref.watch(apiClientProvider));
});

/// The approved customer cognitive operations, all answered by Java.
abstract interface class CognitiveRepository {
  Future<RecommendationResponse> recommend(MealRequest request);

  /// Null when Java offers no details for this recipe.
  Future<RecipeDetails?> recipe(String recipeId);

  /// Canonical ingredients a customer can pick from.
  Future<List<IngredientRef>> ingredients();

  Future<PantryPage> pantry({int page = 0, int size = 100});
  Future<void> addPantry(PantryInput input, String idempotencyKey);
  Future<void> correctPantry(PantryEntry entry, PantryInput input);
  Future<void> removePantry(PantryEntry entry);
  Future<void> consumePantry(
    PantryEntry entry,
    String quantity,
    String idempotencyKey,
  );

  Future<Recognition> recognize(Uint8List image, String mimeType);
  Future<void> confirmRecognition(String recognitionId, PantryInput input);

  Future<PlanSnapshot> planSnapshot();
  Future<PlanResult> createPlan(PlanRequest request, PlanSnapshot snapshot);
  Future<PlanResult> revalidatePlan(PlanRef plan, String snapshotId);
  Future<PlanResult> repairPlan(PlanRef plan, String snapshotId);
  Future<PlanResult> planAlternatives(
    PlanRef plan,
    String snapshotId, {
    String? budget,
    int? servings,
  });
  Future<PlanResult> confirmPlan(
    PlanRef plan,
    String snapshotId,
    String draftId,
    String idempotencyKey,
  );
  Future<void> deletePlan(PlanRef plan);

  Future<void> sendFeedback(
    ({String id, int version}) recommendation,
    FeedbackEvent event,
    String idempotencyKey, {
    String? correctedIngredientId,
  });

  Future<Personalization> personalization();
  Future<Personalization> setPersonalization(
    Personalization current, {
    required bool enabled,
  });
  Future<Personalization> resetPersonalization(Personalization current);
}

typedef PlanRef = ({String id, int version});

/// A rejected or unanswered request. [code] is Java's problem code or one of
/// the constants below.
class CognitiveFailure implements Exception {
  const CognitiveFailure(this.code);

  /// No answer arrived, so the outcome is unknown.
  static const network = 'NETWORK';

  /// The contract exists but this Java build has no provider for it.
  static const notProvided = 'NOT_PROVIDED';
  static const invalidResponse = 'INVALID_RESPONSE';

  final String code;

  @override
  String toString() => 'CognitiveFailure($code)';
}

class DioCognitiveRepository implements CognitiveRepository {
  const DioCognitiveRepository(this._client);
  final Dio _client;

  @override
  Future<RecommendationResponse> recommend(MealRequest request) => _json(
    () => _client.post('/api/v1/recommendations', data: request.toJson()),
    RecommendationResponse.fromJson,
  );

  @override
  Future<RecipeDetails?> recipe(String recipeId) async {
    try {
      return await _json(
        () => _client.get('/api/v1/recipes/$recipeId'),
        RecipeDetails.fromJson,
      );
    } on CognitiveFailure catch (failure) {
      // Java refuses unopened routes with 403 and unknown recipes with 404.
      if (failure.code == 'FORBIDDEN' ||
          failure.code == CognitiveFailure.notProvided ||
          failure.code.endsWith('NOT_FOUND')) {
        return null;
      }
      rethrow;
    }
  }

  /// No customer ingredient lookup is in the contracts yet; only merchants
  /// have one. Names are never guessed from product titles.
  @override
  Future<List<IngredientRef>> ingredients() =>
      Future.error(const CognitiveFailure(CognitiveFailure.notProvided));

  @override
  Future<PantryPage> pantry({int page = 0, int size = 100}) => _json(
    () => _client.get(
      '/api/v1/pantry',
      queryParameters: {'page': page, 'size': size},
    ),
    PantryPage.fromJson,
  );

  @override
  Future<void> addPantry(PantryInput input, String idempotencyKey) => _send(
    () => _client.post(
      '/api/v1/pantry',
      data: input.toJson(),
      options: _once(idempotencyKey),
    ),
  );

  @override
  Future<void> correctPantry(PantryEntry entry, PantryInput input) => _send(
    () => _client.patch(
      '/api/v1/pantry/${entry.id}',
      data: {...input.toJson(), 'expectedVersion': entry.version},
    ),
  );

  @override
  Future<void> removePantry(PantryEntry entry) => _send(
    () => _client.delete(
      '/api/v1/pantry/${entry.id}',
      queryParameters: {'expectedVersion': entry.version},
    ),
  );

  @override
  Future<void> consumePantry(
    PantryEntry entry,
    String quantity,
    String idempotencyKey,
  ) => _send(
    () => _client.post(
      '/api/v1/pantry/${entry.id}/consumptions',
      data: {
        'expectedVersion': entry.version,
        'quantity': quantity,
        'confirmed': true,
      },
      options: _once(idempotencyKey),
    ),
  );

  @override
  Future<Recognition> recognize(Uint8List image, String mimeType) => _json(
    () => _client.post(
      '/api/v1/ingredient-recognitions',
      data: image,
      options: Options(
        contentType: mimeType,
        headers: {Headers.contentLengthHeader: image.length},
      ),
    ),
    Recognition.fromJson,
  );

  @override
  Future<void> confirmRecognition(String recognitionId, PantryInput input) =>
      _send(
        () => _client.post(
          '/api/v1/ingredient-recognitions/$recognitionId/confirm',
          data: {
            'ingredientId': input.ingredientId,
            'quantity': input.quantity,
            'unit': input.unit,
            'userConfirmed': true,
          },
        ),
      );

  @override
  Future<PlanSnapshot> planSnapshot() => _json(
    () => _client.post('/api/v1/meal-plan-snapshots'),
    PlanSnapshot.fromJson,
  );

  @override
  Future<PlanResult> createPlan(PlanRequest request, PlanSnapshot snapshot) =>
      _json(
        () =>
            _client.post('/api/v1/meal-plans', data: request.toJson(snapshot)),
        PlanResult.fromJson,
      );

  @override
  Future<PlanResult> revalidatePlan(PlanRef plan, String snapshotId) =>
      _plan(plan, snapshotId, 'revalidate');

  @override
  Future<PlanResult> repairPlan(PlanRef plan, String snapshotId) =>
      _plan(plan, snapshotId, 'repair');

  @override
  Future<PlanResult> planAlternatives(
    PlanRef plan,
    String snapshotId, {
    String? budget,
    int? servings,
  }) => _plan(plan, snapshotId, 'alternatives', {
    'change': {'budget': ?budget, 'servings': ?servings},
  });

  @override
  Future<PlanResult> confirmPlan(
    PlanRef plan,
    String snapshotId,
    String draftId,
    String idempotencyKey,
  ) => _plan(plan, snapshotId, 'confirm', {
    'draftId': draftId,
    'userConfirmed': true,
  }, _once(idempotencyKey));

  Future<PlanResult> _plan(
    PlanRef plan,
    String snapshotId,
    String action, [
    Map<String, Object> extra = const {},
    Options? options,
  ]) => _json(
    () => _client.post(
      '/api/v1/meal-plans/${plan.id}/$action',
      data: {
        'expectedVersion': plan.version,
        'snapshotId': snapshotId,
        ...extra,
      },
      options: options,
    ),
    PlanResult.fromJson,
  );

  @override
  Future<void> deletePlan(PlanRef plan) => _send(
    () => _client.delete(
      '/api/v1/meal-plans/${plan.id}',
      queryParameters: {'expectedVersion': plan.version},
    ),
  );

  @override
  Future<void> sendFeedback(
    ({String id, int version}) recommendation,
    FeedbackEvent event,
    String idempotencyKey, {
    String? correctedIngredientId,
  }) => _send(
    () => _client.post(
      '/api/v1/recommendations/${recommendation.id}/feedback',
      data: {
        'event': event.apiValue,
        'recommendationVersion': recommendation.version,
        if (correctedIngredientId != null)
          'correction': {'ingredientId': correctedIngredientId},
      },
      options: _once(idempotencyKey),
    ),
  );

  static const _preferences = '/api/v1/cognitive-preferences';

  @override
  Future<Personalization> personalization() =>
      _json(() => _client.get(_preferences), Personalization.fromJson);

  @override
  Future<Personalization> setPersonalization(
    Personalization current, {
    required bool enabled,
  }) => _json(
    () => _client.patch(
      _preferences,
      data: {'expectedVersion': current.version, 'enabled': enabled},
    ),
    Personalization.fromJson,
  );

  @override
  Future<Personalization> resetPersonalization(Personalization current) =>
      _json(
        () => _client.delete(
          _preferences,
          queryParameters: {'expectedVersion': current.version},
        ),
        Personalization.fromJson,
      );

  static Options _once(String key) =>
      Options(headers: {'Idempotency-Key': key});

  static Future<T> _json<T>(
    Future<Response<Map<String, dynamic>>> Function() request,
    T Function(Map<String, dynamic>) parse,
  ) async {
    final response = await _send(request);
    try {
      return parse(response.data!);
    } on FormatException {
      throw const CognitiveFailure(CognitiveFailure.invalidResponse);
    } on TypeError {
      throw const CognitiveFailure(CognitiveFailure.invalidResponse);
    }
  }

  static Future<Response<T>> _send<T>(
    Future<Response<T>> Function() request,
  ) async {
    try {
      return await request();
    } on DioException catch (failure) {
      final response = failure.response;
      if (response == null) {
        throw const CognitiveFailure(CognitiveFailure.network);
      }
      final Object? body = response.data;
      if (body is Map && body['code'] is String) {
        throw CognitiveFailure(body['code'] as String);
      }
      // Every PLATERA provider names its problem. A 404 without a code means
      // no controller answered.
      throw CognitiveFailure(
        response.statusCode == 404
            ? CognitiveFailure.notProvided
            : 'HTTP_${response.statusCode}',
      );
    }
  }
}
