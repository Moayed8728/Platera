import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';

/// One model and its single final test.
class ModelEvaluation {
  const ModelEvaluation({
    required this.name,
    required this.question,
    required this.measured,
    required this.of,
    required this.rule,
    required this.simpleMethod,
    this.unknownsAccepted = false,
  });

  final String name;
  final String question;

  /// Names answered correctly, or unknown photos accepted by mistake.
  final int measured;
  final int of;
  final bool unknownsAccepted;
  final String rule;
  final String simpleMethod;

  String get result {
    final share = (measured / of * 100).toStringAsFixed(1);
    return unknownsAccepted
        ? '$measured of $of unknown photos were named as a vegetable ($share%)'
        : '$measured of $of names were right ($share%)';
  }
}

/// The final Phase 5 results. A test compares every number with
/// docs/evaluation/phase5/final-results.json, so they cannot drift apart.
const modelEvaluations = [
  ModelEvaluation(
    name: 'ANN ingredient matching',
    question: 'Which ingredient does this product name mean?',
    measured: 26,
    of: 43,
    rule: 'At least 80% of names right',
    simpleMethod: 'Best simple method: 28 of 43',
  ),
  ModelEvaluation(
    name: 'DNN ingredient matching',
    question: 'Which ingredient does this product name mean?',
    measured: 25,
    of: 43,
    rule: 'At least 80% of names right',
    simpleMethod: 'Best simple method: 28 of 43',
  ),
  ModelEvaluation(
    name: 'CNN photo recognition',
    question: 'Which vegetable is on this photo, if any?',
    measured: 19,
    of: 200,
    unknownsAccepted: true,
    rule: 'At most 10 of 200 unknown photos',
    simpleMethod:
        'Known vegetables, when it had to answer: 98.1% right '
        '(best simple method 92.2%)',
  ),
];

/// Results of the independent model tests. Read-only: nothing here can switch a
/// model on.
class EvaluationReportScreen extends StatelessWidget {
  const EvaluationReportScreen({super.key});

  static Future<void> open(BuildContext context) => Navigator.of(context).push(
    MaterialPageRoute<void>(builder: (_) => const EvaluationReportScreen()),
  );

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('AI model tests')),
      body: SafeArea(
        child: Align(
          alignment: Alignment.topCenter,
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 720),
            child: ListView(
              padding: const EdgeInsets.all(AppSpacing.medium),
              children: [
                Text('No model passed', style: text.headlineSmall),
                const SizedBox(height: AppSpacing.small),
                const Text(
                  'Each model was tested once, on 28 December 2026. All three '
                  'missed their rule, so the decision is to keep them off. The '
                  'app uses fixed rules and asks the customer instead.',
                ),
                const SizedBox(height: AppSpacing.medium),
                for (final model in modelEvaluations) _ModelCard(model),
                const SizedBox(height: AppSpacing.small),
                const Text(
                  'Limits: the name test is small, and the two people who '
                  'labelled the names have not yet confirmed in writing how '
                  'they worked.',
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _ModelCard extends StatelessWidget {
  const _ModelCard(this.model);
  final ModelEvaluation model;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      margin: const EdgeInsets.only(bottom: AppSpacing.medium),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.medium),
        child: MergeSemantics(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(model.name, style: theme.textTheme.titleMedium),
              Text(model.question),
              const SizedBox(height: AppSpacing.small),
              Text(
                'Failed: ${model.result}',
                style: TextStyle(
                  color: theme.colorScheme.error,
                  fontWeight: FontWeight.w600,
                ),
              ),
              Text('Rule: ${model.rule}'),
              Text(model.simpleMethod),
            ],
          ),
        ),
      ),
    );
  }
}
