import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/session/session.dart';
import '../../marketplace/data/basket_candidate.dart';
import '../../marketplace/data/checkout_repository.dart';
import '../../marketplace/data/marketplace_models.dart';
import '../../marketplace/data/shopping_providers.dart';
import '../recommendation.dart';
import 'cognitive_models.dart';
import 'cognitive_repository.dart';

Duration? _noRetry(int count, Object error) => null;

/// Customer state never survives a change of account.
String? _customer(Ref ref) =>
    ref.watch(sessionProvider.select((session) => session.profile?.id));

/// The assistant's current request and Java's answer to it.
class AssistantState {
  const AssistantState({this.request, this.answer});
  final MealRequest? request;

  /// Null before the first request.
  final AsyncValue<RecommendationResponse>? answer;
}

final assistantProvider = NotifierProvider<AssistantController, AssistantState>(
  AssistantController.new,
);

class AssistantController extends Notifier<AssistantState> {
  int _latest = 0;

  @override
  AssistantState build() {
    _customer(ref);
    _latest++;
    return const AssistantState();
  }

  Future<void> ask(MealRequest request) async {
    final turn = ++_latest;
    state = AssistantState(request: request, answer: const AsyncLoading());
    final answer = await AsyncValue.guard(
      () => ref.read(cognitiveRepositoryProvider).recommend(request),
    );
    // A newer request or another account replaced this one.
    if (ref.mounted && turn == _latest) {
      state = AssistantState(request: request, answer: answer);
    }
  }

  /// Shows an answer the customer already checked and chose to apply.
  void apply(MealRequest request, RecommendationResponse answer) {
    _latest++;
    state = AssistantState(request: request, answer: AsyncData(answer));
  }

  void clear() {
    _latest++;
    state = const AssistantState();
  }
}

/// Recipe details, or null when Java offers none.
final recipeProvider = FutureProvider.autoDispose
    .family<RecipeDetails?, String>(
      (ref, id) => ref.watch(cognitiveRepositoryProvider).recipe(id),
      retry: _noRetry,
    );

final substitutionsProvider = FutureProvider.autoDispose
    .family<List<Substitution>, String>(
      (ref, id) => ref.watch(cognitiveRepositoryProvider).substitutions(id),
      retry: _noRetry,
    );

final ingredientsProvider = FutureProvider<List<IngredientRef>>((ref) {
  _customer(ref);
  return ref.watch(cognitiveRepositoryProvider).ingredients();
}, retry: _noRetry);

/// Canonical names by ID; empty while they are unavailable.
final ingredientNamesProvider = Provider<Map<String, String>>(
  (ref) => {
    for (final item in ref.watch(ingredientsProvider).value ?? const [])
      item.id: item.name,
  },
);

/// Every pantry lot, read from Java on each visit. Nothing is kept on the
/// device, so another phone or a restart shows the same pantry.
final pantryProvider = FutureProvider.autoDispose<List<PantryEntry>>((
  ref,
) async {
  _customer(ref);
  final repository = ref.watch(cognitiveRepositoryProvider);
  final entries = <PantryEntry>[];
  for (var page = 0; ; page++) {
    final next = await repository.pantry(page: page);
    entries.addAll(next.items);
    if (next.items.isEmpty || entries.length >= next.total) return entries;
  }
}, retry: _noRetry);

final personalizationProvider = FutureProvider.autoDispose<Personalization>((
  ref,
) {
  _customer(ref);
  return ref.watch(cognitiveRepositoryProvider).personalization();
}, retry: _noRetry);

/// True after Java said recognition is switched off, so the camera opens on
/// manual entry instead of asking for another photo.
final recognitionWithheldProvider = NotifierProvider<RecognitionWithheld, bool>(
  RecognitionWithheld.new,
);

class RecognitionWithheld extends Notifier<bool> {
  @override
  bool build() {
    _customer(ref);
    return false;
  }

  void set(bool value) => state = value;
}

