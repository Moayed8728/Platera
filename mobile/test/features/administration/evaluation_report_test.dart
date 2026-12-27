import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/administration/data/admin_api.dart';
import 'package:platera/features/administration/presentation/evaluation_report_screen.dart';

void main() {
  test('the report shows exactly the recorded final results', () {
    final record = jsonDecode(
      File('../docs/evaluation/phase5/final-results.json').readAsStringSync(),
    ) as Map<String, dynamic>;
    final methods = record['matching']['methods'] as Map<String, dynamic>;
    final [ann, dnn, cnn] = modelEvaluations;
    for (final (key, model) in [('ann', ann), ('dnn', dnn)]) {
      expect(model.measured, methods[key]['names']['correct']);
      expect(model.of, methods[key]['names']['mentions']);
    }
    final simple = [
      for (final key in [
        'exact',
        'keyword',
        'rapidfuzz',
        'logistic_regression',
      ])
        methods[key]['names']['correct'] as int,
    ]..sort();
    expect(ann.simpleMethod, 'Best simple method: ${simple.last} of 43');
    expect(dnn.simpleMethod, ann.simpleMethod);

    final unknown = record['image']['unknown']['scenesAccepted'];
    expect((cnn.measured, cnn.of), (unknown['count'], unknown['of']));
    String percent(num share) => '${(share * 100).toStringAsFixed(1)}%';
    expect(
      cnn.simpleMethod,
      allOf(
        contains(
          percent(
            record['image']['known']['withoutRejection']['accuracy'] as num,
          ),
        ),
        contains(
          percent(
            record['image']['baselinesWithoutRejection']['colour_histogram']['accuracy']
                as num,
          ),
        ),
      ),
    );
    for (final key in ['ann', 'dnn', 'cnn']) {
      expect(record['decisions'][key]['recommendation'], 'KEEP_OFF');
      expect(record['decisions'][key]['criterionMet'], isFalse);
    }
  });

  testWidgets('the report fits a small screen with large text', (tester) async {
    tester.view
      ..physicalSize = const Size(320, 640)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      const MaterialApp(
        home: MediaQuery(
          data: MediaQueryData(textScaler: TextScaler.linear(2)),
          child: EvaluationReportScreen(),
        ),
      ),
    );
    expect(tester.takeException(), isNull);
    expect(find.text('No model passed'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.textContaining('have not yet confirmed'),
      300,
    );
    expect(tester.takeException(), isNull);
    expect(find.byType(Switch), findsNothing);
  });

  test('a missing overview figure is an error, never a zero', () {
    final complete = {for (final key in AdminOverview.keys) key: 3};
    expect(AdminOverview.fromJson(complete)['customers'], 3);
    for (final key in AdminOverview.keys) {
      expect(
        () => AdminOverview.fromJson({...complete}..remove(key)),
        throwsA(isA<AdminFailure>()),
      );
    }
  });
}
