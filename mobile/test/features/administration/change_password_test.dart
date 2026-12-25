import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/administration/data/auth_api.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/administration/presentation/change_password_screen.dart';
import 'package:platera/features/administration/presentation/sign_in_screen.dart';

import '../../support/fakes.dart';

/// Opens the screen from a stand-in home, without the app's session.
Future<void> openChangePassword(WidgetTester tester, AuthApi api) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [authApiProvider.overrideWithValue(api)],
      child: MaterialApp(
        home: Builder(
          builder: (context) => Scaffold(
            body: Center(
              child: TextButton(
                onPressed: () => ChangePasswordScreen.open(context),
                child: const Text('Open'),
              ),
            ),
          ),
        ),
      ),
    ),
  );
  await tester.tap(find.text('Open'));
  await tester.pumpAndSettle();
}

Future<void> fill(
  WidgetTester tester, {
  required String current,
  required String next,
  String? confirm,
}) async {
  await tester.enterText(
    find.widgetWithText(TextFormField, 'Current password'),
    current,
  );
  await tester.enterText(
    find.widgetWithText(TextFormField, 'New password'),
    next,
  );
  await tester.enterText(
    find.widgetWithText(TextFormField, 'Confirm new password'),
    confirm ?? next,
  );
  await tester.tap(find.widgetWithText(FilledButton, 'Change password'));
  await tester.pumpAndSettle();
}

class _ThrottledAuthApi extends FakeAuthApi {
  @override
  Future<void> changePassword(String current, String next) async =>
      throw const AuthFailure('TOO_MANY_ATTEMPTS');
}

void main() {
  testWidgets('changing the password signs out and asks to sign in again', (
    tester,
  ) async {
    final api = FakeAuthApi();
    final tokens = MemoryTokenStore('old-token');
    await startApp(
      tester,
      api: api,
      tokens: tokens,
      fetchProfile: (_) async => const AccountProfile(
        id: '00000000-0000-4000-8000-000000000009',
        email: 'admin@example.com',
        role: UserRole.admin,
      ),
    );
    await tester.tap(find.byTooltip('Your account'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Change password'));
    await tester.pumpAndSettle();

    await fill(tester, current: 'current password 1', next: 'new password 22');

    expect(api.passwordChanges, ['new password 22']);
    expect(tokens.token, isNull);
    expect(find.byType(SignInScreen), findsOneWidget);
    expect(find.byType(ChangePasswordScreen), findsNothing);
    expect(
      find.text('Password changed. Sign in with your new password.'),
      findsOneWidget,
    );
  });

  testWidgets('form checks run before calling Java', (tester) async {
    final api = FakeAuthApi();
    await openChangePassword(tester, api);

    await fill(tester, current: '', next: 'short', confirm: 'other');

    expect(find.text('Enter your current password.'), findsOneWidget);
    expect(find.text('Use at least 10 characters.'), findsOneWidget);
    expect(find.text('Passwords do not match.'), findsOneWidget);
    expect(api.passwordChanges, isEmpty);
  });

  testWidgets('Java rejections are shown on the right field', (tester) async {
    final api = FakeAuthApi();
    await openChangePassword(tester, api);

    await fill(tester, current: 'wrong password 1', next: 'new password 22');
    expect(find.text('Your current password is incorrect.'), findsOneWidget);

    await fill(
      tester,
      current: 'current password 1',
      next: 'current password 1',
    );
    expect(
      find.text('Choose a password different from the current one.'),
      findsOneWidget,
    );
    expect(api.passwordChanges, isEmpty);
  });

  testWidgets('throttling is explained', (tester) async {
    await openChangePassword(tester, _ThrottledAuthApi());

    await fill(tester, current: 'current password 1', next: 'new password 22');

    expect(find.text('Too many attempts. Try again later.'), findsOneWidget);
  });
}
