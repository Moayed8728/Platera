import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/cognitive_models.dart';
import '../data/cognitive_providers.dart';
import 'cognitive_widgets.dart';

/// Every plan and draft Java keeps for this customer.
class SavedPlansScreen extends ConsumerWidget {
  const SavedPlansScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    void create() => context.push('/customer/meals/planner');
    Future<void> refresh() async {
      ref.invalidate(savedPlansProvider);
      await ref
          .read(savedPlansProvider.future)
          .then<void>((_) {}, onError: (_) {});
    }

    return CognitivePage(
      title: 'My meal plans',
      onRefresh: refresh,
      children: ref
          .watch(savedPlansProvider)
          .when(
            skipLoadingOnReload: true,
            loading: () => const [ResultSkeleton(label: 'Loading your plans')],
            error: (error, _) => [
              CognitiveError(
                error: error,
                feature: 'Meal planning',
                retry: refresh,
              ),
            ],
            data: (plans) => plans.isEmpty
                ? [
                    EmptyState(
                      icon: Icons.calendar_month,
                      title: 'No plans yet',
                      message: 'Plan two or three dinners from one basket.',
                      actionLabel: 'Plan meals',
                      onAction: create,
                    ),
                  ]
                : [
                    PrimaryActionButton(
                      label: 'Plan meals',
                      icon: Icons.add,
                      onPressed: create,
                    ),
                    const SizedBox(height: AppSpacing.regular),
                    for (final plan in plans) _PlanCard(plan),
                    const Text(
                      'Plans are kept for 30 days. Opening one checks it '
                      'against today\'s stock and prices.',
                    ),
                  ],
          ),
    );
  }
}

class _PlanCard extends ConsumerWidget {
  const _PlanCard(this.plan);
  final PlanResult plan;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final draft = plan.drafts.first;
    final meals = {
      for (final meal in draft.meals)
        ref.watch(recipeProvider(meal.recipeId)).value?.name ??
            'Meal for day ${meal.day}',
    };
    return Card(
      child: ListTile(
        leading: Icon(
          plan.plan!.version == 0 ? Icons.edit_calendar : Icons.event_available,
        ),
        title: Text('${draft.days.length} days for ${draft.servings}'),
        subtitle: Text(
          '${meals.join(', ')}\n'
          'RM ${draft.total} of RM ${draft.budget} · '
          '${plan.plan!.version == 0 ? 'Draft' : 'Saved'}',
        ),
        trailing: const Icon(Icons.chevron_right),
        onTap: () {
          ref.read(planProvider.notifier).open(plan);
          context.push('/customer/meals/plan');
        },
      ),
    );
  }
}
