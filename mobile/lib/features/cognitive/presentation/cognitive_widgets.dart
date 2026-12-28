import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../../marketplace/data/marketplace_repository.dart';
import '../../marketplace/data/shopping_providers.dart';
import '../../marketplace/presentation/cart_widgets.dart';
import '../../marketplace/presentation/marketplace_imagery.dart';
import '../data/cognitive_fixtures.dart';
import '../data/cognitive_providers.dart';
import '../data/cognitive_repository.dart';
import '../recommendation.dart';

/// The accepted PLATERA accent pair, also used on the profile header.
const forest = Color(0xFF183D32);
const lime = Color(0xFFC8EE81);

/// `300.000` G becomes `300 g`.
String amountText(String quantity, String unit) {
  final number = quantity.contains('.')
      ? quantity.replaceFirst(RegExp(r'\.?0+$'), '')
      : quantity;
  return switch (unit) {
    'G' => '$number g',
    'ML' => '$number ml',
    _ => '$number pcs',
  };
}

String titleCase(String text) =>
    text.isEmpty ? text : '${text[0].toUpperCase()}${text.substring(1)}';

/// Screen above the shell with the shared page width and cart action.
class CognitivePage extends StatelessWidget {
  const CognitivePage({
    required this.title,
    required this.children,
    this.onRefresh,
    this.floatingAction,
    this.controller,
    super.key,
  });

  final String title;
  final List<Widget> children;
  final Future<void> Function()? onRefresh;
  final Widget? floatingAction;
  final ScrollController? controller;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(title), actions: const [CartAction()]),
    floatingActionButton: floatingAction,
    body: SafeArea(
      child: ShoppingPage(
        onRefresh: onRefresh,
        controller: controller,
        children: [const SyntheticBanner(), ...children],
      ),
    ),
  );
}

/// Results of an action appear at the top, while its button is often at the
/// bottom of a long page.
void showTop(BuildContext context, ScrollController scroll) {
  if (!scroll.hasClients) return;
  if (MediaQuery.disableAnimationsOf(context)) {
    scroll.jumpTo(0);
  } else {
    scroll.animateTo(
      0,
      duration: const Duration(milliseconds: 250),
      curve: Curves.easeOut,
    );
  }
}

/// Shown only while the debug fixtures replace Java.
class SyntheticBanner extends ConsumerWidget {
  const SyntheticBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) =>
      ref.watch(cognitiveRepositoryProvider) is SyntheticCognitiveRepository
      ? const Padding(
          padding: EdgeInsets.only(bottom: AppSpacing.regular),
          child: Row(
            children: [
              Icon(Icons.science_outlined, size: 18),
              SizedBox(width: AppSpacing.small),
              Expanded(child: Text('Synthetic preview data, not real advice')),
            ],
          ),
        )
      : const SizedBox.shrink();
}

/// Compact dark header with one headline and optional content.
class AccentPanel extends StatelessWidget {
  const AccentPanel({
    required this.title,
    this.subtitle,
    this.icon,
    this.child,
    super.key,
  });

  final String title;
  final String? subtitle;
  final IconData? icon;
  final Widget? child;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Container(
      padding: const EdgeInsets.all(AppSpacing.medium),
      decoration: BoxDecoration(
        color: forest,
        borderRadius: BorderRadius.circular(18),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              if (icon != null) ...[
                CircleAvatar(
                  radius: 18,
                  backgroundColor: lime,
                  foregroundColor: forest,
                  child: Icon(icon, size: 20),
                ),
                const SizedBox(width: AppSpacing.regular),
              ],
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: text.titleLarge?.copyWith(
                        color: Colors.white,
                        fontWeight: FontWeight.w800,
                        height: 1.1,
                      ),
                    ),
                    if (subtitle != null)
                      Text(
                        subtitle!,
                        style: text.bodyMedium?.copyWith(color: lime),
                      ),
                  ],
                ),
              ),
            ],
          ),
          if (child != null) ...[
            const SizedBox(height: AppSpacing.regular),
            child!,
          ],
        ],
      ),
    );
  }
}

/// Cross-fades state changes; instant when the customer reduces motion.
class SoftSwitcher extends StatelessWidget {
  const SoftSwitcher({required this.child, super.key});
  final Widget child;

  @override
  Widget build(BuildContext context) => AnimatedSwitcher(
    duration: MediaQuery.disableAnimationsOf(context)
        ? Duration.zero
        : const Duration(milliseconds: 220),
    layoutBuilder: (current, previous) => Stack(
      alignment: Alignment.topCenter,
      children: [...previous, ?current],
    ),
    child: child,
  );
}