/// Every plan Java keeps for this customer, newest first.
final savedPlansProvider = FutureProvider.autoDispose<List<PlanResult>>((
  ref,
) async {
  _customer(ref);
  const size = 20;
  final repository = ref.watch(cognitiveRepositoryProvider);
  final plans = <PlanResult>[];
  for (var page = 0; ; page++) {
    final next = await repository.plans(page: page, size: size);
    plans.addAll(next);
    if (next.length < size) return plans;
  }
}, retry: _noRetry);

/// The plan being reviewed: Java's latest answer about it, and the draft the
/// customer confirmed. A plan nobody confirmed yet has version 0.
class PlanState {
  const PlanState(this.result, {this.saved, this.request});
  final PlanResult result;
  final PlanDraft? saved;

  /// What a new plan was asked for, so a refusal can be changed and retried.
  final PlanRequest? request;
}

final planProvider = NotifierProvider<PlanController, PlanState?>(
  PlanController.new,
);

/// Reads these products again. Screens further down keep their offers alive, so
/// without this a basket could show, and be refused over, an older price.
void _refreshOffers(Ref ref, Iterable<BasketCandidate> baskets) {
  for (final basket in baskets) {
    for (final item in basket.items) {
      ref.invalidate(currentOfferProvider(item.listingId));
    }
  }
}

class PlanController extends Notifier<PlanState?> {
  @override
  PlanState? build() {
    _customer(ref);
    return null;
  }

  CognitiveRepository get _repository => ref.read(cognitiveRepositoryProvider);

  Future<void> create(PlanRequest request, PlanSnapshot snapshot) async {
    final customer = ref.read(sessionProvider).profile?.id;
    final result = await _repository.createPlan(request, snapshot);
    if (!_same(customer)) return;
    ref.invalidate(savedPlansProvider);
    _refresh(result);
    state = PlanState(result, request: request);
  }

  /// Shows a plan from the saved list. It still has to be checked.
  void open(PlanResult plan) => state = _current(plan);

  static PlanState _current(PlanResult plan) =>
      PlanState(plan, saved: plan.plan!.version > 0 ? plan.drafts.first : null);

  /// Saves one draft the customer chose and returns Java's cart quote for its
  /// basket. Carts and orders are not touched.
  Future<CartQuote?> confirm(
    PlanDraft draft,
    PlanResult from,
    String key,
  ) async {
    final customer = ref.read(sessionProvider).profile?.id;
    final result = await _repository.confirmPlan(
      from.plan!,
      from.snapshotId,
      draft.id,
      key,
    );
    if (!_same(customer)) return null;
    ref.invalidate(savedPlansProvider);
    state = PlanState(result, saved: result.drafts.first);
    return result.quote;
  }

  /// Compares the plan with today's stock, prices and pickup times. Returns
  /// a proposal when something changed; the saved plan stays as is.
  Future<PlanResult> check() async {
    final customer = ref.read(sessionProvider).profile?.id;
    final plan = state!.result.plan!;
    final snapshot = await _repository.planSnapshot();
    final checked = await _repository.revalidatePlan(plan, snapshot.id);
    _refresh(checked);
    // The same plan with a fresh draft, which is the one to confirm now.
    if (checked.outcome == PlanOutcome.current && _same(customer)) {
      state = _current(checked);
    }
    return checked;
  }

  Future<PlanResult> whatIf(PlanChange change) async {
    final plan = state!.result.plan!;
    final snapshot = await _repository.planSnapshot();
    final changed = await _repository.planAlternatives(
      plan,
      snapshot.id,
      change,
    );
    _refresh(changed);
    return changed;
  }

  /// Java just read today's prices for these plans; show the same ones.
  void _refresh(PlanResult result) {
    if (!ref.mounted) return;
    _refreshOffers(ref, [
      ?state?.saved?.basket,
      for (final draft in result.drafts) ?draft.basket,
    ]);
  }

  Future<void> delete() async {
    if (state?.result.plan case final plan?) await _repository.deletePlan(plan);
    if (!ref.mounted) return;
    ref.invalidate(savedPlansProvider);
    state = null;
  }

  bool _same(String? customer) =>
      ref.mounted && ref.read(sessionProvider).profile?.id == customer;
}

