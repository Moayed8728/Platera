import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/network/api_client.dart';
import 'package:platera/core/routing/app_router.dart';
import 'package:platera/core/session/session.dart';

import 'support/fakes.dart';

void main() {
  testWidgets('guest can check API readiness from the sign-in screen', (
    tester,
  ) async {
    await startApp(
      tester,
      extra: [apiReadinessProvider.overrideWith((ref) async => true)],
    );
    final link = find.text('Check service connection');
    await tester.ensureVisible(link);
    await tester.tap(link);
    await tester.pumpAndSettle();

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
    await startApp(
      tester,
      extra: [apiClientProvider.overrideWithValue(client)],
    );
    final link = find.text('Check service connection');
    await tester.ensureVisible(link);
    await tester.tap(link);
    await tester.pumpAndSettle();

    await tester.tap(find.widgetWithText(FilledButton, 'Check connection'));
    await tester.pumpAndSettle();
    expect(find.text('Services unavailable'), findsOneWidget);
  });

  test('redirects follow the verified session', () {
    const customer = AccountProfile(
      id: '00000000-0000-4000-8000-000000000001',
      email: 'c@example.com',
      role: UserRole.customer,
    );
    const restoring = SessionState.restoring();
    const signedOut = SessionState.signedOut();
    const signedIn = SessionState.signedIn(customer);

    expect(redirectFor(restoring, '/admin'), '/loading');
    expect(redirectFor(signedOut, '/admin'), '/sign-in');
    expect(redirectFor(signedOut, '/create-account'), isNull);
    expect(redirectFor(signedIn, '/sign-in'), '/customer');
    expect(redirectFor(signedIn, '/admin'), '/customer');
    expect(redirectFor(signedIn, '/customer'), isNull);
  });

  testWidgets('a merchant cannot open the admin area', (tester) async {
    final container = await startApp(
      tester,
      tokens: MemoryTokenStore('merchant-token'),
      fetchProfile: (_) async => const AccountProfile(
        id: '00000000-0000-4000-8000-000000000003',
        email: 'm@example.com',
        role: UserRole.merchant,
      ),
    );
    expect(find.text('Merchant dashboard'), findsOneWidget);

    container.read(routerProvider).go('/admin');
    await tester.pumpAndSettle();

    expect(find.text('Merchant dashboard'), findsOneWidget);
    expect(find.text('Administration'), findsNothing);
  });
}
