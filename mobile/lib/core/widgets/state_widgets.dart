import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../theme/app_theme.dart';

class LoadingState extends StatelessWidget {
  const LoadingState({this.label = 'Loading', super.key});

  final String label;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      liveRegion: true,
      label: label,
      child: LinearProgressIndicator(semanticsLabel: label),
    );
  }
}

/// Keeps the last results on screen, dimmed and untouchable, while the next
/// page or search loads, so the page doesn't jump.
class RefreshingResults<T> extends StatefulWidget {
  const RefreshingResults({
    required this.value,
    required this.builder,
    required this.error,
    super.key,
  });

  final AsyncValue<T> value;
  final Widget Function(T data) builder;
  final Widget Function() error;

  @override
  State<RefreshingResults<T>> createState() => _RefreshingResultsState<T>();
}

class _RefreshingResultsState<T> extends State<RefreshingResults<T>> {
  T? _last;

  @override
  Widget build(BuildContext context) => widget.value.when(
    data: (data) => widget.builder(_last = data),
    error: (_, _) {
      _last = null;
      return widget.error();
    },
    loading: () => switch (_last) {
      final last? => Stack(
        children: [
          ExcludeSemantics(
            child: IgnorePointer(
              child: Opacity(opacity: .45, child: widget.builder(last)),
            ),
          ),
          const Positioned(top: 0, left: 0, right: 0, child: LoadingState()),
        ],
      ),
      null => const Center(child: LoadingState()),
    },
  );
}

class EmptyState extends StatelessWidget {
  const EmptyState({
    required this.message,
    this.title,
    this.icon = Icons.inbox_outlined,
    this.actionLabel,
    this.onAction,
    super.key,
  });

  final String message;
  final String? title;
  final IconData icon;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return LayoutBuilder(
      builder: (context, constraints) => SingleChildScrollView(
        child: ConstrainedBox(
          constraints: BoxConstraints(
            minHeight: constraints.hasBoundedHeight ? constraints.maxHeight : 0,
          ),
          child: Center(
            child: Padding(
              padding: const EdgeInsets.all(AppSpacing.large),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(icon, size: 40, color: theme.colorScheme.secondary),
                    if (title case final title?) ...[
                      const SizedBox(height: AppSpacing.medium),
                      Text(
                        title,
                        textAlign: TextAlign.center,
                        style: theme.textTheme.titleLarge,
                      ),
                    ],
                    const SizedBox(height: AppSpacing.small),
                    Text(message, textAlign: TextAlign.center),
                    if (actionLabel != null && onAction != null) ...[
                      const SizedBox(height: AppSpacing.medium),
                      FilledButton(
                        onPressed: onAction,
                        child: Text(actionLabel!),
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class ErrorState extends StatelessWidget {
  const ErrorState({
    required this.message,
    required this.retry,
    this.title = 'Something went wrong',
    super.key,
  });

  final String title;
  final String message;
  final VoidCallback retry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return LayoutBuilder(
      builder: (context, constraints) => SingleChildScrollView(
        child: ConstrainedBox(
          constraints: BoxConstraints(
            minHeight: constraints.hasBoundedHeight ? constraints.maxHeight : 0,
          ),
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.large),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      Icons.cloud_off_outlined,
                      size: 40,
                      color: theme.colorScheme.error,
                    ),
                    const SizedBox(height: AppSpacing.medium),
                    Text(
                      title,
                      textAlign: TextAlign.center,
                      style: theme.textTheme.titleLarge,
                    ),
                    const SizedBox(height: AppSpacing.small),
                    Text(message, textAlign: TextAlign.center),
                    const SizedBox(height: AppSpacing.medium),
                    OutlinedButton.icon(
                      onPressed: retry,
                      icon: const Icon(Icons.refresh),
                      label: const Text('Try again'),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