/// A basket to review, from a recommendation or a plan. Without a [quote] it
/// can be read but not confirmed. [source] is the request to repeat for a
/// fresh quote; a plan has none and is checked again instead.
typedef BasketRequest = ({
  BasketCandidate basket,
  CartQuote? quote,
  String? budget,
  MealRequest? source,
});

final basketRequestProvider =
    NotifierProvider<BasketRequestController, BasketRequest?>(
      BasketRequestController.new,
    );

class BasketRequestController extends Notifier<BasketRequest?> {
  @override
  BasketRequest? build() {
    _customer(ref);
    return null;
  }

  void open(BasketRequest request) {
    _refreshOffers(ref, [request.basket]);
    state = request;
  }
}

/// The recommended basket beside current offers and the customer's own cart.
/// Advisory: Java checks everything again when the customer confirms.
class BasketReview {
  const BasketReview({
    required this.request,
    required this.offers,
    required this.cart,
  });

  final BasketRequest request;
  BasketCandidate get basket => request.basket;

  /// Current offer per basket line; null when it can no longer be bought.
  final List<MarketplaceListing?> offers;
  final CartSnapshot cart;

  bool get buyable => [
    for (final (index, item) in basket.items.indexed)
      offers[index] != null &&
          offers[index]!.availablePackages >= item.packages &&
          offers[index]!.storeId == basket.storeId,
  ].every((ok) => ok);

  int get currentCents => [
    for (final (index, item) in basket.items.indexed)
      if (offers[index] case final offer?)
        _cents(offer.discountedPrice) * item.packages,
  ].fold(0, (sum, cents) => sum + cents);

  int get recommendedCents => _cents(basket.total);

  /// Compared per product: two changes can cancel out in the total.
  bool get priceChanged =>
      buyable &&
      switch (request.quote) {
        final quote? => [
          for (final (index, offer) in offers.indexed)
            offer!.discountedPrice != quote.unitPrices[index],
        ].any((changed) => changed),
        null => currentCents != recommendedCents,
      };
  int? get budgetLeft =>
      request.budget == null ? null : _cents(request.budget!) - currentCents;

  static int _cents(String money) => int.parse(money.replaceAll('.', ''));
}

final basketReviewProvider = FutureProvider.autoDispose<BasketReview?>((
  ref,
) async {
  final request = ref.watch(basketRequestProvider);
  if (request == null) return null;
  // Read the cart again: its revision is part of the confirmation.
  final cart = await ref.watch(checkoutRepositoryProvider).cart();
  final offers = await Future.wait([
    for (final item in request.basket.items)
      ref.watch(currentOfferProvider(item.listingId).future),
  ]);
  return BasketReview(request: request, offers: offers, cart: cart);
}, retry: _noRetry);

