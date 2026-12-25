import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/administration/data/auth_api.dart';

import '../../support/fakes.dart';

Future<(FakeAuthApi, ProviderContainer)> openAccount(
  WidgetTester tester,
) async {
  final api = FakeAuthApi();
  final container = await startApp(
    tester,
    api: api,
    tokens: MemoryTokenStore('admin-token'),
    fetchProfile: (_) async => const AccountProfile(
      id: '00000000-0000-4000-8000-000000000009',
      email: 'admin@example.com',
      role: UserRole.admin,
      displayName: 'Old name',
    ),
  );
  await tester.tap(find.byTooltip('Your account'));
  await tester.pumpAndSettle();
  return (api, container);
}

Future<void> save(WidgetTester tester, String name) async {
  await tester.enterText(find.byType(TextFormField), name);
  await tester.tap(find.text('Save name'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('the name can be changed and removed', (tester) async {
    final (api, container) = await openAccount(tester);
    expect(find.text('Old name'), findsOneWidget);
    expect(find.text('admin@example.com'), findsOneWidget);

    await save(tester, '  Nur Aisyah ');
    expect(find.text('Name saved'), findsOneWidget);
    expect(container.read(sessionProvider).profile!.displayName, 'Nur Aisyah');

    await save(tester, '   ');
    expect(api.savedNames, ['Nur Aisyah', null]);
    expect(container.read(sessionProvider).profile!.displayName, isNull);
  });

  testWidgets('long names are refused by character, not by code unit', (
    tester,
  ) async {
    final (api, _) = await openAccount(tester);
    await save(tester, '🍚' * 81);
    expect(find.text('Use at most 80 characters.'), findsOneWidget);
    expect(api.savedNames, isEmpty);

    await save(tester, '🍚' * 80);
    expect(api.savedNames, ['🍚' * 80]);
  });

  testWidgets('a failed save keeps the text and explains', (tester) async {
    final (api, container) = await openAccount(tester);
    api.failNextName = const AuthFailure('NETWORK');

    await save(tester, 'New name');

    expect(
      find.text('Can\'t reach PLATERA. Check your connection.'),
      findsOneWidget,
    );
    expect(find.text('New name'), findsOneWidget);
    expect(container.read(sessionProvider).profile!.displayName, 'Old name');
  });

  test('profiles work with and without a name', () {
    const base = {'id': 'x', 'email': 'a@example.com', 'role': 'CUSTOMER'};
    expect(AccountProfile.fromJson(base).displayName, isNull);
    expect(
      AccountProfile.fromJson({...base, 'displayName': 'Aisyah'}).displayName,
      'Aisyah',
    );
    expect(
      () => AccountProfile.fromJson({...base, 'displayName': 7}),
      throwsFormatException,
    );
  });
}
