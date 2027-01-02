import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../../marketplace/data/marketplace_repository.dart';
import '../../marketplace/data/shopping_providers.dart';
import '../../marketplace/presentation/cart_widgets.dart';
import '../../marketplace/presentation/marketplace_imagery.dart';
import '../data/cognitive_models.dart';
import '../data/cognitive_providers.dart';
import '../data/conversation_providers.dart';
import '../recommendation.dart';
import 'cognitive_widgets.dart';
import 'result_screen.dart';

/// The Meals destination: the assistant with pantry, camera and planner.
class AssistantScreen extends ConsumerStatefulWidget {
  const AssistantScreen({super.key});

  @override
  ConsumerState<AssistantScreen> createState() => _AssistantScreenState();
}

class _AssistantScreenState extends ConsumerState<AssistantScreen> {
  late final _text = TextEditingController(
    text: ref.read(assistantProvider).request?.text,
  );
  final _budget = TextEditingController();
  int _servings = 2;
  int _days = 1;
  Set<String> _allergies = const {};
  Set<String> _diets = const {};
  bool _usePantry = false;

  /// Named exactly as Java knows them, for the end of the request.
  List<String> _ingredients = const [];
  bool _leaveOut = false;
  bool _sending = false;
  String? _error;

  @override
  void dispose() {
    _text.dispose();
    _budget.dispose();
    super.dispose();
  }

  /// Diet and allergy words last added to the text.
  String _needs = '';

  /// The controls only write the request the customer can see and edit. Java
  /// alone decides what it means. Selected needs are always part of the text.
  void _compose({bool newBasics = false}) {
    var text = _text.text.trim();
    final budget = _budget.text.trim();
    if (newBasics && BudgetField.parse(budget) != null) {
      text = 'RM$budget for $_servings';
      if (_ingredients.isNotEmpty) {
        text +=
            ' ${_leaveOut ? 'without' : 'using'} ${_ingredients.join(' and ')}';
      }
    } else if (_needs.isNotEmpty && text.endsWith(_needs)) {
      text = text
          .substring(0, text.length - _needs.length)
          .replaceFirst(RegExp(r'[;\s]+$'), '');
    }
    _needs = [
      for (final code in _diets) dietLabels[code]!.toLowerCase(),
      if (_allergies.isNotEmpty)
        'allergic to '
            '${_allergies.map((code) => allergyLabels[code]!.toLowerCase()).join(', ')}',
    ].join('; ');
    if (_needs.isNotEmpty) text = text.isEmpty ? _needs : '$text; $_needs';
    setState(() {
      _error = null;
      _text.text = text;
    });
  }

