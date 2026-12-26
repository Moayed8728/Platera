import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/cognitive_models.dart';
import '../data/cognitive_providers.dart';
import '../data/cognitive_repository.dart';
import 'cognitive_widgets.dart';

/// Consent, withdrawal and reset. Off by default, and only the customer
/// turns it on (ADR 0005, section 2).
class PersonalizationScreen extends ConsumerStatefulWidget {
  const PersonalizationScreen({super.key});

  @override
  ConsumerState<PersonalizationScreen> createState() =>
      _PersonalizationScreenState();
}

class _PersonalizationScreenState extends ConsumerState<PersonalizationScreen> {
  bool _busy = false;

  Future<void> _change(
    Future<Personalization> Function(CognitiveRepository repository) action,
    String done,
  ) async {
    if (_busy) return;
    setState(() => _busy = true);
    var note = done;
    try {
      await action(ref.read(cognitiveRepositoryProvider));
      HapticFeedback.selectionClick();
    } on CognitiveFailure catch (failure) {
      note = cognitiveMessage(failure);
    }
    if (!mounted) return;
    // The switch always shows what Java saved, never what was tapped.
    ref.invalidate(personalizationProvider);
    setState(() => _busy = false);
    showNote(context, note);
  }

  Future<void> _toggle(Personalization current, bool enabled) async {
    if (!enabled) {
      final sure = await showConfirmationDialog(
        context,
        title: 'Turn off personalization?',
        message:
            'This deletes what PLATERA learned and your feedback. Your '
            'orders, pantry and plans stay.',
        confirmLabel: 'Turn off and delete',
        cancelLabel: 'Keep it on',
        destructive: true,
      );
      if (!sure) return;
    }
    await _change(
      (repository) => repository.setPersonalization(current, enabled: enabled),
      enabled
          ? 'Personalization is on'
          : 'Off, and what was learned is deleted',
    );
  }

  Future<void> _reset(Personalization current) async {
    final sure = await showConfirmationDialog(
      context,
      title: 'Start again?',
      message:
          'This deletes what PLATERA learned and your feedback. '
          'Personalization stays on and starts from nothing.',
      confirmLabel: 'Delete and start again',
      destructive: true,
    );
    if (!sure) return;
    await _change(
      (repository) => repository.resetPersonalization(current),
      'What was learned is deleted',
    );
  }

  @override
  Widget build(BuildContext context) => CognitivePage(
    title: 'Personalization',
    children: [
      const AccentPanel(
        icon: Icons.favorite_outline,
        title: 'Matches that suit you',
        subtitle: 'Your choice, and you can undo it any time',
      ),
      const SizedBox(height: AppSpacing.regular),
      ...ref
          .watch(personalizationProvider)
          .when(
            skipLoadingOnReload: true,
            loading: () => const [
              ResultSkeleton(label: 'Loading your setting'),
            ],
            error: (error, _) => [
              CognitiveError(
                error: error,
                feature: 'Personalization',
                retry: () => ref.invalidate(personalizationProvider),
              ),
            ],
            data: (current) => [
              Card(
                child: SwitchListTile(
                  title: const Text('Learn from my feedback'),
                  subtitle: Text(
                    !current.enabled
                        ? 'Off. Everyone sees the same order of matches.'
                        : current.hasLearnedState
                        ? 'On, and using your feedback.'
                        : 'On. Nothing learned yet.',
                  ),
                  value: current.enabled,
                  onChanged: _busy ? null : (value) => _toggle(current, value),
                ),
              ),
              if (current.enabled)
                Align(
                  alignment: Alignment.centerLeft,
                  child: TextButton.icon(
                    onPressed: _busy ? null : () => _reset(current),
                    icon: const Icon(Icons.restart_alt),
                    label: const Text('Reset what was learned'),
                  ),
                ),
            ],
          ),
      const SizedBox(height: AppSpacing.small),
      const SectionCard(
        open: true,
        icon: Icons.info_outline,
        title: 'What this changes',
        children: [
          Text(
            '• Your feedback on matches changes the order you see them in\n'
            '• It never overrides your budget, allergies or diet\n'
            '• While it\'s off, feedback isn\'t stored\n'
            '• Feedback is deleted after 30 days. What was learned stays '
            'until you turn this off or reset it\n'
            '• After a change here, ask again to rate a fresh match\n'
            '• Shopping and the assistant work the same either way',
          ),
        ],
      ),
    ],
  );
}
