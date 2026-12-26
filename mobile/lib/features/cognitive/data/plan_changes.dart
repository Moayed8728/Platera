import '../../marketplace/data/marketplace_repository.dart';
import 'cognitive_models.dart';

/// Differences between two plans Java returned. It only compares; it never
/// decides what a plan should contain.
class PlanChanges {
  PlanChanges(PlanDraft before, PlanDraft after)
    : removed = [
        for (final MapEntry(:key, :value) in _packages(before).entries)
          if (!_packages(after).containsKey(key)) (key, value),
      ],
      added = [
        for (final MapEntry(:key, :value) in _packages(after).entries)
          if (!_packages(before).containsKey(key)) (key, value),
      ],
      resized = [
        for (final MapEntry(:key, :value) in _packages(before).entries)
          if (_packages(after)[key] case final next? when next != value)
            (key, value, next),
      ],
      meals = [
        for (final day in {...before.days, ...after.days}.toList()..sort())
          if (_recipes(before, day).join() != _recipes(after, day).join())
            (day, _recipes(before, day), _recipes(after, day)),
      ],
      swapsAdded = [
        for (final swap in after.swaps)
          if (!before.swaps.contains(swap)) swap,
      ],
      swapsRemoved = [
        for (final swap in before.swaps)
          if (!after.swaps.contains(swap)) swap,
      ],
      costDifference = moneyCents(after.total) - moneyCents(before.total);

  /// Listing ID and packages.
  final List<(String, int)> removed;
  final List<(String, int)> added;

  /// Listing ID, packages before and packages after.
  final List<(String, int, int)> resized;

  /// Day, recipes before and recipes after.
  final List<(int, List<String>, List<String>)> meals;
  final List<PlanSwap> swapsAdded;
  final List<PlanSwap> swapsRemoved;
  final int costDifference;

  static Map<String, int> _packages(PlanDraft draft) => {
    for (final item in draft.basket?.items ?? const [])
      item.listingId: item.packages,
  };

  static List<String> _recipes(PlanDraft draft, int day) => [
    for (final meal in draft.meals)
      if (meal.day == day) meal.recipeId,
  ];
}