  Future<void> _send() async {
    if (_sending) return;
    FocusScope.of(context).unfocus();
    if (_days > 1) {
      // Passed in memory: allergies and diets don't belong in a web address.
      context.push(
        '/customer/meals/planner',
        extra: (
          days: _days,
          servings: _servings,
          budget: _budget.text.trim(),
          allergies: _allergies,
          diets: _diets,
        ),
      );
      return;
    }
    // Restores needs the customer deleted from the text but left selected.
    if (_needs.isNotEmpty && !_text.text.contains(_needs)) _compose();
    setState(() => _sending = true);
    try {
      final pantry = _usePantry
          ? pantryAmounts(await ref.read(pantryProvider.future), DateTime.now())
          : const <IngredientAmount>[];
      final request = MealRequest(_text.text, pantry: pantry);
      if (!mounted) return;
      if (_usePantry && pantry.isEmpty) {
        setState(
          () => _error =
              'Nothing in your pantry has a date and storage you confirmed, '
              'so nothing was sent. Update it, or turn off "Use my pantry".',
        );
        return;
      }
      setState(() => _error = null);
      await ref.read(assistantProvider.notifier).ask(request);
      if (ref.read(assistantProvider).answer?.value?.outcome ==
          RecommendationOutcome.recommended) {
        HapticFeedback.lightImpact();
      }
    } on FormatException {
      if (mounted) {
        setState(
          () => _error = _text.text.trim().isEmpty
              ? 'Type a request or choose a budget first.'
              : 'Keep your request under 500 characters.',
        );
      }
    } catch (error) {
      if (mounted) {
        setState(
          () => _error =
              'Your pantry couldn\'t be read, so nothing was sent. '
              '${cognitiveMessage(error)}',
        );
      }
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  /// Matches found before an edit never stay on offer: they weren't checked
  /// against an allergy or diet the customer added since.
  bool _outdated(MealRequest request) =>
      _text.text.trim() != request.text ||
      (_needs.isNotEmpty && !request.text.contains(_needs));

  void _use(String text) {
    setState(() {
      _text.text = text;
      _days = 1;
      _error = null;
    });
    _send();
  }

  @override
  Widget build(BuildContext context) {
    // Signing in as someone else must not show the previous request.
    ref.listen(assistantProvider, (previous, next) {
      if (next.request case final request?) {
        // Shown in its own conversation, not here.
        if (request.conversation != null) return;
        // An applied what-if brings its own request.
        if (request != previous?.request) {
          if (request.text != _text.text.trim()) _text.text = request.text;
          setState(() => _usePantry = request.pantry.isNotEmpty);
        }
        return;
      }
      _text.clear();
      _budget.clear();
      setState(() {
        _needs = '';
        _allergies = const {};
        _diets = const {};
        _usePantry = false;
        _ingredients = const [];
      });
    });
    final current = ref.watch(assistantProvider);
    final assistant = current.request?.conversation == null
        ? current
        : const AssistantState();
    final busy = _sending || (assistant.answer?.isLoading ?? false);
    return ShoppingPage(
      children: [
        const SyntheticBanner(),
        _requestPanel(busy),
        const SizedBox(height: AppSpacing.small),
        _prompts(busy),
        const SizedBox(height: AppSpacing.small),
        _controls(assistant.request),
        ListenableBuilder(
          listenable: _text,
          builder: (_, _) => SoftSwitcher(
            child: switch (assistant.answer) {
              null => const SizedBox.shrink(key: ValueKey('idle')),
              _ when _outdated(assistant.request!) => const NoticeCard(
                key: ValueKey('outdated'),
                icon: Icons.edit_outlined,
                title: 'Your request changed',
                message:
                    'Tap "Find meals" to check it. Earlier matches are hidden.',
              ),
              final answer => Padding(
                key: ValueKey((assistant.request, answer.isLoading)),
                padding: const EdgeInsets.only(top: AppSpacing.small),
                child: answer.when(
                  loading: () => const ResultSkeleton(
                    label: 'Checking today\'s stock and prices',
                  ),
                  error: (error, _) => NoticeCard(
                    icon: Icons.cloud_off_outlined,
                    title: 'No answer yet',
                    message: cognitiveMessage(error),
                    error: true,
                    actionLabel: 'Try again',
                    onAction: () => ref
                        .read(assistantProvider.notifier)
                        .ask(assistant.request!),
                  ),
                  data: (response) => AssistantAnswer(
                    request: assistant.request!,
                    response: response,
                  ),
                ),
              ),
            },
          ),
        ),
        const SizedBox(height: AppSpacing.medium),
        Text('More for your kitchen', style: _heading(context)),
        const SizedBox(height: AppSpacing.small),
        const _Shortcuts(),
      ],
    );
  }

  TextStyle? _heading(BuildContext context) =>
      Theme.of(context).textTheme.titleLarge;

  Widget _requestPanel(bool busy) => AccentPanel(
    icon: Icons.auto_awesome,
    title: 'What are we cooking?',
    subtitle: 'Ask in English or Malay for today\'s food',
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
            hintText: 'I have RM20 and want dinner for two.',
            counterText: '',
            filled: true,
            fillColor: Colors.white,
            errorText: _error,
            errorMaxLines: 4,
            errorStyle: const TextStyle(color: Color(0xFFFFDAD6)),
          ),
        ),
        const SizedBox(height: AppSpacing.regular),
        FilledButton.icon(
          onPressed: busy ? null : _send,
          style: FilledButton.styleFrom(
            backgroundColor: lime,
            foregroundColor: forest,
            disabledBackgroundColor: lime.withValues(alpha: .6),
            disabledForegroundColor: forest,
          ),
          icon: Icon(_days > 1 ? Icons.calendar_month : Icons.arrow_upward),
          label: Text(
            busy
                ? 'Checking…'
                : _days > 1
                ? 'Plan $_days days'
                : 'Find meals',
          ),
        ),
      ],
    ),
  );

  Widget _prompts(bool busy) => SingleChildScrollView(
    scrollDirection: Axis.horizontal,
    child: Row(
      children: [
        for (final (icon, label, action) in <(IconData, String, VoidCallback)>[
          (
            Icons.dinner_dining,
            'Dinner for two, RM20',
            () => _use('I have RM20 and want dinner for two.'),
          ),
          (
            Icons.lunch_dining,
            'Lunch for one under RM10',
            () => _use('Lunch for one under RM10'),
          ),
          (
            Icons.translate,
            'Makan malam dua orang, RM20',
            () => _use('Makan malam untuk dua orang, bajet RM20'),
          ),
          (
            Icons.calendar_month,
            'Plan three days',
            () => context.push(
              '/customer/meals/planner',
              extra: (
                days: 3,
                servings: _servings,
                budget: _budget.text.trim(),
                allergies: _allergies,
                diets: _diets,
              ),
            ),
          ),
          (
            Icons.kitchen,
            'What\'s in my pantry?',
            () => context.push('/customer/meals/pantry'),
          ),
        ])
          Padding(
            padding: const EdgeInsets.only(right: 6),
            child: ActionChip(
              avatar: Icon(icon, size: 18),
              label: Text(label),
              onPressed: busy ? null : action,
            ),
          ),
      ],
    ),
  );

  /// Written into the request with the exact names Java matches.
  List<Widget> _ingredientChoice() {
    final ready = _days == 1 && BudgetField.parse(_budget.text) != null;
    void change(VoidCallback edit) {
      edit();
      _compose(newBasics: true);
    }

    return [
      Text('Ingredients', style: Theme.of(context).textTheme.titleSmall),
      if (!ready)
        Text(
          _days > 1
              ? 'You can choose these for one meal at a time.'
              : 'Set a budget first, then choose what to use or leave out.',
        )
      else ...[
        const SizedBox(height: AppSpacing.small),
        SegmentedButton<bool>(
          showSelectedIcon: false,
          segments: const [
            ButtonSegment(value: false, label: Text('Use')),
            ButtonSegment(value: true, label: Text('Leave out')),
          ],
          selected: {_leaveOut},
          onSelectionChanged: (value) => change(() => _leaveOut = value.single),
        ),
        const SizedBox(height: AppSpacing.small),
        Wrap(
          spacing: AppSpacing.small,
          children: [
            for (final name in _ingredients)
              InputChip(
                label: Text(titleCase(name)),
                onDeleted: () => change(
                  () => _ingredients = [
                    for (final other in _ingredients)
                      if (other != name) other,
                  ],
                ),
              ),
            if (_ingredients.length < 3)
              ActionChip(
                avatar: const Icon(Icons.add, size: 18),
                label: const Text('Add'),
                onPressed: () async {
                  final chosen = await pickIngredient(
                    context,
                    title: 'Choose an ingredient',
                  );
                  if (chosen == null ||
                      !mounted ||
                      _ingredients.contains(chosen.name)) {
                    return;
                  }
                  change(() => _ingredients = [..._ingredients, chosen.name]);
                },
              ),
          ],
        ),
      ],
    ];
  }

  Widget _controls(MealRequest? sent) {
    final extras =
        _allergies.length +
        _diets.length +
        (_usePantry ? 1 : 0) +
        _ingredients.length;
    return SectionCard(
      // Closes when a request is sent, so its answer isn't below the fold.
      key: ObjectKey(sent),
      icon: Icons.tune,
      title: 'Budget and needs',
      subtitle: [
        if (BudgetField.parse(_budget.text) case final budget?) 'RM $budget',
        '$_servings ${_servings == 1 ? 'person' : 'people'}',
        _days == 1 ? '1 meal' : '$_days days',
        if (extras > 0) '$extras more',
      ].join(' · '),
      children: [
        BudgetField(
          controller: _budget,
          onChanged: () => _compose(newBasics: true),
        ),
        const SizedBox(height: AppSpacing.regular),
        CountStepper(
          label: 'People',
          value: _servings,
          onChanged: (value) {
            _servings = value;
            _compose(newBasics: true);
          },
        ),
        const SizedBox(height: AppSpacing.regular),
        SegmentedButton<int>(
          showSelectedIcon: false,
          segments: const [
            ButtonSegment(value: 1, label: Text('1 meal')),
            ButtonSegment(value: 2, label: Text('2 days')),
            ButtonSegment(value: 3, label: Text('3 days')),
          ],
          selected: {_days},
          onSelectionChanged: (value) => setState(() => _days = value.single),
        ),
        const SizedBox(height: AppSpacing.regular),
        ..._ingredientChoice(),
        PantrySwitch(
          value: _usePantry,
          onChanged: (value) => setState(() => _usePantry = value),
        ),
        Text('Diet', style: Theme.of(context).textTheme.titleSmall),
        CodeChips(
          labels: dietLabels,
          selected: _diets,
          onChanged: (value) {
            _diets = value;
            _compose();
          },
        ),
        const SizedBox(height: AppSpacing.small),
        Text('Allergies', style: Theme.of(context).textTheme.titleSmall),
        CodeChips(
          labels: allergyLabels,
          selected: _allergies,
          onChanged: (value) {
            _allergies = value;
            _compose();
          },
        ),
        if (_diets.isNotEmpty || _allergies.isNotEmpty)
          const Padding(
            padding: EdgeInsets.only(top: AppSpacing.small),
            child: Text(
              'If PLATERA can\'t confirm these, it recommends nothing rather '
              'than guess. Always check the label too.',
            ),
          ),
      ],
    );
  }
}

