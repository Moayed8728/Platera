import 'package:dio/dio.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/marketplace/data/checkout_repository.dart';
import 'package:platera/features/marketplace/data/marketplace_repository.dart';
import 'package:platera/main.dart';

import '../support/fake_checkout.dart';
import '../support/fakes.dart';

/// What a damaged Android Keystore does, for example after a restored backup.
class BrokenTokenStore implements TokenStore {
  Never _fail() => throw PlatformException(code: 'KeyStoreException');
  @override
  Future<String?> read() async => _fail();
  @override
  Future<void> write(String token) async => _fail();
  @override
  Future<void> clear() async => _fail();
}

const _customer = AccountProfile(
  id: '9f7d1a53-6f5b-4c69-9f53-5d3f0c1c2b11',
  email: 'customer@example.invalid',
  role: UserRole.customer,
);

DioException _failure({int? status}) {
  final request = RequestOptions(path: '/api/v1/users/me');
  return DioException(
    requestOptions: request,
    type: status == null
        ? DioExceptionType.connectionTimeout
        : DioExceptionType.badResponse,
    response: status == null
        ? null
        : Response(requestOptions: request, statusCode: status),
  );
}

void main() {
  testWidgets('unreadable secure storage opens sign-in, not a blank wait', (
    tester,
  ) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [tokenStoreProvider.overrideWithValue(BrokenTokenStore())],
        child: const PlateraApp(),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Welcome back'), findsOneWidget);
  });

  for (final status in [null, 503]) {
    testWidgets('no usable answer ($status) keeps the sign-in and can retry', (
      tester,
    ) async {
      final store = MemoryTokenStore('saved');
      var online = false;
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            tokenStoreProvider.overrideWithValue(store),
            marketplaceRepositoryProvider.overrideWithValue(
              SyntheticMarketplaceRepository(),
            ),
            checkoutRepositoryProvider.overrideWithValue(FakeCheckout()),
            profileFetcherProvider.overrideWithValue(
              (_) async => online ? _customer : throw _failure(status: status),
            ),
          ],
          child: const PlateraApp(),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Can\'t reach PLATERA'), findsOneWidget);
      expect(store.token, 'saved');

      online = true;
      final container = ProviderScope.containerOf(
        tester.element(find.text('Can\'t reach PLATERA')),
      );
      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();
      expect(container.read(sessionProvider).status, SessionStatus.signedIn);
    });
  }

  testWidgets('a customer offline at startup can still sign out', (
    tester,
  ) async {
    final store = MemoryTokenStore('saved');
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          tokenStoreProvider.overrideWithValue(store),
          profileFetcherProvider.overrideWithValue((_) => throw _failure()),
        ],
        child: const PlateraApp(),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Use another account'));
    await tester.pumpAndSettle();
    expect(find.text('Welcome back'), findsOneWidget);
    expect(store.token, isNull);
  });

  test('a rejected token is still removed', () async {
    final store = MemoryTokenStore('revoked');
    final container = ProviderContainer(
      overrides: [
        tokenStoreProvider.overrideWithValue(store),
        profileFetcherProvider.overrideWithValue(
          (_) => throw _failure(status: 401),
        ),
      ],
    );
    addTearDown(container.dispose);
    container.listen(sessionProvider, (_, _) {});
    await pumpEventQueue();
    expect(container.read(sessionProvider).status, SessionStatus.signedOut);
    expect(store.token, isNull);
  });

  testWidgets('a build without a valid server address says so', (tester) async {
    await tester.pumpWidget(const MisconfiguredApp());
    expect(find.text('This copy of PLATERA can\'t connect'), findsOneWidget);
    expect(find.textContaining('PLATERA_API_BASE_URL'), findsNothing);
  });
}
