import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../../marketplace/data/checkout_repository.dart';
import '../../marketplace/data/marketplace_repository.dart';
import '../../marketplace/data/shopping_providers.dart';
import '../../marketplace/presentation/cart_widgets.dart';
import '../data/cognitive_models.dart';
import '../data/cognitive_providers.dart';
import '../data/plan_changes.dart';
import 'cognitive_widgets.dart';
import 'result_screen.dart';

/// A plan proposal or the saved plan, with repair and what-if proposals.
/// Proposals never touch the saved plan, the cart or an order until accepted.
class PlanScreen extends ConsumerStatefulWidget {
  const PlanScreen({super.key});

  @override
  ConsumerState<PlanScreen> createState() => _PlanScreenState();
}

class _PlanScreenState extends ConsumerState<PlanScreen> {
  int _option = 0;
  int _day = 1;
  bool _busy = false;
  String? _problem;
  String? _checked;

  /// A repair or what-if result waiting for the customer's decision.
  PlanResult? _proposal;
  bool _isRepair = false;

  /// A retry after a lost answer confirms the same draft only once.
  final _keys = <String, String>{};

  @override
  void initState() {
    super.initState();
    // A saved plan is compared with today's stock each time it is opened.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && ref.read(planProvider)?.saved != null) _check();
    });
  }

  Future<void> _run(Future<void> Function(PlanController plan) action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _problem = null;
      _checked = null;
    });
    try {
      await action(ref.read(planProvider.notifier));
    } catch (error) {
      if (mounted) setState(() => _problem = cognitiveMessage(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _check() => _run((plan) async {
    final result = await plan.check();
    if (!mounted) return;
    setState(() {
      if (result.outcome == PlanOutcome.current) {
        _proposal = null;
        _checked = 'Checked against today\'s stock and prices. Still good.';
      } else {
        _proposal = result;
        _isRepair = true;
      }
    });
  });

  Future<void> _whatIf(PlanDraft saved) async {
    final change =
        await showModalBottomSheet<({String? budget, int? servings})>(
          context: context,
          isScrollControlled: true,
          useSafeArea: true,
          showDragHandle: true,
          builder: (_) => _PlanChangeSheet(saved: saved),
        );
    if (change == null) return;
    await _run((plan) async {
      final result = await plan.whatIf(
        budget: change.budget,
        servings: change.servings,
      );
      if (!mounted) return;
      setState(() {
        _proposal = result;
        _isRepair = false;
      });
    });
  }

  Future<void> _confirm(PlanDraft draft, PlanResult from) => _run((plan) async {
    await plan.confirm(
      draft,
      from,
      _keys.putIfAbsent(
        '${from.snapshotId}/${draft.id}',
        newCheckoutIdempotencyKey,
      ),
    );
    HapticFeedback.mediumImpact();
    if (!mounted) return;
    setState(() {
      _proposal = null;
      _option = 0;
      _day = 1;
      _checked = 'Plan saved. Your cart hasn\'t changed.';
    });
  });

  Future<void> _delete() async {
    final sure = await showConfirmationDialog(
      context,
      title: 'Delete this plan?',
      message:
          'This also deletes the allergy and diet choices saved with it. Your '
          'cart and orders stay.',
      confirmLabel: 'Delete plan',
      destructive: true,
    );
    if (!sure) return;
    await _run((plan) => plan.delete());
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(planProvider);
    return CognitivePage(
      title: 'Meal plan',
      children: [
        if (_problem != null)
          NoticeCard(
            title: 'That didn\'t work',
            message: _problem!,
            error: true,
          ),
        if (_checked != null)
          NoticeCard(
            icon: Icons.check_circle_outline,
            title: 'All set',
            message: _checked!,
          ),
        if (state == null)
          EmptyState(
            icon: Icons.calendar_month,
            title: 'No plan open',
            message: 'Create a two or three day plan to see it here.',
            actionLabel: 'Plan meals',
            onAction: () => context.pushReplacement('/customer/meals/planner'),
          )
        else if (_proposal case final proposal?)
          ..._comparison(state, proposal)
        else if (state.saved case final saved?)
          ..._saved(saved)
        else
          ..._options(state.result),
      ],
    );
  }

  List<Widget> _options(PlanResult result) {
    if (result.drafts.isEmpty) {
      return [
        NoticeCard(
          icon: Icons.search_off,
          title: result.outcome == PlanOutcome.infeasible
              ? 'No plan fits'
              : 'More information is needed',
          message: result.reasons.map(planReason).join('\n'),
          actionLabel: 'Change my plan',
          onAction: () => context.pushReplacement('/customer/meals/planner'),
        ),
      ];
    }
    final draft = result.drafts[_option.clamp(0, result.drafts.length - 1)];
    return [
      if (result.drafts.length > 1) ...[
        Wrap(
          spacing: AppSpacing.small,
          children: [
            for (final (index, option) in result.drafts.indexed)
              ChoiceChip(
                label: Text('Option ${index + 1} · RM ${option.total}'),
                selected: draft.id == option.id,
                onSelected: (_) => setState(() {
                  _option = index;
                  _day = 1;
                }),
              ),
          ],
        ),
        const SizedBox(height: AppSpacing.small),
      ],
      ..._draft(draft),
      PrimaryActionButton(
        label: 'Save this plan',
        busy: _busy,
        onPressed: () => _confirm(draft, result),
      ),
    ];
  }

  List<Widget> _saved(PlanDraft saved) => [
    ..._draft(saved),
    if (saved.basket case final basket?)
      PrimaryActionButton(
        label: 'Review basket',
        icon: Icons.shopping_bag_outlined,
        onPressed: _busy
            ? null
            : () {
                ref.read(basketRequestProvider.notifier).open((
                  basket: basket,
                  quote: null,
                  budget: saved.budget,
                  source: null,
                ));
                context.push('/customer/meals/basket');
              },
      ),
    const SizedBox(height: AppSpacing.small),
    Wrap(
      spacing: AppSpacing.small,
      children: [
        OutlinedButton.icon(
          onPressed: _busy ? null : _check,
          icon: const Icon(Icons.refresh),
          label: Text(_busy ? 'Checking…' : 'Check for changes'),
        ),
        OutlinedButton.icon(
          onPressed: _busy ? null : () => _whatIf(saved),
          icon: const Icon(Icons.alt_route),
          label: const Text('What if?'),
        ),
        TextButton.icon(
          onPressed: _busy ? null : _delete,
          icon: const Icon(Icons.delete_outline),
          label: const Text('Delete plan'),
        ),
      ],
    ),
  ];

  List<Widget> _draft(PlanDraft draft) {
    final day = draft.days.contains(_day) ? _day : draft.days.first;
    final left = moneyCents(draft.budget) - moneyCents(draft.total);
    return [
      AccentPanel(
        icon: Icons.calendar_month,
        title: '${draft.days.length} days for ${draft.servings}',
        subtitle:
            'RM ${draft.total} in total · RM ${moneyText(left.abs())} '
            '${left < 0 ? 'over' : 'left'}',
      ),
      const SizedBox(height: AppSpacing.regular),
      SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: Row(
          children: [
            for (final (index, value) in draft.days.indexed) ...[
              if (index > 0) const SizedBox(width: 20, child: Divider()),
              ChoiceChip(
                avatar: const Icon(Icons.restaurant, size: 18),
                // The check mark would cover the icon.
                showCheckmark: false,
                label: Text('Day $value'),
                selected: value == day,
                onSelected: (_) => setState(() => _day = value),
              ),
            ],
          ],
        ),
      ),
      const SizedBox(height: AppSpacing.small),
      SoftSwitcher(
        child: Column(
          key: ValueKey((draft.id, day)),
          children: [
            for (final meal in draft.meals)
              if (meal.day == day) _MealCard(meal: meal),
          ],
        ),
      ),
      SectionCard(
        open: true,
        icon: Icons.shopping_basket_outlined,
        title: 'Shared basket',
        subtitle: draft.basket == null
            ? 'Your pantry covers this plan'
            : 'RM ${draft.total} for all days together',
        children: [
          for (final item in draft.basket?.items ?? const [])
            ProductLine(listingId: item.listingId, packages: item.packages),
          const Text(
            'A package can be used on more than one day, so there is no '
            'separate price per day.',
          ),
        ],
      ),
      if (draft.leftovers.isNotEmpty)
        SectionCard(
          icon: Icons.inventory_2_outlined,
          title: 'Expected to be left over',
          children: [for (final item in draft.leftovers) AllocationRow(item)],
        ),
      const SectionCard(
        icon: Icons.info_outline,
        title: 'What this plan assumes',
        children: [
          Text(
            '• One meal a day for the same number of people\n'
            '• Amounts are uncooked, and leftovers aren\'t cooked food\n'
            '• You store food as its label says\n'
            '• Nothing is reserved, and your pantry isn\'t deducted',
          ),
        ],
      ),
      const SizedBox(height: AppSpacing.small),
    ];
  }

  List<Widget> _comparison(PlanState state, PlanResult proposal) {
    final before = state.saved!;
    final after = proposal.drafts.firstOrNull;
    final theme = Theme.of(context);
    // Names the product where Java said which one; no reason is shown twice.
    final products = {
      for (final item in before.basket?.items ?? const []) item.listingId,
    };
    final named = [
      for (final item in proposal.evidence)
        if (products.contains(item.subjectId)) item,
    ];
    final reasons = [
      for (final item in named)
        '${_product(item.subjectId)}: ${planReason(item.reason)}',
      for (final reason in proposal.reasons)
        if (!named.any((item) => item.reason == reason)) planReason(reason),
    ].join('\n');
    final keep = OutlinedButton(
      onPressed: _busy ? null : () => setState(() => _proposal = null),
      child: const Text('Keep my current plan'),
    );
    if (after == null) {
      return [
        NoticeCard(
          icon: Icons.error_outline,
          title: _isRepair ? 'No repair works' : 'That change doesn\'t work',
          message: '$reasons\nYour saved plan hasn\'t changed.',
        ),
        const SizedBox(height: AppSpacing.small),
        keep,
      ];
    }
    final changes = PlanChanges(before, after);
    String recipes(List<String> ids) => ids.isEmpty
        ? 'No meal'
        : ids
              .map((id) => ref.watch(recipeProvider(id)).value?.name)
              .map((name) => name ?? 'Another recipe')
              .join(', ');
    return [
      NoticeCard(
        icon: _isRepair ? Icons.build_outlined : Icons.alt_route,
        title: _isRepair ? 'Your plan needs a change' : 'This change works',
        message: reasons.isEmpty
            ? 'Compare it with your saved plan below.'
            : reasons,
      ),
      const SizedBox(height: AppSpacing.small),
      Row(
        children: [
          Expanded(
            child: _CostTile(label: 'Before', total: before.total),
          ),
          const Padding(
            padding: EdgeInsets.all(4),
            child: Icon(Icons.arrow_forward),
          ),
          Expanded(
            child: _CostTile(label: 'After', total: after.total, strong: true),
          ),
        ],
      ),
      Card(
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.medium),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              FactRow(
                'Cost difference',
                signedMoney(changes.costDifference),
                strong: true,
              ),
              if (after.budget != before.budget)
                FactRow('Budget', 'RM ${before.budget} to RM ${after.budget}'),
              if (after.servings != before.servings)
                FactRow('People', '${before.servings} to ${after.servings}'),
              for (final (title, icon, lines) in [
                (
                  'Taken out',
                  Icons.remove_circle_outline,
                  [
                    for (final (id, packages) in changes.removed)
                      '$packages × ${_product(id)}',
                  ],
                ),
                (
                  'Put in',
                  Icons.add_circle_outline,
                  [
                    for (final (id, packages) in changes.added)
                      '$packages × ${_product(id)}',
                  ],
                ),
                (
                  'Different amount',
                  Icons.swap_vert,
                  [
                    for (final (id, old, next) in changes.resized)
                      '${_product(id)}: $old to $next packages',
                  ],
                ),
                (
                  'Different meals',
                  Icons.restaurant,
                  [
                    for (final (day, old, next) in changes.meals)
                      'Day $day: ${recipes(old)} becomes ${recipes(next)}',
                  ],
                ),
              ])
                if (lines.isNotEmpty) ...[
                  const Divider(),
                  Row(
                    children: [
                      Icon(icon, size: 18),
                      const SizedBox(width: AppSpacing.small),
                      Expanded(
                        child: Text(title, style: theme.textTheme.titleSmall),
                      ),
                    ],
                  ),
                  for (final line in lines) Text(line),
                ],
            ],
          ),
        ),
      ),
      const Text(
        'Your cart and orders stay as they are whichever you choose.',
        textAlign: TextAlign.center,
      ),
      const SizedBox(height: AppSpacing.small),
      PrimaryActionButton(
        label: 'Accept new plan',
        busy: _busy,
        onPressed: () => _confirm(after, proposal),
      ),
      const SizedBox(height: AppSpacing.small),
      keep,
    ];
  }

  String _product(String id) {
    final offer = ref.watch(currentOfferProvider(id)).value;
    return (offer ?? ref.watch(seenCatalogProvider).listings[id])?.name ??
        'Product ${id.substring(0, 8)}';
  }
}

