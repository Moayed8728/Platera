import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../data/marketplace_repository.dart';

class ListingFilters {
  const ListingFilters({required this.maximumPrice, required this.sort});

  final String maximumPrice;
  final ListingSort? sort;
}

class ListingFiltersSheet extends StatefulWidget {
  const ListingFiltersSheet({
    required this.initialMaximumPrice,
    required this.initialSort,
    this.discover = false,
    super.key,
  });

  final String initialMaximumPrice;
  final ListingSort? initialSort;
  final bool discover;

  @override
  State<ListingFiltersSheet> createState() => _ListingFiltersSheetState();
}

class _ListingFiltersSheetState extends State<ListingFiltersSheet> {
  late final TextEditingController _priceController;
  late ListingSort? _sort;
  String? _error;

  @override
  void initState() {
    super.initState();
    _priceController = TextEditingController(text: widget.initialMaximumPrice);
    _sort = widget.initialSort;
  }

  @override
  void dispose() {
    _priceController.dispose();
    super.dispose();
  }

  void _apply() {
    try {
      final price = normalizeMaximumPrice(_priceController.text);
      Navigator.of(context)
          .pop(ListingFilters(maximumPrice: price, sort: _sort));
    } on FormatException catch (error) {
      setState(() => _error = error.message);
    }
  }

  @override
  Widget build(BuildContext context) => SafeArea(
    child: SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(
        AppSpacing.large,
        AppSpacing.large,
        AppSpacing.large,
        AppSpacing.large + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Filter and sort',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: AppSpacing.medium),
          TextField(
            controller: _priceController,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText: 'Maximum price (MYR)',
              prefixText: 'RM ',
              errorText: _error,
            ),
          ),
          const SizedBox(height: AppSpacing.medium),
          DropdownButtonFormField<ListingSort?>(
            initialValue: _sort,
            decoration: const InputDecoration(labelText: 'Sort by'),
            items: [
              DropdownMenuItem<ListingSort?>(
                value: null,
                child: Text(widget.discover ? 'Ending soon' : 'Name'),
              ),
              const DropdownMenuItem(
                value: ListingSort.priceAscending,
                child: Text('Lowest price'),
              ),
              if (widget.discover)
                const DropdownMenuItem(
                  value: ListingSort.savingsDescending,
                  child: Text('Biggest savings (RM)'),
                )
              else
                const DropdownMenuItem(
                  value: ListingSort.expiryAscending,
                  child: Text('Soonest expiry'),
                ),
            ],
            isExpanded: true,
            onChanged: (value) => setState(() => _sort = value),
          ),
          const SizedBox(height: AppSpacing.large),
          Wrap(
            alignment: WrapAlignment.end,
            spacing: AppSpacing.medium,
            children: [
              TextButton(
                onPressed: () => Navigator.of(context)
                    .pop(const ListingFilters(maximumPrice: '', sort: null)),
                child: const Text('Clear filters'),
              ),
              FilledButton(
                onPressed: _apply,
                child: const Text('Show results'),
              ),
            ],
          ),
        ],
      ),
    ),
  );
}
