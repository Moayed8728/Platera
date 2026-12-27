import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

class DiscountBadge extends StatelessWidget {
  const DiscountBadge({
    required this.currentPrice,
    required this.originalPrice,
    super.key,
  });

  final String currentPrice;
  final String originalPrice;

  @override
  Widget build(BuildContext context) {
    final discount = _discountPercent(originalPrice, currentPrice);
    if (discount == null || discount < 1) return const SizedBox.shrink();
    final colors = Theme.of(context).colorScheme;
    return Semantics(
      label: '$discount percent off',
      child: ExcludeSemantics(
        child: DecoratedBox(
          decoration: BoxDecoration(
            color: colors.tertiaryContainer,
            borderRadius: BorderRadius.circular(AppRadius.pill),
          ),
          child: Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: AppSpacing.small,
              vertical: AppSpacing.extraSmall,
            ),
            child: Text(
              '$discount% off',
              style: Theme.of(context).textTheme.labelMedium?.copyWith(
                color: colors.onTertiaryContainer,
                fontWeight: FontWeight.w700,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class DiscountPrice extends StatelessWidget {
  const DiscountPrice({
    required this.currentPrice,
    this.originalPrice,
    super.key,
  });

  final String currentPrice;
  final String? originalPrice;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final hasDiscount =
        originalPrice != null &&
        _hasPriceReduction(originalPrice!, currentPrice);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          'RM $currentPrice',
          style: theme.textTheme.titleMedium?.copyWith(
            color: theme.colorScheme.primary,
            fontWeight: FontWeight.w700,
          ),
        ),
        if (hasDiscount)
          Text(
            'Was RM $originalPrice',
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
              decoration: TextDecoration.lineThrough,
              decorationColor: theme.colorScheme.onSurfaceVariant,
            ),
          ),
      ],
    );
  }
}

class AppImage extends StatelessWidget {
  const AppImage({
    required this.semanticLabel,
    this.image,
    this.aspectRatio = 4 / 3,
    super.key,
  });

  final ImageProvider<Object>? image;
  final String semanticLabel;
  final double aspectRatio;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: semanticLabel,
      image: true,
      child: ExcludeSemantics(
        child: AspectRatio(
          aspectRatio: aspectRatio,
          child: image == null
              ? _ImagePlaceholder(semanticLabel: semanticLabel)
              : Image(
                  image: image!,
                  fit: BoxFit.cover,
                  frameBuilder:
                      (context, child, frame, wasSynchronouslyLoaded) {
                        if (wasSynchronouslyLoaded || frame != null) {
                          return child;
                        }
                        return const _ImagePlaceholder(
                          semanticLabel: 'Image loading',
                          loading: true,
                        );
                      },
                  errorBuilder: (_, _, _) =>
                      _ImagePlaceholder(semanticLabel: semanticLabel),
                ),
        ),
      ),
    );
  }
}

class _ImagePlaceholder extends StatelessWidget {
  const _ImagePlaceholder({required this.semanticLabel, this.loading = false});

  final String semanticLabel;
  final bool loading;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return ColoredBox(
      color: colors.surfaceContainerHighest,
      child: Center(
        child: loading
            ? Icon(Icons.image_outlined, color: colors.onSurfaceVariant)
            : Icon(
                Icons.image_not_supported_outlined,
                semanticLabel: semanticLabel,
                color: colors.onSurfaceVariant,
              ),
      ),
    );
  }
}

class StoreCard extends StatelessWidget {
  const StoreCard({
    required this.name,
    required this.locationLabel,
    required this.onTap,
    this.image,
    this.imageSemanticLabel,
    this.offerSummary,
    super.key,
  });

  final String name;
  final String locationLabel;
  final String? offerSummary;
  final ImageProvider<Object>? image;
  final String? imageSemanticLabel;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(10),
          child: Row(
            children: [
              if (image != null) ...[
                SizedBox.square(
                  dimension: 54,
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(AppRadius.small),
                    child: AppImage(
                      image: image,
                      semanticLabel: imageSemanticLabel ?? '$name image',
                      aspectRatio: 1,
                    ),
                  ),
                ),
                const SizedBox(width: AppSpacing.medium),
              ],
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(name, style: Theme.of(context).textTheme.titleMedium),
                    const SizedBox(height: AppSpacing.extraSmall),
                    Text(locationLabel),
                    if (offerSummary case final offerSummary?) ...[
                      const SizedBox(height: AppSpacing.extraSmall),
                      Text(offerSummary),
                    ],
                  ],
                ),
              ),
              const SizedBox(width: AppSpacing.small),
              const Icon(Icons.chevron_right),
            ],
          ),
        ),
      ),
    );
  }
}

/// Room for an [OfferCard]'s photo and text at the reader's text size. The
/// name may take two lines.
double offerCardExtent(
  BuildContext context,
  double width, {
  required bool showsPackage,
}) {
  final scale = MediaQuery.textScalerOf(context).scale;
  final price = scale(40) > 48 ? scale(40) : 48.0;
  return width / 1.85 + 44 + price + scale(showsPackage ? 76 : 56);
}

/// False when the name already ends with the package size.
bool packageAddsToName(String name, String packageLabel) =>
    !name.toLowerCase().endsWith(' · ${packageLabel.toLowerCase()}');

class OfferCard extends StatelessWidget {
  const OfferCard({
    required this.name,
    required this.packageLabel,
    required this.currentPrice,
    required this.availabilityLabel,
    required this.onTap,
    this.originalPrice,
    this.image,
    this.imageSemanticLabel,
    this.onAdd,
    super.key,
  });

