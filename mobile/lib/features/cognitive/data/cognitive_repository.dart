import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../recommendation.dart';
import 'cognitive_fixtures.dart';
import 'cognitive_models.dart';
import 'conversation.dart';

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

  /// Reviewed swaps for one ingredient, for information.
  Future<List<Substitution>> substitutions(String ingredientId);

  /// Canonical ingredients a customer can pick from.
  Future<List<IngredientRef>> ingredients();

  Future<PantryPage> pantry({int page = 0, int size = 100});

  /// Permission to create one entry. Reused with the same key and details
  /// when an answer is lost, so an item is never added twice.
  Future<String> pantryCapability();
  Future<void> addPantry(
    PantryInput input,
    String capability,
    String idempotencyKey,
  );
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
  Future<List<PlanResult>> plans({int page = 0, int size = 20});
  Future<PlanResult> createPlan(PlanRequest request, PlanSnapshot snapshot);

  /// The same plan again, or a repair proposal when it no longer works.
  Future<PlanResult> revalidatePlan(PlanRef plan, String snapshotId);
  Future<PlanResult> planAlternatives(
    PlanRef plan,
    String snapshotId,
    PlanChange change,
  );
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

  /// Proposed operations, not in Java yet: CONVERSATION_CUSTOMER_CONTRACT.md.
  Future<ConversationMemory> conversationMemory();
  Future<ConversationMemory> setConversationMemory(
    ConversationMemory current, {
    required bool enabled,
  });
  Future<List<Conversation>> conversations();
  Future<Conversation> conversation(String id);
  Future<ConversationTurn> startConversation(
    String text,
    ConversationMemory consent,
    String idempotencyKey,
  );
  Future<ConversationTurn> continueConversation(
    Conversation conversation,
    String text,
  );
  Future<Conversation> confirmConversation(
    Conversation conversation,
    String proposalId,
    String idempotencyKey, {
    required bool acceptSafetyChange,
  });

  /// Search without an allergy, diet or food that was mentioned but never
  /// answered. Only after the customer's own separate yes.
  Future<Conversation> dropOpenRestrictions(
    Conversation conversation,
    String idempotencyKey,
  );
  Future<void> deleteConversation(Conversation conversation);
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
      if (failure.code == 'RECIPE_NOT_FOUND') return null;
      rethrow;
    }
  }

  @override
  Future<List<Substitution>> substitutions(String ingredientId) => _json(
    () => _client.get('/api/v1/ingredients/$ingredientId/substitutions'),
    (Map<String, dynamic> body) =>
        _list(body['items'] as List<dynamic>, Substitution.fromJson),
  );

  @override
  Future<List<IngredientRef>> ingredients() => _json(
    () => _client.get('/api/v1/pantry/ingredients'),
    (List<dynamic> rows) => _list(
      rows,
      (row) =>
          IngredientRef(id: row['id'] as String, name: row['name'] as String),
    ),
  );

  @override
  Future<PantryPage> pantry({int page = 0, int size = 100}) => _json(
    () => _client.get(
      '/api/v1/pantry',
      queryParameters: {'page': page, 'size': size},
    ),
    PantryPage.fromJson,
  );

  @override
  Future<String> pantryCapability() => _json(
    () => _client.post('/api/v1/pantry/create-capabilities'),
    (Map<String, dynamic> body) => body['id'] as String,
  );

  @override
  Future<void> addPantry(
    PantryInput input,
    String capability,
    String idempotencyKey,
  ) => _send(
    () => _client.post(
      '/api/v1/pantry',
      data: {...input.toJson(), 'createCapabilityId': capability},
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
  Future<List<PlanResult>> plans({int page = 0, int size = 20}) => _json(
    () => _client.get(
      '/api/v1/meal-plans',
      queryParameters: {'page': page, 'size': size},
    ),
    (List<dynamic> rows) => _list(rows, PlanResult.fromJson),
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
  Future<PlanResult> planAlternatives(
    PlanRef plan,
    String snapshotId,
    PlanChange change,
  ) => _plan(plan, snapshotId, 'alternatives', {'change': change.toJson()});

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

  static const _memory = '/api/v1/conversation-memory';
  static const _conversations = '/api/v1/conversations';

  @override
  Future<ConversationMemory> conversationMemory() =>
      _json(() => _client.get(_memory), ConversationMemory.fromJson);

  @override
  Future<ConversationMemory> setConversationMemory(
    ConversationMemory current, {
    required bool enabled,
  }) => _json(
    () => _client.patch(
      _memory,
      data: {'expectedVersion': current.version, 'enabled': enabled},
    ),
    ConversationMemory.fromJson,
  );

  @override
  Future<List<Conversation>> conversations() => _json(
    () => _client.get(_conversations),
    (Map<String, dynamic> body) =>
        _list(body['items'] as List<dynamic>, Conversation.fromJson),
  );

  @override
  Future<Conversation> conversation(String id) =>
      _json(() => _client.get('$_conversations/$id'), Conversation.fromJson);

  @override
  Future<ConversationTurn> startConversation(
    String text,
    ConversationMemory consent,
    String idempotencyKey,
  ) => _json(
    () => _client.post(
      _conversations,
      data: {'text': text, 'consentVersion': consent.version},
      options: _once(idempotencyKey),
    ),
    ConversationTurn.fromJson,
  );

  @override
  Future<ConversationTurn> continueConversation(
    Conversation conversation,
    String text,
  ) => _json(
    () => _client.post(
      '$_conversations/${conversation.id}/turns',
      data: {'text': text, 'expectedRevision': conversation.revision},
    ),
    ConversationTurn.fromJson,
  );

  @override
  Future<Conversation> confirmConversation(
    Conversation conversation,
    String proposalId,
    String idempotencyKey, {
    required bool acceptSafetyChange,
  }) => _confirm(conversation, idempotencyKey, {
    'proposalId': proposalId,
    'acceptSafetyChange': acceptSafetyChange,
  });

  @override
  Future<Conversation> dropOpenRestrictions(
    Conversation conversation,
    String idempotencyKey,
  ) => _confirm(conversation, idempotencyKey, {
    'dropOpenRestriction': true,
    'acceptSafetyChange': true,
  });

  Future<Conversation> _confirm(
    Conversation conversation,
    String idempotencyKey,
    Map<String, Object> body,
  ) => _json(
    () => _client.post(
      '$_conversations/${conversation.id}/confirmations',
      data: {...body, 'expectedRevision': conversation.revision},
      options: _once(idempotencyKey),
    ),
    Conversation.fromJson,
  );

  @override
  Future<void> deleteConversation(Conversation conversation) =>
      _send(() => _client.delete('$_conversations/${conversation.id}'));

  static Options _once(String key) =>
      Options(headers: {'Idempotency-Key': key});

  static List<T> _list<T>(
    List<dynamic> rows,
    T Function(Map<String, dynamic>) parse,
  ) => List.unmodifiable(rows.map((row) => parse(row as Map<String, dynamic>)));

  static Future<T> _json<T, B>(
    Future<Response<dynamic>> Function() request,
    T Function(B) parse,
  ) async {
    final response = await _send(request);
    try {
      return parse(response.data as B);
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
