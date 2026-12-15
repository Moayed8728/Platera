import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/widgets/shared_widgets.dart';
import 'catalog_listing.dart';

class MerchantCatalogView extends StatelessWidget {
  const MerchantCatalogView({
    required this.listings,
    required this.onRetry,
    required this.onListingSelected,
    super.key,
  });

  final AsyncValue<List<CatalogListing>> listings;
  final VoidCallback onRetry;
  final ValueChanged<CatalogListing> onListingSelected;

  @override
  Widget build(BuildContext context) {
    return listings.when(
      loading: () => const LoadingState(),
      error: (_, _) =>
          ErrorState(message: 'Could not load your listings.', retry: onRetry),
      data: (items) {
        if (items.isEmpty) {
          return const EmptyState(message: 'No listings available.');
        }
        return ListView(
          children: [
            for (final listing in items)
              ProductCard(
                name: listing.name,
                packageLabel:
                    '${listing.packageQuantity} ${listing.packageUnit.apiValue}',
                priceLabel: 'RM ${listing.discountedPrice}',
                onTap: () => onListingSelected(listing),
              ),
          ],
        );
      },
    );
  }
}