class _CostTile extends StatelessWidget {
  const _CostTile({
    required this.label,
    required this.total,
    this.strong = false,
  });

  final String label;
  final String total;
  final bool strong;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Card(
      color: strong ? forest : null,
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.regular),
        child: Column(
          children: [
            Text(label, style: TextStyle(color: strong ? lime : null)),
            Text(
              'RM $total',
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.titleLarge?.copyWith(
                color: strong ? Colors.white : colors.onSurface,
                fontWeight: FontWeight.w800,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _MealCard extends ConsumerWidget {
  const _MealCard({required this.meal});
  final PlannedMeal meal;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final recipe = ref.watch(recipeProvider(meal.recipeId)).value;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.medium),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              recipe?.name ?? 'Meal for day ${meal.day}',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            for (final (title, fromPantry) in const [
              ('From your pantry', true),
              ('From the basket', false),
            ])
              if (meal.allocations.any((a) => a.fromPantry == fromPantry)) ...[
                const SizedBox(height: AppSpacing.small),
                Text(title, style: Theme.of(context).textTheme.titleSmall),
                for (final item in meal.allocations)
                  if (item.fromPantry == fromPantry) AllocationRow(item),
              ],
          ],
        ),
      ),
    );
  }
}

class AllocationRow extends ConsumerWidget {
  const AllocationRow(this.allocation, {super.key});
  final Allocation allocation;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final name =
        ref.watch(ingredientNamesProvider)[allocation.ingredientId] ??
        (allocation.fromPantry
            ? 'pantry item'
            : ref
                      .watch(currentOfferProvider(allocation.sourceId))
                      .value
                      ?.name ??
                  'product ${allocation.sourceId.substring(0, 8)}');
    return FactRow(
      titleCase(name),
      amountText(allocation.quantity, allocation.unit),
    );
  }
}

