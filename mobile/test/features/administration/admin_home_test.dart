import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/administration/data/admin_api.dart';

import '../../support/fakes.dart';

/// In-memory administrator API that applies decisions like Java would.
class FakeAdminApi implements AdminApi {
  final stores = <MerchantApplication>[
    MerchantApplication(
      id: 'm1',
      email: 'fresh.shop@example.com',
      approval: MerchantApproval.pending,
      registeredAt: DateTime.utc(2026, 12, 10),
    ),
  ];
  final shelf = <ModeratedListing>[
    ModeratedListing(
      id: 'l1',
      productName: 'Jasmine rice 1 kg',
      storeName: 'Example Pantry',
      merchantEmail: 'merchant@example.com',
      price: '9.00',
      expiresAt: DateTime.utc(2030),
      merchantActive: true,
      hidden: false,
    ),
  ];
  final audits = <AuditEntry>[];
  final accounts = <AdminUser>[
    AdminUser(
      id: 'u1',
      email: 'shopper@example.com',
      role: UserRole.customer,
      active: true,
      createdAt: DateTime.utc(2026, 12, 1),
    ),
    AdminUser(
      id: 'u2',
      email: 'fresh.shop@example.com',
      role: UserRole.merchant,
      active: true,
      createdAt: DateTime.utc(2026, 12, 10),
      merchantApproval: MerchantApproval.pending,
    ),
    AdminUser(
      id: 'u3',
      email: 'gone@example.com',
      role: UserRole.customer,
      active: false,
      createdAt: DateTime.utc(2026, 11, 2),
    ),
  ];
  final userQueries = <(String, UserRole?)>[];
  AdminFailure? failNextDecision;

  @override
  Future<AdminOverview> overview() async => AdminOverview({
    'customers': 12,
    'merchantsPending': stores
        .where((s) => s.approval == MerchantApproval.pending)
        .length,
    'listingsHidden': shelf.where((l) => l.hidden).length,
  });

  @override
  Future<List<MerchantApplication>> merchants(
    MerchantApproval approval,
  ) async => stores.where((s) => s.approval == approval).toList();

  @override
  Future<void> decideMerchant(
    String id, {
    required bool approve,
    required String reason,
  }) async {
    final failure = failNextDecision;
    failNextDecision = null;
    if (failure != null) throw failure;
    final index = stores.indexWhere((s) => s.id == id);
    final store = stores[index];
    stores[index] = MerchantApplication(
      id: id,
      email: store.email,
      approval: approve ? MerchantApproval.approved : MerchantApproval.rejected,
      registeredAt: store.registeredAt,
      decisionReason: reason,
    );
    _log(approve ? 'MERCHANT_APPROVED' : 'MERCHANT_REJECTED', id, reason);
  }

  @override
  Future<List<ModeratedListing>> listings({bool? hidden}) async =>
      shelf.where((l) => hidden == null || l.hidden == hidden).toList();

  @override
  Future<void> moderateListing(
    String id, {
    required bool hide,
    required String reason,
  }) async {
    final index = shelf.indexWhere((l) => l.id == id);
    final old = shelf[index];
    shelf[index] = ModeratedListing(
      id: id,
      productName: old.productName,
      storeName: old.storeName,
      merchantEmail: old.merchantEmail,
      price: old.price,
      expiresAt: old.expiresAt,
      merchantActive: old.merchantActive,
      hidden: hide,
    );
    _log(hide ? 'LISTING_HIDDEN' : 'LISTING_SHOWN', id, reason);
  }

  @override
  Future<List<AuditEntry>> audit() async => audits.reversed.toList();

  @override
  Future<List<AdminUser>> users({String query = '', UserRole? role}) async {
    userQueries.add((query, role));
    return accounts
        .where((u) => u.email.contains(query.toLowerCase()))
        .where((u) => role == null || u.role == role)
        .toList();
  }

  void _log(String action, String subject, String reason) => audits.add(
    AuditEntry(
      action: action,
      subjectId: subject,
      actorEmail: 'admin@example.com',
      reason: reason,
      occurredAt: DateTime.utc(2026, 12, 16, 8),
    ),
  );
}

Future<FakeAdminApi> openAdmin(WidgetTester tester) async {
  final admin = FakeAdminApi();
  await startApp(
    tester,
    tokens: MemoryTokenStore('admin-token'),
    fetchProfile: (_) async => const AccountProfile(
      id: '00000000-0000-4000-8000-000000000009',
      email: 'admin@example.com',
      role: UserRole.admin,
    ),
    extra: [adminApiProvider.overrideWithValue(admin)],
  );
  return admin;
}

Future<void> openTab(WidgetTester tester, String label) async {
  await tester.tap(
    find.descendant(of: find.byType(NavigationBar), matching: find.text(label)),
  );
  await tester.pumpAndSettle();
}

