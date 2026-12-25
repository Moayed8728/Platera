import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

class SearchFilterField extends StatelessWidget {
  const SearchFilterField({
    required this.controller,
    required this.onChanged,
    this.onSubmitted,
    this.onFilterPressed,
    this.filterCount = 0,
    this.busy = false,
    this.errorText,
    this.hintText = 'Search stores or products',
    this.maxLength,
    super.key,
  }) : assert(filterCount >= 0);

  final TextEditingController controller;
  final ValueChanged<String> onChanged;
  final ValueChanged<String>? onSubmitted;
  final VoidCallback? onFilterPressed;
  final int filterCount;
  final bool busy;
  final String? errorText;
  final String hintText;
  final int? maxLength;

  @override
  Widget build(BuildContext context) {
    final filterLabel = filterCount == 0
        ? 'Filters'
        : 'Filters, $filterCount active';
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          child: ValueListenableBuilder<TextEditingValue>(
            valueListenable: controller,
            builder: (context, value, _) => TextField(
              controller: controller,
              maxLength: maxLength,
              enabled: !busy,
              textInputAction: TextInputAction.search,
              onChanged: onChanged,
              onSubmitted: onSubmitted,
              decoration: InputDecoration(
                hintText: hintText,
                labelText: 'Search',
                errorText: errorText,
                counterText: maxLength == null ? null : '',
                prefixIcon: const Icon(Icons.search),
                suffixIcon: value.text.isEmpty
                    ? null
                    : IconButton(
                        tooltip: 'Clear search',
                        onPressed: busy
                            ? null
                            : () {
                                controller.clear();
                                onChanged('');
                              },
                        icon: const Icon(Icons.clear),
                      ),
              ),
            ),
          ),
        ),
        if (onFilterPressed != null) ...[
          const SizedBox(width: AppSpacing.small),
          IconButton.filledTonal(
            onPressed: busy ? null : onFilterPressed,
            tooltip: filterLabel,
            constraints: const BoxConstraints(minWidth: 48, minHeight: 56),
            icon: Badge(
              isLabelVisible: filterCount > 0,
              label: Text('$filterCount'),
              child: const Icon(Icons.tune),
            ),
          ),
        ],
        if (busy)
          Padding(
            padding: const EdgeInsets.only(left: AppSpacing.small, top: 20),
            child: Semantics(
              label: 'Searching',
              liveRegion: true,
              child: SizedBox.square(
                dimension: 20,
                child: CircularProgressIndicator(strokeWidth: 2),
              ),
            ),
          ),
      ],
    );
  }
}
