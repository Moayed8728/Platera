import '../recommendation.dart';
import 'cognitive_fixtures.dart';
import 'cognitive_models.dart';
import 'cognitive_repository.dart';
import 'conversation.dart';

/// In-memory double of the proposed conversation contract, for previews and
/// tests. It follows the rules for consent, revisions, replay, expiry and open
/// restrictions, and understands only the sample sentences below. It isn't NLP.
mixin SyntheticConversations {
  var memory = const ConversationMemory(enabled: false, version: 0);
  final _open = <String, Conversation>{};
  final _proposals = <String, ConversationProposal>{};
  final _created = <String, String>{};
  final _confirmed = <String, (String, int)>{};
  int _next = 0;

  static final _nothing = ConversationFacts({
    for (final field in FactField.values)
      field: field == FactField.allergyStatement
          ? 'UNPROVIDED'
          : field.isList
          ? const <String>[]
          : null,
  });

  static const _names = {
    'carrots': SyntheticCognitiveRepository.carrots,
    'chicken breast': SyntheticCognitiveRepository.chicken,
    'eggs': SyntheticCognitiveRepository.eggs,
    'green beans': SyntheticCognitiveRepository.greenBeans,
    'jasmine rice': SyntheticCognitiveRepository.rice,
  };

  void _consented() {
    if (!memory.enabled) throw const CognitiveFailure('CONSENT_REQUIRED');
  }

  Conversation _owned(String id, [int? revision]) {
    _consented();
    final conversation = _open[id];
    if (conversation == null ||
        DateTime.now().isAfter(conversation.expiresAt)) {
      endConversation(id);
      throw const CognitiveFailure('CONVERSATION_NOT_FOUND');
    }
    if (revision != null && conversation.revision != revision) {
      throw const CognitiveFailure('CONVERSATION_CHANGED');
    }
    return conversation;
  }

  /// As when Java deletes it at its end.
  void endConversation(String id) {
    _open.remove(id);
    _proposals.remove(id);
  }

  Future<ConversationMemory> conversationMemory() async => memory;

  Future<ConversationMemory> setConversationMemory(
    ConversationMemory current, {
    required bool enabled,
  }) async {
    if (current.version != memory.version) {
      throw const CognitiveFailure('CONVERSATION_MEMORY_VERSION_CHANGED');
    }
    if (!enabled) {
      _open.clear();
      _proposals.clear();
    }
    return memory = ConversationMemory(
      enabled: enabled,
      version: current.version + 1,
    );
  }

  Future<List<Conversation>> conversations() async =>
      memory.enabled ? _open.values.toList() : const [];

  Future<Conversation> conversation(String id) async => _owned(id);

  Future<ConversationTurn> startConversation(
    String text,
    ConversationMemory consent,
    String idempotencyKey,
  ) async {
    _consented();
    if (_created[idempotencyKey] case final id?) {
      final saved = _owned(id);
      return ConversationTurn(conversation: saved, proposal: _proposals[id]);
    }
    if (_open.length >= maximumConversations) {
      throw const CognitiveFailure('CONVERSATION_LIMIT');
    }
    final id = _conversationId('76000000');
    _created[idempotencyKey] = id;
    _save(id, 0, _nothing);
    return _turn(id, text);
  }

  Future<ConversationTurn> continueConversation(
    Conversation conversation,
    String text,
  ) async {
    _owned(conversation.id, conversation.revision);
    return _turn(conversation.id, text);
  }

  Future<Conversation> confirmConversation(
    Conversation conversation,
    String proposalId,
    String idempotencyKey, {
    required bool acceptSafetyChange,
  }) async {
    if (_replayed(idempotencyKey) case final done?) return done;
    final current = _owned(conversation.id, conversation.revision);
    final proposal = _proposals[current.id];
    if (proposal?.id != proposalId) {
      throw const CognitiveFailure('PROPOSAL_EXPIRED');
    }
    if (proposal!.relaxes && !acceptSafetyChange) {
      throw const CognitiveFailure('SAFETY_CONFIRMATION_REQUIRED');
    }
    return _apply(
      current,
      idempotencyKey,
      ConversationFacts({
        ...current.facts.values,
        for (final change in proposal.changes) change.field: change.after,
      }),
    );
  }

  Future<Conversation> dropOpenRestrictions(
    Conversation conversation,
    String idempotencyKey,
  ) async {
    if (_replayed(idempotencyKey) case final done?) return done;
    final current = _owned(conversation.id, conversation.revision);
    return _apply(current, idempotencyKey, current.facts);
  }

  Future<void> deleteConversation(Conversation conversation) async =>
      endConversation(conversation.id);

  Conversation? _replayed(String key) {
    final done = _confirmed[key];
    return done == null ? null : _owned(done.$1, done.$2);
  }

  Conversation _apply(
    Conversation current,
    String key,
    ConversationFacts facts,
  ) {
    _proposals.remove(current.id);
    _confirmed[key] = (current.id, current.revision + 1);
    return _save(current.id, current.revision + 1, facts);
  }

  Conversation _save(
    String id,
    int revision,
    ConversationFacts facts, [
    List<String> openRestrictions = const [],
  ]) => _open[id] = Conversation(
    id: id,
    revision: revision,
    expiresAt: DateTime.now().add(const Duration(minutes: 30)),
    facts: facts,
    openRestrictions: openRestrictions,
  );

  String _conversationId(String prefix) =>
      '$prefix-0000-4000-8000-${(++_next).toString().padLeft(12, '0')}';

  ConversationTurn _turn(String id, String text) {
    final current = _open[id]!;
    final facts = current.facts;
    final said = text.trim().toLowerCase();
    final after = <FactField, Object?>{};
    final unclear = <String>[];
    // A new message replaces the open proposal, but never an open question.
    final open = {...current.openRestrictions};
    _proposals.remove(id);

    RegExpMatch? match(String pattern) => RegExp(pattern).firstMatch(said);
    if (match(r'rm ?(\d+)') case final found?) {
      after[FactField.budget] = '${found.group(1)}.00';
    }
    if (match(r'for (\d+)') case final found?) {
      after[FactField.servings] = int.parse(found.group(1)!);
    }
    if (match(r'(\d) days') case final found?) {
      after[FactField.days] = int.parse(found.group(1)!);
    }
    const excluded = FactField.excludedIngredientIds;
    if (match(r'without (.+)$') case final found?) {
      if (_names[found.group(1)] case final food?) {
        after[excluded] = [
          ...{...facts.ids(excluded), food},
        ];
      } else {
        unclear.add('excluded_ingredients.UNKNOWN');
      }
      open.add('EXCLUSION');
    }
    if (match(r'^(.+) (?:is|are) fine') case final found?) {
      final food = _names[found.group(1)];
      if (facts.ids(excluded).contains(food)) {
        after[excluded] = [
          for (final other in facts.ids(excluded))
            if (other != food) other,
        ];
      }
    }
    if (said.contains('allerg')) {
      final codes = [
        for (final MapEntry(:key, :value) in allergyLabels.entries)
          if (said.contains(value.toLowerCase())) key,
      ];
      if (codes.isEmpty) {
        unclear.add('allergies.UNKNOWN');
      } else {
        after[FactField.allergyStatement] = 'REPORTED';
        after[FactField.allergies] = [
          ...{...facts.ids(FactField.allergies), ...codes},
        ];
      }
      open.add('ALLERGY');
    }
    for (final MapEntry(:key, :value) in dietLabels.entries) {
      if (said.contains(value.toLowerCase())) {
        after[FactField.dietaryRestrictions] = [
          ...{...facts.ids(FactField.dietaryRestrictions), key},
        ];
        open.add('DIET');
      }
    }

    final changes = [
      for (final MapEntry(:key, :value) in after.entries)
        if ('$value' != '${facts.values[key]}')
          FactChange(
            field: key,
            before: facts.values[key],
            after: value,
            relaxes:
                key == excluded &&
                (value! as List<String>).length < facts.ids(excluded).length,
          ),
    ];
    if (changes.isEmpty && unclear.isEmpty && after.isEmpty) {
      unclear.add('REQUEST_REQUIRES_CLARIFICATION');
    }
    final saved = _save(id, current.revision, facts, [...open]);
    if (unclear.isNotEmpty || changes.isEmpty) {
      return ConversationTurn(conversation: saved, clarifications: unclear);
    }
    final proposal = _proposals[id] = ConversationProposal(
      id: _conversationId('77000000'),
      changes: changes,
    );
    return ConversationTurn(conversation: saved, proposal: proposal);
  }

  /// The remembered facts as a sentence the sample assistant answers.
  String sentenceFor(ConversationRef reference) {
    final current = _owned(reference.id, reference.revision);
    if (current.openRestrictions.isNotEmpty) {
      throw const CognitiveFailure('RESTRICTION_OPEN');
    }
    final facts = current.facts;
    if (facts.ids(FactField.allergies).isNotEmpty ||
        facts.ids(FactField.dietaryRestrictions).isNotEmpty) {
      return 'allergies and diets can\'t be checked for one meal';
    }
    final leftOut = [
      for (final MapEntry(:key, :value) in _names.entries)
        if (facts.ids(FactField.excludedIngredientIds).contains(value)) key,
    ];
    return [
      'RM${facts.budget} for ${facts.servings}',
      if (leftOut.isNotEmpty) 'without ${leftOut.join(' and ')}',
    ].join(' ');
  }
}
