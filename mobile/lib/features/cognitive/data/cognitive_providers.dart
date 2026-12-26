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

/// The plan being reviewed. [saved] is the draft the customer confirmed.
class PlanState {
  const PlanState({required this.request, required this.result, this.saved});
  final PlanRequest request;
  final PlanResult result;
  final PlanDraft? saved;
}

final planProvider = NotifierProvider<PlanController, PlanState?>(
  PlanController.new,
);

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
    if (_same(customer)) state = PlanState(request: request, result: result);
  }

  /// Saves one draft the customer chose. Carts and orders are not touched.
  Future<void> confirm(PlanDraft draft, PlanResult from, String key) async {
    final current = state!;
    final customer = ref.read(sessionProvider).profile?.id;
    final result = await _repository.confirmPlan(
      from.plan ?? current.result.plan!,
      from.snapshotId,
      draft.id,
      key,
    );
    if (!_same(customer)) return;
    state = PlanState(
      request: PlanRequest(
        days: current.request.days,
        servings: draft.servings,
        budget: draft.budget,
        allergies: current.request.allergies,
        diets: current.request.diets,
        pantry: current.request.pantry,
      ),
      result: PlanResult(
        snapshotId: result.snapshotId,
        outcome: result.outcome,
        drafts: result.drafts,
        reasons: result.reasons,
        plan: result.plan ?? from.plan ?? current.result.plan,
      ),
      saved:
          result.drafts.where((next) => next.id == draft.id).firstOrNull ??
          draft,
    );
  }

  /// Compares the saved plan with today's stock, prices and pickup times.
  /// Returns a proposal when something changed; the saved plan stays as is.
  Future<PlanResult> check() async {
    final plan = state!.result.plan!;
    final snapshot = await _repository.planSnapshot();
    final checked = await _repository.revalidatePlan(plan, snapshot.id);
    if (checked.outcome == PlanOutcome.current) return checked;
    return _repository.repairPlan(checked.plan ?? plan, snapshot.id);
  }

  Future<PlanResult> whatIf({String? budget, int? servings}) async {
    final plan = state!.result.plan!;
    final snapshot = await _repository.planSnapshot();
    return _repository.planAlternatives(
      plan,
      snapshot.id,
      budget: budget,
      servings: servings,
    );
  }

  Future<void> delete() async {
    if (state?.result.plan case final plan?) await _repository.deletePlan(plan);
    if (ref.mounted) state = null;
  }

  bool _same(String? customer) =>
      ref.mounted && ref.read(sessionProvider).profile?.id == customer;
}

/// The basket opened for review, from a recommendation or a plan.
/// A basket to review. Without a [quote] it can be read but not confirmed.
/// [source] is the request to repeat for a fresh quote.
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

  void open(BasketRequest request) => state = request;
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
  CognitiveFailure(code: 'PANTRY_INSUFFICIENT_QUANTITY') =>
    'That is more than your pantry has.',
  CognitiveFailure(code: 'PREFERENCES_VERSION_CHANGED') =>
    'This setting was changed somewhere else. Check it and try again.',
  CognitiveFailure(code: 'CONSENT_REQUIRED') =>
    'Turn on personalization first. Feedback isn\'t stored while it\'s off.',
  CognitiveFailure(code: 'IDEMPOTENCY_CONFLICT') =>
    'This was already sent with different details. Reload and check.',
  CognitiveFailure(code: 'RECOGNITION_UNAVAILABLE') =>
    'Photo recognition is switched off. Enter the ingredient yourself.',
  CognitiveFailure(code: 'TOO_MANY_ATTEMPTS' || 'HTTP_429') =>
    'Too many photos for now. Wait a minute or enter it yourself.',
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
    'For now PLATERA can match a budget and a number of people, like '
        '"RM20 for 2". It can\'t check anything else yet, including '
        'allergies and diets, so it recommended nothing.',
  'CONFIRMED_INPUTS_NOT_SUPPORTED' =>
    'Pantry items can\'t be used for a single meal yet.',
  'SNAPSHOT_CHANGED' =>
    'Stock or prices changed while PLATERA was checking. Try again.',
  'USE_MEAL_PLAN_WORKFLOW' => 'Use the meal planner for more than one day.',
  'CONFIRM_PANTRY_QUANTITIES' => 'Confirm how much of each item you have.',
  'PANTRY_SAFETY_EVIDENCE_REQUIRED' || 'AUTHORITATIVE_EVIDENCE_REQUIRED' =>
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

String planReason(String code) => switch (code) {
  'BUDGET' => 'The cost no longer fits the budget.',
  'STOCK' => 'A product sold out or has fewer packages left.',
  'EXPIRY' => 'Something would expire before it is used or collected.',
  'SAFETY' => 'An allergy or diet requirement can\'t be met.',
  'UNVERIFIED_FACT' => 'Some product information hasn\'t been checked.',
  'INPUT_REQUIRED' => 'More information is needed from you.',
  'PREFERENCE_CHANGED' => 'Your requirements changed.',
  _ => 'Something in this plan changed.',
};