String cognitiveMessage(Object error) => switch (error) {
  CognitiveFailure(code: CognitiveFailure.network) =>
    'Can\'t reach PLATERA. Check your connection and try again.',
  CognitiveFailure(code: CognitiveFailure.notProvided) =>
    'This isn\'t switched on in PLATERA yet.',
  CognitiveFailure(code: 'COGNITIVE_UNAVAILABLE' || 'DEPENDENCY_UNAVAILABLE') =>
    'The meal assistant is unavailable right now. Shopping still works.',
  CognitiveFailure(code: 'STALE_SNAPSHOT') =>
    'Stock or prices moved on since this was prepared. Try again to use '
        'today\'s.',
  CognitiveFailure(code: 'PANTRY_VERSION_CHANGED') =>
    'This item was changed somewhere else. Check the latest details, then '
        'try again.',
  CognitiveFailure(code: 'PANTRY_ENTRY_NOT_FOUND') =>
    'This item is no longer in your pantry.',
  CognitiveFailure(code: 'PANTRY_SNAPSHOT_TOO_LARGE') =>
    'Your pantry has more than 100 items PLATERA could use. Remove some or '
        'plan without it.',
  CognitiveFailure(code: 'PLAN_VERSION_CHANGED' || 'REPLAY_CONFLICT') =>
    'This plan was changed somewhere else. Open it again from your saved '
        'plans.',
  CognitiveFailure(code: 'MEAL_PLAN_NOT_FOUND') =>
    'This plan was deleted or is older than 30 days.',
  CognitiveFailure(code: 'MEAL_PLAN_DRAFT_NOT_FOUND') =>
    'This version of the plan has expired. Check the plan again.',
  CognitiveFailure(
    code: 'RECOMMENDATION_NOT_FOUND' || 'RECOMMENDATION_VERSION_CHANGED',
  ) =>
    'This match has expired. Ask again to rate a fresh one.',
  CognitiveFailure(code: 'SUBSTITUTION_CHANGED') =>
    'This swap was changed or withdrawn. Open "What if?" again to see the '
        'current ones.',
  CognitiveFailure(code: 'RECOMMENDATION_RATE_LIMIT' || 'REQUEST_RATE_LIMIT') =>
    'That\'s a lot of requests in a short time. Wait a minute, then try '
        'again.',
  CognitiveFailure(code: 'PANTRY_INSUFFICIENT_QUANTITY') =>
    'That is more than your pantry has.',
  CognitiveFailure(code: 'PREFERENCES_VERSION_CHANGED') =>
    'This setting was changed somewhere else. Check it and try again.',
  CognitiveFailure(code: 'CONSENT_REQUIRED') =>
    'Turn on personalization first. Feedback isn\'t stored while it\'s off.',
  CognitiveFailure(code: 'IDEMPOTENCY_CONFLICT') =>
    'This was already sent with different details. Reload and check.',
  CognitiveFailure(code: 'CONVERSATION_NOT_FOUND') =>
    'This conversation has ended. Start a new one.',
  CognitiveFailure(code: 'CONVERSATION_CHANGED') =>
    'This conversation changed. Check what is remembered now, then try '
        'again.',
  CognitiveFailure(code: 'PROPOSAL_EXPIRED') =>
    'That change has expired. Send it again.',
  CognitiveFailure(code: 'RESTRICTION_OPEN') =>
    'Answer the question about what to avoid first. Nothing was searched.',
  CognitiveFailure(code: 'CONVERSATION_LIMIT') =>
    'You already have three conversations. Delete one to start another.',
  CognitiveFailure(code: 'CONVERSATION_MEMORY_VERSION_CHANGED') =>
    'This setting was changed somewhere else. Check it and try again.',
  CognitiveFailure(code: 'RECOGNITION_UNAVAILABLE') =>
    'Photo recognition is switched off. Enter the ingredient yourself.',
  CognitiveFailure(code: 'TOO_MANY_ATTEMPTS' || 'HTTP_429') =>
    'Too many tries for now. Wait a minute, then try again.',
  CognitiveFailure(code: 'UNAUTHENTICATED' || 'HTTP_401') =>
    'Sign in again to continue.',
  CognitiveFailure(code: 'FORBIDDEN') => 'Only customer accounts can use this.',
  CognitiveFailure(code: CognitiveFailure.invalidResponse) =>
    'PLATERA sent an answer this app can\'t verify, so it isn\'t shown.',
  CheckoutFailure() => shoppingMessage(error),
  _ => 'Something went wrong. Please try again.',
};

