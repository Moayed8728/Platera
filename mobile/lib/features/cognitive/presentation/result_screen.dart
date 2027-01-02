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
import '../data/cognitive_repository.dart';
import '../recommendation.dart';
import 'assistant_screen.dart';
import 'cognitive_widgets.dart';

class ResultScreen extends ConsumerWidget {
  const ResultScreen({required this.index, super.key});
  final int index;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final response = ref.watch(assistantProvider).answer?.value;
    final result = response?.results.elementAtOrNull(index);
    if (response == null || result == null) {
      return const _NothingToShow();
    }
    final store = ref.watch(storeNamesProvider).value?[result.storeId];
    final recipe = ref.watch(recipeProvider(result.recipeId)).value;
    final names = ref.watch(ingredientNamesProvider);
    String name(String id) => titleCase(names[id] ?? 'Ingredient');
    final sent = ref.watch(assistantProvider).request?.pantry ?? const [];
    final bought = {for (final match in result.evidence) match.ingredientId};
    final swaps = [
      for (final item in recipe?.ingredients ?? const <IngredientAmount>[])
        ...?ref.watch(substitutionsProvider(item.ingredientId)).value,
    ];
    return CognitivePage(
      title: 'Meal match',
      children: [
        AccentPanel(
          icon: Icons.restaurant,
          title: recommendationTitle(ref, result),
          subtitle: [?store, 'RM ${result.total} in total'].join(' · '),
          child: budgetLeftText(result.total, response.budget) == null
              ? null
              : Text(
                  budgetLeftText(result.total, response.budget)!,
                  style: const TextStyle(color: Colors.white),
                ),
        ),
        const SizedBox(height: AppSpacing.regular),
        PrimaryActionButton(
          label: 'Review basket',
          icon: Icons.shopping_bag_outlined,
          onPressed: () =>
              openBasketReview(context, ref, result, response.budget),
        ),
        const SizedBox(height: AppSpacing.small),
        Wrap(
          spacing: AppSpacing.small,
          children: [
            OutlinedButton.icon(
              onPressed: () =>
                  context.go(requestPath(ref.read(assistantProvider).request)),
              icon: const Icon(Icons.tune),
              label: const Text('Adjust request'),
            ),
            if (response.onlyBudgetAndServings &&
                ref.watch(assistantProvider).request?.conversation == null)
              OutlinedButton.icon(
                onPressed: () => context.push('/customer/meals/what-if'),
                icon: const Icon(Icons.alt_route),
                label: const Text('What if?'),
              ),
          ],
        ),
        MissingWishes(
          recommendation: result,
          wanted: response.preferredIngredientIds,
        ),
        const AllergenNote(),
        SectionCard(
          open: true,
          icon: Icons.lightbulb_outline,
          title: 'Why this fits',
          children: [Text(result.explanation)],
        ),
        SectionCard(
          open: true,
          icon: Icons.shopping_basket_outlined,
          title: 'What to buy',
          subtitle: 'RM ${result.total} when it was matched',
          children: [
            for (final item in result.items)
              ProductLine(listingId: item.listingId, packages: item.packages),
          ],
        ),
        SectionCard(
          icon: Icons.checklist,
          title: 'Ingredients',
          subtitle: recipe == null
              ? null
              : [
                  'Recipe for ${recipe.baseServings}',
                  if (recipe.preparationMinutes case final minutes?)
                    '$minutes min',
                ].join(' · '),
          children: [
            if (recipe == null)
              const Text(
                'The recipe couldn\'t be loaded, so only the products are '
                'shown.',
              )
            else
              for (final item in recipe.ingredients)
                FactRow(
                  name(item.ingredientId),
                  [
                    amountText(item.quantity, item.unit),
                    if (!bought.contains(item.ingredientId) &&
                        sent.any(
                          (own) => own.ingredientId == item.ingredientId,
                        ))
                      'from your pantry',
                  ].join(' · '),
                ),
          ],
        ),
        if (swaps.isNotEmpty)
          SectionCard(
            icon: Icons.published_with_changes,
            title: 'Reviewed swaps',
            children: [
              for (final swap in swaps) ...[
                Text(
                  '${name(swap.replacementId)} instead of '
                  '${name(swap.ingredientId).toLowerCase()}',
                  style: Theme.of(context).textTheme.titleSmall,
                ),
                Text('${swap.rationale} ${swap.condition}'),
              ],
              const Text(
                'This basket keeps the recipe\'s own ingredients. In a saved '
                'meal plan, "What if?" can use a swap.',
              ),
            ],
          ),
        if (result.evidence.isNotEmpty)
          SectionCard(
            icon: Icons.fact_check_outlined,
            title: 'How products were matched',
            children: [
              for (final match in result.evidence)
                FactRow(
                  ref
                          .watch(currentOfferProvider(match.listingId))
                          .value
                          ?.name ??
                      missingProduct(
                        ref.watch(currentOfferProvider(match.listingId)),
                      ),
                  '${amountText(match.suppliedQuantity, match.unit)} · '
                  '${switch (match.method) {
                    'EXACT' => 'exact ingredient',
                    'SUBSTITUTION' => 'approved substitute',
                    _ => 'similar ingredient',
                  }}',
                ),
            ],
          ),
        if (response.results.length > 1)
          SectionCard(
            icon: Icons.swap_horiz,
            title: 'Other matches',
            children: [
              for (final (other, option) in response.results.indexed)
                if (other != index)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text(recommendationTitle(ref, option)),
                    subtitle: Text('RM ${option.total}'),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => context.pushReplacement(
                      '/customer/meals/result/$other',
                    ),
                  ),
            ],
          ),
        FeedbackCard(key: ValueKey(result), recommendation: result),
      ],
    );
  }
}

