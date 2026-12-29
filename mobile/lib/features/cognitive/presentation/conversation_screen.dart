import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../../marketplace/presentation/cart_widgets.dart';
import '../data/cognitive_models.dart';
import '../data/cognitive_providers.dart';
import '../data/conversation.dart';
import '../data/conversation_providers.dart';
import 'assistant_screen.dart';
import 'cognitive_widgets.dart';
import 'planner_screen.dart';

/// One remembered value in words, or null when there is nothing to show.
String? factText(FactField field, Object? value, Map<String, String> names) {
  String list(String Function(String) label) =>
      [for (final item in value! as List<String>) label(item)].join(', ');
  String foods() => list((id) => titleCase(names[id] ?? 'a food'));
  if (value == null || (value is List && value.isEmpty)) return null;
  return switch (field) {
    FactField.budget => 'RM $value',
    FactField.servings => value == 1 ? '1 person' : '$value people',
    FactField.days => value == 1 ? '1 meal' : '$value days',
    FactField.maximumMinutes => 'Within $value minutes',
    FactField.requiredIngredientIds => 'Use ${foods()}',
    FactField.excludedIngredientIds => 'Leave out ${foods()}',
    FactField.preferredIngredientIds => 'Prefer ${foods()}',
    FactField.dietaryRestrictions => list((code) => dietLabels[code] ?? code),
    FactField.allergies =>
      'Allergy: ${list((code) => allergyLabels[code] ?? code)}',
    FactField.allergyStatement => switch (value) {
      'UNPROVIDED' => null,
      'USER_STATED_NONE' => 'No allergies',
      'REPORTED' => 'Allergy mentioned',
      _ => 'Allergy unclear',
    },
  };
}

List<String> factTexts(ConversationFacts facts, Map<String, String> names) => [
  for (final field in FactField.values)
    // The named allergies already say it.
    if (field != FactField.allergyStatement ||
        facts.ids(FactField.allergies).isEmpty)
      ?factText(field, facts.values[field], names),
];

/// Follow-up questions over facts Java remembers, with the customer's consent.
class ConversationScreen extends ConsumerStatefulWidget {
  const ConversationScreen({super.key});

  @override
  ConsumerState<ConversationScreen> createState() => _ConversationScreenState();
}

class _ConversationScreenState extends ConsumerState<ConversationScreen> {
  final _text = TextEditingController();
  Timer? _end;
  bool _busy = false;
  String? _problem;

  ConversationController get _controller =>
      ref.read(conversationProvider.notifier);

