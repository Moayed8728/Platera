import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/widgets/shared_widgets.dart';
import 'recommendation.dart';

class RecommendationView extends StatelessWidget {
  const RecommendationView({
    required this.response,
    required this.onRetry,
    super.key,
  });

  final AsyncValue<RecommendationResponse> response;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return response.when(
      loading: () => const LoadingState(),
      error: (_, _) => ErrorState(
        message: 'Could not load meal recommendations.',
        retry: onRetry,
      ),
      data: (value) => switch (value.outcome) {
        RecommendationOutcome.noFeasibleRecipe => const EmptyState(
          message: 'No meal fits the current request.',
        ),
        RecommendationOutcome.needsClarification => const EmptyState(
          message: 'Add more detail to your meal request.',
        ),
        RecommendationOutcome.recommended => ListView(
          children: [
            for (final recommendation in value.results)
              ListTile(
                title: Text(recommendation.explanation),
                trailing: Text('RM ${recommendation.total}'),
              ),
          ],
        ),
      },
    );
  }
}
