import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/administration/data/auth_api.dart';
import 'package:platera/main.dart';
import 'package:platera/features/cognitive/data/cognitive_fixtures.dart';
import 'package:platera/features/cognitive/data/cognitive_repository.dart';
import 'package:platera/features/marketplace/data/checkout_repository.dart';
import 'package:platera/features/marketplace/data/marketplace_repository.dart';

import 'fake_checkout.dart';

class MemoryTokenStore implements TokenStore {
  MemoryTokenStore([this.token]);
  String? token;

  @override
  Future<String?> read() async => token;
  @override
  Future<void> write(String value) async => token = value;
  @override
  Future<void> clear() async => token = null;
}

/// In-memory stand-in for the Java auth API with one known password per email.
class FakeAuthApi implements AuthApi {
  final accounts = <String, (String password, UserRole role)>{};
  int registrations = 0;

  @override
  Future<AccountProfile> register(
    String email,
    String password, {
    bool storeOwner = false,
  }) async {
    final key = email.toLowerCase();
    if (accounts.containsKey(key)) throw const AuthFailure('EMAIL_UNAVAILABLE');
    registrations++;
    accounts[key] = (
      password,
      storeOwner ? UserRole.merchant : UserRole.customer,
    );
    return profile(key);
  }

  @override
  Future<SignedIn> signIn(String email, String password) async {
    final key = email.toLowerCase();
    final account = accounts[key];
    if (account == null || account.$1 != password) {
      throw const AuthFailure('INVALID_CREDENTIALS');
    }
    return SignedIn(accessToken: 'token-for-$key', profile: profile(key));
  }

  /// Password of the signed-in user for [changePassword].
  String currentPassword = 'current password 1';
  final passwordChanges = <String>[];

  @override
  Future<void> changePassword(String current, String next) async {
    if (current != currentPassword) {
      throw const AuthFailure('CURRENT_PASSWORD_INCORRECT');
    }
    if (next == currentPassword) throw const AuthFailure('PASSWORD_UNCHANGED');
    currentPassword = next;
    passwordChanges.add(next);
  }

  /// Names sent to [updateDisplayName].
  final savedNames = <String?>[];
  AuthFailure? failNextName;

  @override
  Future<AccountProfile> updateDisplayName(String? displayName) async {
    final failure = failNextName;
    failNextName = null;
    if (failure != null) throw failure;
    savedNames.add(displayName);
    return AccountProfile(
      id: '00000000-0000-4000-8000-000000000009',
      email: 'admin@example.com',
      role: UserRole.admin,
      displayName: displayName,
    );
  }

  AccountProfile profile(String email) => AccountProfile(
    id: '00000000-0000-4000-8000-000000000001',
    email: email,
    role: accounts[email]!.$2,
    merchantApproval: accounts[email]!.$2 == UserRole.merchant
        ? MerchantApproval.pending
        : null,
  );
}

/// Starts the app with fakes and lets the session restore finish.
Future<ProviderContainer> startApp(
  WidgetTester tester, {
  MemoryTokenStore? tokens,
  FakeAuthApi? api,
  MarketplaceRepository? marketplace,
  CheckoutRepository? checkout,
  CognitiveRepository? cognitive,
  Future<AccountProfile> Function(String token)? fetchProfile,
  List<Override> extra = const [],
}) async {
  final container = ProviderContainer(
    overrides: [
      marketplaceRepositoryProvider.overrideWithValue(
        marketplace ?? SyntheticMarketplaceRepository(),
      ),
      checkoutRepositoryProvider.overrideWithValue(checkout ?? FakeCheckout()),
      cognitiveRepositoryProvider.overrideWithValue(
        cognitive ?? SyntheticCognitiveRepository(),
      ),
      ...extra,
      tokenStoreProvider.overrideWithValue(tokens ?? MemoryTokenStore()),
      authApiProvider.overrideWithValue(api ?? FakeAuthApi()),
      profileFetcherProvider.overrideWithValue(
        fetchProfile ??
            (_) async => throw DioException(
              requestOptions: RequestOptions(),
              response: Response(
                requestOptions: RequestOptions(),
                statusCode: 401,
              ),
            ),
      ),
    ],
  );
  addTearDown(container.dispose);
  await tester.pumpWidget(
    UncontrolledProviderScope(container: container, child: const PlateraApp()),
  );
  await tester.pumpAndSettle();
  return container;
}
