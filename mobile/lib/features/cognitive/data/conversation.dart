import 'cognitive_models.dart';

/// Remembered conversations (CONVERSATION_CUSTOMER_CONTRACT.md). Java keeps
/// them; the app shows its latest answer and saves nothing on the device.
class ConversationMemory {
  const ConversationMemory({required this.enabled, required this.version});

  factory ConversationMemory.fromJson(Map<String, dynamic> json) =>
      ConversationMemory(
        enabled: json['enabled'] as bool,
        version: json['version'] as int,
      );

  final bool enabled;
  final int version;
}

/// Most conversations one customer can have at a time.
const maximumConversations = 3;

/// Everything a conversation can remember, in the order it is shown.
enum FactField {
  budget,
  servings,
  days,
  maximumMinutes,
  requiredIngredientIds,
  excludedIngredientIds,
  preferredIngredientIds,
  dietaryRestrictions,
  allergyStatement,
  allergies;

  bool get isList => switch (this) {
    requiredIngredientIds ||
    excludedIngredientIds ||
    preferredIngredientIds ||
    dietaryRestrictions ||
    allergies => true,
    _ => false,
  };

  bool get isRestriction => switch (this) {
    excludedIngredientIds || dietaryRestrictions || allergies => true,
    _ => false,
  };

  /// A value of the wrong type is refused: it couldn't be shown correctly.
  /// The same goes for a diet or allergy outside the fixed lists.
  Object? read(Object? value) => switch (this) {
    dietaryRestrictions => _codes(value, dietLabels),
    allergies => _codes(value, allergyLabels),
    budget => value as String?,
    servings || days || maximumMinutes => value as int?,
    allergyStatement => value as String?,
    _ => _strings(value),
  };

  static List<String> _strings(Object? value) =>
      List.unmodifiable((value as List<dynamic>).cast<String>());

  static List<String> _codes(Object? value, Map<String, String> known) {
    final codes = _strings(value);
    if (!codes.every(known.containsKey)) {
      throw const FormatException('Unknown diet or allergy code.');
    }
    return codes;
  }
}

class ConversationFacts {
  const ConversationFacts(this.values);

  factory ConversationFacts.fromJson(Map<String, dynamic> json) =>
      ConversationFacts(
        Map.unmodifiable({
          for (final field in FactField.values)
            field: field.read(json[field.name]),
        }),
      );

  final Map<FactField, Object?> values;

  List<String> ids(FactField field) =>
      values[field] as List<String>? ?? const [];
  String? get budget => values[FactField.budget] as String?;
  int? get servings => values[FactField.servings] as int?;
  int? get days => values[FactField.days] as int?;
  int? get minutes => values[FactField.maximumMinutes] as int?;
}

class Conversation {
  const Conversation({
    required this.id,
    required this.revision,
    required this.expiresAt,
    required this.facts,
    this.openRestrictions = const [],
  });

  factory Conversation.fromJson(Map<String, dynamic> json) => Conversation(
    id: json['id'] as String,
    revision: json['revision'] as int,
    expiresAt: DateTime.parse(json['expiresAt'] as String),
    facts: ConversationFacts.fromJson(json['facts'] as Map<String, dynamic>),
    openRestrictions: List.unmodifiable(
      (json['openRestrictions'] as List<dynamic>).cast<String>(),
    ),
  );

  final String id;
  final int revision;
  final DateTime expiresAt;
  final ConversationFacts facts;

  /// ALLERGY, DIET or EXCLUSION: mentioned, but not answered yet. Java refuses
  /// to search while there is one.
  final List<String> openRestrictions;
}

class FactChange {
  const FactChange({
    required this.field,
    required this.before,
    required this.after,
    required this.relaxes,
  });

  factory FactChange.fromJson(Map<String, dynamic> json) {
    // An unknown field is refused: nobody can agree to what isn't shown.
    final field = FactField.values
        .where((value) => value.name == json['field'])
        .firstOrNull;
    if (field == null) throw const FormatException('Unknown field.');
    final before = field.read(json['before']);
    final after = field.read(json['after']);
    return FactChange(
      field: field,
      before: before,
      after: after,
      relaxes:
          json['relaxesRestriction'] as bool ||
          // Java decides. This only ever adds a question.
          (field.isRestriction &&
              (before! as List<String>).any(
                (value) => !(after! as List<String>).contains(value),
              )),
    );
  }

  final FactField field;
  final Object? before;
  final Object? after;

  /// Removes something that protects the customer; needs its own yes.
  final bool relaxes;
}

class ConversationProposal {
  const ConversationProposal({required this.id, required this.changes});

  factory ConversationProposal.fromJson(Map<String, dynamic> json) {
    final changes = [
      for (final change in json['changes'] as List<dynamic>)
        FactChange.fromJson(change as Map<String, dynamic>),
    ];
    if (changes.isEmpty) throw const FormatException('Empty proposal.');
    return ConversationProposal(
      id: json['id'] as String,
      changes: List.unmodifiable(changes),
    );
  }

  final String id;
  final List<FactChange> changes;

  bool get relaxes => changes.any((change) => change.relaxes);
}

/// Java's answer to one message. Nothing has changed until it is confirmed.
class ConversationTurn {
  const ConversationTurn({
    required this.conversation,
    this.proposal,
    this.clarifications = const [],
  });

  factory ConversationTurn.fromJson(Map<String, dynamic> json) {
    final outcome = json['outcome'];
    if (!const {
      'PROPOSED',
      'UNCHANGED',
      'NEEDS_CLARIFICATION',
    }.contains(outcome)) {
      throw const FormatException('Unknown conversation outcome.');
    }
    final proposal = json['proposal'];
    if ((outcome == 'PROPOSED') != (proposal != null)) {
      throw const FormatException('Proposal disagrees with the outcome.');
    }
    return ConversationTurn(
      conversation: Conversation.fromJson(
        json['conversation'] as Map<String, dynamic>,
      ),
      proposal: proposal == null
          ? null
          : ConversationProposal.fromJson(proposal as Map<String, dynamic>),
      clarifications: List.unmodifiable(
        (json['clarifications'] as List<dynamic>).cast<String>(),
      ),
    );
  }

  final Conversation conversation;
  final ConversationProposal? proposal;
  final List<String> clarifications;
}