class _NothingToShow extends StatelessWidget {
  const _NothingToShow();

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(),
    body: EmptyState(
      icon: Icons.restaurant_menu,
      title: 'Start with a request',
      message: 'Matches aren\'t kept after you leave, so ask again.',
      actionLabel: 'Ask for a meal',
      onAction: () => context.go('/customer/meals'),
    ),
  );
}

/// Accept, reject or correct one recommendation. Each answer is sent once.
class FeedbackCard extends ConsumerStatefulWidget {
  const FeedbackCard({required this.recommendation, super.key});
  final Recommendation recommendation;

  @override
  ConsumerState<FeedbackCard> createState() => _FeedbackCardState();
}

class _FeedbackCardState extends ConsumerState<FeedbackCard> {
  /// A retry after a lost answer repeats the key, so Java stores it once.
  final _keys = <(FeedbackEvent, String?), String>{};
  bool _busy = false;
  FeedbackEvent? _sent;
  String? _problem;
  bool _needsConsent = false;

  /// Java no longer accepts feedback on this match, only on a new one.
  bool _outdated = false;

  Future<void> _send(FeedbackEvent event) async {
    if (_busy || _sent != null) return;
    String? correction;
    if (event == FeedbackEvent.correct) {
      final chosen = await pickIngredient(
        context,
        title: 'What would you rather have?',
        // Java refuses an ingredient the match already has.
        except: {
          for (final item
              in ref
                      .read(recipeProvider(widget.recommendation.recipeId))
                      .value
                      ?.ingredients ??
                  const <IngredientAmount>[])
            item.ingredientId,
        },
      );
      if (chosen == null || !mounted) return;
      correction = chosen.id;
    }
    setState(() => _busy = true);
    try {
      await ref
          .read(cognitiveRepositoryProvider)
          .sendFeedback(
            widget.recommendation.feedback!,
            event,
            _keys.putIfAbsent((event, correction), newCheckoutIdempotencyKey),
            correctedIngredientId: correction,
          );
      HapticFeedback.selectionClick();
      if (mounted) setState(() => _sent = event);
    } on CognitiveFailure catch (failure) {
      if (mounted) {
        setState(() {
          _needsConsent = failure.code == 'CONSENT_REQUIRED';
          final changed = failure.code == 'PREFERENCES_VERSION_CHANGED';
          _outdated = changed || failure.code.startsWith('RECOMMENDATION_');
          _problem = changed
              ? 'Your personalization setting changed after this match. Ask '
                    'again to rate a fresh one.'
              : cognitiveMessage(failure);
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _openSettings() async {
    await context.push('/customer/meals/personalization');
    if (!mounted) return;
    final bool enabled;
    try {
      final settings = await ref.refresh(personalizationProvider.future);
      enabled = settings.enabled;
    } on Exception {
      return;
    }
    if (!mounted || !enabled) return;
    // Java accepts feedback only on matches made after the choice.
    setState(() {
      _needsConsent = false;
      _outdated = true;
      _problem = 'Personalization is on. Ask again to rate a fresh match.';
    });
  }

  @override
  Widget build(BuildContext context) {
    final available = widget.recommendation.feedback != null;
    final locked = _busy || _sent != null || !available;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.medium),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Is this a good match?',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: AppSpacing.small),
            Wrap(
              spacing: AppSpacing.small,
              children: [
                for (final (event, icon, label) in const [
                  (FeedbackEvent.accept, Icons.thumb_up_outlined, 'Yes'),
                  (FeedbackEvent.reject, Icons.thumb_down_outlined, 'No'),
                  (FeedbackEvent.correct, Icons.edit_outlined, 'Suggest'),
                ])
                  ChoiceChip(
                    avatar: Icon(icon, size: 18),
                    label: Text(label),
                    selected: _sent == event,
                    onSelected: locked ? null : (_) => _send(event),
                  ),
              ],
            ),
            Semantics(
              liveRegion: true,
              child: Text(
                !available
                    ? 'Feedback isn\'t available for this match.'
                    : _sent != null
                    ? 'Thanks. This can shape your future matches.'
                    : _problem ?? 'Used only while personalization is on.',
              ),
            ),
            if (_needsConsent && _sent == null)
              TextButton(
                onPressed: _openSettings,
                child: const Text('Personalization settings'),
              ),
            if (_outdated)
              TextButton(
                onPressed: () {
                  final request = ref.read(assistantProvider).request;
                  if (request != null) {
                    ref.read(assistantProvider.notifier).ask(request);
                  }
                  context.go('/customer/meals');
                },
                child: const Text('Get a fresh match'),
              ),
          ],
        ),
      ),
    );
  }
}

