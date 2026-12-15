import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:platera/core/network/api_client.dart';
import 'package:platera/core/routing/app_router.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/main.dart';

void main() {
  testWidgets('guest can check API readiness', (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [apiReadinessProvider.overrideWith((ref) async => true)],
        child: const PlateraApp(),
      ),
    );
    await tester.tap(find.widgetWithText(FilledButton, 'Check connection'));
    await tester.pumpAndSettle();
    expect(find.text('Services online'), findsOneWidget);
  });

  testWidgets('a readiness 503 shows services unavailable', (tester) async {
    final client = Dio();
    addTearDown(client.close);
    client.interceptors.add(
      InterceptorsWrapper(
        onRequest: (request, handler) {
          expect(request.validateStatus(503), isTrue);
          handler.resolve(
            Response<Map<String, dynamic>>(
              requestOptions: request,
              statusCode: 503,
              data: {'status': 'down'},
            ),
          );
        },
      ),
    );
    await tester.pumpWidget(
      ProviderScope(
        overrides: [apiClientProvider.overrideWithValue(client)],
        child: const PlateraApp(),
      ),
    );
    await tester.tap(find.widgetWithText(FilledButton, 'Check connection'));
    await tester.pumpAndSettle();
    expect(find.text('Services unavailable'), findsOneWidget);
  });

  testWidgets('role routes reject guests and redirect incompatible roles', (
    tester,
  ) async {
    final container = ProviderContainer();
    addTearDown(container.dispose);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: const PlateraApp(),
      ),
    );
    final router = container.read(routerProvider);
    router.go('/admin');
    await tester.pumpAndSettle();
    expect(find.text('Service connection'), findsOneWidget);

    container.read(sessionProvider.notifier).acceptVerifiedRole('MERCHANT');
    await tester.pumpAndSettle();
    expect(find.text('Merchant dashboard'), findsOneWidget);

    router.go('/admin');
    await tester.pumpAndSettle();
    expect(find.text('Merchant dashboard'), findsOneWidget);
    expect(find.text('Administration'), findsNothing);
  });
}
