import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/admin_api.dart';

/// One plain message per backend problem code.
String adminMessage(Object? error) => switch (error) {
  AdminFailure(code: 'NETWORK') =>
    'Can\'t reach PLATERA. Check your connection.',
  AdminFailure(code: 'SERVICE_UNAVAILABLE') =>
    'PLATERA is temporarily unavailable. Try again soon.',
  AdminFailure(code: 'ALREADY_DECIDED') =>
    'Another administrator already decided this store.',
  AdminFailure(code: 'MODERATION_UNCHANGED') =>
    'This listing was already changed by someone else.',
  AdminFailure(code: 'STATUS_UNCHANGED') =>
    'This account was already changed by someone else.',
  AdminFailure(code: 'SELF_CHANGE') => 'You can\'t disable your own account.',
  AdminFailure(code: 'LAST_ADMIN') =>
    'At least one administrator must stay active.',
  AdminFailure(
    code: 'MERCHANT_NOT_FOUND' || 'LISTING_NOT_FOUND' || 'USER_NOT_FOUND',
  ) =>
    'This item no longer exists.',
  _ => 'Something went wrong. Please try again.',
};

String adminDate(DateTime value) {
  final local = value.toLocal();
  String two(int n) => n.toString().padLeft(2, '0');
  return '${local.year}-${two(local.month)}-${two(local.day)} '
      '${two(local.hour)}:${two(local.minute)}';
}

/// A Java page list with loading, error and empty states, pull-to-refresh and
/// a "Load more" row. Give it a new key when a filter changes.
class AdminPagedList<T> extends StatefulWidget {
  const AdminPagedList({
    required this.load,
    required this.idOf,
    required this.itemBuilder,
    required this.emptyMessage,
    super.key,
  });

  final Future<AdminPage<T>> Function(int page) load;

  /// Rows can move to a later page while an administrator reads; the id keeps
  /// them from being shown twice.
  final String Function(T item) idOf;

  /// `reload` starts again from the first page after a change.
  final Widget Function(BuildContext context, T item, VoidCallback reload)
  itemBuilder;
  final String emptyMessage;

  @override
  State<AdminPagedList<T>> createState() => _AdminPagedListState<T>();
}

class _AdminPagedListState<T> extends State<AdminPagedList<T>> {
  final _items = <String, T>{};
  int _nextPage = 0;
  bool _hasMore = false;
  bool _ready = false;
  bool _loadingMore = false;
  Object? _error;
  Object? _moreError;

  /// Increases on every restart so that answers to older requests are dropped.
  int _generation = 0;

  @override
  void initState() {
    super.initState();
    _fetchFirst();
  }

  void _reload() {
    if (!mounted) return;
    setState(() {
      _ready = false;
      _error = null;
    });
    _fetchFirst();
  }

  Future<void> _fetchFirst() async {
    final generation = ++_generation;
    _loadingMore = false;
    try {
      final page = await widget.load(0);
      if (!mounted || generation != _generation) return;
      setState(() {
        _items.clear();
        _error = null;
        _moreError = null;
        _add(page, 0);
        _ready = true;
      });
    } on Object catch (error) {
      if (!mounted || generation != _generation) return;
      setState(() {
        _error = error;
        _ready = true;
      });
    }
  }

  Future<void> _fetchMore() async {
    if (_loadingMore) return;
    final generation = _generation;
    final page = _nextPage;
    setState(() {
      _loadingMore = true;
      _moreError = null;
    });
    try {
      final result = await widget.load(page);
      if (!mounted || generation != _generation) return;
      setState(() {
        _add(result, page);
        _loadingMore = false;
      });
    } on Object catch (error) {
      if (!mounted || generation != _generation) return;
      setState(() {
        _moreError = error;
        _loadingMore = false;
      });
    }
  }

  void _add(AdminPage<T> page, int number) {
    for (final item in page.items) {
      _items[widget.idOf(item)] = item;
    }
    _nextPage = number + 1;
    _hasMore = page.hasMore;
  }

  @override
  Widget build(BuildContext context) {
    if (!_ready) {
      return const Align(alignment: Alignment.topCenter, child: LoadingState());
    }
    if (_error != null) {
      return ErrorState(message: adminMessage(_error), retry: _reload);
    }
    final items = _items.values.toList();
    return RefreshIndicator(
      onRefresh: _fetchFirst,
      child: items.isEmpty
          ? ListView(children: [EmptyState(message: widget.emptyMessage)])
          : ListView.separated(
              physics: const AlwaysScrollableScrollPhysics(),
              itemCount: items.length + (_hasMore ? 1 : 0),
              separatorBuilder: (_, _) => const Divider(height: 1),
              itemBuilder: (context, index) => index < items.length
                  ? widget.itemBuilder(context, items[index], _reload)
                  : _more(context),
            ),
    );
  }

  Widget _more(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.all(AppSpacing.medium),
      child: Column(
        children: [
          if (_moreError != null) ...[
            Semantics(
              liveRegion: true,
              child: Text(
                adminMessage(_moreError),
                textAlign: TextAlign.center,
                style: TextStyle(color: colors.error),
              ),
            ),
            const SizedBox(height: AppSpacing.small),
          ],
          PrimaryActionButton(
            label: 'Load more',
            busy: _loadingMore,
            onPressed: _fetchMore,
          ),
        ],
      ),
    );
  }
}

/// Single-choice filter that wraps on narrow screens and with large text.
class AdminFilterChips<T> extends StatelessWidget {
  const AdminFilterChips({
    required this.options,
    required this.selected,
    required this.onSelected,
    this.trailing,
    super.key,
  });

  final Map<T, String> options;
  final T selected;
  final ValueChanged<T> onSelected;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(AppSpacing.medium),
      child: Wrap(
        spacing: AppSpacing.small,
        runSpacing: AppSpacing.small,
        children: [
          for (final MapEntry(key: value, value: label) in options.entries)
            ChoiceChip(
              label: Text(label),
              selected: value == selected,
              onSelected: (_) => onSelected(value),
            ),
          ?trailing,
        ],
      ),
    );
  }
}