/// Searchable list of canonical ingredients.
Future<IngredientRef?> pickIngredient(
  BuildContext context, {
  required String title,
  Set<String> except = const {},
}) => showModalBottomSheet<IngredientRef>(
  context: context,
  isScrollControlled: true,
  useSafeArea: true,
  showDragHandle: true,
  builder: (_) => _IngredientSheet(title: title, except: except),
);

class _IngredientSheet extends ConsumerStatefulWidget {
  const _IngredientSheet({required this.title, required this.except});
  final String title;
  final Set<String> except;

  @override
  ConsumerState<_IngredientSheet> createState() => _IngredientSheetState();
}

class _IngredientSheetState extends ConsumerState<_IngredientSheet> {
  final _search = TextEditingController();

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final query = _search.text.trim().toLowerCase();
    return FractionallySizedBox(
      heightFactor: .8,
      child: Padding(
        padding: EdgeInsets.fromLTRB(
          16,
          0,
          16,
          MediaQuery.viewInsetsOf(context).bottom,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(widget.title, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: AppSpacing.regular),
            SearchFilterField(
              controller: _search,
              hintText: 'Ingredient name',
              onChanged: (_) => setState(() {}),
            ),
            const SizedBox(height: AppSpacing.small),
            Expanded(
              child: ref
                  .watch(ingredientsProvider)
                  .when(
                    loading: () =>
                        const LoadingState(label: 'Loading ingredients'),
                    error: (error, _) => CognitiveError(
                      error: error,
                      feature: 'The ingredient list',
                      retry: () => ref.invalidate(ingredientsProvider),
                    ),
                    data: (all) {
                      final items = [
                        for (final item in all)
                          if (!widget.except.contains(item.id) &&
                              item.name.toLowerCase().contains(query))
                            item,
                      ];
                      return items.isEmpty
                          ? const EmptyState(
                              icon: Icons.search_off,
                              message: 'No ingredient with that name.',
                            )
                          : ListView(
                              children: [
                                for (final item in items)
                                  ListTile(
                                    title: Text(titleCase(item.name)),
                                    onTap: () => Navigator.pop(context, item),
                                  ),
                              ],
                            );
                    },
                  ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Tries another budget, number of people or the pantry for one meal. Only offered
/// when the request had nothing else in it, so no requirement gets lost.
class WhatIfScreen extends ConsumerStatefulWidget {
  const WhatIfScreen({super.key});

  @override
  ConsumerState<WhatIfScreen> createState() => _WhatIfScreenState();
}

class _WhatIfScreenState extends ConsumerState<WhatIfScreen> {
  late final RecommendationResponse? _original = ref
      .read(assistantProvider)
      .answer
      ?.value;
  late final _budget = TextEditingController(text: _original?.budget ?? '');
  late int _servings = _original?.servings ?? 1;
  late final bool _hadPantry =
      ref.read(assistantProvider).request?.pantry.isNotEmpty ?? false;
  late bool _usePantry = _hadPantry;
  MealRequest? _asked;
  AsyncValue<RecommendationResponse>? _answer;

  @override
  void dispose() {
    _budget.dispose();
    super.dispose();
  }

  int _turn = 0;

  Future<void> _check() async {
    final turn = ++_turn;
    final text = 'RM${BudgetField.parse(_budget.text)} for $_servings';
    setState(() => _answer = const AsyncLoading());
    MealRequest? request;
    final answer = await AsyncValue.guard(() async {
      request = MealRequest(
        text,
        pantry: _usePantry
            ? pantryAmounts(
                await ref.read(pantryProvider.future),
                DateTime.now(),
              )
            : const [],
      );
      return ref.read(cognitiveRepositoryProvider).recommend(request!);
    });
    if (mounted && turn == _turn) {
      setState(() {
        _asked = request;
        _answer = answer;
      });
    }
  }

  void _changed() => setState(() {
    _turn++;
    _asked = null;
    _answer = null;
  });

  @override
  Widget build(BuildContext context) {
    final original = _original;
    if (original == null || !original.onlyBudgetAndServings) {
      return const _NothingToShow();
    }
    final before = original.results.firstOrNull;
    final budget = BudgetField.parse(_budget.text);
    final changed =
        budget != original.budget ||
        _servings != original.servings ||
        _usePantry != _hadPantry;
    final base = moneyCents(original.budget!) ~/ 100;
    return CognitivePage(
      title: 'What if?',
      children: [
        AccentPanel(
          icon: Icons.alt_route,
          title: 'You asked for RM ${original.budget} for ${original.servings}',
          subtitle: before == null
              ? 'No match for that'
              : 'Best match costs RM ${before.total}',
        ),
        const SizedBox(height: AppSpacing.medium),
        BudgetField(
          controller: _budget,
          onChanged: _changed,
          quick: [base + 5, base + 10, base + 20],
        ),
        const SizedBox(height: AppSpacing.regular),
        CountStepper(
          label: 'People',
          value: _servings,
          onChanged: (value) {
            _servings = value;
            _changed();
          },
        ),
        PantrySwitch(
          value: _usePantry,
          onChanged: (value) {
            _usePantry = value;
            _changed();
          },
        ),
        const SizedBox(height: AppSpacing.medium),
        PrimaryActionButton(
          label: 'Check this change',
          busy: _answer?.isLoading ?? false,
          onPressed: budget == null || !changed ? null : _check,
        ),
        const SizedBox(height: AppSpacing.medium),
        SoftSwitcher(
          child: switch (_answer) {
            null => const Text('Nothing changes until you choose to use it.'),
            AsyncError(:final error) => NoticeCard(
              title: 'That couldn\'t be checked',
              message: cognitiveMessage(error),
              error: true,
            ),
            AsyncData(:final value) => _comparison(before, value),
            _ => const ResultSkeleton(label: 'Checking this change'),
          },
        ),
      ],
    );
  }

  Widget _comparison(Recommendation? before, RecommendationResponse after) {
    final match = after.results.firstOrNull;
    if (match == null) {
      return NoticeCard(
        icon: Icons.search_off,
        title: after.outcome == RecommendationOutcome.noFeasibleRecipe
            ? 'Still nothing fits'
            : after.searchedWithoutMatch
            ? 'Still no match'
            : 'That couldn\'t be checked',
        message: after.outcome == RecommendationOutcome.noFeasibleRecipe
            ? 'RM ${after.budget} for ${after.servings} isn\'t enough for '
                  'today\'s stock either.'
            : after.searchedWithoutMatch
            ? searchedWithoutMatchMessage
            : after.clarifications.map(clarificationMessage).join('\n'),
      );
    }
    final difference = before == null
        ? null
        : moneyCents(match.total) - moneyCents(before.total);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.medium),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('This works', style: Theme.of(context).textTheme.titleLarge),
            Text(recommendationTitle(ref, match)),
            const Divider(),
            FactRow(
              'Before',
              before == null ? 'No match' : 'RM ${before.total}',
            ),
            FactRow('After', 'RM ${match.total}', strong: true),
            if (difference != null)
              FactRow('Difference', signedMoney(difference)),
            const SizedBox(height: AppSpacing.regular),
            FilledButton(
              onPressed: () {
                ref.read(assistantProvider.notifier).apply(_asked!, after);
                context.go('/customer/meals');
              },
              child: Text('Use RM ${after.budget} for ${after.servings}'),
            ),
          ],
        ),
      ),
    );
  }
}

String signedMoney(int cents) => cents == 0
    ? 'No change'
    : '${cents > 0 ? '+' : '−'}RM ${moneyText(cents.abs())}';
