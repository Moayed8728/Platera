import 'package:flutter/material.dart';

import '../theme/app_theme.dart';
import 'catalog_widgets.dart';

/// Compatibility card retained for existing marketplace call sites.
class ProductCard extends StatelessWidget {
  const ProductCard({
    required this.name,
    required this.packageLabel,
    required this.priceLabel,
    required this.onTap,
    this.originalPriceLabel,
    this.image,
    this.imageSemanticLabel,
    this.onAdd,
    super.key,
  });

  final String name;
  final String packageLabel;
  final String priceLabel;
  final String? originalPriceLabel;
  final ImageProvider<Object>? image;
  final String? imageSemanticLabel;
  final VoidCallback? onAdd;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: ListTile(
        minVerticalPadding: AppSpacing.small,
        leading: image == null
            ? null
            : SizedBox.square(
                dimension: 72,
                child: AppImage(
                  image: image,
                  aspectRatio: 1,
                  semanticLabel: imageSemanticLabel ?? '$name image',
                ),
              ),
        title: Text(name),
        subtitle: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(packageLabel),
            if (onAdd != null)
              Text(
                priceLabel,
                style: Theme.of(context).textTheme.titleSmall?.copyWith(
                  color: Theme.of(context).colorScheme.primary,
                  fontWeight: FontWeight.w700,
                ),
              ),
            if (originalPriceLabel != null)
              Text(
                'Was $originalPriceLabel',
                style: Theme.of(context).textTheme.bodySmall
                    ?.copyWith(decoration: TextDecoration.lineThrough),
              ),
          ],
        ),
        trailing: onAdd == null
            ? Text(priceLabel)
            : IconButton.filledTonal(
                tooltip: 'Add $name to cart',
                onPressed: onAdd,
                icon: const Icon(Icons.add_shopping_cart),
              ),
        onTap: onTap,
      ),
    );
  }
}
