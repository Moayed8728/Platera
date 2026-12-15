import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

class LoadingState extends StatelessWidget {
  const LoadingState({super.key});

  @override
  Widget build(BuildContext context) {
    return const LinearProgressIndicator(semanticsLabel: 'Loading');
  }
}

class EmptyState extends StatelessWidget {
  const EmptyState({required this.message, super.key});
  final String message;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.large),
        child: Text(message, textAlign: TextAlign.center),
      ),
    );
  }
}

class ErrorState extends StatelessWidget {
  const ErrorState({required this.message, required this.retry, super.key});
  final String message;
  final VoidCallback retry;

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(message),
        const SizedBox(height: AppSpacing.small),
        OutlinedButton(onPressed: retry, child: const Text('Try again')),
      ],
    );
  }
}

class ProductCard extends StatelessWidget {
  const ProductCard({
    required this.name,
    required this.packageLabel,
    required this.priceLabel,
    required this.onTap,
    super.key,
  });

  final String name;
  final String packageLabel;
  final String priceLabel;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: ListTile(
        title: Text(name),
        subtitle: Text(packageLabel),
        trailing: Text(priceLabel),
        onTap: onTap,
      ),
    );
  }
}