/// The contract accepts a new budget or number of people. Allergies and
/// diets are never part of a what-if.
class _PlanChangeSheet extends StatefulWidget {
  const _PlanChangeSheet({required this.saved});
  final PlanDraft saved;

  @override
  State<_PlanChangeSheet> createState() => _PlanChangeSheetState();
}

class _PlanChangeSheetState extends State<_PlanChangeSheet> {
  late final _budget = TextEditingController(text: widget.saved.budget);
  late int _servings = widget.saved.servings;

  @override
  void dispose() {
    _budget.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final budget = BudgetField.parse(_budget.text);
    final newBudget = budget != widget.saved.budget;
    final newServings = _servings != widget.saved.servings;
    final base = moneyCents(widget.saved.budget) ~/ 100;
    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(
        16,
        0,
        16,
        16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('What if?', style: Theme.of(context).textTheme.titleLarge),
          const Text(
            'See the result before anything changes. Allergies and diets '
            'always stay.',
          ),
          const SizedBox(height: AppSpacing.regular),
          BudgetField(
            controller: _budget,
            onChanged: () => setState(() {}),
            quick: [base + 5, base + 10, base + 20],
          ),
          const SizedBox(height: AppSpacing.regular),
          CountStepper(
            label: 'People',
            value: _servings,
            onChanged: (value) => setState(() => _servings = value),
          ),
          const SizedBox(height: AppSpacing.regular),
          FilledButton(
            onPressed: budget == null || !(newBudget || newServings)
                ? null
                : () => Navigator.pop(context, (
                    budget: newBudget ? budget : null,
                    servings: newServings ? _servings : null,
                  )),
            child: const Text('Check this change'),
          ),
        ],
      ),
    );
  }
}