class _Shortcuts extends ConsumerWidget {
  const _Shortcuts();

  @override
  Widget build(BuildContext context, WidgetRef ref) => LayoutBuilder(
    builder: (context, constraints) {
      final large = MediaQuery.textScalerOf(context).scale(16) > 22;
      final columns = large ? 1 : (constraints.maxWidth >= 600 ? 4 : 2);
      final width = (constraints.maxWidth - (columns - 1) * 10) / columns;
      return Wrap(
        spacing: 10,
        runSpacing: 10,
        children: [
          for (final (icon, title, detail, path) in [
            // Only offered when this PLATERA server has the service.
            if (ref.watch(conversationMemoryProvider).hasValue)
              (
                Icons.forum_outlined,
                'Conversations',
                'Ask follow-ups',
                'conversation',
              ),
            (Icons.kitchen, 'Pantry', 'What you have', 'pantry'),
            (Icons.center_focus_strong, 'Scan', 'Add an ingredient', 'camera'),
            (Icons.calendar_month, 'Meal plans', 'Two or three days', 'plans'),
            (Icons.takeout_dining, 'Ready meals', 'From restaurants', 'ready'),
          ])
            SizedBox(
              width: width,
              child: Card(
                margin: EdgeInsets.zero,
                child: InkWell(
                  onTap: () => context.push('/customer/meals/$path'),
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.regular),
                    child: Row(
                      children: [
                        Icon(
                          icon,
                          color: Theme.of(context).colorScheme.primary,
                        ),
                        const SizedBox(width: AppSpacing.small),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              // Shrinks a long word instead of splitting it.
                              FittedBox(
                                fit: BoxFit.scaleDown,
                                child: Text(
                                  title,
                                  style: Theme.of(context).textTheme.titleSmall,
                                ),
                              ),
                              Text(
                                detail,
                                style: Theme.of(context).textTheme.bodySmall,
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
        ],
      );
    },
  );
}

class AssistantAnswer extends ConsumerWidget {
  const AssistantAnswer({
    required this.request,
    required this.response,
    super.key,
  });
  final MealRequest request;
  final RecommendationResponse response;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final asked = response.budget == null || response.servings == null
        ? 'your request'
        : 'RM ${response.budget} for ${response.servings}';
    // In a conversation, a follow-up message does what a what-if does here.
    final canVary =
        response.onlyBudgetAndServings && request.conversation == null;
    switch (response.outcome) {
      case RecommendationOutcome.recommended:
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Semantics(
              liveRegion: true,
              child: Text(
                '${response.results.length == 1 ? '1 match' : '${response.results.length} matches'} for $asked',
                style: Theme.of(context).textTheme.titleLarge,
              ),
            ),
            const SizedBox(height: AppSpacing.small),
            for (final (index, result) in response.results.indexed)
              RecommendationCard(
                recommendation: result,
                budget: response.budget,
                wanted: response.preferredIngredientIds,
                onOpen: () => context.push('/customer/meals/result/$index'),
              ),
          ],
        );
      case RecommendationOutcome.noFeasibleRecipe:
        return NoticeCard(
          icon: Icons.search_off,
          title: 'Nothing fits $asked',
          message:
              'No recipe can be made from today\'s stock within that. Your '
              'request was not changed.',
          actionLabel: canVary ? 'Try a what-if' : null,
          onAction: canVary
              ? () => context.push('/customer/meals/what-if')
              : null,
        );
      case RecommendationOutcome.needsClarification
          when response.searchedWithoutMatch:
        return NoticeCard(
          icon: Icons.search_off,
          title: 'No match for $asked',
          message: searchedWithoutMatchMessage,
          actionLabel: canVary ? 'Try a what-if' : null,
          onAction: canVary
              ? () => context.push('/customer/meals/what-if')
              : null,
        );
      case RecommendationOutcome.needsClarification:
        final codes = response.clarifications;
        final (
          title,
          action,
          onAction,
        ) = codes.contains('CONFIRMED_INPUTS_NOT_SUPPORTED')
            ? (
                'Your pantry couldn\'t be used',
                'Search without my pantry',
                () => ref
                    .read(assistantProvider.notifier)
                    .ask(MealRequest(request.text)),
              )
            : codes.contains('USE_MEAL_PLAN_WORKFLOW')
            ? (
                'That\'s one for the meal planner',
                'Plan meals',
                () => context.push('/customer/meals/planner'),
              )
            : codes.contains('CONFIRM_PANTRY_QUANTITIES')
            ? (
                'Your pantry needs a budget too',
                'Open my pantry',
                () => context.push('/customer/meals/pantry'),
              )
            : codes.contains('AUTHORITATIVE_EVIDENCE_REQUIRED')
            ? (
                'No meal can be checked yet',
                'Browse offers',
                () => context.go('/customer'),
              )
            : ('PLATERA needs a clearer request', null, null);
        return NoticeCard(
          icon: Icons.help_outline,
          title: title,
          message: _reasons(response),
          actionLabel: action,
          onAction: onAction,
        );
      case RecommendationOutcome.incomplete
          when response.clarifications.contains(
            'PANTRY_ONLY_OUTSIDE_BASKET_CONTRACT',
          ):
        return NoticeCard(
          icon: Icons.kitchen,
          title: 'Nothing to buy',
          message: _reasons(response),
          actionLabel: 'Open my pantry',
          onAction: () => context.push('/customer/meals/pantry'),
        );
      case RecommendationOutcome.incomplete:
        return NoticeCard(
          icon: Icons.update,
          title: 'The check didn\'t finish',
          message: _reasons(response),
          actionLabel: 'Try again',
          onAction: () => ref.read(assistantProvider.notifier).ask(request),
        );
    }
  }

  static String _reasons(RecommendationResponse response) =>
      response.clarifications.isEmpty
      ? 'Add your budget and how many people you\'re feeding.'
      : {for (final code in response.clarifications) clarificationMessage(code)}
            .join('\n');
}

/// "RM 6.50 left of RM 20.00", from Java's total and understood budget.
String? budgetLeftText(String total, String? budget) {
  if (budget == null) return null;
  final left = moneyCents(budget) - moneyCents(total);
  return left < 0
      ? 'RM ${moneyText(-left)} over RM $budget'
      : 'RM ${moneyText(left)} left of RM $budget';
}

/// The recipe name when Java provides one, else the actual products.
String recommendationTitle(WidgetRef ref, Recommendation recommendation) {
  final recipe = ref.watch(recipeProvider(recommendation.recipeId)).value;
  if (recipe != null) return recipe.name;
  final names = [
    for (final item in recommendation.items)
      ?ref.watch(currentOfferProvider(item.listingId)).value?.name,
  ];
  return names.isEmpty ? 'Meal basket' : names.join(' + ');
}

/// Says when a match lacks a food the customer named. Java treats such foods
/// as wishes, so a match can be offered without them.
class MissingWishes extends ConsumerWidget {
  const MissingWishes({
    required this.recommendation,
    required this.wanted,
    super.key,
  });

  final Recommendation recommendation;
  final Set<String> wanted;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final recipe = ref.watch(recipeProvider(recommendation.recipeId)).value;
    // Without the recipe, something from the pantry could look missing.
    if (recipe == null) return const SizedBox.shrink();
    final names = ref.watch(ingredientNamesProvider);
    final missing = [
      for (final id in wanted.difference({
        for (final item in recipe.ingredients) item.ingredientId,
        for (final match in recommendation.evidence) match.ingredientId,
      }))
        names[id] ?? 'a food you named',
    ];
    if (missing.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(top: AppSpacing.small),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            Icons.info_outline,
            size: 20,
            color: Theme.of(context).colorScheme.primary,
          ),
          const SizedBox(width: AppSpacing.small),
          Expanded(
            child: Text(
              'Without ${missing.join(' or ')}. To see only meals with it, '
              'write "using ${missing.first}".',
            ),
          ),
        ],
      ),
    );
  }
}

