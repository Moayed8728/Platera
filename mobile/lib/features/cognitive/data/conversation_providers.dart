import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/session/session.dart';
import '../../marketplace/data/checkout_repository.dart';
import '../recommendation.dart';
import 'cognitive_providers.dart';
import 'cognitive_repository.dart';
import 'conversation.dart';

/// The customer's own setting. Fails while Java has no conversation service.
final conversationMemoryProvider =
    FutureProvider.autoDispose<ConversationMemory>((ref) {
      ref.watch(sessionProvider.select((session) => session.profile?.id));
      return ref.watch(cognitiveRepositoryProvider).conversationMemory();
    }, retry: (_, _) => null);

final conversationsProvider = FutureProvider.autoDispose<List<Conversation>>((
  ref,
) {
  ref.watch(sessionProvider.select((session) => session.profile?.id));
  return ref.watch(cognitiveRepositoryProvider).conversations();
}, retry: (_, _) => null);

class ConversationState {
  const ConversationState({this.open, this.turn});

  /// The conversation the customer chose. The app never chooses one.
  final Conversation? open;

  /// Java's answer to the last message, until it is confirmed or replaced.
  final ConversationTurn? turn;
}

final conversationProvider =
    NotifierProvider<ConversationController, ConversationState>(
      ConversationController.new,
    );

/// Every action returns a message for the customer when it didn't work.
class ConversationController extends Notifier<ConversationState> {
  /// A lost answer is retried with the same key, so nothing happens twice.
  final _keys = <String, String>{};
  int _latest = 0;
  bool _busy = false;

  @override
  ConversationState build() {
    ref.watch(sessionProvider.select((session) => session.profile?.id));
    _latest++;
    _busy = false;
    _keys.clear();
    return const ConversationState();
  }

  CognitiveRepository get _repository => ref.read(cognitiveRepositoryProvider);

  void open(Conversation conversation) =>
      state = ConversationState(open: conversation);

  /// Back to the list. Java keeps the conversation until it ends.
  void leave() => _clear();

  Future<String?> send(String text) => _run(() async {
    final open = state.open;
    final turn = open == null
        ? await _once(
            'create $text',
            (key) async => _repository.startConversation(
              text,
              await ref.read(conversationMemoryProvider.future),
              key,
            ),
          )
        : await _repository.continueConversation(open, text);
    return ConversationState(open: turn.conversation, turn: turn);
  });

  Future<String?> confirm({required bool acceptSafetyChange}) => _run(() async {
    final proposal = state.turn!.proposal!;
    return ConversationState(
      open: await _once(
        'confirm ${proposal.id}',
        (key) => _repository.confirmConversation(
          state.open!,
          proposal.id,
          key,
          acceptSafetyChange: acceptSafetyChange,
        ),
      ),
    );
  });

  /// The customer's separate yes to searching without what they mentioned.
  Future<String?> dropOpenRestrictions() => _run(() async {
    final open = state.open!;
    return ConversationState(
      open: await _once(
        'drop ${open.id} ${open.revision}',
        (key) => _repository.dropOpenRestrictions(open, key),
      ),
    );
  });

  /// Reads the open conversation again, for example once it may have ended.
  Future<String?> refresh() async {
    final open = state.open;
    if (open == null || _busy) return null;
    final problem = await _run(() async {
      final now = await _repository.conversation(open.id);
      return ConversationState(
        open: now,
        turn: now.revision == open.revision ? state.turn : null,
      );
    });
    // Unreachable past its end: don't keep showing it.
    if (problem != null &&
        ref.mounted &&
        state.open == open &&
        DateTime.now().isAfter(open.expiresAt)) {
      _clear();
    }
    return problem;
  }

  Future<String?> delete(Conversation conversation) => _run(() async {
    await _repository.deleteConversation(conversation);
    return state.open?.id == conversation.id
        ? const ConversationState()
        : state;
  });

  Future<String?> setMemory(ConversationMemory current, bool enabled) =>
      _run(() async {
        try {
          await _repository.setConversationMemory(current, enabled: enabled);
        } finally {
          // The switch shows what Java saved, never what was tapped.
          if (ref.mounted) ref.invalidate(conversationMemoryProvider);
        }
        return const ConversationState();
      });

  /// Uses only confirmed facts, checked by Java against [Conversation.revision].
  Future<String?> search() async {
    final open = state.open!;
    await ref
        .read(assistantProvider.notifier)
        .ask(MealRequest.conversation((id: open.id, revision: open.revision)));
    if (!ref.mounted || state.open != open) return null;
    return switch (ref.read(assistantProvider).answer?.error) {
      CognitiveFailure(:final code) && final failure
          when _recoverable.contains(code) =>
        _run(() => throw failure),
      _ => null,
    };
  }

  static const _reload = {
    'CONVERSATION_CHANGED',
    'PROPOSAL_EXPIRED',
    'RESTRICTION_OPEN',
    'IDEMPOTENCY_CONFLICT',
  };
  static const _recoverable = {
    ..._reload,
    'CONVERSATION_NOT_FOUND',
    'CONSENT_REQUIRED',
  };

  Future<T> _once<T>(
    String action,
    Future<T> Function(String key) request,
  ) async {
    final key = _keys.putIfAbsent(action, newCheckoutIdempotencyKey);
    try {
      final result = await request(key);
      _keys.remove(action);
      return result;
    } on CognitiveFailure catch (failure) {
      // Only a lost answer leaves the outcome open.
      if (failure.code != CognitiveFailure.network) _keys.remove(action);
      rethrow;
    }
  }

  Future<String?> _run(Future<ConversationState> Function() action) async {
    if (_busy) return null;
    _busy = true;
    final mine = ++_latest;
    // An answer for the previous customer is dropped.
    bool current() => ref.mounted && mine == _latest;
    try {
      final next = await action();
      if (!current()) return null;
      if (next.open == null) {
        _clear();
      } else {
        state = next;
      }
      ref.invalidate(conversationsProvider);
      return null;
    } catch (error) {
      if (!current()) return null;
      if (error is CognitiveFailure) {
        await _recover(error.code, current);
      }
      return _message(error);
    } finally {
      if (current()) _busy = false;
    }
  }

  Future<void> _recover(String code, bool Function() current) async {
    if (code == 'CONSENT_REQUIRED') {
      _clear();
      ref.invalidate(conversationMemoryProvider);
    } else if (code == 'CONVERSATION_NOT_FOUND') {
      _clear();
      ref.invalidate(conversationsProvider);
    } else if (code == 'CONVERSATION_LIMIT') {
      ref.invalidate(conversationsProvider);
    } else if (_reload.contains(code) && state.open != null) {
      final open = state.open!;
      try {
        final now = await _repository.conversation(open.id);
        if (current()) state = ConversationState(open: now);
      } on CognitiveFailure catch (failure) {
        if (!current()) return;
        if (failure.code == 'CONVERSATION_NOT_FOUND') {
          _clear();
        } else {
          state = ConversationState(open: open);
        }
      }
    }
  }

  void _clear() {
    state = const ConversationState();
    // Its matches go too. A normal request on the Meals screen stays.
    if (ref.read(assistantProvider).request?.conversation != null) {
      ref.read(assistantProvider.notifier).clear();
    }
  }

  static String _message(Object error) =>
      error is CognitiveFailure && error.code == 'CONSENT_REQUIRED'
      ? 'Remembering is off, so nothing was kept. Turn it on to continue.'
      : cognitiveMessage(error);
}