/// Explains why Java asked for more detail or stopped early.
String clarificationMessage(String code) => switch (code) {
  'REQUEST_REQUIRES_CLARIFICATION' =>
    'PLATERA can match one budget, a number of people, ingredients and a '
        'time limit, like "RM20 for two using broccoli within 30 minutes". '
        'It can\'t check allergies or diets for one meal yet, so it '
        'recommended nothing.',
  'CONFIRM_BUDGET_SERVINGS_AND_INGREDIENTS' =>
    'Say your budget, how many people and the exact ingredient, like "RM20 '
        'for two using broccoli". You can pick ingredients PLATERA knows '
        'under "Budget and needs".',
  'CONFIRMED_INPUTS_NOT_SUPPORTED' =>
    'Your pantry changed or something in it can\'t be used now, so nothing '
        'was matched.',
  'PANTRY_ONLY_OUTSIDE_BASKET_CONTRACT' =>
    'Your pantry has everything for this meal, so there is nothing to buy.',
  'SNAPSHOT_CHANGED' =>
    'Stock or prices changed while PLATERA was checking. Try again.',
  'USE_MEAL_PLAN_WORKFLOW' => 'Use the meal planner for more than one day.',
  'CONFIRM_PANTRY_QUANTITIES' =>
    'Set a budget and people, then turn on "Use my pantry" under "Budget and '
        'needs". Only items with a date and storage you confirmed count.',
  // About the stores' records, not about how the request was worded.
  'AUTHORITATIVE_EVIDENCE_REQUIRED' =>
    'Today\'s food doesn\'t have enough checked information, such as '
        'allergens, so PLATERA can\'t recommend a meal safely. You can still '
        'browse the offers.',
  'PANTRY_SAFETY_EVIDENCE_REQUIRED' =>
    'There isn\'t enough checked allergy or diet information to recommend '
        'something safely.',
  'COMPUTATION_LIMIT' || 'OBSERVATION_LIMIT' =>
    'This request was too large to finish checking. Try a simpler one.',
  _ when code.startsWith('budget.') => 'Add one clear budget, like RM20.',
  _ when code.startsWith('servings.') => 'Say how many people you\'re feeding.',
  _ when code.startsWith('allergies.') =>
    'PLATERA couldn\'t confirm the allergy in your request.',
  _ when code.startsWith('dietary_requirements.') =>
    'PLATERA couldn\'t confirm the diet in your request.',
  _ => 'Part of your request wasn\'t clear. Try saying it another way.',
};

/// Every reason for a plan answer, with the lowest budget that would work
/// when Java proved one.
String planReasons(PlanResult result) {
  final works = result.drafts.isNotEmpty;
  // Java also uses this code when a product left the shop. Alone, on a refusal,
  // it does mean that checked facts are missing.
  final moved = works || (result.plan != null && result.reasons.length > 1);
  return {
    for (final reason in result.reasons)
      switch (reason) {
        // A proposal still fits the budget.
        'BUDGET' when works => 'A price changed.',
        'UNVERIFIED_FACT' when moved =>
          'Something in your plan is no longer offered, or its details or a '
              'swap changed.',
        'NO_VALIDATED_SCHEDULE'
            when result.reasons.contains('MINIMUM_UNPROVEN') =>
          'No plan fits this budget. A higher budget may help.',
        _ => planReason(reason),
      },
    if (result.minimumFeasibleCost case final cost?)
      'The lowest budget that works today is RM\u00A0$cost.',
  }.join('\n');
}

String planReason(String code) => switch (code) {
  'BUDGET' => 'Today\'s food for this costs more than your budget.',
  'STOCK' => 'A product sold out or doesn\'t have enough packages left.',
  'INGREDIENT_UNAVAILABLE' =>
    'No store has everything a meal needs, with details PLATERA can check '
        'and a pickup within 6 hours of planning. In the evening, try again '
        'the next day.',
  'ALLERGEN_UNVERIFIED' =>
    'Some of the food has no checked allergen information.',
  'DIET_UNVERIFIED' => 'Some of the food has no checked diet information.',
  'STORAGE_UNVERIFIED' =>
    'Some of the food has no checked storage date, so PLATERA can\'t tell '
        'if it keeps until the meal.',
  'ALLERGY_RESTRICTION' => 'A meal needs something you\'re allergic to.',
  'DIET_INCOMPATIBLE' => 'A meal needs something that doesn\'t fit your diet.',
  'SUBSTITUTION_UNSUPPORTED' => 'That ingredient swap doesn\'t work here.',
  'SEARCH_LIMIT' =>
    'There were too many combinations to check, so a plan may still exist. '
        'Try fewer days.',
  'NO_VALIDATED_SCHEDULE' => 'No set of meals works with today\'s food.',
  'MINIMUM_UNPROVEN' => 'The lowest budget has not been established.',
  'EXPIRY' =>
    'A meal time has passed, or something would expire before it is used.',
  'SAFETY' => 'An allergy or diet requirement can\'t be met.',
  'UNVERIFIED_FACT' =>
    'PLATERA doesn\'t have enough checked storage, allergy or diet '
        'information about today\'s food to plan this safely.',
  'INPUT_REQUIRED' => 'More information is needed from you.',
  'PREFERENCE_CHANGED' => 'This is what your change would do.',
  _ => 'Something in this plan changed.',
};
