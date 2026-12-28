import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../../marketplace/presentation/cart_widgets.dart';
import '../data/cognitive_models.dart';
import '../data/cognitive_providers.dart';
import '../data/cognitive_repository.dart';
import 'cognitive_widgets.dart';

typedef PlannerSeed = ({
  int days,
  int servings,
  String budget,
  Set<String> allergies,
  Set<String> diets,
});

/// A seed from a remembered conversation. The customer confirms the allergy
/// and the diet again before anything is planned with them.
class RememberedNeeds {
  const RememberedNeeds(this.seed);
  final PlannerSeed seed;
}

final _snapshotProvider = FutureProvider.autoDispose<PlanSnapshot>(
  (ref) => ref.watch(cognitiveRepositoryProvider).planSnapshot(),
  retry: (_, _) => null,
);

/// Collects the constraints for a two or three day plan. Java and the
/// planning engine decide every meal, amount and price.
class PlannerScreen extends ConsumerStatefulWidget {
  const PlannerScreen({this.seed, this.remembered = false, super.key});
  final PlannerSeed? seed;
  final bool remembered;

  @override
  ConsumerState<PlannerScreen> createState() => _PlannerScreenState();
}

class _PlannerScreenState extends ConsumerState<PlannerScreen> {
  late int _days = (widget.seed?.days ?? 2).clamp(2, 3);
  late int _servings = widget.seed?.servings ?? 2;
  late final _budget = TextEditingController(text: widget.seed?.budget ?? '');
  late Set<String> _allergies = widget.seed?.allergies ?? const {};
  late Set<String> _diets = widget.seed?.diets ?? const {};

  /// Null until the customer says; silence is never read as "no allergies".
  late bool? _hasAllergies = _allergies.isEmpty ? null : true;
  late bool _needsChecked = !widget.remembered;
  bool _usePantry = false;
  bool _accepted = false;
  bool _busy = false;
  String? _problem;

  @override
  void dispose() {
    _budget.dispose();
    super.dispose();
  }

  String? get _missing => BudgetField.parse(_budget.text) == null
      ? 'Add a budget for all $_days days.'
      : _hasAllergies == null
      ? 'Say whether anyone has an allergy.'
      : _hasAllergies! && _allergies.isEmpty
      ? 'Choose the allergies to avoid.'
      : !_needsChecked
      ? 'Confirm the allergies and diet.'
      : !_accepted
      ? 'Accept how your needs are stored.'
      : null;

  Future<void> _create(PlanSnapshot snapshot) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _problem = null;
    });
    try {
      final pantry = _usePantry
          ? [
              for (final entry in await ref.read(pantryProvider.future))
                if (entry.usable(DateTime.now())) entry,
            ]
          : const <PantryEntry>[];
      await ref
          .read(planProvider.notifier)
          .create(
            PlanRequest(
              days: _days,
              servings: _servings,
              budget: BudgetField.parse(_budget.text)!,
              allergies: _hasAllergies! ? _allergies : const {},
              diets: _diets,
              pantry: pantry,
            ),
            snapshot,
          );
      HapticFeedback.lightImpact();
      if (mounted) context.pushReplacement('/customer/meals/plan');
    } catch (error) {
      if (!mounted) return;
      setState(() => _problem = cognitiveMessage(error));
      if (error case CognitiveFailure(code: 'STALE_SNAPSHOT')) {
        ref.invalidate(_snapshotProvider);
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => CognitivePage(
    title: 'Plan meals',
    children: ref
        .watch(_snapshotProvider)
        .when(
          skipLoadingOnReload: true,
          loading: () => const [
            ResultSkeleton(label: 'Getting the planner ready'),
          ],
          error: (error, _) => [
            CognitiveError(
              error: error,
              feature: 'Meal planning',
              retry: () => ref.invalidate(_snapshotProvider),
            ),
          ],
          data: _form,
        ),
  );

  List<Widget> _form(PlanSnapshot snapshot) {
    final heading = Theme.of(context).textTheme.titleMedium;
    const gap = SizedBox(height: AppSpacing.medium);
    return [
      const AccentPanel(
        icon: Icons.calendar_month,
        title: 'One basket, several dinners',
        subtitle: 'One meal a day from one store',
      ),
      gap,
      SegmentedButton<int>(
        showSelectedIcon: false,
        segments: const [
          ButtonSegment(value: 2, label: Text('2 days')),
          ButtonSegment(value: 3, label: Text('3 days')),
        ],
        selected: {_days},
        onSelectionChanged: (value) => setState(() => _days = value.single),
      ),
      gap,
      BudgetField(
        controller: _budget,
        onChanged: () => setState(() {}),
        quick: const [20, 40, 60],
      ),
      gap,
      CountStepper(
        label: 'People',
        value: _servings,
        onChanged: (value) => setState(() => _servings = value),
      ),
      gap,
      Text('Does anyone have an allergy?', style: heading),
      const SizedBox(height: AppSpacing.small),
      SegmentedButton<bool>(
        showSelectedIcon: false,
        emptySelectionAllowed: true,
        segments: const [
          ButtonSegment(value: false, label: Text('No')),
          ButtonSegment(value: true, label: Text('Yes')),
        ],
        selected: {?_hasAllergies},
        onSelectionChanged: (value) =>
            setState(() => _hasAllergies = value.firstOrNull),
      ),
      if (_hasAllergies ?? false) ...[
        const SizedBox(height: AppSpacing.small),
        CodeChips(
          labels: allergyLabels,
          selected: _allergies,
          onChanged: (value) => setState(() => _allergies = value),
        ),
      ],
      gap,
      Text('Diet', style: heading),
      CodeChips(
        labels: dietLabels,
        selected: _diets,
        onChanged: (value) => setState(() => _diets = value),
      ),
      if (widget.remembered)
        CheckboxListTile(
          contentPadding: EdgeInsets.zero,
          controlAffinity: ListTileControlAffinity.leading,
          title: const Text(
            'The allergies and diet above are right for everyone eating',
          ),
          value: _needsChecked,
          onChanged: (value) => setState(() => _needsChecked = value ?? false),
        ),
      PantrySwitch(
        value: _usePantry,
        onChanged: (value) => setState(() => _usePantry = value),
      ),
      CheckboxListTile(
        contentPadding: EdgeInsets.zero,
        controlAffinity: ListTileControlAffinity.leading,
        title: Text(snapshot.notice),
        value: _accepted,
        onChanged: (value) => setState(() => _accepted = value ?? false),
      ),
      if (_diets.isNotEmpty || (_hasAllergies ?? false))
        const Text(
          'PLATERA only plans around allergies and diets when today\'s food '
          'has checked information. If it doesn\'t, you get no plan rather '
          'than a guess.',
        ),
      if (_problem != null)
        NoticeCard(title: 'No plan yet', message: _problem!, error: true),
      const SizedBox(height: AppSpacing.small),
      PrimaryActionButton(
        label: 'Create my plan',
        icon: Icons.auto_awesome,
        busy: _busy,
        onPressed: _missing == null ? () => _create(snapshot) : null,
      ),
      if (_missing case final missing?)
        Padding(
          padding: const EdgeInsets.only(top: AppSpacing.small),
          child: Text(missing, textAlign: TextAlign.center),
        ),
    ];
  }
}
