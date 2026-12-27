import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/administration/data/auth_api.dart';

import '../../support/fakes.dart';

const password = 'correct horse battery';

Future<void> enter(WidgetTester tester, String label, String value) async {
  await tester.enterText(find.widgetWithText(TextFormField, label), value);
}

Future<void> tapButton(WidgetTester tester, String label) async {
  final button = find.widgetWithText(FilledButton, label);
  await tester.ensureVisible(button);
  await tester.tap(button);
  await tester.pumpAndSettle();
}

Future<void> openCreateAccount(WidgetTester tester) async {
  final link = find.widgetWithText(OutlinedButton, 'Create account');
  await tester.ensureVisible(link);
  await tester.tap(link);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('signed-out users start on the sign-in screen', (tester) async {
    await startApp(tester);

    expect(find.text('Welcome back'), findsOneWidget);
    expect(
      find.widgetWithText(OutlinedButton, 'Create account'),
      findsOneWidget,
    );
  });

  testWidgets('sign in opens the role home and stores the token', (
    tester,
  ) async {
    final tokens = MemoryTokenStore();
    final api = FakeAuthApi()
      ..accounts['omar@example.com'] = (password, UserRole.customer);
    await startApp(tester, tokens: tokens, api: api);

    await enter(tester, 'Email', ' Omar@Example.com ');
    await enter(tester, 'Password', password);
    await tapButton(tester, 'Sign in');

    expect(find.text('Marketplace'), findsOneWidget);
    await tester.tap(find.text('Profile'));
    await tester.pumpAndSettle();
    expect(find.text('omar@example.com'), findsOneWidget);
    expect(tokens.token, 'token-for-omar@example.com');
  });

  testWidgets('wrong password shows a message and stays signed out', (
    tester,
  ) async {
    final api = FakeAuthApi()
      ..accounts['omar@example.com'] = (password, UserRole.customer);
    final tokens = MemoryTokenStore();
    await startApp(tester, tokens: tokens, api: api);

    await enter(tester, 'Email', 'omar@example.com');
    await enter(tester, 'Password', 'wrong password!');
    await tapButton(tester, 'Sign in');

    expect(find.text('Email or password is incorrect.'), findsOneWidget);
    expect(find.text('Welcome back'), findsOneWidget);
    expect(tokens.token, isNull);
  });

  testWidgets('a throttled sign-in asks the user to wait', (tester) async {
    await startApp(tester, api: _ThrottledAuthApi());

    await enter(tester, 'Email', 'omar@example.com');
    await enter(tester, 'Password', password);
    await tapButton(tester, 'Sign in');

    expect(
      find.text('Too many sign-in attempts. Wait a few minutes and try again.'),
      findsOneWidget,
    );
    expect(find.text('Welcome back'), findsOneWidget);
  });

  testWidgets('sign-in form checks empty and malformed input locally', (
    tester,
  ) async {
    await startApp(tester);

    await enter(tester, 'Email', 'not-an-email');
    await tapButton(tester, 'Sign in');

    expect(find.text('Enter a valid email address.'), findsOneWidget);
    expect(find.text('Enter your password.'), findsOneWidget);
  });

  testWidgets('create account validates, registers and signs in', (
    tester,
  ) async {
    final api = FakeAuthApi();
    final tokens = MemoryTokenStore();
    await startApp(tester, api: api, tokens: tokens);
    await openCreateAccount(tester);
    expect(find.text('Create your account'), findsOneWidget);

    await enter(tester, 'Email', 'new@example.com');
    await enter(tester, 'Password', 'short');
    await enter(tester, 'Confirm password', 'different');
    await tapButton(tester, 'Create account');
    expect(find.text('Use at least 10 characters.'), findsOneWidget);
    expect(find.text('Passwords don\'t match.'), findsOneWidget);
    expect(api.registrations, 0);

    await enter(tester, 'Password', password);
    await enter(tester, 'Confirm password', password);
    await tapButton(tester, 'Create account');

    expect(api.registrations, 1);
    expect(find.text('Marketplace'), findsOneWidget);
    expect(tokens.token, 'token-for-new@example.com');
  });

  testWidgets('store owners register as merchants awaiting approval', (
    tester,
  ) async {
    final api = FakeAuthApi();
    await startApp(tester, api: api);
    await openCreateAccount(tester);

    await tester.tap(find.text('I run a store'));
    await tester.pumpAndSettle();
    expect(find.textContaining('checked by the PLATERA team'), findsOneWidget);

    await enter(tester, 'Email', 'shop@example.com');
    await enter(tester, 'Password', password);
    await enter(tester, 'Confirm password', password);
    await tapButton(tester, 'Create account');

    expect(api.accounts['shop@example.com']!.$2, UserRole.merchant);
    expect(find.text('Merchant dashboard'), findsOneWidget);
    expect(find.text('Your store is waiting for approval'), findsOneWidget);
  });

  test(
    'profile parsing reads merchant approval and rejects unknown values',
    () {
      final merchant = AccountProfile.fromJson({
        'id': 'a',
        'email': 'm@example.com',
        'role': 'MERCHANT',
        'merchantApproval': 'APPROVED',
      });
      expect(merchant.isApprovedMerchant, isTrue);
      final customer = AccountProfile.fromJson({
        'id': 'b',
        'email': 'c@example.com',
        'role': 'CUSTOMER',
      });
      expect(customer.merchantApproval, isNull);
      expect(customer.isApprovedMerchant, isFalse);
      expect(
        () => AccountProfile.fromJson({
          'id': 'c',
          'email': 'x@example.com',
          'role': 'MERCHANT',
          'merchantApproval': 'MAYBE',
        }),
        throwsFormatException,
      );
    },
  );

  testWidgets('duplicate email is shown on the email field', (tester) async {
    final api = FakeAuthApi()
      ..accounts['taken@example.com'] = (password, UserRole.customer);
    await startApp(tester, api: api);
    await openCreateAccount(tester);

    await enter(tester, 'Email', 'taken@example.com');
    await enter(tester, 'Password', password);
    await enter(tester, 'Confirm password', password);
    await tapButton(tester, 'Create account');

    expect(
      find.text('An account with this email already exists.'),
      findsOneWidget,
    );
    expect(find.text('Create your account'), findsOneWidget);
  });

  testWidgets('a stored token restores the session from Java', (tester) async {
    await startApp(
      tester,
      tokens: MemoryTokenStore('stored-token'),
      fetchProfile: (token) async {
        expect(token, 'stored-token');
        return const AccountProfile(
          id: '00000000-0000-4000-8000-000000000002',
          email: 'merchant@example.com',
          role: UserRole.merchant,
        );
      },
    );

    expect(find.text('Merchant dashboard'), findsOneWidget);
  });

  testWidgets('a rejected stored token is deleted', (tester) async {
    final tokens = MemoryTokenStore('revoked-token');
    await startApp(tester, tokens: tokens);

    expect(find.text('Welcome back'), findsOneWidget);
    expect(tokens.token, isNull);
  });

  testWidgets('an offline restore keeps the token and offers a retry', (
    tester,
  ) async {
    final tokens = MemoryTokenStore('kept-token');
    await startApp(
      tester,
      tokens: tokens,
      fetchProfile: (_) async =>
          throw DioException(requestOptions: RequestOptions()),
    );

    expect(find.text('Can\'t reach PLATERA'), findsOneWidget);
    expect(tokens.token, 'kept-token');
  });

  testWidgets('sign out clears the token and returns to sign-in', (
    tester,
  ) async {
    final tokens = MemoryTokenStore();
    final api = FakeAuthApi()
      ..accounts['omar@example.com'] = (password, UserRole.customer);
    await startApp(tester, tokens: tokens, api: api);
    await enter(tester, 'Email', 'omar@example.com');
    await enter(tester, 'Password', password);
    await tapButton(tester, 'Sign in');

    await tester.tap(find.byTooltip('Sign out'));
    await tester.pumpAndSettle();

    expect(find.text('Welcome back'), findsOneWidget);
    expect(tokens.token, isNull);
  });
}

class _ThrottledAuthApi extends FakeAuthApi {
  @override
  Future<SignedIn> signIn(String email, String password) async =>
      throw const AuthFailure('TOO_MANY_ATTEMPTS');
}