/// Expandable card for supporting detail.
class SectionCard extends StatelessWidget {
  const SectionCard({
    required this.title,
    required this.icon,
    required this.children,
    this.subtitle,
    this.open = false,
    super.key,
  });

  final String title;
  final String? subtitle;
  final IconData icon;
  final List<Widget> children;
  final bool open;

  @override
  Widget build(BuildContext context) => Card(
    child: ExpansionTile(
      initiallyExpanded: open,
      shape: const Border(),
      collapsedShape: const Border(),
      leading: Icon(icon),
      title: Text(title),
      subtitle: subtitle == null ? null : Text(subtitle!),
      childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
      expandedCrossAxisAlignment: CrossAxisAlignment.stretch,
      children: children,
    ),
  );
}

/// Label and value that wrap instead of truncating.
class FactRow extends StatelessWidget {
  const FactRow(this.label, this.value, {this.strong = false, super.key});
  final String label;
  final String value;
  final bool strong;

  @override
  Widget build(BuildContext context) {
    final style = strong ? Theme.of(context).textTheme.titleMedium : null;
    return MergeSemantics(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(child: Text(label, style: style)),
            const SizedBox(width: AppSpacing.regular),
            Flexible(
              child: Text(value, style: style, textAlign: TextAlign.end),
            ),
          ],
        ),
      ),
    );
  }
}

/// Plus and minus around a whole number.
class CountStepper extends StatelessWidget {
  const CountStepper({
    required this.label,
    required this.value,
    required this.onChanged,
    this.min = 1,
    this.max = 20,
    super.key,
  });

  final String label;
  final int value;
  final int min;
  final int max;
  final ValueChanged<int> onChanged;

  @override
  Widget build(BuildContext context) => Row(
    children: [
      Expanded(
        child: Text(label, style: Theme.of(context).textTheme.titleSmall),
      ),
      IconButton.outlined(
        tooltip: 'Fewer $label'.toLowerCase(),
        onPressed: value <= min ? null : () => onChanged(value - 1),
        icon: const Icon(Icons.remove),
      ),
      SizedBox(
        width: 40,
        child: Text(
          '$value',
          textAlign: TextAlign.center,
          semanticsLabel: '$value $label'.toLowerCase(),
          style: Theme.of(context).textTheme.titleMedium,
        ),
      ),
      IconButton.outlined(
        tooltip: 'More $label'.toLowerCase(),
        onPressed: value >= max ? null : () => onChanged(value + 1),
        icon: const Icon(Icons.add),
      ),
    ],
  );
}

/// Budget text with quick amounts. The value is normalised MYR or null.
class BudgetField extends StatelessWidget {
  const BudgetField({
    required this.controller,
    required this.onChanged,
    this.quick = const [10, 20, 30, 50],
    super.key,
  });

  final TextEditingController controller;
  final VoidCallback onChanged;
  final List<int> quick;

  /// `20` becomes `20.00`; null when it isn't a positive amount.
  static String? parse(String text) {
    try {
      final value = normalizeMaximumPrice(text);
      return value.isEmpty || moneyCents(value) == 0 ? null : value;
    } on FormatException {
      return null;
    }
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      TextField(
        controller: controller,
        keyboardType: const TextInputType.numberWithOptions(decimal: true),
        onChanged: (_) => onChanged(),
        decoration: InputDecoration(
          labelText: 'Budget',
          prefixText: 'RM ',
          errorText:
              controller.text.trim().isEmpty || parse(controller.text) != null
              ? null
              : 'Enter an amount like 20 or 20.50',
        ),
      ),
      const SizedBox(height: AppSpacing.small),
      Wrap(
        spacing: AppSpacing.small,
        children: [
          for (final amount in quick)
            ChoiceChip(
              label: Text('RM$amount'),
              selected: parse(controller.text) == '$amount.00',
              onSelected: (_) {
                controller.text = '$amount';
                onChanged();
              },
            ),
        ],
      ),
    ],
  );
}

/// Multi-select chips for contract codes.
class CodeChips extends StatelessWidget {
  const CodeChips({
    required this.labels,
    required this.selected,
    required this.onChanged,
    super.key,
  });

  final Map<String, String> labels;
  final Set<String> selected;
  final ValueChanged<Set<String>> onChanged;

  @override
  Widget build(BuildContext context) => Wrap(
    spacing: AppSpacing.small,
    children: [
      for (final MapEntry(:key, :value) in labels.entries)
        FilterChip(
          label: Text(value),
          selected: selected.contains(key),
          onSelected: (on) =>
              onChanged(on ? {...selected, key} : ({...selected}..remove(key))),
        ),
    ],
  );
}

/// One product line with its current public offer.
class ProductLine extends ConsumerWidget {
  const ProductLine({
    required this.listingId,
    required this.packages,
    this.showPrice = true,
    super.key,
  });

