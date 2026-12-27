import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/administration/data/admin_api.dart';
import 'package:platera/features/administration/presentation/auth_widgets.dart';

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
  int pageSize = 50;
  int detailRequests = 0;
  AdminFailure? failNextPage;

  AdminPage<T> _page<T>(List<T> all, int page) {
    final failure = failNextPage;
    if (page > 0 && failure != null) {
      failNextPage = null;
      throw failure;
    }
    return AdminPage(
      all.skip(page * pageSize).take(pageSize).toList(),
      hasMore: (page + 1) * pageSize < all.length,
    );
  }

  AdminFailure? failNextDecision;
  AdminFailure? failNextStatistics;

  @override
  Future<AdminOverview> overview() async => AdminOverview({
    for (final key in AdminOverview.keys) key: 0,
    'customers': 12,
    'merchantsPending': stores
        .where((s) => s.approval == MerchantApproval.pending)
        .length,
    'listingsHidden': shelf.where((l) => l.hidden).length,
  });

  @override
  Future<AdminStatistics> statistics() async {
    final failure = failNextStatistics;
    failNextStatistics = null;
    if (failure != null) throw failure;
    return const AdminStatistics(placed: 41, collected: 29);
  }

  @override
  Future<AdminPage<MerchantApplication>> merchants(
    MerchantApproval approval, {
    int page = 0,
  }) async => _page(stores.where((s) => s.approval == approval).toList(), page);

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
  Future<AdminPage<ModeratedListing>> listings({
    bool? hidden,
    int page = 0,
  }) async => _page(
    shelf.where((l) => hidden == null || l.hidden == hidden).toList(),
    page,
  );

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
  Future<AdminPage<AuditEntry>> audit({int page = 0}) async =>
      _page(audits.reversed.toList(), page);

  @override
  Future<AdminPage<AdminUser>> users({
    String query = '',
    UserRole? role,
    bool? active,
    int page = 0,
  }) async {
    userQueries.add((query, role));
    return _page(
      accounts
          .where((u) => u.email.contains(query.toLowerCase()))
          .where((u) => role == null || u.role == role)
          .where((u) => active == null || u.active == active)
          .toList(),
      page,
    );
  }

  @override
  Future<AdminUserDetail> user(String id) async {
    detailRequests++;
    final found = accounts.where((u) => u.id == id);
    if (found.isEmpty) throw const AdminFailure('USER_NOT_FOUND');
    return AdminUserDetail(
      user: found.single,
      hasPassword: id != 'u3',
      decisionReason: id == 'u2' ? 'Licence missing' : null,
      decidedAt: id == 'u2' ? DateTime.utc(2026, 12, 11) : null,
    );
  }

  @override
  Future<AdminUserDetail> setUserActive(
    String id, {
    required bool active,
    required String reason,
  }) async {
    final failure = failNextDecision;
    failNextDecision = null;
    if (failure != null) throw failure;
    final index = accounts.indexWhere((u) => u.id == id);
    final old = accounts[index];
    accounts[index] = AdminUser(
      id: id,
      email: old.email,
      role: old.role,
      active: active,
      createdAt: old.createdAt,
      merchantApproval: old.merchantApproval,
    );
    _log(active ? 'ACCOUNT_ENABLED' : 'ACCOUNT_DISABLED', id, reason);
    return user(id);
  }

  void _log(String action, String subject, String reason) => audits.add(
    AuditEntry(
      id: 'a${audits.length}',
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

Future<void> tapInSheet(WidgetTester tester, String label) async {
  await tester.ensureVisible(find.text(label));
  await tester.pumpAndSettle();
  await tester.tap(find.text(label));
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

  testWidgets('the overview shows order counts', (tester) async {
    await openAdmin(tester);
    await tester.scrollUntilVisible(find.text('Orders collected'), 200);
    expect(find.text('Orders placed'), findsOneWidget);
    expect(find.text('41'), findsOneWidget);
    expect(find.text('29'), findsOneWidget);
  });

  testWidgets('the overview opens the model test report', (tester) async {
    await openAdmin(tester);
    await tester.scrollUntilVisible(find.text('AI model tests'), 200);
    await tester.tap(find.text('AI model tests'));
    await tester.pumpAndSettle();
    expect(find.text('No model passed'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Customers'), findsOneWidget);
  });

  testWidgets('failed order counts are an error, not zero', (tester) async {
    final admin = await openAdmin(tester);
    admin.failNextStatistics = const AdminFailure('NETWORK');
    await tester.drag(find.byType(ListView).first, const Offset(0, 400));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
    expect(find.text('Orders placed'), findsNothing);
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Orders placed'), 200);
    expect(find.text('41'), findsOneWidget);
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
    expect(find.textContaining('Customer · Disabled'), findsOneWidget);

    await tester.tap(find.widgetWithText(ChoiceChip, 'Stores'));
    await tester.pumpAndSettle();
    expect(find.text('shopper@example.com'), findsNothing);
    expect(find.text('fresh.shop@example.com'), findsOneWidget);
    expect(admin.userQueries.last, ('', UserRole.merchant));

    await tester.enterText(find.byType(TextField), 'nobody');
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    expect(find.text('No accounts match.'), findsOneWidget);
    expect(admin.userQueries.last, ('nobody', UserRole.merchant));
  });

  testWidgets('long lists load page by page without repeating rows', (
    tester,
  ) async {
    final admin = await openAdmin(tester)
      ..pageSize = 2;
    await openTab(tester, 'Accounts');
    expect(find.text('shopper@example.com'), findsOneWidget);
    expect(find.text('gone@example.com'), findsNothing);

    // A new registration shifts u2 onto the second page.
    admin.accounts.insert(
      0,
      AdminUser(
        id: 'u0',
        email: 'newest@example.com',
        role: UserRole.customer,
        active: true,
        createdAt: DateTime.utc(2026, 12, 20),
      ),
    );
    admin.failNextPage = const AdminFailure('NETWORK');
    await tester.tap(find.text('Load more'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Can\'t reach PLATERA'), findsOneWidget);
    expect(find.text('shopper@example.com'), findsOneWidget);

    await tester.tap(find.text('Load more'));
    await tester.pumpAndSettle();
    expect(find.text('fresh.shop@example.com'), findsOneWidget);
    expect(find.text('gone@example.com'), findsOneWidget);
    expect(find.text('Load more'), findsNothing);
  });

  testWidgets('disabled accounts can be filtered and opened', (tester) async {
    final admin = await openAdmin(tester);
    await openTab(tester, 'Accounts');
    await tester.tap(find.widgetWithText(FilterChip, 'Disabled only'));
    await tester.pumpAndSettle();
    expect(find.text('shopper@example.com'), findsNothing);

    await tester.tap(find.text('gone@example.com'));
    await tester.pumpAndSettle();
    expect(admin.detailRequests, 1);
    expect(find.text('Disabled'), findsOneWidget);
    expect(find.text('Not set, so can\'t sign in'), findsOneWidget);
    expect(find.text('Store approval'), findsNothing);
  });

  testWidgets('disabling and enabling an account is logged', (tester) async {
    final admin = await openAdmin(tester);
    await openTab(tester, 'Accounts');
    await tester.tap(find.text('shopper@example.com'));
    await tester.pumpAndSettle();

    await tapInSheet(tester, 'Disable account');
    await tester.tap(find.widgetWithText(FilledButton, 'Disable'));
    await tester.pumpAndSettle();
    expect(find.text('Enter a reason.'), findsOneWidget);
    await giveReason(tester, 'Repeated abuse', 'Disable');
    expect(admin.accounts.first.active, isFalse);
    expect(find.text('Enable account'), findsOneWidget);
    expect(find.byType(FormErrorBanner), findsNothing);

    await tapInSheet(tester, 'Enable account');
    await giveReason(tester, 'Appeal accepted', 'Enable');
    expect(admin.accounts.first.active, isTrue);
    expect(find.text('Disable account'), findsOneWidget);

    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();
    await openTab(tester, 'Activity');
    expect(find.text('Account disabled'), findsOneWidget);
    expect(find.text('Account enabled'), findsOneWidget);
  });

  testWidgets('a refused account change is explained', (tester) async {
    final admin = await openAdmin(tester);
    await openTab(tester, 'Accounts');
    await tester.tap(find.text('shopper@example.com'));
    await tester.pumpAndSettle();
    admin.failNextDecision = const AdminFailure('STATUS_UNCHANGED');

    await tapInSheet(tester, 'Disable account');
    await giveReason(tester, 'Too late', 'Disable');

    expect(
      find.text('This account was already changed by someone else.'),
      findsOneWidget,
    );
    expect(admin.audits, isEmpty);
    expect(admin.detailRequests, 2);
  });

  testWidgets('administrators cannot disable themselves', (tester) async {
    final admin = await openAdmin(tester);
    admin.accounts.add(
      AdminUser(
        id: '00000000-0000-4000-8000-000000000009',
        email: 'admin@example.com',
        role: UserRole.admin,
        active: true,
        createdAt: DateTime.utc(2026, 11),
      ),
    );
    await openTab(tester, 'Accounts');
    await tester.tap(find.text('admin@example.com'));
    await tester.pumpAndSettle();

    expect(
      find.text('This is your account, so you can\'t disable it.'),
      findsOneWidget,
    );
    expect(find.text('Disable account'), findsNothing);
  });

  testWidgets('store details show the last decision', (tester) async {
    await openAdmin(tester);
    await openTab(tester, 'Accounts');
    await tester.tap(find.text('fresh.shop@example.com'));
    await tester.pumpAndSettle();
    expect(find.text('Licence missing'), findsOneWidget);
    expect(find.text('Store approval'), findsOneWidget);
  });

  testWidgets('a search Java would refuse is not sent; clearing resets', (
    tester,
  ) async {
    final admin = await openAdmin(tester);
    await openTab(tester, 'Accounts');
    await tester.enterText(find.byType(TextField), 'shopper');
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    final sent = admin.userQueries.length;

    await tester.enterText(find.byType(TextField), 'x' * 255);
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    expect(find.text('Use at most 254 characters.'), findsOneWidget);
    expect(admin.userQueries.length, sent);

    await tester.tap(find.byTooltip('Clear search'));
    await tester.pumpAndSettle();
    expect(find.text('Use at most 254 characters.'), findsNothing);
    expect(admin.userQueries.last, ('', null));
  });

  testWidgets('every tab fits a small phone with large text', (tester) async {
    tester.view
      ..physicalSize = const Size(320, 640)
      ..devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await openAdmin(tester);
    for (final tab in ['Stores', 'Listings', 'Accounts', 'Activity']) {
      await openTab(tester, tab);
      expect(tester.takeException(), isNull, reason: tab);
    }
  });

  testWidgets('wide windows use a rail and keep the filter when resized', (
    tester,
  ) async {
    tester.view
      ..physicalSize = const Size(1200, 400)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await openAdmin(tester);
    expect(find.byType(NavigationBar), findsNothing);
    await tester.tap(
      find.descendant(
        of: find.byType(NavigationRail),
        matching: find.text('Listings'),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(ChoiceChip, 'Hidden'));
    await tester.pumpAndSettle();

    tester.view.physicalSize = const Size(500, 800);
    await tester.pumpAndSettle();
    expect(find.byType(NavigationBar), findsOneWidget);
    expect(
      tester
          .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'Hidden'))
          .selected,
      isTrue,
    );
  });

  test('pages parse Java paging and reject other shapes', () {
    AdminPage<String> page(int number, int total) => AdminPage.fromJson({
      'items': [
        {'id': 'x'},
      ],
      'page': number,
      'size': 50,
      'total': total,
    }, (json) => json['id']! as String);
    expect(page(0, 51).hasMore, isTrue);
    expect(page(1, 100).hasMore, isFalse);
    expect(page(0, 51).items, ['x']);
    expect(
      () => AdminPage.fromJson({'items': <Object?>[]}, (json) => json),
      throwsFormatException,
    );
    final detail = AdminUserDetail.fromJson({
      'id': 'u',
      'email': 'shop@example.com',
      'role': 'MERCHANT',
      'status': 'ACTIVE',
      'merchantApproval': 'APPROVED',
      'createdAt': '2026-12-01T00:00:00Z',
      'hasPassword': true,
      'merchantDecisionReason': 'Licence checked',
      'merchantDecidedAt': '2026-12-02T00:00:00Z',
    });
    expect(detail.hasPassword, isTrue);
    expect(detail.decisionReason, 'Licence checked');
    expect(detail.decidedAt, DateTime.utc(2026, 12, 2));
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
    final overview = AdminOverview.fromJson({
      for (final (index, key) in AdminOverview.keys.indexed) key: index,
    });
    expect(overview['customers'], 0);
    expect(overview['listingsAvailable'], 9);
    final orders = AdminStatistics.fromJson({
      'ordersPlaced': 5,
      'ordersCollected': 2,
    });
    expect((orders.placed, orders.collected), (5, 2));
    expect(() => AdminStatistics.fromJson(const {}), throwsA(anything));
  });
}