  final String name;
  final String packageLabel;
  final String currentPrice;
  final String? originalPrice;
  final String availabilityLabel;
  final ImageProvider<Object>? image;
  final String? imageSemanticLabel;
  final VoidCallback onTap;
  final VoidCallback? onAdd;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: InkWell(
        onTap: onTap,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Stack(
              children: [
                AppImage(
                  image: image,
                  aspectRatio: 1.85,
                  semanticLabel: imageSemanticLabel ?? '$name image',
                ),
                if (originalPrice != null)
                  Positioned(
                    top: AppSpacing.small,
                    left: AppSpacing.small,
                    child: DiscountBadge(
                      currentPrice: currentPrice,
                      originalPrice: originalPrice!,
                    ),
                  ),
              ],
            ),
            Padding(
              padding: const EdgeInsets.all(10),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    name,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: Theme.of(context).textTheme.titleSmall,
                  ),
                  const SizedBox(height: AppSpacing.extraSmall),
                  if (packageAddsToName(name, packageLabel)) Text(packageLabel),
                  const SizedBox(height: AppSpacing.small),
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.center,
                    children: [
                      Expanded(
                        child: DiscountPrice(
                          currentPrice: currentPrice,
                          originalPrice: originalPrice,
                        ),
                      ),
                      if (onAdd != null)
                        IconButton.filledTonal(
                          tooltip: 'Add $name to cart',
                          onPressed: onAdd,
                          icon: const Icon(Icons.add),
                        ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.small),
                  Text(
                    availabilityLabel,
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class OfferCardSkeleton extends StatelessWidget {
  const OfferCardSkeleton({super.key});

  @override
  Widget build(BuildContext context) {
    final placeholder = Theme.of(context).colorScheme.surfaceContainerHighest;
    return Semantics(
      label: 'Loading offer',
      liveRegion: true,
      child: ExcludeSemantics(
        child: Card(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              AspectRatio(
                aspectRatio: 4 / 3,
                child: ColoredBox(color: placeholder),
              ),
              Padding(
                padding: const EdgeInsets.all(AppSpacing.medium),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _SkeletonBlock(width: 152, color: placeholder),
                    const SizedBox(height: AppSpacing.small),
                    _SkeletonBlock(width: 96, height: 14, color: placeholder),
                    const SizedBox(height: AppSpacing.medium),
                    _SkeletonBlock(width: 84, color: placeholder),
                    const SizedBox(height: AppSpacing.small),
                    _SkeletonBlock(width: 124, height: 14, color: placeholder),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SkeletonBlock extends StatelessWidget {
  const _SkeletonBlock({
    required this.width,
    required this.color,
    this.height = 20,
  });

  final double width;
  final double height;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: width,
      height: height,
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: color,
          borderRadius: BorderRadius.circular(AppRadius.small),
        ),
      ),
    );
  }
}

int? _discountPercent(String original, String current) {
  final originalCents = _priceInCents(original);
  final currentCents = _priceInCents(current);
  if (originalCents == null || currentCents == null || originalCents <= 0) {
    return null;
  }
  if (currentCents >= originalCents || currentCents < 0) return null;
  return ((originalCents - currentCents) * 100) ~/ originalCents;
}

bool _hasPriceReduction(String original, String current) {
  final originalCents = _priceInCents(original);
  final currentCents = _priceInCents(current);
  return originalCents != null &&
      currentCents != null &&
      originalCents > 0 &&
      currentCents < originalCents;
}

int? _priceInCents(String value) {
  if (!RegExp(r'^(0|[1-9][0-9]{0,9})(\.[0-9]{1,2})?$').hasMatch(value)) {
    return null;
  }
  final parts = value.split('.');
  final whole = int.parse(parts.first);
  final fraction = parts.length == 1 ? '' : parts.last;
  return whole * 100 + int.parse(fraction.padRight(2, '0'));
}

/// Read-only workspace count with the same hierarchy across merchant and admin.
/// An operational summary followed by compact, related counters.
class OperationsSummary extends StatelessWidget {
  const OperationsSummary({
    required this.primary,
    required this.rows,
    required this.details,
    required this.detailLabel,
    super.key,
  });
  final (String, int, IconData) primary;
  final List<(String, int, IconData)> rows, details;
  final String detailLabel;

  Widget _line((String, int, IconData) item) => Semantics(
    label: '${item.$1}: ${item.$2}',
    excludeSemantics: true,
    child: ListTile(
      dense: true,
      contentPadding: EdgeInsets.zero,
      leading: Icon(item.$3, size: 19),
      title: Text(item.$1),
      trailing: Text(
        '${item.$2}',
        style: const TextStyle(fontWeight: FontWeight.bold),
      ),
    ),
  );

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      Container(
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(
          color: const Color(0xFF183D32),
          borderRadius: BorderRadius.circular(16),
        ),
        child: Row(
          children: [
            Icon(primary.$3, color: const Color(0xFFC8EE81)),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                primary.$1,
                style: const TextStyle(
                  color: Colors.white,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
            Text(
              '${primary.$2}',
              style: Theme.of(context).textTheme.headlineMedium
                  ?.copyWith(color: Colors.white),
            ),
          ],
        ),
      ),
      for (final item in rows) _line(item),
      ExpansionTile(
        tilePadding: EdgeInsets.zero,
        title: Text(detailLabel),
        children: [for (final item in details) _line(item)],
      ),
    ],
  );
}