  @override
  void initState() {
    super.initState();
    // It may have ended or changed on another phone since the last visit.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _refresh();
    });
  }

  @override
  void dispose() {
    _end?.cancel();
    _text.dispose();
    super.dispose();
  }

  Future<void> _refresh() async {
    final problem = await _controller.refresh();
    if (!mounted) return;
    if (problem != null) setState(() => _problem = problem);
    _watchEnd(ref.read(conversationProvider).open);
  }

  /// Asks Java at the shown end, because another phone may have extended it.
  void _watchEnd(Conversation? open) {
    _end?.cancel();
    if (open == null) return;
    final left = open.expiresAt.difference(DateTime.now());
    const least = Duration(minutes: 1);
    _end = Timer(left > least ? left : least, _refresh);
  }

  Future<bool> _do(Future<String?> Function() action) async {
    if (_busy) return false;
    setState(() {
      _busy = true;
      _problem = null;
    });
    final problem = await action();
    if (!mounted) return false;
    setState(() {
      _busy = false;
      _problem = problem;
    });
    return problem == null;
  }

  Future<void> _send() async {
    FocusScope.of(context).unfocus();
    final text = _text.text.trim();
    if (text.isEmpty) {
      setState(() => _problem = 'Type a message first.');
      return;
    }
    // A message that wasn't delivered stays in the field.
    if (await _do(() => _controller.send(text))) _text.clear();
  }

  /// Confirmed facts for one meal are searched at once. Several days, or an
  /// open question, wait for the customer.
  Future<String?> _find() async {
    final open = ref.read(conversationProvider).open;
    if (open == null ||
        open.openRestrictions.isNotEmpty ||
        (open.facts.days ?? 1) > 1) {
      return null;
    }
    return _controller.search();
  }

  Future<void> _confirm(ConversationProposal proposal) async {
    if (proposal.relaxes) {
      final names = ref.read(ingredientNamesProvider);
      final sure = await showConfirmationDialog(
        context,
        title: 'Stop avoiding this?',
        message: [
          for (final change in proposal.changes)
            if (change.relaxes)
              '${factText(change.field, change.before, names) ?? 'Nothing'}'
                  ' becomes '
                  '${factText(change.field, change.after, names) ?? 'nothing to avoid'}.',
        ].join('\n'),
        confirmLabel: 'Yes, change it',
        cancelLabel: 'Keep avoiding it',
        destructive: true,
      );
      if (!sure) return;
    }
    await _do(
      () async =>
          await _controller.confirm(acceptSafetyChange: proposal.relaxes) ??
          await _find(),
    );
    HapticFeedback.selectionClick();
  }

  Future<void> _dropRestriction(Conversation open) async {
    final sure = await showConfirmationDialog(
      context,
      title: 'Search without this restriction?',
      message: open.openRestrictions.length == 3
          ? 'PLATERA could not fully read your message. Search without '
                'resolving it? Confirmed restrictions will still apply.'
          : 'You mentioned ${_openText(open.openRestrictions)}, and PLATERA '
                'won\'t take it into account. Meals may contain it.',
      confirmLabel: 'Search without it',
      cancelLabel: 'Go back',
      destructive: true,
    );
    if (!sure) return;
    await _do(
      () async => await _controller.dropOpenRestrictions() ?? await _find(),
    );
  }

  Future<void> _plan(ConversationFacts facts) async {
    final names = ref.read(ingredientNamesProvider);
    // The planner has no place for these; never drop them silently.
    final lost = [
      for (final field in const [
        FactField.excludedIngredientIds,
        FactField.requiredIngredientIds,
        FactField.preferredIngredientIds,
        FactField.maximumMinutes,
      ])
        ?factText(field, facts.values[field], names),
    ];
    if (lost.isNotEmpty) {
      final sure = await showConfirmationDialog(
        context,
        title: 'The planner can\'t use everything',
        message:
            'It plans without these:\n${lost.map((item) => '• $item').join('\n')}\n'
            'Check every meal before you accept the plan.',
        confirmLabel: 'Plan without them',
        cancelLabel: 'Go back',
      );
      if (!sure) return;
    }
    if (!mounted) return;
    context.push(
      '/customer/meals/planner',
      extra: RememberedNeeds((
        days: facts.days ?? 2,
        servings: facts.servings ?? 2,
        budget: facts.budget ?? '',
        allergies: {...facts.ids(FactField.allergies)},
        diets: {...facts.ids(FactField.dietaryRestrictions)},
      )),
    );
  }

  Future<void> _toggle(ConversationMemory current, bool enabled) async {
    if (!enabled) {
      final sure = await showConfirmationDialog(
        context,
        title: 'Stop remembering?',
        message:
            'This deletes all your conversations now. Your orders, plans and '
            'cart stay.',
        confirmLabel: 'Turn off and delete',
        cancelLabel: 'Keep it on',
        destructive: true,
      );
      if (!sure) return;
    }
    await _do(() => _controller.setMemory(current, enabled));
  }

  Future<void> _delete(Conversation conversation) async {
    final sure = await showConfirmationDialog(
      context,
      title: 'Delete this conversation?',
      message:
          'PLATERA forgets what is remembered here. Your orders, plans and '
          'cart stay.',
      confirmLabel: 'Delete',
      destructive: true,
    );
    if (sure) await _do(() => _controller.delete(conversation));
  }

  @override
  Widget build(BuildContext context) {
    ref.listen(conversationProvider, (previous, next) {
      if (next.open != previous?.open) _watchEnd(next.open);
      // Another customer or an ended conversation: nothing typed stays.
      if (next.open == null && previous?.open != null) _text.clear();
    });
    final memory = ref.watch(conversationMemoryProvider);
    final state = ref.watch(conversationProvider);
    return CognitivePage(
      title: 'Conversations',
      children: memory.when(
        skipLoadingOnReload: true,
        loading: () => const [ResultSkeleton(label: 'Loading your setting')],
        error: (error, _) => [
          CognitiveError(
            error: error,
            feature: 'Remembering conversations',
            retry: () => ref.invalidate(conversationMemoryProvider),
          ),
        ],
        data: (current) => [
          if (state.open case final open? when current.enabled)
            ..._open(open, state.turn)
          else ...[
            if (current.enabled) ..._choose(),
            if (!current.enabled && _problem != null)
              NoticeCard(title: 'Not changed', message: _problem!, error: true),
            _consent(current),
          ],
        ],
      ),
    );
  }

  Widget _consent(ConversationMemory current) => Card(
    child: SwitchListTile(
      title: const Text('Remember my conversations'),
      subtitle: const Text(
        'PLATERA keeps your budget, people, food choices, allergies and diet '
        'for up to 2 hours, not your messages. Allergies and some diets are '
        'sensitive information. Turning this off deletes everything it '
        'remembers.',
      ),
      value: current.enabled,
      onChanged: _busy ? null : (value) => _toggle(current, value),
    ),
  );

  Widget _input({required bool first}) => AccentPanel(
    icon: Icons.forum_outlined,
    title: first ? 'Start a conversation' : 'Change or add something',
    subtitle: first
        ? 'Then ask follow-ups like "make it RM30"'
        : 'For example "make it RM30" or "for 3 people"',
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TextField(
          controller: _text,
          minLines: 1,
          maxLines: 4,
          maxLength: 500,
          textInputAction: TextInputAction.send,
          onSubmitted: (_) => _send(),
          decoration: InputDecoration(
            hintText: first ? 'RM20 for 2' : 'Your message',
            counterText: '',
            filled: true,
            fillColor: Colors.white,
            errorText: _problem,
            errorMaxLines: 4,
            errorStyle: const TextStyle(color: Color(0xFFFFDAD6)),
          ),
        ),
        const SizedBox(height: AppSpacing.regular),
        FilledButton.icon(
          onPressed: _busy ? null : _send,
          style: FilledButton.styleFrom(
            backgroundColor: lime,
            foregroundColor: forest,
            disabledBackgroundColor: lime.withValues(alpha: .6),
            disabledForegroundColor: forest,
          ),
          icon: const Icon(Icons.arrow_upward),
          label: Text(_busy ? 'Checking…' : 'Send'),
        ),
      ],
    ),
  );

  List<Widget> _choose() {
    final names = ref.watch(ingredientNamesProvider);
    return ref
        .watch(conversationsProvider)
        .when(
          skipLoadingOnReload: true,
          loading: () => const [
            ResultSkeleton(label: 'Loading your conversations'),
          ],
          error: (error, _) => [
            CognitiveError(
              error: error,
              feature: 'Remembering conversations',
              retry: () => ref.invalidate(conversationsProvider),
            ),
          ],
          data: (saved) => [
            if (saved.length >= maximumConversations)
              NoticeCard(
                title: 'You have $maximumConversations conversations',
                message:
                    _problem ??
                    'Delete one to start another, or continue one below.',
              )
            else
              _input(first: true),
            const SizedBox(height: AppSpacing.medium),
            if (saved.isNotEmpty)
              Text(
                'Continue a conversation',
                style: Theme.of(context).textTheme.titleLarge,
              ),
            for (final conversation in saved)
              Card(
                child: ListTile(
                  title: Text(switch (factTexts(conversation.facts, names)) {
                    [] => 'Nothing confirmed yet',
                    final facts => facts.join(' · '),
                  }),
                  subtitle: Text(_ends(conversation)),
                  onTap: _busy
                      ? null
                      : () {
                          setState(() => _problem = null);
                          _controller.open(conversation);
                        },
                  trailing: IconButton(
                    tooltip: 'Delete conversation',
                    onPressed: _busy ? null : () => _delete(conversation),
                    icon: const Icon(Icons.delete_outline),
                  ),
                ),
              ),
          ],
        );
  }

  String _ends(Conversation conversation) {
    final end = TimeOfDay.fromDateTime(conversation.expiresAt.toLocal());
    return 'Ends at ${end.format(context)} if you don\'t use it';
  }

  static String _openText(List<String> open) => {
    for (final kind in open)
      switch (kind) {
        'ALLERGY' => 'an allergy',
        'DIET' => 'a diet',
        'EXCLUSION' => 'something to leave out',
        _ => 'something to avoid',
      },
  }.join(' and ');

  List<Widget> _open(Conversation open, ConversationTurn? turn) {
    final names = ref.watch(ingredientNamesProvider);
    final facts = factTexts(open.facts, names);
    const gap = SizedBox(height: AppSpacing.small);
    return [
      Card(
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.regular),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'What PLATERA remembers',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              gap,
              if (facts.isEmpty)
                const Text('Nothing yet. A change counts once you accept it.')
              else
                Wrap(
                  spacing: AppSpacing.small,
                  runSpacing: AppSpacing.small,
                  children: [for (final fact in facts) Chip(label: Text(fact))],
                ),
              // Another conversation may know an allergy that this one doesn't.
              if (open.facts.values[FactField.allergyStatement] ==
                      'UNPROVIDED' &&
                  open.facts.ids(FactField.allergies).isEmpty &&
                  !open.openRestrictions.contains('ALLERGY')) ...[
                gap,
                const Text('No allergy given in this conversation.'),
              ],
              gap,
              Text(_ends(open), style: Theme.of(context).textTheme.bodySmall),
              Wrap(
                spacing: AppSpacing.small,
                children: [
                  TextButton.icon(
                    onPressed: _busy ? null : () => _delete(open),
                    icon: const Icon(Icons.restart_alt),
                    label: const Text('Start over'),
                  ),
                  TextButton(
                    onPressed: _busy
                        ? null
                        : () {
                            _text.clear();
                            setState(() => _problem = null);
                            _controller.leave();
                          },
                    child: const Text('All conversations'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
      gap,
      _input(first: false),
      ListenableBuilder(
        listenable: _text,
        builder: (context, _) => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            gap,
            // An unsent message may hold a new restriction, so nothing older
            // can be accepted or bought past it.
            if (_text.text.trim().isNotEmpty)
              const NoticeCard(
                icon: Icons.edit_outlined,
                title: 'Message not sent yet',
                message: 'Send or clear your message to continue.',
              )
            else
              ..._next(open, turn, names),
          ],
        ),
      ),
    ];
  }

  List<Widget> _next(
    Conversation open,
    ConversationTurn? turn,
    Map<String, String> names,
  ) {
    final proposal = turn?.proposal;
    final asked = open.openRestrictions.isNotEmpty;
    return [
      if (turn != null && turn.clarifications.isNotEmpty)
        NoticeCard(
          icon: Icons.help_outline,
          title: 'PLATERA needs a clearer message',
          message: [
            ...{
              for (final code in turn.clarifications)
                clarificationMessage(code),
            },
            'Nothing you confirmed was changed.',
          ].join('\n'),
        )
      else if (turn != null && proposal == null)
        const NoticeCard(
          title: 'Nothing to change',
          message: 'PLATERA already remembers this.',
        ),
      if (proposal != null) _proposal(proposal, open, names),
      if (asked)
        NoticeCard(
          icon: Icons.warning_amber,
          title: 'One thing to settle first',
          message:
              '${open.openRestrictions.length == 3 ? 'PLATERA could not fully understand your last message.' : 'You mentioned ${_openText(open.openRestrictions)}.'} '
              '${proposal == null ? 'Say it again exactly, like "allergic to peanuts" or "without carrots".' : 'Accept the change above to keep it.'} '
              'PLATERA won\'t search until this is settled.',
        ),
      // Quiet on purpose: naming the restriction is the safe way on.
      if (asked)
        TextButton(
          onPressed: _busy ? null : () => _dropRestriction(open),
          child: const Text('Search without this restriction'),
        ),
      if (!asked && proposal == null) ..._results(open),
    ];
  }

  Widget _proposal(
    ConversationProposal proposal,
    Conversation open,
    Map<String, String> names,
  ) => Card(
    child: Padding(
      padding: const EdgeInsets.all(AppSpacing.regular),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Semantics(
            liveRegion: true,
            child: Text(
              'Is this right?',
              style: Theme.of(context).textTheme.titleMedium,
            ),
          ),
          for (final change in proposal.changes)
            FactRow(
              switch (change.field) {
                FactField.budget => 'Budget',
                FactField.servings => 'People',
                FactField.days => 'Days',
                FactField.maximumMinutes => 'Time',
                FactField.requiredIngredientIds => 'Use',
                FactField.excludedIngredientIds => 'Leave out',
                FactField.preferredIngredientIds => 'Prefer',
                FactField.dietaryRestrictions => 'Diet',
                FactField.allergyStatement ||
                FactField.allergies => 'Allergies',
              },
              '${factText(change.field, change.before, names) ?? 'Not set'}'
              ' → '
              '${factText(change.field, change.after, names) ?? 'Not set'}',
            ),
          const SizedBox(height: AppSpacing.small),
          PrimaryActionButton(
            label: proposal.relaxes
                ? 'Check this change'
                : (_after(proposal, FactField.days) ?? open.facts.days ?? 1)
                          as int >
                      1
                ? 'Use this'
                : 'Use this and find meals',
            busy: _busy,
            onPressed: () => _confirm(proposal),
          ),
        ],
      ),
    ),
  );

  static Object? _after(ConversationProposal proposal, FactField field) =>
      proposal.changes
          .where((change) => change.field == field)
          .firstOrNull
          ?.after;

  List<Widget> _results(Conversation open) {
    if ((open.facts.days ?? 1) > 1) {
      return [
        PrimaryActionButton(
          label: 'Plan ${open.facts.days} days',
          icon: Icons.calendar_month,
          onPressed: () => _plan(open.facts),
        ),
      ];
    }
    if (open.revision == 0) return const [];
    final assistant = ref.watch(assistantProvider);
    final request = assistant.request;
    // Matches for other facts are never shown beside these.
    final answer =
        request?.conversation == (id: open.id, revision: open.revision)
        ? assistant.answer
        : null;
    return [
      if (answer == null)
        PrimaryActionButton(
          label: 'Find meals',
          icon: Icons.search,
          busy: _busy,
          onPressed: () => _do(_find),
        )
      else
        answer.when(
          loading: () =>
              const ResultSkeleton(label: 'Checking today\'s stock and prices'),
          error: (error, _) => NoticeCard(
            icon: Icons.cloud_off_outlined,
            title: 'No answer yet',
            message: cognitiveMessage(error),
            error: true,
            actionLabel: 'Try again',
            onAction: () => _do(_find),
          ),
          data: (response) =>
              AssistantAnswer(request: request!, response: response),
        ),
    ];
  }
}