Future<void> giveReason(
  WidgetTester tester,
  String reason,
  String action,
) async {
  await tester.enterText(find.widgetWithText(TextFormField, 'Reason'), reason);
  await tester.tap(find.widgetWithText(FilledButton, action));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('admins land on the overview with live counts', (tester) async {
    await openAdmin(tester);

    expect(find.text('Overview'), findsWidgets);
    expect(find.text('Customers'), findsOneWidget);
    expect(find.text('12'), findsOneWidget);
    expect(find.text('Stores waiting'), findsOneWidget);
  });

  testWidgets('approving a store needs a reason and is logged', (tester) async {
    final admin = await openAdmin(tester);
    await openTab(tester, 'Stores');
    expect(find.text('fresh.shop@example.com'), findsOneWidget);

    await tester.tap(find.byTooltip('Approve fresh.shop@example.com'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Approve'));
    await tester.pumpAndSettle();
    expect(find.text('Enter a reason.'), findsOneWidget);
    expect(admin.audits, isEmpty);

    await giveReason(tester, 'Food licence checked', 'Approve');
    expect(find.text('Store approved'), findsOneWidget);
    expect(find.text('No stores are waiting for approval.'), findsOneWidget);
    expect(admin.stores.single.approval, MerchantApproval.approved);

    await openTab(tester, 'Activity');
    expect(find.widgetWithText(ListTile, 'Store approved'), findsOneWidget);
    expect(find.textContaining('Food licence checked'), findsOneWidget);
  });

  testWidgets('a store decided elsewhere shows a clear message', (
    tester,
  ) async {
    final admin = await openAdmin(tester)
      ..failNextDecision = const AdminFailure('ALREADY_DECIDED');
    await openTab(tester, 'Stores');

    await tester.tap(find.byTooltip('Reject fresh.shop@example.com'));
    await tester.pumpAndSettle();
    await giveReason(tester, 'Duplicate store', 'Reject');

    expect(
      find.text('Another administrator already decided this store.'),
      findsOneWidget,
    );
    expect(admin.stores.single.approval, MerchantApproval.pending);
  });

  testWidgets('hiding and showing a listing', (tester) async {
    final admin = await openAdmin(tester);
    await openTab(tester, 'Listings');
    expect(find.text('Jasmine rice 1 kg'), findsOneWidget);

    await tester.tap(find.widgetWithText(OutlinedButton, 'Hide'));
    await tester.pumpAndSettle();
    await giveReason(tester, 'Wrong photo', 'Hide');
    expect(admin.shelf.single.hidden, isTrue);
    expect(find.textContaining('Hidden'), findsWidgets);

    await tester.tap(find.widgetWithText(OutlinedButton, 'Show'));
    await tester.pumpAndSettle();
    await giveReason(tester, 'Photo fixed', 'Show');
    expect(admin.shelf.single.hidden, isFalse);
    expect(admin.audits.map((e) => e.action), [
      'LISTING_HIDDEN',
      'LISTING_SHOWN',
    ]);
  });

  testWidgets('accounts can be searched and filtered by role', (tester) async {
    final admin = await openAdmin(tester);
    await openTab(tester, 'Accounts');

    expect(find.text('shopper@example.com'), findsOneWidget);
    expect(find.textContaining('Store · Waiting'), findsOneWidget);
    expect(find.textContaining('Disabled'), findsOneWidget);

    await tester.tap(
      find.descendant(
        of: find.byWidgetPredicate((widget) => widget is SegmentedButton),
        matching: find.text('Stores'),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('shopper@example.com'), findsNothing);
    expect(find.text('fresh.shop@example.com'), findsOneWidget);
    expect(admin.userQueries.last, ('', UserRole.merchant));

    await tester.enterText(
      find.widgetWithText(TextField, 'Search by email'),
      'nobody',
    );
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    expect(find.text('No accounts match.'), findsOneWidget);
    expect(admin.userQueries.last, ('nobody', UserRole.merchant));
  });

  test('admin data parses Java responses', () {
    final listing = ModeratedListing.fromJson({
      'id': 'l',
      'productName': 'Milk',
      'storeId': 's',
      'storeName': 'Shop',
      'merchantEmail': 'm@example.com',
      'discountedPrice': '4.50',
      'expiresAt': '2030-01-20T12:00:00Z',
      'merchantActive': true,
      'moderation': 'HIDDEN',
    });
    expect(listing.hidden, isTrue);
    expect(listing.price, '4.50');
    final merchant = AdminUser.fromJson({
      'id': 'u',
      'email': 'shop@example.com',
      'role': 'MERCHANT',
      'status': 'DISABLED',
      'merchantApproval': 'REJECTED',
      'createdAt': '2026-12-01T00:00:00Z',
    });
    expect(merchant.role, UserRole.merchant);
    expect(merchant.active, isFalse);
    expect(merchant.merchantApproval, MerchantApproval.rejected);
    final customer = AdminUser.fromJson({
      'id': 'c',
      'email': 'c@example.com',
      'role': 'CUSTOMER',
      'status': 'ACTIVE',
      'createdAt': '2026-12-01T00:00:00Z',
    });
    expect(customer.merchantApproval, isNull);
    final overview = AdminOverview.fromJson({'customers': 3, 'admins': 1});
    expect(overview['customers'], 3);
    expect(overview['listingsHidden'], 0);
  });
}
