import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/administration/data/auth_api.dart';
import 'package:platera/features/administration/presentation/change_password_screen.dart';

import '../../support/fakes.dart';

/// Opens the screen from a stand-in home so a successful change can pop back.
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
  testWidgets('changing the password returns to the previous screen', (
    tester,
  ) async {
    final api = FakeAuthApi();
    await openChangePassword(tester, api);

    await fill(tester, current: 'current password 1', next: 'new password 22');

    expect(api.passwordChanges, ['new password 22']);
    expect(find.text('Password changed'), findsOneWidget);
    expect(find.text('Open'), findsOneWidget);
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
