import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/cognitive/recommendation.dart';
import 'package:platera/features/cognitive/recommendation_view.dart';

void main() {
  testWidgets('shows when the response requires clarification', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: RecommendationView(
          response: const AsyncData(
            RecommendationResponse(
              RecommendationOutcome.needsClarification,
              [],
            ),
          ),
          onRetry: () {},
        ),
      ),
    );
    expect(find.text('Add more detail to your meal request.'), findsOneWidget);
  });
}
