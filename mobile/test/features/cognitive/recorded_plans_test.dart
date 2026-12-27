import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/routing/app_router.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/cognitive/data/cognitive_fixtures.dart';
import 'package:platera/features/cognitive/data/cognitive_models.dart';
import 'package:platera/features/cognitive/data/cognitive_repository.dart';

import '../../support/fake_checkout.dart';
import '../../support/fakes.dart';

/// Replies that Java really sent during the Phase 5 customer journeys.
final _recorded = jsonDecode(
  File('../docs/evaluation/customer-journeys/replies.json').readAsStringSync(),
) as Map<String, dynamic>;

class RecordedPlans extends SyntheticCognitiveRepository {
  RecordedPlans(this.saved, this.checked);
  final PlanResult saved;
  final PlanResult checked;

  @override
  Future<List<PlanResult>> plans({int page = 0, int size = 20}) async => [
    saved,
  ];

  @override
  Future<PlanResult> revalidatePlan(PlanRef plan, String snapshotId) async =>
      checked;
}

int _cents(Object? amount) => (double.parse('$amount') * 100).round();
String _money(int cents) => (cents / 100).toStringAsFixed(2);

void main() {
  for (final MapEntry(key: name, :value) in _recorded.entries) {
    testWidgets('$name shows the amounts Java sent', (tester) async {
      final json = value as Map<String, dynamic>;
      final saved = json['saved'] as Map<String, dynamic>;
      final checked = (json['checked'] ?? saved) as Map<String, dynamic>;
      final container = await startApp(
        tester,
        tokens: MemoryTokenStore('restored-customer'),
        marketplace: FakeCheckout().catalog,
        cognitive: RecordedPlans(
          PlanResult.fromJson(saved),
          PlanResult.fromJson(checked),
        ),
        fetchProfile: (_) async => const AccountProfile(
          id: '00000000-0000-4000-8000-000000000001',
          email: 'customer@example.invalid',
          role: UserRole.customer,
        ),
      );
      container.read(routerProvider).go('/customer/meals/plans');
      await tester.pumpAndSettle();

      final before = (saved['drafts'] as List).single as Map<String, dynamic>;
      final days = (before['entries'] as List).length;
      await tester.tap(find.text('$days days for ${before['servings']}'));
      await tester.pumpAndSettle();

      final total = (before['basket'] as Map)['total'] as String;
      final proposals = checked['drafts'] as List;
      if (proposals.isEmpty) {
        expect(find.text('No repair works'), findsOneWidget);
        expect(find.textContaining('hasn\'t changed'), findsOneWidget);
      } else if (checked['outcome'] == 'CHANGED') {
        final after = (proposals.single as Map)['basket'] as Map;
        final change = _cents(after['total']) - _cents(total);
        expect(find.text('RM $total'), findsOneWidget);
        expect(find.text('RM ${after['total']}'), findsOneWidget);
        expect(find.textContaining(_money(change.abs())), findsOneWidget);
      } else {
        final left = _money(_cents(before['budget']) - _cents(total));
        expect(find.text('RM $total in total · RM $left left'), findsOneWidget);
        await tester.scrollUntilVisible(
          find.text('RM $total for all days together'),
          200,
          scrollable: find.byType(Scrollable).first,
        );
      }
    });
  }

  test('the recording covers plans, repairs and an impossible repair', () {
    expect(
      _recorded.keys,
      containsAll(['P01', 'P02', 'P03', 'X01', 'X03', 'X06']),
    );
  });
}
