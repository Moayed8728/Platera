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
import '../recommendation.dart';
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

  /// The day a what-if was meant for, to point out changes to other days.
  int? _askedDay;

  /// A retry after a lost answer confirms the same draft only once.
  final _keys = <String, String>{};
  final _scroll = ScrollController();

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  @override
  void initState() {
    super.initState();
    // A plan from the list is compared with today's stock when it is opened.
    // One that was just created is already up to date.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted &&
          ref.read(planProvider)?.result.outcome == PlanOutcome.current) {
        _check();
      }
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
      if (mounted) {
        setState(() => _busy = false);
        showTop(context, _scroll);
      }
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
        _repair(result);
      }
    });
  });

  void _repair(PlanResult result) {
    _proposal = result;
    _isRepair = true;
    _askedDay = null;
  }

  /// Java prices a plan for the cart only when the customer confirms it, so
  /// this checks the plan, confirms it unchanged and opens its basket.
  Future<void> _reviewBasket() => _run((plan) async {
    final checked = await plan.check();
    if (!mounted) return;
    if (checked.outcome != PlanOutcome.current) {
      setState(() => _repair(checked));
      return;
    }
    final draft = checked.drafts.first;
    final quote = await plan.confirm(draft, checked, _key(checked, draft));
    if (!mounted) return;
    ref.read(basketRequestProvider.notifier).open((
      basket: draft.basket!,
      quote: quote,
      budget: draft.budget,
      source: null,
    ));
    context.push('/customer/meals/basket');
  });

  String _key(PlanResult from, PlanDraft draft) => _keys.putIfAbsent(
    '${from.snapshotId}/${draft.id}',
    newCheckoutIdempotencyKey,
  );

  Future<void> _whatIf(PlanDraft saved) async {
    final change = await showModalBottomSheet<PlanChange>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (_) => _PlanChangeSheet(saved: saved),
    );
    if (change == null) return;
    await _run((plan) async {
      final result = await plan.whatIf(change);
      if (!mounted) return;
      setState(() {
        _proposal = result;
        _isRepair = false;
        _askedDay = change.day;
      });
    });
  }

  Future<void> _confirm(PlanDraft draft, PlanResult from) => _run((plan) async {
    await plan.confirm(draft, from, _key(from, draft));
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
      controller: _scroll,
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
            message: 'Open one of your saved plans or create a new one.',
            actionLabel: 'See my plans',
            onAction: () => context.go('/customer/meals/plans'),
          )
        else if (_proposal case final proposal?)
          ..._comparison(state, proposal)
        else if (state.saved case final saved?)
          ..._saved(saved)
        else
          ..._options(state.result, state.request),
      ],
    );
  }

  List<Widget> _options(PlanResult result, PlanRequest? asked) {
    if (result.drafts.isEmpty) {
      final unfinished = result.reasons.contains('SEARCH_LIMIT');
      return [
        NoticeCard(
          icon: unfinished ? Icons.update : Icons.search_off,
          title: unfinished
              ? 'The check didn\'t finish'
              : result.outcome == PlanOutcome.infeasible
              ? 'No plan fits'
              : 'More information is needed',
          message: planReasons(result),
          actionLabel: 'Change my plan',
          // Nothing is resent until the customer creates the plan again.
          onAction: () => context.pushReplacement(
            '/customer/meals/planner',
            extra: asked == null
                ? null
                : (
                    days: asked.days,
                    servings: asked.servings,
                    budget: result.minimumFeasibleCost ?? asked.budget,
                    allergies: asked.allergies,
                    diets: asked.diets,
                  ),
          ),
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
      const SizedBox(height: AppSpacing.small),
      const Text(
        'Until you save it, this stays in your plans as a draft.',
        textAlign: TextAlign.center,
      ),
      TextButton.icon(
        onPressed: _busy ? null : _delete,
        icon: const Icon(Icons.delete_outline),
        label: const Text('Delete draft'),
      ),
    ];
  }

  List<Widget> _saved(PlanDraft saved) => [
    ..._draft(saved),
    if (saved.basket != null)
      PrimaryActionButton(
        label: 'Confirm and review basket',
        icon: Icons.shopping_bag_outlined,
        busy: _busy,
        onPressed: _reviewBasket,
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
              if (meal.day == day) _MealCard(meal: meal, swaps: draft.swaps),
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
      const AllergenNote(),
      const SectionCard(
        icon: Icons.info_outline,
        title: 'What this plan assumes',
        children: [
          Text(
            '• One meal a day for the same number of people\n'
            '• The first meal is about 6 hours after you create the plan\n'
            '• Amounts are uncooked, and leftovers aren\'t cooked food\n'
            '• Food to buy keeps until the date its store read on the label\n'
            '• You store food as its label says\n'
            '• Nothing is reserved, and your pantry isn\'t deducted',
          ),
        ],
      ),
      const SizedBox(height: AppSpacing.small),
    ];
  }

  List<Widget> _comparison(PlanState state, PlanResult proposal) {
    final before = state.saved ?? state.result.drafts.first;
    final after = proposal.drafts.firstOrNull;
    final theme = Theme.of(context);
    final reasons = planReasons(proposal);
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
        if (_isRepair) ...[
          PrimaryActionButton(
            label: 'Make a new plan',
            icon: Icons.calendar_month,
            onPressed: () => context.pushReplacement(
              '/customer/meals/planner',
              extra: (
                days: before.days.length,
                servings: before.servings,
                budget: proposal.minimumFeasibleCost ?? before.budget,
                allergies: const <String>{},
                diets: const <String>{},
              ),
            ),
          ),
          const SizedBox(height: AppSpacing.small),
        ],
        keep,
      ];
    }
    final changes = PlanChanges(before, after);
    final otherDays = [
      if (_askedDay case final asked?)
        for (final (day, _, _) in changes.meals)
          if (day != asked) 'day $day',
    ];
    // Fewer people or a new budget can also bring other meals.
    final mealsMoved =
        !_isRepair && _askedDay == null && changes.meals.isNotEmpty;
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
      if (otherDays.isNotEmpty)
        NoticeCard(
          title: 'Other days change too',
          message:
              'You asked about day $_askedDay, but this also changes '
              '${otherDays.join(' and ')}.',
        ),
      if (mealsMoved)
        const NoticeCard(
          title: 'Your meals change too',
          message:
              'You didn\'t ask for other meals, but this change brings them. '
              'Check them below.',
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
                  'Swapped ingredients',
                  Icons.published_with_changes,
                  [
                    for (final swap in changes.swapsAdded) swapText(ref, swap),
                    for (final swap in changes.swapsRemoved)
                      'No longer: ${swapText(ref, swap)}',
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
      if (_isRepair)
        const Text(
          'This keeps as much of your plan as it can. It may not be the '
          'cheapest option.',
          textAlign: TextAlign.center,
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
    final offer = ref.watch(currentOfferProvider(id));
    final known = offer.value ?? ref.watch(seenCatalogProvider).listings[id];
    if (known != null) return known.name;
    // Java no longer shows it, but the plan still knows what it was for.
    final plan = ref.read(planProvider);
    final use = [
      for (final draft in [?plan?.saved, ...?plan?.result.drafts])
        for (final meal in draft.meals) ...meal.allocations,
    ].where((use) => use.sourceId == id).firstOrNull;
    return missingProduct(
      offer,
      ref.watch(ingredientNamesProvider)[use?.ingredientId],
    );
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

String swapText(WidgetRef ref, PlanSwap swap) {
  final names = ref.watch(ingredientNamesProvider);
  return '${titleCase(names[swap.replacementId] ?? 'Another ingredient')} '
      'instead of ${names[swap.ingredientId] ?? 'the original'}';
}

class _MealCard extends ConsumerWidget {
  const _MealCard({required this.meal, required this.swaps});
  final PlannedMeal meal;
  final List<PlanSwap> swaps;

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
            for (final swap in swaps)
              if (swap.recipeId == meal.recipeId)
                Text('${swapText(ref, swap)}, as you agreed'),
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

enum _Kind {
  budget('Budget'),
  people('People'),
  pantry('Pantry'),
  recipe('Meal'),
  swap('Ingredient');

  const _Kind(this.label);
  final String label;
}

/// Java accepts one change at a time. Allergies and diets are never part of
/// a what-if.
class _PlanChangeSheet extends ConsumerStatefulWidget {
  const _PlanChangeSheet({required this.saved});
  final PlanDraft saved;

  @override
  ConsumerState<_PlanChangeSheet> createState() => _PlanChangeSheetState();
}

class _PlanChangeSheetState extends ConsumerState<_PlanChangeSheet> {
  late final _budget = TextEditingController(text: widget.saved.budget);
  late int _servings = widget.saved.servings;
  late int _day = widget.saved.days.first;
  String? _recipe;
  (String, Substitution)? _swap;
  bool _agreed = false;
  _Kind _kind = _Kind.budget;

  @override
  void dispose() {
    _budget.dispose();
    super.dispose();
  }

  bool get _usesPantry => widget.saved.meals
      .expand((meal) => meal.allocations)
      .any((use) => use.fromPantry);

  PlanChange? get _change {
    final budget = BudgetField.parse(_budget.text);
    return switch (_kind) {
      _Kind.budget =>
        budget == null || budget == widget.saved.budget
            ? null
            : PlanChange.budget(budget),
      _Kind.people =>
        _servings == widget.saved.servings
            ? null
            : PlanChange.servings(_servings),
      _Kind.pantry => PlanChange.pantry(include: !_usesPantry),
      _Kind.recipe =>
        _recipe == null ? null : PlanChange.recipe(_day, _recipe!),
      _Kind.swap => switch (_swap) {
        (final recipeId, final swap) when _agreed => PlanChange.swap(
          recipeId,
          swap,
        ),
        _ => null,
      },
    };
  }

  @override
  Widget build(BuildContext context) {
    // No API lists recipes, so only ones the customer has already seen in a
    // match or in this plan can be chosen.
    final matches =
        ref.watch(assistantProvider).answer?.value?.results ??
        const <Recommendation>[];
    final known = {
      for (final match in matches) match.recipeId,
      for (final meal in widget.saved.meals) meal.recipeId,
    };
    final today = {
      for (final meal in widget.saved.meals)
        if (meal.day == _day) meal.recipeId,
    };
    final names = ref.watch(ingredientNamesProvider);
    final swaps = [
      for (final id in {for (final meal in widget.saved.meals) meal.recipeId})
        for (final item
            in ref.watch(recipeProvider(id)).value?.ingredients ??
                const <IngredientAmount>[])
          for (final swap
              in ref.watch(substitutionsProvider(item.ingredientId)).value ??
                  const <Substitution>[])
            if (!widget.saved.swaps.contains((
              recipeId: id,
              ingredientId: swap.ingredientId,
              replacementId: swap.replacementId,
            )))
              (id, swap),
    ];
    final base = moneyCents(widget.saved.budget) ~/ 100;
    final change = _change;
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
            'Try one change and see the result before anything is saved. '
            'Allergies and diets always stay.',
          ),
          const SizedBox(height: AppSpacing.small),
          Wrap(
            spacing: AppSpacing.small,
            children: [
              for (final kind in _Kind.values)
                if (switch (kind) {
                  _Kind.recipe => known.length > 1,
                  _Kind.swap => swaps.isNotEmpty,
                  _ => true,
                })
                  ChoiceChip(
                    label: Text(kind.label),
                    selected: _kind == kind,
                    onSelected: (_) => setState(() => _kind = kind),
                  ),
            ],
          ),
          const SizedBox(height: AppSpacing.regular),
          switch (_kind) {
            _Kind.budget => BudgetField(
              controller: _budget,
              onChanged: () => setState(() {}),
              quick: [base + 5, base + 10, base + 20],
            ),
            _Kind.people => CountStepper(
              label: 'People',
              value: _servings,
              onChanged: (value) => setState(() => _servings = value),
            ),
            _Kind.pantry => Text(
              _usesPantry
                  ? 'Buy everything and leave my pantry out of this plan.'
                  : 'Use pantry items with a date and storage I confirmed.',
            ),
            _Kind.recipe => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: AppSpacing.small,
                  children: [
                    for (final day in widget.saved.days)
                      ChoiceChip(
                        label: Text('Day $day'),
                        selected: _day == day,
                        onSelected: (_) => setState(() {
                          _day = day;
                          _recipe = null;
                        }),
                      ),
                  ],
                ),
                for (final id in known.difference(today))
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: Icon(
                      _recipe == id
                          ? Icons.radio_button_checked
                          : Icons.radio_button_off,
                    ),
                    selected: _recipe == id,
                    title: Text(
                      ref.watch(recipeProvider(id)).value?.name ??
                          'Another recipe',
                    ),
                    onTap: () => setState(() => _recipe = id),
                  ),
              ],
            ),
            _Kind.swap => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final (id, swap) in swaps)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: Icon(
                      _swap?.$1 == id && _swap?.$2 == swap
                          ? Icons.radio_button_checked
                          : Icons.radio_button_off,
                    ),
                    selected: _swap?.$1 == id && _swap?.$2 == swap,
                    title: Text(
                      '${titleCase(names[swap.replacementId] ?? 'Another ingredient')} '
                      'instead of ${names[swap.ingredientId] ?? 'the original'}',
                    ),
                    subtitle: Text(
                      [
                        ?ref.watch(recipeProvider(id)).value?.name,
                        swap.rationale,
                      ].join(' · '),
                    ),
                    onTap: () => setState(() {
                      _swap = (id, swap);
                      // Each swap has its own condition to agree to.
                      _agreed = false;
                    }),
                  ),
                if (_swap case (_, final swap)) ...[
                  Text('Condition: ${swap.condition}'),
                  CheckboxListTile(
                    contentPadding: EdgeInsets.zero,
                    controlAffinity: ListTileControlAffinity.leading,
                    value: _agreed,
                    onChanged: (value) =>
                        setState(() => _agreed = value ?? false),
                    title: const Text('I agree to this swap and its condition'),
                  ),
                ],
                const Text(
                  'PLATERA hasn\'t checked the replacement for allergens. Read '
                  'its label.',
                ),
              ],
            ),
          },
          const SizedBox(height: AppSpacing.regular),
          FilledButton(
            onPressed: change == null
                ? null
                : () => Navigator.pop(context, change),
            child: const Text('Check this change'),
          ),
        ],
      ),
    );
  }
}