class RecommendationCard extends ConsumerWidget {
  const RecommendationCard({
    required this.recommendation,
    required this.budget,
    this.wanted = const {},
    required this.onOpen,
    super.key,
  });

  final Recommendation recommendation;
  final String? budget;
  final Set<String> wanted;
  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final store = ref.watch(storeNamesProvider).value?[recommendation.storeId];
    final category = ref
        .watch(currentOfferProvider(recommendation.items.first.listingId))
        .value
        ?.category;
    final packages = recommendation.items.fold(
      0,
      (n, item) => n + item.packages,
    );
    return Card(
      child: InkWell(
        onTap: onOpen,
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.regular),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  SizedBox.square(
                    dimension: 64,
                    child: ClipRRect(
                      borderRadius: BorderRadius.circular(AppRadius.input),
                      child: AppImage(
                        image: marketplacePhoto(category),
                        aspectRatio: 1,
                        semanticLabel: 'Category illustration',
                      ),
                    ),
                  ),
                  const SizedBox(width: AppSpacing.regular),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          recommendationTitle(ref, recommendation),
                          style: theme.textTheme.titleMedium,
                        ),
                        Text(
                          [
                            ?store,
                            packages == 1 ? '1 package' : '$packages packages',
                          ].join(' · '),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.regular),
              Wrap(
                spacing: AppSpacing.regular,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  Text(
                    'RM ${recommendation.total}',
                    style: theme.textTheme.titleLarge?.copyWith(
                      color: theme.colorScheme.primary,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                  if (budgetLeftText(recommendation.total, budget)
                      case final left?)
                    Text(left),
                ],
              ),
              MissingWishes(recommendation: recommendation, wanted: wanted),
              const SizedBox(height: AppSpacing.small),
              Wrap(
                spacing: AppSpacing.small,
                children: [
                  FilledButton(
                    onPressed: () =>
                        openBasketReview(context, ref, recommendation, budget),
                    child: const Text('Review basket'),
                  ),
                  TextButton(
                    onPressed: onOpen,
                    child: const Text('Why this meal?'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

void openBasketReview(
  BuildContext context,
  WidgetRef ref,
  Recommendation recommendation,
  String? budget,
) {
  ref.read(basketRequestProvider.notifier).open((
    basket: recommendation.basket,
    quote: recommendation.quote,
    budget: budget,
    source: ref.read(assistantProvider).request,
  ));
  context.push('/customer/meals/basket');
}