  final String listingId;
  final int packages;
  final bool showPrice;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final current = ref.watch(currentOfferProvider(listingId));
    final offer =
        current.value ?? ref.watch(seenCatalogProvider).listings[listingId];
    final gone = current.hasValue && current.value == null;
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        children: [
          SizedBox.square(
            dimension: 44,
            child: ClipRRect(
              borderRadius: BorderRadius.circular(AppRadius.small),
              child: AppImage(
                image: marketplacePhoto(offer?.category),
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
                  '$packages × ${offer?.name ?? missingProduct(current)}',
                  style: theme.textTheme.titleSmall,
                ),
                if (offer != null &&
                    packageAddsToName(offer.name, offer.packageLabel))
                  Text(offer.packageLabel),
                if (gone)
                  Text(
                    'No longer available',
                    style: TextStyle(color: theme.colorScheme.error),
                  )
                else if (showPrice && current.value != null)
                  Text('RM ${offer!.discountedPrice} each today'),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Stands in for a product name. Only a confirmed answer says it is gone.
String missingProduct(AsyncValue<Object?> offer, [String? ingredient]) {
  final name = ingredient == null ? 'A product' : titleCase(ingredient);
  if (offer.hasValue) return '$name (no longer offered)';
  return offer.isLoading ? 'Loading product' : name;
}

/// Placeholder while Java answers.
class ResultSkeleton extends StatelessWidget {
  const ResultSkeleton({required this.label, super.key});
  final String label;

  @override
  Widget build(BuildContext context) {
    final color = Theme.of(context).colorScheme.surfaceContainerHighest;
    Widget block(double height, double width) => FractionallySizedBox(
      widthFactor: width,
      alignment: Alignment.centerLeft,
      child: Container(
        height: height,
        decoration: BoxDecoration(
          color: color,
          borderRadius: BorderRadius.circular(AppRadius.small),
        ),
      ),
    );
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.medium),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            LoadingState(label: label),
            const SizedBox(height: AppSpacing.medium),
            block(20, .7),
            const SizedBox(height: AppSpacing.small),
            block(14, .45),
            const SizedBox(height: AppSpacing.medium),
            block(44, 1),
          ],
        ),
      ),
    );
  }
}

/// A failed read. Missing providers get a calm explanation, not an error.
class CognitiveError extends StatelessWidget {
  const CognitiveError({
    required this.error,
    required this.retry,
    required this.feature,
    super.key,
  });

  final Object error;
  final VoidCallback retry;

  /// For example "Your pantry".
  final String feature;

  @override
  Widget build(BuildContext context) {
    if (error case CognitiveFailure(code: CognitiveFailure.notProvided)) {
      return EmptyState(
        icon: Icons.construction_outlined,
        title: '$feature isn\'t switched on yet',
        message:
            'This screen is ready, but PLATERA\'s service for it isn\'t '
            'running yet. Nothing you entered was saved.',
        actionLabel: 'Check again',
        onAction: retry,
      );
    }
    return ErrorState(message: cognitiveMessage(error), retry: retry);
  }
}

/// Where a request can be changed: its conversation or the Meals screen.
String requestPath(MealRequest? request) => request?.conversation == null
    ? '/customer/meals'
    : '/customer/meals/conversation';

void showNote(BuildContext context, String message) =>
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));

/// No product has checked allergen information, and a match says nothing about
/// it when the customer mentioned no allergy.
class AllergenNote extends StatelessWidget {
  const AllergenNote({super.key});

  @override
  Widget build(BuildContext context) => const Padding(
    padding: EdgeInsets.symmetric(vertical: AppSpacing.small),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(Icons.info_outline, size: 18),
        SizedBox(width: AppSpacing.small),
        Expanded(
          child: Text(
            'Allergens weren\'t checked. Read the labels if anyone has an '
            'allergy.',
          ),
        ),
      ],
    ),
  );
}

/// Offers the customer's own food, saying how much of it can be counted.
class PantrySwitch extends ConsumerWidget {
  const PantrySwitch({required this.value, required this.onChanged, super.key});
  final bool value;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final entries = value ? ref.watch(pantryProvider).value : null;
    final now = DateTime.now();
    final ready = entries?.where((entry) => entry.usable(now)).length;
    return SwitchListTile(
      contentPadding: EdgeInsets.zero,
      title: const Text('Use my pantry'),
      subtitle: Text(
        ready == null
            ? 'Nothing is deducted until you say you used it'
            : '$ready of ${entries!.length} items have a date and storage '
                  'you confirmed. Only those count.',
      ),
      value: value,
      onChanged: onChanged,
    );
  }
}
